# Industrial Plant 3D Reconstruction (SfM + MVS)

An image-based reconstruction project using selected views of the NORA industrial replica, an open, full-scale non-operational oil-and-gas-like process facility. This is a more appropriate source than unrelated refinery stock photos: it provides real overlapping panoramic captures of pipes, tanks, pumps, valves and steel structure, and is openly licensed under CC BY 4.0. The source also contains TLS scans and a CAD model, but this project reconstructs from the selected images and does not substitute those reference products for the SfM/MVS result.

## Pipeline

1. Download six adjacent panorama captures from the official Zenodo record with `download_nora_sample.py` (about 1.2 GB of original panorama data; they are not copied into Git).
2. Reproject each equirectangular panorama into six overlapping perspective images using `make_views.py` (90° field of view, 60° yaw spacing).
3. Run COLMAP Structure-from-Motion to estimate camera poses and a sparse point cloud. The pipeline seeds incremental mapping with a cross-station image pair that was verified to have a usable baseline; IDs are looked up by image name, not hard-coded.
4. Import the undistorted COLMAP scene into OpenMVS; estimate MVS neighbor pairs from the image-pair baselines, densify it and reconstruct a surface mesh on CPU.
5. Copy the dense cloud and reconstructed triangle mesh into `results/`, then generate both a shaded mesh image and a self-contained interactive 3D viewer.

The saved perspective views are the compact, redistributable working sample. Each image has its source panorama and orientation recorded in `view_manifest.json`. Because these are separate TLS scanner stations rather than a handheld camera sequence, and the input panoramas are reprojected into virtual perspective cameras, the SfM reconstruction is partial. In the recorded run, COLMAP registered 31 of 36 views and produced 545 sparse points with a mean reprojection error of 0.488 px. OpenMVS generated 6,897 dense points and a mesh with 5,076 vertices and 10,140 faces. This is a sample reconstruction, not a survey-grade model; reflections, repeated pipes, dark surfaces and occlusion limit matching and dense depth estimation.

View contact sheet: `results/views_contact.jpg`. The committed surface mesh contains 5,076 vertices and 10,140 triangular faces. The PNG below is rendered from those triangles (not from the point cloud). For rotation, zoom and wireframe inspection, open the [interactive 3D viewer](results/refinery_mesh_viewer.html) in a browser. The original PLY outputs are `results/refinery_dense_points.ply` and `results/refinery_mesh.ply`; the mesh also opens in CloudCompare or MeshLab. The SfM coordinate scale and axes are arbitrary because the image-only reconstruction has no metric control points.

![Shaded triangular surface mesh reconstructed from the NORA views](results/refinery_mesh_preview.png)

## Setup

Install Python dependencies:

```bash
python -m pip install -r requirements.txt
```

Download the six selected source panoramas and convert them:

```bash
python download_nora_sample.py
python make_views.py
python make_contact_sheet.py
```

After running the reconstruction, `run_colmap.ps1` copies the OpenMVS dense cloud and mesh to `results/` and creates both previews automatically. To regenerate them from a mesh later:

```bash
python make_preview.py results/refinery_mesh.ply results/refinery_mesh_preview.png
python make_interactive_preview.py results/refinery_mesh.ply results/refinery_mesh_viewer.html
```

Install COLMAP and OpenMVS (Windows x64) from their official release pages. Put `colmap.exe` on `PATH` or set `COLMAP_EXE` to its full path. By default the script looks for OpenMVS 2.4.0 at `../tools/openmvs/vc17/x64/Release`; otherwise pass `-OpenMvsBin`. The script runs feature extraction, matching, seeded sparse mapping, undistortion, OpenMVS dense reconstruction and meshing:

```powershell
./run_colmap.ps1
```

The pipeline uses COLMAP's CPU-capable sparse SfM and OpenMVS's CPU dense reconstruction, so an NVIDIA GPU is not required. Dense processing takes several minutes and memory. If only sparse SfM is needed, run `./run_colmap.ps1 -SkipDense`. Intermediate outputs are written under the ignored `reconstruction/` folder; the full-resolution 360° source panoramas under ignored `source_panoramas/` are not committed. The compact final PLY results and preview are committed under `results/`.

## Reproducibility and attribution

Dataset: NORA, *A multimodal 3D dataset of an oil and gas non-operational replica*, Zenodo record [10.5281/zenodo.15269127](https://doi.org/10.5281/zenodo.15269127), licensed CC BY 4.0. Cite the dataset paper when reusing the images. Source file names and SHA-256 checksums are listed in `source_manifest.json`. This repository includes perspective crops derived from the source panoramas with attribution retained in their manifest; original full-resolution 360° panoramas are downloaded by the script rather than committed.

The compact PLY results, shaded PNG, and self-contained HTML viewer are committed under `results/`. The HTML viewer includes the mesh data and uses built-in WebGL, so it needs no Python package or external script when opened locally.

COLMAP is a separate BSD-licensed SfM/MVS tool. See [official COLMAP installation and release resources](https://colmap.github.io/install.html).
