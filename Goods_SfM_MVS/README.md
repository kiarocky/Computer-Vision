# Sports Shoe Reconstruction with COLMAP and OpenMVS

This project reconstructs a scanned Adidas sports shoe from 48 masked multi-view images, using COLMAP for Structure-from-Motion (SfM) and OpenMVS for dense reconstruction and meshing. It includes a real Amazon running-shoe catalog gallery as a comparison sample, but that gallery is not used as the reconstruction input because its eight images mix viewpoints, scales, crops, a lifestyle image, and one image showing two shoes. Those are useful product photos, but not a consistent photogrammetry sequence.

## The failure this project addresses

The earlier object trial registered only 70 of 200 frames and produced a noisy, incomplete mesh. Its rotating object shared the frames with a mostly static background, so background features falsely suggested that the whole scene was rigid. The resulting camera solution was unstable and the dense stage triangulated inconsistent surfaces.

This run fixes the input and pipeline conditions that caused that failure:

- The new test uses a stationary shoe with a moving camera and 48 overlapping views.
- The source supplies a foreground alpha channel; the project preserves it as a binary COLMAP mask, so background features do not enter SfM.
- Diffuse-only views reduce moving specular highlights on the glossy shoe.
- COLMAP estimates one shared camera model rather than reusing a hard-coded focal length intended for a different image size and field of view.
- The runner validates image/mask pairs, chooses the sparse model with the highest registered-image count, and refuses dense meshing if fewer than 65% of the views register.
- OpenMVS mesh cleanup leaves unseen holes open instead of filling them into a blob.

## Verified reconstruction

The CPU run registered **48/48 views** and produced 9,929 sparse points with a mean reprojection error of **0.230 px**. OpenMVS produced a dense point cloud and a triangular surface mesh with **188,878 vertices and 374,994 faces**. The shaded preview has been inspected: the overall shoe silhouette and major surfaces are recognizable, while small holes and local surface noise remain around low-texture and occluded areas.

For an approximate shape check, the mesh was similarity-aligned to the separately supplied reference model (not used as reconstruction input). The deterministically sampled symmetric mean distance was **1.31% of the reference bounding-box diagonal**; the 95th percentile was **5.29%**, and 94.5% of sampled points fell within 5%. This is a sampled geometric comparison, not a claim of exact scan accuracy.

![Inspected Adidas shoe surface mesh](results/shoe_mesh_preview.png)

The Amazon gallery contact sheet is included at [`amazon_catalog_sample/contact_sheet.jpg`](amazon_catalog_sample/contact_sheet.jpg) for comparison with the controlled photogrammetry views.

The generic refinery runner was also corrected: empty default seed-image names are no longer checked as if they were real files, and candidate sparse models are ranked by the actual registered-image count instead of `images.bin` byte size. `-MaskPath` is optional for datasets that have masks.

## Dataset and attribution

The 48 diffuse-only views are from the [Synthetic Photogrammetric Survey Dataset](https://zenodo.org/records/15402118), prepared by the Visual Computing Lab at CNR-ISTI. They are 1280 × 1280 JPEG derivatives of the dataset's 2000 × 2000 transparent PNG views. The shoe asset is **“Scanned Adidas Sports Shoe” by 3Digify**, originally published on [Sketchfab](https://skfb.ly/QZo9) under **CC BY 4.0**. Dataset and source-model attribution are retained in [`ATTRIBUTION.md`](ATTRIBUTION.md).

The Amazon comparison gallery is for **Klepe Men's Running Shoes**, ASIN `B086T3Z27G`, from the Amazon Berkeley Objects dataset. The eight catalog images are included in `amazon_catalog_sample/images/` under the dataset's CC BY 4.0 terms. Credit the image/data provider as Amazon.com and the dataset authors listed in `ATTRIBUTION.md`. These catalog photos are not a 360° sequence, and no matching 3D model or turntable capture is present for this product in the dataset metadata.

## Run

Requirements: Windows x64, Python 3.10+ with packages in `requirements.txt`, and COLMAP 4.2+ and OpenMVS 2.4+ available locally. This run used CPU builds of COLMAP and OpenMVS; no GPU is required.

```powershell
python -m pip install -r requirements.txt
./run_colmap.ps1 `
  -ColmapExe 'C:/tools/colmap/bin/colmap.exe' `
  -OpenMvsBin 'C:/tools/openmvs/vc17/x64/Release' `
  -ResolutionLevel 1 `
  -MaxResolution 1280
```

The script rebuilds its local `reconstruction/` workspace. It does not alter source images, masks, or the reference model. For a sparse-only check, add `-SkipDense`.

## Outputs

- `results/shoe_mesh.ply` — triangular OpenMVS surface mesh.
- `results/shoe_dense_points.ply` — dense point cloud.
- `results/shoe_mesh_preview.png` — shaded PNG preview.
- `results/shoe_views_contact.png` — contact sheet of all 48 source views.
- `results/shoe_mesh_viewer.html` — self-contained, interactive 3D viewer.
- `results/mesh_quality.json` — approximate similarity-aligned comparison against the reference mesh.
- `results/sparse_summary.txt` — COLMAP registered-view and reprojection summary.

Open the HTML viewer in a modern browser, or inspect the PLY files in CloudCompare or MeshLab. Image-only SfM does not recover metric scale; the mesh orientation and scale are arbitrary.

## Scope and limitation

This verifies COLMAP/OpenMVS on an e-commerce-style sports shoe with controlled multi-view coverage. It does **not** claim that a typical Amazon or Shopify product gallery alone contains enough geometric evidence for a reliable full 3D scan. The included Amazon gallery demonstrates why: it has eight catalog images but no known camera trajectory, consistent framing, or common background, and several pictures show different shoe arrangements. A real store listing would need a true spin sequence or a newly captured turntable/handheld photo set to build a defensible 3D model.
