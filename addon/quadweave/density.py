"""Per-patch quad size multipliers: painted density and curvature adaptivity."""

import numpy as np

from . import meshio
from .source import transform

ADAPTIVE_LIMIT = 2.5


def _vertex_normals(verts, tris):
    a = verts[tris[:, 0]]
    b = verts[tris[:, 1]]
    c = verts[tris[:, 2]]
    face_normals = np.cross(b - a, c - a)
    normals = np.zeros_like(verts)
    for corner in range(3):
        np.add.at(normals, tris[:, corner], face_normals)
    lengths = np.linalg.norm(normals, axis=1)
    lengths[lengths == 0.0] = 1.0
    return normals / lengths[:, None]


def _triangle_curvature(verts, tris):
    """Rough 1/radius per triangle: change of vertex normal along each edge."""
    normals = _vertex_normals(verts, tris)
    total = np.zeros(len(tris))
    for first, second in ((0, 1), (1, 2), (2, 0)):
        i = tris[:, first]
        j = tris[:, second]
        length = np.linalg.norm(verts[i] - verts[j], axis=1)
        length[length == 0.0] = np.inf
        total += np.linalg.norm(normals[i] - normals[j], axis=1) / length
    return total / 3.0


def _weighted_median(values, weights):
    order = np.argsort(values)
    cumulative = np.cumsum(weights[order])
    return float(values[order][np.searchsorted(cumulative, cumulative[-1] * 0.5)])


def _painted_log_multiplier(source, verts, tris, density_range):
    centroids = transform(verts[tris].mean(axis=1), source.to_local)
    weights = source.full_weights
    full_tris = source.full_tris
    bvh = source.bvh
    sampled = np.full(len(tris), 0.5)
    for index, point in enumerate(centroids.tolist()):
        _, _, face, _ = bvh.find_nearest(point)
        if face is not None:
            sampled[index] = weights[full_tris[face]].mean()
    return (0.5 - sampled) * np.log(density_range)


def patch_multipliers(source, verts, tris, patches, settings):
    """Edge-length multiplier per patch, or None when density is uniform.

    The result is normalised so the expected quad count stays the same;
    only the distribution changes.
    """
    painted = settings.use_painted_density and source.full_weights is not None
    adaptive = settings.adaptive_density > 0.0
    if not painted and not adaptive:
        return None

    areas = meshio.triangle_areas(verts, tris)
    if areas.sum() <= 0.0:
        return None
    log_multiplier = np.zeros(len(tris))

    if adaptive:
        curvature = _triangle_curvature(verts, tris)
        reference = _weighted_median(curvature, areas)
        if reference > 0.0:
            floor = reference / ADAPTIVE_LIMIT ** 2
            ratio = reference / np.maximum(curvature, floor)
            limit = np.log(ADAPTIVE_LIMIT)
            log_multiplier += np.clip(np.log(ratio) * settings.adaptive_density, -limit, limit)

    if painted:
        log_multiplier += _painted_log_multiplier(source, verts, tris, settings.density_range)

    patch_count = int(patches.max()) + 1 if len(patches) else 0
    if patch_count == 0 or len(patches) != len(tris):
        return None
    patch_area = np.bincount(patches, weights=areas, minlength=patch_count)
    patch_log = np.bincount(patches, weights=areas * log_multiplier, minlength=patch_count)
    valid = patch_area > 0.0
    patch_log[valid] /= patch_area[valid]
    multipliers = np.exp(patch_log)

    expected = (patch_area / multipliers ** 2).sum() / patch_area.sum()
    multipliers *= np.sqrt(expected)
    if np.allclose(multipliers, 1.0, atol=1e-3):
        return None
    return multipliers
