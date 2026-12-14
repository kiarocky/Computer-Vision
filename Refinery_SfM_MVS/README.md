# Industrial Plant 3D Reconstruction with COLMAP and OpenMVS

This project reconstructs an oil-and-gas-like industrial replica from six adjacent NORA scanner panoramas. It turns 360-degree captures into overlapping perspective images, estimates camera poses and sparse geometry with COLMAP, builds dense surfaces with OpenMVS, and publishes a PLY mesh, point cloud, shaded preview, and interactive browser viewer.

The saved image sample is a research/demo reconstruction. It is not a survey deliverable: the source images are virtual perspective crops made from scanner panoramas, the cameras are separated TLS stations rather than a continuous handheld trajectory, some views have weak overlap, and image-only SfM has no metric scale without an external reference.

## The diagnosed failure and the fix

The first mesh was visibly wrong: several large triangles bridged empty space between pipes and equipment, so the plant structure read as a solid faceted lump. The capture contributes to this: repeated pipes, dark and reflective surfaces, occlusion, and the wide spacing between scanner stations create weak or ambiguous depth evidence. The old mesh settings then closed holes and smoothed across gaps that were actually unobserved.

The pipeline now disables automatic hole closing and smoothing, enables free-space support, removes spurious components and spikes, checks seed-image overrides only when supplied, supports optional image masks, and selects the COLMAP model with the most registered images by reading `model_analyzer` output. This avoids turning empty seed defaults into missing-file errors or choosing a weaker model based on the byte size of a binary file. A cleaned mesh can retain real holes: that is more honest than filling a pipe corridor with invented surfaces.

The new run did reduce the unsupported bridges, but it did **not** produce a complete, connected refinery model. The sparse solve registered 29 of 36 virtual views and found 540 points from 2,188 observations (mean reprojection error 0.480 px). The mesh has 5,409 vertices, 10,647 triangles, and eight disconnected components; its largest components contain 4,066, 944, and 321 vertices. The 99th-percentile edge is about 4.6% of the scene bounding-box diagonal, which flags remaining long, weakly supported triangles. These measurements and the view below are why the result remains a diagnostic partial reconstruction, not a finished plant model.

Each run saves the COLMAP analysis in [`results/sparse_summary.txt`](results/sparse_summary.txt) and produces [`results/mesh_quality.json`](results/mesh_quality.json) with mesh size, bounds, connected components, and normalized edge-length diagnostics. The PLY files, shaded preview, and interactive viewer are also in `results/`.

![Current reconstructed industrial plant mesh](results/refinery_mesh_preview.png)

## Deep dive into the 3D pipeline

```mermaid
flowchart LR
  A[NORA 360 panoramas] --> B[Perspective crops + provenance]
  B --> C[SIFT features + pair matching]
  C --> D[Geometric verification]
  D --> E[COLMAP SfM + bundle adjustment]
  E --> F[Best registered sparse model]
  F --> G[Undistort + COLMAP scene export]
  G --> H[OpenMVS depth maps + consistency]
  H --> I[Dense point fusion]
  I --> J[Free-space-aware mesh]
  J --> K[PLY + PNG + interactive viewer]
```

### 1. Capture selection and perspective views

`download_nora_sample.py` retrieves six neighboring source panoramas from the attributed NORA Zenodo dataset. Only the compact derived views and manifests are kept in the project; the multi-gigabyte source panorama downloads are not committed. `make_views.py` reads each equirectangular panorama with OpenCV and remaps it into six 960 × 960 perspective views at 60° yaw intervals and 90° field of view. Together this creates 36 views with intentional overlap. `view_manifest.json` records each crop's source panorama, yaw and field of view; `source_manifest.json` records the source files and checksums.

This remapping does not create 36 independent physical camera positions: each group of six views shares one scanner centre. That is a major geometric limitation. The 90° virtual pinhole projection is represented by a 480 px focal length and 479.5 px principal point for these 960 px crops. When changing the crop size or FOV, those intrinsics must change too.

### 2. Features, matches and camera poses (COLMAP SfM)

The runner creates a fresh COLMAP database, extracts SIFT features, exhaustively matches image pairs, and geometrically verifies matches. Exhaustive matching is a reasonable choice for this small set; COLMAP recommends it for collections up to several hundred images. For larger sets, use sequential matching for video, or a vocabulary/overlap-based matcher for unordered collections.

