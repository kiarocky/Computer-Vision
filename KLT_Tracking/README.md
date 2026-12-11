# Sparse KLT Object Tracking

This project revisits the supplied KLT implementation and presentation. It contains a runnable pyramidal Lucas–Kanade tracker, a short road-traffic input clip, an annotated demonstration output, tracking logs, and a Colab-compatible notebook.

## Quick start

```bash
python -m pip install -r requirements.txt
python klt_tracker.py sample_videos/road_traffic_sample.mp4 --bbox 220 215 110 75
```

The bounding box is `x y width height` in pixels on the first frame. To select a region interactively, use `--interactive-roi` instead of `--bbox`. With no ROI option, the initial region is the full frame. Output video and CSV log default to files next to the input. The local requirements use GUI-enabled `opencv-python` for these optional display/selection features; the Colab notebook uses the headless build and does not open desktop windows.

Optional preview window:

```bash
python klt_tracker.py sample_videos/road_traffic_sample.mp4 --bbox 220 215 110 75 --display
```

Press `q` to stop the preview. The tracker continues to process the entire video when run without `--display`.

## What the tracker does

1. Detects Harris corners inside the initial region.
2. Tracks them between adjacent frames with pyramidal sparse Lucas–Kanade optical flow.
3. Rejects unreliable tracks using forward–backward flow consistency.
4. Estimates a robust partial-affine motion from the surviving points with RANSAC and updates the bounding box.
5. Re-detects corners when the remaining set becomes small.
6. Saves an annotated video and one CSV row per processed frame.

The implementation reads frames until the video ends, keeps capture and writer resources local to the function, and uses OpenCV's BGR image convention. It avoids the GUI-only Matplotlib backend and fixed 400-frame assumption in the original notebook.

## Example video and recorded run

`sample_videos/road_traffic_sample.mp4` is a five-second, 960 × 540, 20-fps excerpt from the supplied `Test-1.mp4` video. It is included so the example can run without downloading the original 110 MB file. The example initializes a box around the gray pickup at `(220, 215, 110, 75)`.

The recorded example processed 100 frames, started with 35 corners, retained an average of 35 tracks per frame, and reported no frames below the configured low-track threshold. These are execution diagnostics, not an accuracy score: the clip has no ground-truth object boxes, and a single short clip does not establish general tracking performance.

- Annotated video: [`results/road_traffic_klt_preview.mp4`](results/road_traffic_klt_preview.mp4)
- Frame-by-frame log: [`results/road_traffic_tracks.csv`](results/road_traffic_tracks.csv)
- Preview contact sheet: [`results/tracking_preview_contact.jpg`](results/tracking_preview_contact.jpg)
- Executable notebook: [`klt_tracking.ipynb`](klt_tracking.ipynb)

## Original materials

The supplied files are preserved unchanged in `source/`:

- `Kia_KLT_original.ipynb` — the original three-cell notebook with its saved output.
- `KLT_original.pptx` — the 48-slide KLT lecture/project presentation.

The presentation covers feature tracking, Harris corner detection, image alignment, translation and affine motion models, and the Lucas–Kanade method. The notebook implements a custom single-level translation update and similarity-transform box update. I kept it intact for reference and placed the runnable, documented version alongside it.

## Limitations

Sparse KLT follows visual texture, not semantic object identity. It can drift when the target is occluded, changes appearance, leaves the frame, or has too few corners. RANSAC filters inconsistent motion but cannot guarantee that all surviving points belong to the intended object. For crowded scenes or long-term identity, use a detector/re-identification tracker and evaluate against labeled ground truth.
