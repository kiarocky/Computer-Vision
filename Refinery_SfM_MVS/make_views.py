"""Convert selected equirectangular NORA panoramas to overlapping perspective views."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np


def perspective(pano: np.ndarray, yaw_degrees: float, size: int = 960, fov_degrees: float = 90):
    height, width = pano.shape[:2]
    f = size / (2 * np.tan(np.deg2rad(fov_degrees) / 2))
    xx, yy = np.meshgrid(np.arange(size), np.arange(size))
    x_cam = (xx - (size - 1) / 2) / f
    y_cam = -((yy - (size - 1) / 2) / f)
    z_cam = np.ones_like(x_cam)
    norm = np.sqrt(x_cam * x_cam + y_cam * y_cam + z_cam * z_cam)
    x_cam, y_cam, z_cam = x_cam / norm, y_cam / norm, z_cam / norm
    yaw = np.deg2rad(yaw_degrees)
    x_world = x_cam * np.cos(yaw) + z_cam * np.sin(yaw)
    z_world = -x_cam * np.sin(yaw) + z_cam * np.cos(yaw)
    longitude = np.arctan2(x_world, z_world)
    latitude = np.arcsin(np.clip(y_cam, -1, 1))
    map_x = ((longitude / (2 * np.pi) + 0.5) * width).astype(np.float32)
    map_y = ((0.5 - latitude / np.pi) * height).astype(np.float32)
    return cv2.remap(pano, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--panoramas", type=Path, default=Path("source_panoramas"))
    p.add_argument("--images", type=Path, default=Path("images"))
    p.add_argument("--size", type=int, default=960)
    p.add_argument("--fov", type=float, default=90)
    p.add_argument("--step", type=int, default=60)
    args = p.parse_args()
    inputs = sorted(args.panoramas.glob("FARO_Scan_*.png"))
    if not inputs:
        raise SystemExit(f"No downloaded FARO panoramas found in {args.panoramas}")
    args.images.mkdir(parents=True, exist_ok=True)
    manifest = []
    for path in inputs:
        pano = cv2.imread(str(path), cv2.IMREAD_COLOR)
        if pano is None:
            print(f"Skip unreadable panorama: {path.name}")
            continue
        for yaw in range(0, 360, args.step):
            view = perspective(pano, yaw, args.size, args.fov)
            out = args.images / f"{path.stem}_yaw{yaw:03d}.jpg"
            cv2.imwrite(str(out), view, [cv2.IMWRITE_JPEG_QUALITY, 92])
            manifest.append({"file": out.name, "source_panorama": path.name,
                             "yaw_degrees_within_panorama": yaw, "fov_degrees": args.fov,
                             "width": args.size, "height": args.size})
        print(f"Converted {path.name} ({pano.shape[1]}x{pano.shape[0]})")
        del pano
    (root_manifest := args.images.parent / "view_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Created {len(manifest)} perspective views in {args.images}")


if __name__ == "__main__":
    main()
