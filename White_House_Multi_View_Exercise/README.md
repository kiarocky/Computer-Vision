# White House Multi-View Matching Exercise

This folder is the **Exercise 1** material from *Computer Vision: Algorithms and Applications* (chapter 5). The original prompt asks the reader to verify matches in the book's White House example (page 66) and try to improve the result. The supplied 13 low-resolution photographs show the White House from different viewpoints.

The original `Untitled.ipynb` is preserved as `Original_Exercise.ipynb`. It also attempts a 3D projection exercise, but it imports a missing `camera.py` module and expects `2D/` and `3D/` datasets that were not present in the supplied folder. Therefore the original notebook cannot run as-is. The working example below implements the image-matching and geometric-verification part using the included photographs.

## Run the self-contained example

```bash
python -m pip install -r requirements.txt
python verify_matches.py
```

By default, the script compares `Pic02.jpg` and `Pic05.jpg`, detects ORB keypoints, filters descriptor matches with Lowe's ratio test, then uses a RANSAC-estimated fundamental matrix to retain geometrically consistent matches. The resulting visualization is written to `results/verified_matches.jpg`.

Try other views with:

```bash
python verify_matches.py images/Pic03.jpg images/Pic10.jpg --output results/pic03_pic10.jpg
```

The images are small and viewpoints vary; some pairs may not produce enough reliable matches. RANSAC inliers are a geometric-consistency check, not proof that every correspondence is semantically correct. No camera calibration or 3D ground truth is included, so this runnable exercise does not claim a full reconstruction.

## Contents

- `Original_Exercise.ipynb` — supplied notebook, preserved for reference.
- `verify_matches.py` — standalone feature-matching and fundamental-matrix workflow.
- `images/` — all 13 supplied White House scene images.
