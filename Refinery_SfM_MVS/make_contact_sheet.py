"""Save a labeled overview of the generated perspective images."""
from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", type=Path, default=Path("images"))
    parser.add_argument("--output", type=Path, default=Path("results/views_contact.jpg"))
    parser.add_argument("--thumb-size", type=int, default=220)
    args = parser.parse_args()
    files = sorted(args.images.glob("FARO_Scan_*_yaw*.jpg"))
    if not files:
        raise SystemExit(f"No perspective images found in {args.images}")
    size = args.thumb_size
    columns = 6
    rows = (len(files) + columns - 1) // columns
    sheet = np.full((rows * (size + 26), columns * size, 3), 250, dtype=np.uint8)
    for index, path in enumerate(files):
        image = cv2.imread(str(path))
        if image is None:
            continue
        thumb = cv2.resize(image, (size, size), interpolation=cv2.INTER_AREA)
        x, y = (index % columns) * size, (index // columns) * (size + 26)
        sheet[y:y + size, x:x + size] = thumb
        cv2.putText(sheet, path.stem.replace("FARO_Scan_", ""),
                    (x + 5, y + size + 19), cv2.FONT_HERSHEY_SIMPLEX,
                    0.48, (25, 25, 25), 1, cv2.LINE_AA)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(args.output), sheet, [cv2.IMWRITE_JPEG_QUALITY, 90])
    print(f"Saved {len(files)} views to {args.output}")


if __name__ == "__main__":
    main()
