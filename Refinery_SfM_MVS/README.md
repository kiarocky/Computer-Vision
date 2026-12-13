# Industrial Plant 3D Reconstruction (SfM + MVS)

An image-based reconstruction project using selected views of the NORA industrial replica, an open, full-scale non-operational oil-and-gas-like process facility. This is a more appropriate source than unrelated refinery stock photos: it provides real overlapping panoramic captures of pipes, tanks, pumps, valves and steel structure, and is openly licensed under CC BY 4.0. The source also contains TLS scans and a CAD model, but this project reconstructs from the selected images and does not substitute those reference products for the SfM/MVS result.

## Pipeline

1. Download six adjacent panorama captures from the official Zenodo record with `download_nora_sample.py` (about 1.2 GB of original panorama data; they are not copied into Git).
2. Reproject each equirectangular panorama into six overlapping perspective images using `make_views.py` (90° field of view, 60° yaw spacing).
3. Run COLMAP Structure-from-Motion to estimate camera poses and a sparse point cloud. By default, COLMAP selects the initial image pair automatically; optional seed-image overrides are available when a specific cross-station pair has been verified for a particular dataset.
4. Import the undistorted COLMAP scene into OpenMVS; densify the full 960-pixel views using up to eight neighbors, then reconstruct a surface mesh on CPU. Mesh cleanup uses free-space support, a stricter spurious-face filter and no automatic hole closing, so unseen gaps between pipes and frames are not bridged into large solid sheets.
5. Copy the dense cloud and reconstructed triangle mesh into `results/`, then generate both a shaded mesh image and a self-contained interactive 3D viewer.

The saved perspective views are the compact, redistributable working sample. Each image has its source panorama and orientation recorded in `view_manifest.json`. Because these are separate TLS scanner stations rather than a handheld camera sequence, and the input panoramas are reprojected into virtual perspective cameras, the SfM reconstruction is partial. In the earlier recorded run, COLMAP registered 31 of 36 views and produced 545 sparse points with a mean reprojection error of 0.488 px. OpenMVS generated 6,897 dense points and a mesh with 5,076 vertices and 10,140 faces. That earlier mesh visibly bridged unobserved gaps and should be treated as a diagnostic output; the updated pipeline below disables automatic hole closing and tightens mesh cleanup. Reflections, repeated pipes, dark surfaces and occlusion still limit image matching and depth estimation, so this is not a survey-grade model.

View contact sheet: `results/views_contact.jpg`. The currently committed surface mesh (5,076 vertices and 10,140 faces) is from the earlier run and contains false bridges; its preview is retained only to show the diagnosed failure. Re-run the updated pipeline below to replace the mesh, PNG and interactive viewer with the cleaned reconstruction. The original PLY outputs open in CloudCompare or MeshLab. The SfM coordinate scale and axes are arbitrary because the image-only reconstruction has no metric control points.

![Earlier diagnostic mesh with unsupported bridges; regenerate using the updated pipeline below](results/refinery_mesh_preview.png)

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

After running the reconstruction, `run_colmap.ps1` copies the OpenMVS dense cloud and mesh to `results/` and creates both previews automatically. COLMAP chooses its initial pair automatically unless both `-InitialImage1` and `-InitialImage2` are supplied. The script now validates manual seed names only when supplied, supports an optional COLMAP mask directory (`-MaskPath`), and selects the sparse model with the highest registered-image count instead of inferring that count from a binary-file size. The defaults use full input resolution (`-DenseResolutionLevel 0`, `-DenseMaxResolution 960`), up to eight source views, free-space support, `--remove-spurious 4`, and `--close-holes 0`. This is intended to keep unsupported surfaces open instead of filling gaps between plant structures. To regenerate previews from an existing mesh later:

```bash
python make_preview.py results/refinery_mesh.ply results/refinery_mesh_preview.png
python make_interactive_preview.py results/refinery_mesh.ply results/refinery_mesh_viewer.html
```

Install COLMAP and OpenMVS (Windows x64) from their official release pages. Put `colmap.exe` on `PATH` or set `COLMAP_EXE` to its full path. By default the script looks for OpenMVS 2.4.0 at `../tools/openmvs/vc17/x64/Release`; otherwise pass `-OpenMvsBin`. The script runs feature extraction, matching, sparse mapping, undistortion, OpenMVS dense reconstruction and meshing:

```powershell
./run_colmap.ps1
```

The pipeline uses COLMAP's CPU-capable sparse SfM and OpenMVS's CPU dense reconstruction, so an NVIDIA GPU is not required. Full-resolution dense processing uses more memory and time than the earlier low-resolution run. If only sparse SfM is needed, run `./run_colmap.ps1 -SkipDense`. Intermediate outputs are written under the ignored `reconstruction/` folder; the full-resolution 360° source panoramas under ignored `source_panoramas/` are not committed. The compact final PLY results and preview are committed under `results/` after a successful rerun.

## Reproducibility and attribution

Dataset: NORA, *A multimodal 3D dataset of an oil and gas non-operational replica*, Zenodo record [10.5281/zenodo.15269127](https://doi.org/10.5281/zenodo.15269127), licensed CC BY 4.0. Cite the dataset paper when reusing the images. Source file names and SHA-256 checksums are listed in `source_manifest.json`. This repository includes perspective crops derived from the source panoramas with attribution retained in their manifest; original full-resolution 360° panoramas are downloaded by the script rather than committed.

The compact PLY results, shaded PNG, and self-contained HTML viewer are committed under `results/`. The HTML viewer includes the mesh data and uses built-in WebGL, so it needs no Python package or external script when opened locally.

COLMAP is a separate BSD-licensed SfM/MVS tool. See [official COLMAP installation and release resources](https://colmap.github.io/install.html).