COLMAP's incremental mapper selects and registers an initial image pair, triangulates tracks, registers additional images, and repeatedly optimizes camera poses and 3D points with bundle adjustment. If explicit seed names are supplied, the script resolves those names to database image IDs; otherwise COLMAP chooses an initial pair. It analyses every resulting sparse model and selects the one with the highest registered-image count. The sparse model is a set of camera poses and matched feature points, not yet a complete surface.

### 3. Undistortion and dense multi-view stereo (OpenMVS)

`image_undistorter` writes the registered images and camera model in COLMAP format. `InterfaceCOLMAP` converts that scene to OpenMVS. `DensifyPointCloud` estimates per-view depth maps from neighboring images, checks geometric consistency, and fuses supported depth samples into a dense point cloud. Current defaults use the full 960 px views, up to eight neighbors, and four CPU threads. Dense processing can be slower than SfM and can use substantially more memory.

`ReconstructMesh` converts the dense surface evidence into a triangle mesh. Free-space support helps reject surfaces contradicted by camera visibility; `--remove-spurious 4` and `--remove-spikes 1` target isolated components and narrow artifacts. `--close-holes 0` and `--smooth 0` avoid sealing or smoothing across unobserved industrial gaps. These filters cannot recover geometry hidden from every camera, and they may leave holes where the photographs do not constrain a surface.

### 4. Outputs, inspection and repeatability

The runner copies outputs to `results/`, then creates a shaded PNG and a self-contained HTML/WebGL viewer. PLY can be opened in CloudCompare or MeshLab. `run_colmap.ps1` rebuilds only its `reconstruction/` workspace and writes final files after OpenMVS has produced both dense points and a mesh. `-SkipDense` runs the sparse stage only; `-MaskPath` supplies an optional COLMAP foreground mask directory; `-InitialImage1` and `-InitialImage2` are optional and must be provided together.

```powershell
python -m pip install -r requirements.txt
python download_nora_sample.py
python make_views.py
python make_contact_sheet.py
./run_colmap.ps1 `
  -ColmapExe 'C:/tools/colmap/bin/colmap.exe' `
  -OpenMvsBin 'C:/tools/openmvs/vc17/x64/Release'
```

