"""Sparse pyramidal Lucas-Kanade tracking with robust bounding-box updates."""
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import cv2
import numpy as np


@dataclass
class TrackerConfig:
    max_corners: int = 120
    quality_level: float = 0.01
    min_distance: float = 7.0
    window_size: int = 21
    pyramid_levels: int = 3
    fb_threshold: float = 1.5
    ransac_threshold: float = 3.0
    min_tracks: int = 8
    reinitialize_below: int = 25


def _clip_box(box: np.ndarray, width: int, height: int) -> np.ndarray:
    x1, y1 = np.clip(box[0], [0, 0], [width - 1, height - 1])
    x2, y2 = np.clip(box[1], [0, 0], [width, height])
    if x2 - x1 < 2 or y2 - y1 < 2:
        raise ValueError("The tracked bounding box collapsed or left the image.")
    return np.array([[x1, y1], [x2, y2]], dtype=np.float32)


def _detect(gray: np.ndarray, box: np.ndarray, existing: Optional[np.ndarray], cfg: TrackerConfig) -> np.ndarray:
    h, w = gray.shape
    (x1, y1), (x2, y2) = _clip_box(box, w, h).astype(int)
    mask = np.zeros((h, w), dtype=np.uint8)
    mask[y1:y2, x1:x2] = 255
    if existing is not None and len(existing):
        for point in existing.reshape(-1, 2):
            cv2.circle(mask, tuple(np.round(point).astype(int)), int(cfg.min_distance), 0, -1)
    points = cv2.goodFeaturesToTrack(
        gray, mask=mask, maxCorners=cfg.max_corners, qualityLevel=cfg.quality_level,
        minDistance=cfg.min_distance, blockSize=7, useHarrisDetector=True, k=0.04,
    )
    if points is None:
        return np.empty((0, 1, 2), dtype=np.float32)
    if existing is not None and len(existing):
        points = np.concatenate([existing.reshape(-1, 1, 2).astype(np.float32), points], axis=0)
    return points[:cfg.max_corners].astype(np.float32)


def _update_box(box: np.ndarray, old_points: np.ndarray, new_points: np.ndarray, width: int, height: int, cfg: TrackerConfig) -> tuple[np.ndarray, np.ndarray]:
    if len(old_points) >= 3:
        matrix, inliers = cv2.estimateAffinePartial2D(
            old_points.reshape(-1, 2), new_points.reshape(-1, 2), method=cv2.RANSAC,
            ransacReprojThreshold=cfg.ransac_threshold, maxIters=2000,
            confidence=0.99, refineIters=10,
        )
    else:
        matrix, inliers = None, None
    if matrix is None or inliers is None or int(inliers.sum()) < 2:
        displacement = np.median(new_points.reshape(-1, 2) - old_points.reshape(-1, 2), axis=0)
        matrix = np.array([[1.0, 0.0, displacement[0]], [0.0, 1.0, displacement[1]]])
        inlier_mask = np.ones(len(old_points), dtype=bool)
    else:
        inlier_mask = inliers.ravel().astype(bool)
    (x1, y1), (x2, y2) = box
    corners = np.array([[[x1, y1], [x2, y1], [x2, y2], [x1, y2]]], dtype=np.float32)
    transformed = cv2.transform(corners, matrix)[0]
    new_box = np.array([transformed.min(axis=0), transformed.max(axis=0)], dtype=np.float32)
    return _clip_box(new_box, width, height), inlier_mask


