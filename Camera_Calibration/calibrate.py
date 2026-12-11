"""Calibrate a pinhole camera from checkerboard photographs."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np


def find_corners(image: np.ndarray, pattern: tuple[int, int]):
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    if hasattr(cv2, "findChessboardCornersSB"):
        ok, corners = cv2.findChessboardCornersSB(gray, pattern)
        if ok:
            return True, corners.astype(np.float32)
    flags = cv2.CALIB_CB_ADAPTIVE_THRESH | cv2.CALIB_CB_NORMALIZE_IMAGE
    ok, corners = cv2.findChessboardCorners(gray, pattern, flags)
    if ok:
        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 40, 1e-4)
        corners = cv2.cornerSubPix(gray, corners, (11, 11), (-1, -1), criteria)
    return ok, corners if ok else None


def calibrate(images: list[Path], cols: int, rows: int, square_mm: float, test_image: Path | None, out: Path):
    pattern = (cols, rows)
    obj_template = np.zeros((rows * cols, 3), np.float32)
    obj_template[:, :2] = np.mgrid[0:cols, 0:rows].T.reshape(-1, 2) * square_mm
    object_points, image_points, used, skipped = [], [], [], []
    size = None
    for path in images:
        image = cv2.imread(str(path))
        if image is None:
            skipped.append({"file": path.name, "reason": "unreadable image"})
            continue
        current_size = (image.shape[1], image.shape[0])
        if size is not None and current_size != size:
            skipped.append({"file": path.name, "reason": f"resolution {current_size} differs from {size}"})
            continue
        size = current_size
        ok, corners = find_corners(image, pattern)
        if not ok:
            skipped.append({"file": path.name, "reason": "checkerboard not detected"})
            continue
        object_points.append(obj_template.copy())
        image_points.append(corners)
        used.append(path.name)
    if len(used) < 3:
        raise RuntimeError(f"Need at least 3 usable checkerboard views; found {len(used)}.")
    rms, camera_matrix, distortion, rvecs, tvecs = cv2.calibrateCamera(object_points, image_points, size, None, None)
    per_view = []
    for obj, observed, rvec, tvec, name in zip(object_points, image_points, rvecs, tvecs, used):
        projected, _ = cv2.projectPoints(obj, rvec, tvec, camera_matrix, distortion)
        error = cv2.norm(observed.reshape(-1, 2), projected.reshape(-1, 2), cv2.NORM_L2) / len(projected) ** 0.5
        per_view.append({"file": name, "reprojection_error_px": float(error)})
    out.mkdir(parents=True, exist_ok=True)
    np.savez(out / "calibration.npz", camera_matrix=camera_matrix, distortion=distortion,
             rvecs=np.array(rvecs), tvecs=np.array(tvecs), image_size=np.array(size))
    report = {"checkerboard_inner_corners": [cols, rows], "square_size_mm": square_mm,
              "image_size_px": list(size), "views_used": used, "views_skipped": skipped,
              "rms_reprojection_error_px": float(rms), "per_view_reprojection_error": per_view,
              "camera_matrix": camera_matrix.tolist(), "distortion_coefficients": distortion.ravel().tolist(),
              "note": "Reprojection error is an internal fit diagnostic, not independent ground-truth accuracy."}
    (out / "calibration_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    if test_image:
        image = cv2.imread(str(test_image))
        if image is None:
            raise FileNotFoundError(test_image)
        h, w = image.shape[:2]
        optimal, roi = cv2.getOptimalNewCameraMatrix(camera_matrix, distortion, (w, h), 1, (w, h))
        undistorted = cv2.undistort(image, camera_matrix, distortion, None, optimal)
        x, y, rw, rh = roi
        if rw and rh:
            undistorted = undistorted[y:y + rh, x:x + rw]
        cv2.imwrite(str(out / "undistorted_test_image.jpg"), undistorted)
    print(f"Used {len(used)} views; skipped {len(skipped)}; RMS reprojection error: {rms:.4f} px")
    print(f"Wrote {out / 'calibration_report.json'} and {out / 'calibration.npz'}")
    if skipped:
        print("Skipped:", ", ".join(item["file"] for item in skipped))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", type=Path, default=Path("sample_images"))
    parser.add_argument("--pattern", nargs=2, type=int, default=(8, 6), metavar=("COLS", "ROWS"))
    parser.add_argument("--square-mm", type=float, default=40.0)
    parser.add_argument("--test-image", type=Path, default=Path("sample_images/test_image.JPG"))
    parser.add_argument("--out", type=Path, default=Path("results"))
    args = parser.parse_args()
    files = sorted(p for p in args.images.glob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".bmp"} and p.resolve() != args.test_image.resolve())
    if not files:
        raise SystemExit(f"No calibration images found in {args.images}")
    test_image = args.test_image if args.test_image.exists() else None
    calibrate(files, *args.pattern, args.square_mm, test_image, args.out)


if __name__ == "__main__":
    main()