The current implementation uses COLMAP for camera solving and OpenMVS for dense reconstruction/meshing. COLMAP also offers a built-in PatchMatch/fusion/Poisson or Delaunay dense pipeline; this repository uses OpenMVS for its explicit dense and mesh-cleanup controls. See the [COLMAP pipeline tutorial](https://colmap.github.io/tutorial/) and [OpenMVS project](https://github.com/cdcseacave/openMVS).

## Production-ready 3D assets

The present outputs are a scientific PLY point cloud/mesh and a diagnostic viewer. They are **not yet e-commerce deliverables**: the pipeline does not create a UV atlas, clean texture maps, PBR material maps, GLB/USDZ packages, LODs, or a measured real-world scale.

A production asset stage would:

1. Validate object bounds, connected components, normals, topology, holes, self-intersections and scale; send uncertain geometry to review rather than silently filling it.
2. Remove the background, crop/support base where appropriate, align a documented origin and axis convention, and set units from trusted dimensions.
3. Keep a high-resolution source mesh, create optimized LODs, decimate against a geometric error budget, and bake detail into normal/AO maps where needed.
4. Generate non-overlapping UVs and bake multi-view colour into a texture atlas. Separate base colour from baked light/shadows; author roughness, metallic and normal maps rather than storing glare as albedo.
5. Export a validated GLB for web commerce and, where needed, USDZ for Apple AR workflows. glTF's standard material model is metallic-roughness PBR. Produce thumbnails/turntables and a preview manifest alongside the asset.
6. Run automated gates: format parse, texture and file-size limits, triangle/texture budgets, orientation and unit checks, turntable render checks, and visual inspection at mobile and desktop sizes.

For furniture placement, the scale must come from manufacturer measurements or a calibrated scan. A visually plausible generative mesh is not sufficient for fit-critical placement. IKEA has described its product models as true-to-scale; the important product requirement is consistent dimensions and placement metadata, not one particular reconstruction model.

## Architecture, scale and DevOps/MLOps

This repository is a local command-line demonstration, not a SaaS service. For thousands of customer jobs, I would separate the control plane from the compute plane:

- **API/control plane:** authenticated tenant/project records, upload-session creation, consent/retention rules, quotas, job status and signed download URLs.
- **Input storage:** immutable original video/images and capture metadata in object storage; content hashes detect duplicate uploads and enable safe stage caching.
- **Workflow orchestration:** a durable job queue and versioned DAG for validation, frame selection, masking, SfM, dense reconstruction, asset optimization and QA. Each stage is idempotent, checkpointed, retryable, time-limited and records its input/code/model/parameter hashes.
- **Elastic workers:** CPU pools for image preparation, matching and mesh post-processing; GPU workers only for learned matching, segmentation, depth or generative single-image models. Route small/low-risk jobs to cheaper settings and scale larger jobs by queue depth and resource estimates.
- **Results and delivery:** versioned meshes/textures in object storage, metadata and audit records in a relational database, CDN delivery, expiring scratch storage and customer-controlled deletion.
- **Observability and release controls:** trace every stage; record registered-view ratio, reprojection error, depth coverage, mesh validity, latency, CPU/GPU minutes, peak memory, storage and per-job cost. Use labelled QA samples, geometry/appearance regressions, model-version canaries and a CI release gate. Keep a human review path for ambiguous geometry and material branches.

Those are recommended design patterns, not components already implemented here and not claims about the private internals of Luma AI or Polycam. I would benchmark batch size, queue delay, GPU memory, cache hit rate and quality/cost by object category before promising a throughput or price.

## Handling hard capture cases

### Glossy, reflective or transparent objects

The pipeline should not force every upload through the same photogrammetry route. First detect motion blur, exposure changes, background movement, view coverage and material/reflection cues. For opaque glossy metal, ask for a locked exposure, diffuse light, multiple views and optionally cross-polarized light; a projected texture or removable matte coating can restore correspondence if the item and customer permit it. For glass, changing reflections and transmitted backgrounds violate the simple “same surface appearance” assumption. Use controlled backgrounds and lighting, silhouette/refraction cues, polarization or deflectometry/structured light where available, and separate geometry from a physically authored transparent material. MASt3R can improve difficult multi-view correspondence, but learned matching cannot create evidence where transparent surfaces provide none. If coverage or consistency checks fail, return a confidence report and route the item to recapture or expert review. Polarimetric and structured-light techniques are useful extra cues for reflective, featureless surfaces, not universal fixes.

### MASt3R and 2D Gaussian Splatting

MASt3R is a learned 3D-aware image matcher/point-map system that can provide stronger correspondences across difficult viewpoints and initialize or complement conventional SfM. I would test it as a branch for low-texture/large-baseline pairs, preserve camera/reprojection checks, and fall back to COLMAP where learned correspondences disagree. 2D Gaussian Splatting represents a surface with oriented 2D Gaussian disks and can produce high-quality novel views plus geometry/mesh extraction. It is useful when view synthesis and surface appearance matter; it does not by itself solve transparent material ambiguity or make every extracted mesh watertight. Neither MASt3R nor 2DGS is currently installed or used by this project. See the [MASt3R repository](https://github.com/naver/mast3r) and [2DGS project](https://surfsplatting.github.io/).

### Single-image reconstruction for large catalogs

For a catalog photo with only one view, a feed-forward image-to-3D model such as [TripoSR](https://github.com/VAST-AI-Research/TripoSR) or [Microsoft TRELLIS](https://github.com/microsoft/TRELLIS) can synthesize a starting asset quickly. The unseen back, underside and internal geometry are inferred, not measured. I would use this route for browse/AR previews only when that level of uncertainty is acceptable; include product dimensions, category priors and multi-view validation when possible. For dimension-critical furniture or shoes, prefer manufacturer CAD, a guided spin capture, or multi-view photogrammetry. Batch processing should deduplicate images, select a model by category and target quality, cache by content/model/version, and send low-confidence outputs for review. TripoSR and TRELLIS are discussed as candidate extensions only; they are not in this repo's implemented dependency set.

## Answers to the 14 design questions

### 1. Deep Dive into 3D Pipeline

The implemented path is: NORA panorama selection → calibrated equirectangular-to-perspective remapping → SIFT feature extraction → exhaustive pair matching and geometric verification → incremental COLMAP mapping and bundle adjustment → best registered sparse model selection → image undistortion → OpenMVS scene import → neighboring-view depth estimation and consistency filtering → dense point fusion → free-space/spike/spurious-aware mesh reconstruction → PLY/PNG/HTML outputs. Its weakest stage is not simply “meshing”: sparse views and repeated reflective structure leave ambiguous depth, and the previous hole-closing behavior turned that uncertainty into unsupported triangles. The current filters preserve unknown regions instead.

### 2. Production-Ready 3D Assets

After reconstruction, I would validate geometry, set the origin/axes and known scale, clean and retopologize, generate LODs, unwrap UVs, bake multi-view colour, separate illumination from albedo, author PBR maps, export GLB/USDZ, and validate file size, texture/materials, normals, scale and visual quality in target viewers. This asset-preparation layer is a planned production step; current PLY exports have no UV/PBR packaging.

### 3. Infrastructure, Scalability and DevOps/MLOps

I would package each stage in versioned containers and run them as retryable DAG tasks on a durable queue. Store raw captures and outputs in object storage, metadata and lineage in a database, use CPU workers for classical SfM/MVS and autoscaled GPU workers for learned branches, cache stages by input and parameter hashes, and enforce tenant quotas and retention. Monitor quality, latency, resource use and cost; gate releases on held-out capture sets and regression thresholds, with human review for uncertain cases. This is a proposed SaaS design, not current project code.

### 4. Glossy-object video

Validate the video first: blur, exposure, object motion, background motion, overlap and coverage. Request or guide a controlled capture when needed: fixed exposure/focus, diffuse or cross-polarized lighting, multiple backgrounds/angles, and projected texture for opaque featureless surfaces. For transparent glass, explicitly branch to silhouette/refraction/polarization/deflectometry cues and a separate material workflow. Score geometric consistency and confidence at every stage; retry a suitable branch, request recapture, or review instead of publishing a confidently wrong mesh.

### 5. Real-world scale without LiDAR

Uncalibrated monocular SfM has an unknown global similarity scale. Recover metres by supplying at least one trusted length: a calibration bar/AprilTag board visible with the object, a known baseline between camera positions, a measured dimension from the product record, or a known-size reference object in the same scene. Calibrated intrinsics alone do not remove scale ambiguity. Store the scale source and uncertainty with the output; do not infer metric dimensions from a generative single image.

### 6. Quality versus speed and cost

Use a staged budget: cheap input checks and low-resolution sparse solve first; estimate overlap and expected quality; run medium density for ordinary product preview; reserve full-resolution depth, texture baking and human review for high-value or low-confidence jobs. Stop early when capture quality is insufficient. Report latency, GPU/CPU time and measured quality together so users can choose the service tier. Never trade away scale or geometric QA when the asset is used for fit, safety or measurement.

### 7. Textureless and glossy surfaces with MASt3R and 2DGS

Use MASt3R as an optional correspondence/point-map aid, then compare its pose and depth evidence with COLMAP and calibrated capture constraints. Use 2DGS as an appearance/surface-reconstruction branch for view-consistent rendering and mesh extraction. Improve acquisition with diffuse/cross-polarized or multi-light frames, silhouette/background control, projected patterns on safe opaque items, and polarization/deflectometry for glass or polished surfaces. Keep separate geometry, reflectance/material and lighting; treat unobservable regions as unknown. These methods are a proposed extension and do not yet run in this repository.

### 8. One image: TripoSR/TRELLIS for catalogs

Run segmentation and quality checks, generate an initial mesh with TripoSR or TRELLIS, then use category-specific priors and known catalogue dimensions to normalize scale and orientation. Clean topology, produce a UV/PBR asset and render diagnostic views. Compare those renders with any additional product photos; if backs/undersides differ or uncertainty is high, request more views or use approved CAD. One-view output is a plausible inferred model, not an all-angle measurement. This is a future high-volume fallback, not an implemented feature.

### 9. Delighting for IKEA-style AR

Capture colour targets and neutral lighting where possible, lock exposure and white balance, and acquire multiple lighting/polarization conditions for reflective products. Estimate intrinsic base colour/reflectance separately from cast shadows, specular highlights and environment illumination; remove or neutralize only the capture lighting from the material maps, while preserving material reflectance. At runtime, let AR lighting and shadowing respond to the user’s room instead of baking studio shadows into the product. Validate colour and plausible placement in mobile AR. The current project does not implement delighting; it exports a geometry preview only.

### 10. Metric scale for luggage or furniture apps

Use product dimensions from the manufacturer as the scale prior and compare the reconstruction's aspect ratios and dimensions against those values. For user-measured objects without metadata, guide the camera around a printable known-size marker or a measured reference; alternatively use visual-inertial motion and a measured camera baseline, then refine scale against plane/room dimensions. Phone depth sensing can be an optional sensor path, not a requirement. Report confidence and uncertainty, because monocular scale can drift and a wrong scale defeats a fit/measurement app.

### 11. Scalable cloud pipeline and lower server cost

Follow the stage/caching/worker design above: upload once, store immutable originals, queue jobs, cache image embeddings/features and intermediate depth maps by exact inputs and versions, avoid rerunning unchanged stages, and select low/medium/high compute from a quality target. Keep scratch data close to workers and expire it; store and CDN only validated deliverables. Batch compatible GPU inference, autoscale by queue depth, cap per-tenant concurrency, and use CPU where quality and latency meet the target. Benchmark with real captures before claiming parity with commercial services; their internal architectures are not documented by this project.

### 12. Libraries and tools in `3D-Reconstruct`

This `Refinery_SfM_MVS` project uses **OpenCV** for panorama remapping and image I/O; **NumPy** for projection grids and vector math; **COLMAP** for SIFT, matching, geometric verification, camera calibration/poses, triangulation, bundle adjustment and undistortion; **OpenMVS** for COLMAP scene import, dense depth maps, dense fusion and triangle meshing; **Matplotlib** for a static shaded mesh preview; and built-in **WebGL** for the self-contained interactive viewer. **Requests** and **RemoteZip** download only selected NORA archive members instead of downloading every original. Python orchestrates and validates the command-line stages. MASt3R, 2DGS, TripoSR, TRELLIS, Blender, texture baking, cloud queues, Kubernetes, MLOps, and SaaS services are not used in this implementation.

### 13. Turning the local code into SaaS for thousands of users

Add tenant identity/authorization, signed resumable uploads, quotas, billing records, metadata/version storage, job queue and workflow orchestration, object storage, isolated CPU/GPU workers, autoscaling, safe retries, checkpoints, cache invalidation, webhook/status APIs, CDN delivery, logs/traces/metrics, secrets management, encryption, retention/deletion controls and abuse/rate limits. Version the data contract and every model/tool/parameter; validate schema and input capture before expensive work. Use CI capture fixtures, stage-level golden outputs, regression gates and canary rollouts. Preserve a manual QA lane. None of these SaaS components currently exist here.

### 14. Largest current limitation and improvement

The main limitation is capture geometry: six scanner centres were converted into 36 virtual views, so each six-image group has little or no translational parallax. At the same time, pipes repeat, surfaces are dark or shiny, and structures occlude one another. The old output formed broad false bridges. We corrected the most damaging meshing behavior by disabling hole-closing and smoothing and enabling stricter free-space/spurious/spike filtering, and fixed model/seed selection in the runner. The new mesh confirms that this removes some false bridging but leaves an incomplete, eight-component surface; the reconstruction challenge is therefore only partly mitigated. More mesh cleanup cannot reconstruct surfaces that were not observed or resolve unreliable poses. A sound next iteration needs more genuine camera translations and vertical coverage, pose/intrinsic validation against scanner metadata, stronger capture masks where suitable, and alignment against the NORA TLS scan/ground truth. Only then should scale or completeness claims be made.

## Attribution and references

Images are derived from Eduardo Farinati Leite et al., *A multimodal 3D dataset of an oil and gas non-operational replica*, [NORA Zenodo record 15269127](https://doi.org/10.5281/zenodo.15269127), CC BY 4.0. See [`ATTRIBUTION.md`](ATTRIBUTION.md), `source_manifest.json` and `view_manifest.json` for attribution and provenance.

Research/system references: [COLMAP documentation](https://colmap.github.io/), [OpenMVS](https://github.com/cdcseacave/openMVS), [MASt3R](https://github.com/naver/mast3r), [2D Gaussian Splatting](https://surfsplatting.github.io/), [TripoSR](https://github.com/VAST-AI-Research/TripoSR), [Microsoft TRELLIS](https://github.com/microsoft/TRELLIS), and the [Khronos glTF PBR specification](https://www.khronos.org/gltf/pbr).