def track_video(
    input_path: str | Path,
    output_path: str | Path,
    log_path: str | Path,
    bbox: Optional[tuple[int, int, int, int]] = None,
    interactive_roi: bool = False,
    display: bool = False,
    config: Optional[TrackerConfig] = None,
) -> dict[str, float | int | str]:
    """Track a region through a video; bbox is (x, y, width, height)."""
    cfg = config or TrackerConfig()
    cap = cv2.VideoCapture(str(input_path))
    if not cap.isOpened():
        raise FileNotFoundError(f"Could not open input video: {input_path}")
    ok, first = cap.read()
    if not ok or first is None:
        cap.release()
        raise ValueError(f"The input video contains no readable frames: {input_path}")
    height, width = first.shape[:2]
    if interactive_roi:
        x, y, w, h = map(int, cv2.selectROI("Select object to track", first, showCrosshair=True))
        cv2.destroyWindow("Select object to track")
        if w <= 0 or h <= 0:
            cap.release()
            raise ValueError("No valid region was selected.")
        box = np.array([[x, y], [x + w, y + h]], dtype=np.float32)
    elif bbox is not None:
        x, y, w, h = bbox
        if w <= 0 or h <= 0:
            cap.release()
            raise ValueError("Bounding-box width and height must be positive.")
        box = np.array([[x, y], [x + w, y + h]], dtype=np.float32)
    else:
        box = np.array([[0, 0], [width, height]], dtype=np.float32)
    try:
        box = _clip_box(box, width, height)
    except Exception:
        cap.release()
        raise

    fps = cap.get(cv2.CAP_PROP_FPS)
    fps = fps if np.isfinite(fps) and fps > 0 else 25.0
    out_path, csv_path = Path(output_path), Path(log_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    codec = cv2.VideoWriter_fourcc(*("mp4v" if out_path.suffix.lower() == ".mp4" else "MJPG"))
    writer = cv2.VideoWriter(str(out_path), codec, fps, (width, height))
    if not writer.isOpened():
        cap.release()
        raise OSError(f"Could not create output video: {out_path}")

    prev_gray = cv2.cvtColor(first, cv2.COLOR_BGR2GRAY)
    points = _detect(prev_gray, box, None, cfg)
    initial_features = len(points)
    lk = dict(
        winSize=(cfg.window_size, cfg.window_size), maxLevel=cfg.pyramid_levels,
        criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01),
    )
    frame_index, lost_frames, total_kept = 0, 0, 0
    total_inliers = 0
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        log = csv.writer(handle)
        log.writerow(["frame", "time_seconds", "x", "y", "width", "height", "tracked_points", "inliers"])
        while True:
            frame = first if frame_index == 0 else None
            if frame_index > 0:
                ok, frame = cap.read()
                if not ok or frame is None:
                    break
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            inlier_mask = np.zeros(len(points), dtype=bool)
            if frame_index > 0:
                if len(points):
                    forward, status_f, _ = cv2.calcOpticalFlowPyrLK(prev_gray, gray, points, None, **lk)
                else:
                    forward, status_f = None, None
                if forward is not None and status_f is not None:
                    backward, status_b, _ = cv2.calcOpticalFlowPyrLK(gray, prev_gray, forward, None, **lk)
                    if backward is not None and status_b is not None:
                        fb = np.linalg.norm(points.reshape(-1, 2) - backward.reshape(-1, 2), axis=1)
                        valid = (status_f.ravel() == 1) & (status_b.ravel() == 1) & (fb <= cfg.fb_threshold)
                        old_good = points.reshape(-1, 2)[valid]
                        new_good = forward.reshape(-1, 2)[valid]
                    else:
                        old_good = new_good = np.empty((0, 2), dtype=np.float32)
                else:
                    old_good = new_good = np.empty((0, 2), dtype=np.float32)
                if len(new_good) >= 2:
                    box, inlier_mask = _update_box(box, old_good, new_good, width, height, cfg)
                    total_inliers += int(inlier_mask.sum())
                else:
                    inlier_mask = np.zeros(len(new_good), dtype=bool)
                points = new_good[inlier_mask].reshape(-1, 1, 2).astype(np.float32)
                if len(points) < cfg.reinitialize_below:
                    points = _detect(gray, box, points, cfg)
                if len(points) < cfg.min_tracks:
                    lost_frames += 1
                total_kept += len(new_good)
            (x1, y1), (x2, y2) = box
            x1i, y1i, x2i, y2i = map(int, [x1, y1, x2, y2])
            annotated = frame.copy()
            cv2.rectangle(annotated, (x1i, y1i), (x2i, y2i), (0, 220, 0), 2)
            for point in points.reshape(-1, 2):
                cv2.circle(annotated, tuple(np.round(point).astype(int)), 3, (0, 0, 255), -1)
            cv2.putText(annotated, f"frame {frame_index} | tracks {len(points)}", (12, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2, cv2.LINE_AA)
            writer.write(annotated)
            log.writerow([frame_index, f"{frame_index / fps:.4f}", x1i, y1i, x2i - x1i, y2i - y1i, len(points), int(inlier_mask.sum()) if frame_index else len(points)])
            if display:
                cv2.imshow("Pyramidal KLT tracking", annotated)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
            prev_gray, frame_index = gray, frame_index + 1
    cap.release()
    writer.release()
    if display:
        cv2.destroyAllWindows()
    return {
        "input": str(input_path), "output_video": str(out_path), "tracking_log": str(csv_path),
        "frames_processed": frame_index, "initial_features": initial_features,
        "mean_tracked_points": float(total_kept / max(frame_index - 1, 1)),
        "lost_frames": lost_frames, "total_ransac_inliers": total_inliers,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Input video path")
    parser.add_argument("--bbox", nargs=4, type=int, metavar=("X", "Y", "WIDTH", "HEIGHT"))
    parser.add_argument("--interactive-roi", action="store_true", help="Select the initial object region with the mouse")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--log", type=Path)
    parser.add_argument("--display", action="store_true", help="Show the annotated video while tracking")
    parser.add_argument("--max-corners", type=int, default=120)
    parser.add_argument("--min-tracks", type=int, default=8)
    args = parser.parse_args()
    stem = args.input.stem
    result = track_video(
        args.input,
        args.output or args.input.with_name(stem + "_tracked.mp4"),
        args.log or args.input.with_name(stem + "_tracks.csv"),
        bbox=tuple(args.bbox) if args.bbox else None,
        interactive_roi=args.interactive_roi,
        display=args.display,
        config=TrackerConfig(max_corners=args.max_corners, min_tracks=args.min_tracks),
    )
    for key, value in result.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
