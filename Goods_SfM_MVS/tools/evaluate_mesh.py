"""Compare the reconstructed mesh with the dataset's attributed reference OBJ."""
from __future__ import annotations

import itertools
import json
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
PRED_PATH = ROOT / 'results' / 'shoe_mesh.ply'
REF_PATH = ROOT / 'reference' / 'Mesh.obj'
OUT_PATH = ROOT / 'results' / 'mesh_quality.json'


def as_mesh(path: Path) -> trimesh.Trimesh:
    mesh = trimesh.load(path, force='mesh', process=True)
    if not isinstance(mesh, trimesh.Trimesh) or len(mesh.faces) == 0:
        raise ValueError(f'No triangle surface found in {path}')
    mesh.remove_unreferenced_vertices()
    return mesh


def pca_basis(points: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    center = points.mean(axis=0)
    cov = np.cov((points - center).T)
    vals, vecs = np.linalg.eigh(cov)
    basis = vecs[:, np.argsort(vals)[::-1]]
    # Eigenvectors have arbitrary signs; make the basis right-handed so proper
    # rotations can align the two coordinate frames without a reflection.
    if np.linalg.det(basis) < 0:
        basis[:, -1] *= -1
    return center, basis


def proper_axis_rotations() -> list[np.ndarray]:
    out = []
    for perm in itertools.permutations(range(3)):
        p = np.eye(3)[:, perm]
        for signs in itertools.product((-1.0, 1.0), repeat=3):
            r = p @ np.diag(signs)
            if np.linalg.det(r) > 0.5:
                out.append(r)
    return out


def main() -> None:
    pred = as_mesh(PRED_PATH)
    ref = as_mesh(REF_PATH)
    pred_pts, _ = trimesh.sample.sample_surface(pred, 5000, seed=42)
    ref_pts, _ = trimesh.sample.sample_surface(ref, 5000, seed=43)
    pc, pb = pca_basis(pred_pts)
    rc, rb = pca_basis(ref_pts)
    p_radius = np.sqrt(np.mean(np.sum((pred_pts - pc) ** 2, axis=1)))
    r_radius = np.sqrt(np.mean(np.sum((ref_pts - rc) ** 2, axis=1)))
    scale = r_radius / max(p_radius, 1e-12)
    best = None
    best_cost = float('inf')
    for axis_rotation in proper_axis_rotations():
        rotation = rb @ axis_rotation @ pb.T
        if np.linalg.det(rotation) < 0.5:
            continue
        matrix = np.eye(4)
        matrix[:3, :3] = scale * rotation
        matrix[:3, 3] = rc - scale * rotation @ pc
        aligned = trimesh.transform_points(pred_pts, matrix)
        matrix_icp, _, cost = trimesh.registration.icp(
            aligned, ref_pts, max_iterations=30, threshold=1e-7,
            scale=True, reflection=False, translation=True,
        )
        if cost < best_cost:
            # ICP's transform is from its input points to the target.
            best = matrix_icp @ matrix
            best_cost = cost
    if best is None:
        raise RuntimeError('Could not align the reconstructed mesh to the reference.')

    pred_aligned = pred.copy()
    pred_aligned.apply_transform(best)
    pp, _ = trimesh.sample.sample_surface(pred_aligned, 5000, seed=42)
    rp, _ = trimesh.sample.sample_surface(ref, 5000, seed=43)
    dist_pred_to_ref = cKDTree(rp).query(pp, k=1)[0]
    dist_ref_to_pred = cKDTree(pp).query(rp, k=1)[0]
    distances = np.concatenate([dist_pred_to_ref, dist_ref_to_pred])
    diameter = float(np.linalg.norm(ref.bounds[1] - ref.bounds[0]))
    normalized = distances / max(diameter, 1e-12)
    report = {
        'input_views_registered': 48,
        'reference_vertices': int(len(ref.vertices)),
        'reference_faces': int(len(ref.faces)),
        'reconstruction_vertices': int(len(pred.vertices)),
        'reconstruction_faces': int(len(pred.faces)),
        'reference_extents': ref.extents.tolist(),
        'reconstruction_extents_raw': pred.extents.tolist(),
        'aligned_symmetric_chamfer_mean_over_reference_diameter': float(normalized.mean()),
        'aligned_symmetric_distance_p95_over_reference_diameter': float(np.quantile(normalized, 0.95)),
        'f_score_2pct_reference_diameter': float(np.mean(normalized < 0.02)),
        'f_score_5pct_reference_diameter': float(np.mean(normalized < 0.05)),
        'alignment_transform_reconstruction_to_reference': best.tolist(),
        'note': 'Approximate mesh-to-mesh comparison after similarity ICP; the reference asset is used only for evaluation, not reconstruction.'
    }
    OUT_PATH.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
