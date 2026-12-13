"""Render a shaded, triangle-based PNG preview of an OpenMVS binary PLY mesh."""
from __future__ import annotations

import argparse
import struct
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import cm, colors
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

PLY_TYPES = {
    "char": "b", "int8": "b", "uchar": "B", "uint8": "B",
    "short": "h", "int16": "h", "ushort": "H", "uint16": "H",
    "int": "i", "int32": "i", "uint": "I", "uint32": "I",
    "float": "f", "float32": "f", "double": "d", "float64": "d",
}


def load_mesh(path: Path) -> tuple[np.ndarray, np.ndarray]:
    """Read the binary little-endian vertex/face layout emitted by OpenMVS."""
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

        vertex_count = next(int(line.split()[2]) for line in lines if line.startswith("element vertex "))
        face_count = next((int(line.split()[2]) for line in lines if line.startswith("element face ")), 0)
        vertex_properties: list[tuple[str, str]] = []
        in_vertex = False
        for line in lines:
            parts = line.split()
            if parts[:2] == ["element", "vertex"]:
                in_vertex = True
            elif parts[:1] == ["element"]:
                in_vertex = False
            elif in_vertex and parts[:1] == ["property"]:
                if len(parts) != 3 or parts[1] not in PLY_TYPES:
                    raise ValueError(f"Unsupported PLY vertex property: {line}")
                vertex_properties.append((parts[2], PLY_TYPES[parts[1]]))

        names = [name for name, _ in vertex_properties]
        if not all(name in names for name in ("x", "y", "z")):
            raise ValueError("PLY vertices must contain x, y and z")
        record = struct.Struct("<" + "".join(kind for _, kind in vertex_properties))
        raw_vertices = stream.read(vertex_count * record.size)
        if len(raw_vertices) != vertex_count * record.size:
            raise ValueError("PLY vertex data ended unexpectedly")
        xyz = np.empty((vertex_count, 3), dtype=np.float64)
        xyz_indices = [names.index(axis) for axis in ("x", "y", "z")]
        for i in range(vertex_count):
            values = record.unpack_from(raw_vertices, i * record.size)
            xyz[i] = [values[j] for j in xyz_indices]

        # OpenMVS writes each face as uchar vertex_count followed by uint32 indices.
        # Accept the common uint8/uint32 schema and fan-triangulate polygons.
        face_schema = next((line.split() for line in lines if line.startswith("property list ")), None)
        if not face_count or not face_schema:
            raise ValueError("PLY contains no face list; a surface mesh is required")
        if face_schema[2] not in ("uchar", "uint8") or face_schema[3] not in ("uint", "uint32"):
            raise ValueError(f"Unsupported PLY face list schema: {' '.join(face_schema)}")
        triangles: list[tuple[int, int, int]] = []
        for _ in range(face_count):
            prefix = stream.read(1)
            if len(prefix) != 1:
                raise ValueError("PLY face data ended unexpectedly")
            n = prefix[0]
            indices_raw = stream.read(4 * n)
            if len(indices_raw) != 4 * n:
                raise ValueError("PLY face indices ended unexpectedly")
            indices = struct.unpack("<" + "I" * n, indices_raw)
            for j in range(1, n - 1):
                triangles.append((indices[0], indices[j], indices[j + 1]))
    faces = np.asarray(triangles, dtype=np.int32)
    if not len(faces):
        raise ValueError("PLY mesh contains no triangles")
    if faces.min() < 0 or faces.max() >= len(xyz):
        raise ValueError("PLY face refers to a vertex outside the vertex array")
    return xyz, faces


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("mesh", type=Path, help="Input binary PLY surface mesh")
    parser.add_argument("output", type=Path, help="Output shaded mesh preview PNG")
    parser.add_argument("--title", default="Sports shoe — shaded SfM + MVS surface mesh")
    args = parser.parse_args()

    xyz, faces = load_mesh(args.mesh)
    center = (xyz.min(axis=0) + xyz.max(axis=0)) / 2
    xyz -= center
    vertices = xyz[faces]
    face_normals = np.cross(vertices[:, 1] - vertices[:, 0], vertices[:, 2] - vertices[:, 0])
    lengths = np.linalg.norm(face_normals, axis=1)
    face_normals /= np.maximum(lengths[:, None], 1e-12)
    light = np.array([0.35, -0.5, 0.79])
    light /= np.linalg.norm(light)
    shade = 0.35 + 0.65 * np.abs(face_normals @ light)
    z = vertices[:, :, 2].mean(axis=1)
    norm = colors.Normalize(vmin=float(z.min()), vmax=float(z.max()) if z.max() != z.min() else float(z.min() + 1))
    rgba = cm.viridis(norm(z))
    rgba[:, :3] *= shade[:, None]
    collection = Poly3DCollection(vertices, facecolors=rgba, edgecolors="none", linewidths=0, antialiased=True)

    span = np.ptp(xyz, axis=0)
    fig = plt.figure(figsize=(10, 7.5), facecolor="#f4f6f7")
    ax = fig.add_subplot(111, projection="3d", facecolor="#f4f6f7")
    ax.add_collection3d(collection)
    ax.set_title(args.title, pad=18, fontsize=14)
    ax.set_xlabel("X (arbitrary SfM scale)")
    ax.set_ylabel("Y")
    ax.set_zlabel("Z")
    ax.view_init(elev=27, azim=-58)
    radius = max(float(span.max()) / 2, 1e-3)
    ax.set_xlim(-radius, radius)
    ax.set_ylim(-radius, radius)
    ax.set_zlim(-radius, radius)
    ax.set_box_aspect((1, 1, 1))
    ax.grid(True, alpha=0.2)
    fig.text(0.5, 0.025, f"Triangle surface • {len(xyz):,} vertices • {len(faces):,} faces • arbitrary SfM scale", ha="center", color="#4b5563", fontsize=9)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=180, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    main()
