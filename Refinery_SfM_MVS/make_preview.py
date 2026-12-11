"""Render a lightweight preview of an OpenMVS binary PLY mesh."""
from __future__ import annotations

import argparse
import struct
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def load_vertices(path: Path) -> np.ndarray:
    with path.open("rb") as stream:
        header = bytearray()
        while not header.endswith(b"end_header\n"):
            byte = stream.read(1)
            if not byte:
                raise ValueError("PLY header is incomplete")
            header.extend(byte)
        lines = header.decode("ascii").splitlines()
        if "format binary_little_endian 1.0" not in lines:
            raise ValueError("Expected a binary little-endian PLY")
        count = next(int(line.split()[2]) for line in lines if line.startswith("element vertex "))
        props = [line.split()[2] for line in lines if line.startswith("property ")][:3]
        if props != ["x", "y", "z"]:
            raise ValueError(f"Expected x/y/z as first vertex properties; got {props}")
        raw = stream.read(count * 12)
    return np.frombuffer(raw, dtype="<f4").reshape(-1, 3).copy()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("mesh", type=Path, help="Input binary PLY mesh")
    parser.add_argument("output", type=Path, help="Output preview PNG")
    args = parser.parse_args()
    xyz = load_vertices(args.mesh)
    center = (xyz.min(axis=0) + xyz.max(axis=0)) / 2
    xyz -= center
    span = np.ptp(xyz, axis=0)
    fig = plt.figure(figsize=(10, 7), facecolor="#f4f6f7")
    ax = fig.add_subplot(111, projection="3d", facecolor="#f4f6f7")
    ax.scatter(xyz[:, 0], xyz[:, 1], xyz[:, 2], c=xyz[:, 2], cmap="viridis", s=2.2, alpha=0.82, linewidths=0)
    ax.set_title("NORA industrial replica — SfM + MVS reconstruction", pad=18, fontsize=14)
    ax.set_xlabel("X (arbitrary SfM scale)")
    ax.set_ylabel("Y")
    ax.set_zlabel("Z")
    ax.view_init(elev=27, azim=-58)
    ax.set_box_aspect(np.maximum(span, 1e-6))
    ax.grid(True, alpha=0.2)
    fig.text(0.5, 0.025, f"OpenMVS mesh preview • {len(xyz):,} vertices • source scale is arbitrary", ha="center", color="#4b5563", fontsize=9)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=180, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    main()
