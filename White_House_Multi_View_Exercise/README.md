# White House Multi-View Matching Exercise

This folder is the **Exercise 1** material from *Computer Vision: Algorithms and Applications* (chapter 5). The original prompt asks the reader to verify matches in the book's White House example (page 66) and try to improve the result. The supplied 13 low-resolution photographs show the White House from different viewpoints.

The submitted notebook also contained a separate 3D projection exercise that imported a missing `camera.py` module and expected `2D/` and `3D/` datasets that were not present in the supplied folder. That broken version is excluded from the repository. The clean notebook and script implement the image-matching and geometric-verification part using the included photographs.

## Run the self-contained example

```bash
python -m pip install -r requirements.txt
python verify_matches.py
```

Open `Exercise_1.ipynb` in Jupyter and run its single code cell for the same example.

By default, the script compares `Pic02.jpg` and `Pic05.jpg`, detects ORB keypoints, filters descriptor matches with Lowe's ratio test, then uses a RANSAC-estimated fundamental matrix to retain geometrically consistent matches. The resulting visualization is written to `results/verified_matches.jpg`.

Try other views with:

```bash
python verify_matches.py images/Pic03.jpg images/Pic10.jpg --output results/pic03_pic10.jpg
```

The images are small and viewpoints vary; some pairs may not produce enough reliable matches. RANSAC inliers are a geometric-consistency check, not proof that every correspondence is semantically correct. No camera calibration or 3D ground truth is included, so this runnable exercise does not claim a full reconstruction.

## Contents

- `verify_matches.py` — standalone feature-matching and fundamental-matrix workflow.
- `Exercise_1.ipynb` — clean, runnable notebook using the same workflow.
- `images/` — all 13 supplied White House scene images.
