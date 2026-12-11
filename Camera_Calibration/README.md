# Camera Calibration from Checkerboard Images

This project estimates a pinhole camera matrix and lens-distortion coefficients from checkerboard photographs. The clean notebook and command-line program use the included Canon 8×6 inner-corner, 40 mm checkerboard set. Twenty-three images are used for fitting; `test_image.JPG` is held out and only undistorted after calibration.

## Run

Use Python 3.10+ and install the small dependency set:

```bash
python -m pip install -r requirements.txt
python calibrate.py
```

The default checkerboard size means **8 inner corners across by 6 down**, not the number of printed squares. `--square-mm 40` is the physical spacing between adjacent inner corners. Results are written to `results/`: a JSON report, an NPZ file for downstream use, and an undistorted held-out image.

For another camera or board, pass the matching folder and geometry, for example:

```bash
python calibrate.py --images path/to/images --pattern 9 6 --square-mm 25 --test-image path/to/test.jpg --out results/other_camera
```

Images with no detected board or inconsistent dimensions are listed as skipped. At least three valid views are required. The reprojection error measures consistency with the fitted model; it is not a ground-truth accuracy guarantee. The included test image is a qualitative visual check, not a separately measured calibration target.

## Files

- `calibrate.py` — reusable command-line calibration workflow with subpixel corner refinement, per-view diagnostics, and held-out undistortion.
- `Camera_Calibration.ipynb` — clean notebook that runs the same workflow on the included sample set.
- `sample_images/` — 23 calibration captures and one held-out test image from the Canon 8×6 set.
- `results/` — reproducible example output.

The focused repository contains only the clean runnable workflow and its required sample data; unrelated camera/board datasets and exploratory notebook versions are excluded.
