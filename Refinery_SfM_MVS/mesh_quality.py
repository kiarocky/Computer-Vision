"""Write lightweight geometry diagnostics for an OpenMVS binary PLY mesh."""
from __future__ import annotations

import argparse
import json
import struct
from pathlib import Path

import numpy as np


def load_mesh(path: Path) -> tuple[np.ndarray, np.ndarray]:
    with path.open("rb") as stream:
        header: list[str] = []
        while True:
            line = stream.readline()
            if not line:
                raise ValueError("Incomplete PLY header")
            header.append(line.decode("ascii").strip())
            if line.strip() == b"end_header":
                break
        if "format binary_little_endian 1.0" not in header:
            raise ValueError("Expected binary little-endian PLY")
        vertex_count = int(next(line.split()[-1] for line in header if line.startswith("element vertex ")))
        face_count = int(next(line.split()[-1] for line in header if line.startswith("element face ")))
        type_formats = {"float": "f", "float32": "f", "double": "d", "float64": "d",
                        "char": "b", "int8": "b", "uchar": "B", "uint8": "B",
                        "short": "h", "int16": "h", "ushort": "H", "uint16": "H",
                        "int": "i", "int32": "i", "uint": "I", "uint32": "I"}
        vertex_properties: list[tuple[str, str]] = []
        in_vertex = False
        for line in header:
            parts = line.split()
            if parts[:2] == ["element", "vertex"]:
                in_vertex = True
            elif parts[:1] == ["element"]:
                in_vertex = False
            elif in_vertex and parts[:1] == ["property"]:
                if len(parts) != 3 or parts[1] not in type_formats:
                    raise ValueError(f"Unsupported vertex property: {line}")
                vertex_properties.append((parts[2], type_formats[parts[1]]))
        names = [name for name, _ in vertex_properties]
        if not all(name in names for name in ("x", "y", "z")):
            raise ValueError("PLY vertices must contain x/y/z properties")
        vertex_record = struct.Struct("<" + "".join(kind for _, kind in vertex_properties))
        raw_vertices = stream.read(vertex_count * vertex_record.size)
        if len(raw_vertices) != vertex_count * vertex_record.size:
            raise ValueError("Truncated PLY vertex section")
        xyz_indices = [names.index(axis) for axis in ("x", "y", "z")]
        vertices = np.empty((vertex_count, 3), dtype=np.float64)
        for index in range(vertex_count):
            record = vertex_record.unpack_from(raw_vertices, index * vertex_record.size)
            vertices[index] = [record[item] for item in xyz_indices]
        faces = np.empty((face_count, 3), dtype=np.int64)
        for index in range(face_count):
            n_bytes = stream.read(1)
            if len(n_bytes) != 1:
                raise ValueError("Truncated PLY face section")
            count = struct.unpack("<B", n_bytes)[0]
            indices = struct.unpack("<" + "I" * count, stream.read(4 * count))
            if count != 3:
                raise ValueError(f"Expected triangle faces, found a face with {count} vertices")
            faces[index] = indices
    return vertices, faces


def inspect(path: Path) -> dict[str, object]:
    vertices, faces = load_mesh(path)
    parent = np.arange(len(vertices), dtype=np.int64)
    sizes = np.ones(len(vertices), dtype=np.int64)

    def find(value: int) -> int:
        while parent[value] != value:
            parent[value] = parent[parent[value]]
            value = int(parent[value])
        return value

    for a, b, c in faces:
        for left, right in ((a, b), (b, c), (c, a)):
            root_a, root_b = find(int(left)), find(int(right))
            if root_a != root_b:
                if sizes[root_a] < sizes[root_b]:
                    root_a, root_b = root_b, root_a
                parent[root_b] = root_a
                sizes[root_a] += sizes[root_b]
    roots, counts = np.unique([find(i) for i in range(len(vertices))], return_counts=True)
    del roots
    component_sizes = sorted((int(value) for value in counts), reverse=True)

    edges = np.concatenate((faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]))
    lengths = np.linalg.norm(vertices[edges[:, 0]] - vertices[edges[:, 1]], axis=1)
    diagonal = float(np.linalg.norm(vertices.max(axis=0) - vertices.min(axis=0)))
    percentiles = {str(q): float(np.percentile(lengths, q)) for q in (50, 95, 99, 99.9)}
    normalized = {key: value / diagonal if diagonal else 0.0 for key, value in percentiles.items()}
    return {
        "mesh": path.name,
        "vertices": int(len(vertices)),
        "faces": int(len(faces)),
        "bounds_min_arbitrary_sfm_units": vertices.min(axis=0).astype(float).tolist(),
        "bounds_max_arbitrary_sfm_units": vertices.max(axis=0).astype(float).tolist(),
        "bounding_box_diagonal_arbitrary_sfm_units": diagonal,
        "connected_component_count": len(component_sizes),
        "largest_component_vertex_counts": component_sizes[:10],
        "edge_length_percentiles_arbitrary_sfm_units": percentiles,
        "edge_length_percentiles_fraction_of_bbox_diagonal": normalized,
        "faces_with_edge_over_2_percent_bbox_diagonal": int(
            np.count_nonzero(lengths.reshape(3, len(faces)).max(axis=0) > diagonal * 0.02)
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mesh", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report = inspect(args.mesh)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
