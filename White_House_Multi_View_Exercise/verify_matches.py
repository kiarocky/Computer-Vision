"""Detect, match, and geometrically verify features between two White House views."""
from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np


def verify(image_a: Path, image_b: Path, output: Path, max_features: int = 3000):
    a = cv2.imread(str(image_a), cv2.IMREAD_GRAYSCALE)
    b = cv2.imread(str(image_b), cv2.IMREAD_GRAYSCALE)
    if a is None or b is None:
        raise FileNotFoundError(f"Could not read both images: {image_a}, {image_b}")
    detector = cv2.ORB_create(nfeatures=max_features)
    key_a, desc_a = detector.detectAndCompute(a, None)
    key_b, desc_b = detector.detectAndCompute(b, None)
    if desc_a is None or desc_b is None:
        raise RuntimeError("Not enough image texture to compute feature descriptors.")
    pairs = cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(desc_a, desc_b, k=2)
    # knnMatch may return a one-item row when the train image has too few
    # descriptors. Ignore those rows instead of raising during tuple unpacking.
    good = [row[0] for row in pairs if len(row) == 2 and row[0].distance < 0.75 * row[1].distance]
    if len(good) < 8:
        raise RuntimeError(f"Only {len(good)} tentative matches; at least 8 are needed for a fundamental matrix.")
    points_a = [key_a[m.queryIdx].pt for m in good]
    points_b = [key_b[m.trainIdx].pt for m in good]
    fundamental, mask = cv2.findFundamentalMat(
        np.float32(points_a), np.float32(points_b), cv2.FM_RANSAC,
        1.5, 0.995,
    )
    if fundamental is None or mask is None:
        raise RuntimeError("RANSAC could not estimate a fundamental matrix for this pair.")
    inliers = [m for m, keep in zip(good, mask.ravel()) if keep]
    rendered = cv2.drawMatches(a, key_a, b, key_b, inliers, None,
                               matchColor=(60, 220, 60), flags=cv2.DrawMatchesFlags_NOT_DRAW_SINGLE_POINTS)
    output.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(output), rendered)
    count = len(inliers)
    print(f"{image_a.name} vs {image_b.name}: {len(key_a)} / {len(key_b)} keypoints")
    print(f"Ratio-test matches: {len(good)}; RANSAC inliers: {count} ({count / len(good):.1%})")
    print(f"Saved verified-match visualization: {output}")
    return len(good), count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image_a", nargs="?", type=Path, default=Path("images/Pic02.jpg"))
    parser.add_argument("image_b", nargs="?", type=Path, default=Path("images/Pic05.jpg"))
    parser.add_argument("--output", type=Path, default=Path("results/verified_matches.jpg"))
    args = parser.parse_args()
    verify(args.image_a, args.image_b, args.output)


if __name__ == "__main__":
    main()
