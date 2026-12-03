"""Plain-file mesh exchange with the remeshing engine."""

import numpy as np


def write_obj(path, verts, tris):
    lines = ["v %.9g %.9g %.9g" % (x, y, z) for x, y, z in verts.tolist()]
    lines.extend("f %d %d %d" % (a + 1, b + 1, c + 1) for a, b, c in tris.tolist())
    with open(path, "w", newline="\n") as handle:
        handle.write("\n".join(lines))
        handle.write("\n")


def write_sharp(path, features):
    """features: iterable of (kind, face_index, edge_index); kind 0 concave, 1 convex."""
    features = list(features)
    with open(path, "w", newline="\n") as handle:
        handle.write("%d\n" % len(features))
        for kind, face, edge in features:
            handle.write("%d,%d,%d,\n" % (kind, face, edge))


def read_obj(path):
    """Return (verts Nx3 float64, faces list of index tuples)."""
    verts = []
    faces = []
    with open(path, "r", errors="replace") as handle:
        for line in handle:
            if line.startswith("v "):
                parts = line.split()
                verts.append((float(parts[1]), float(parts[2]), float(parts[3])))
            elif line.startswith("f "):
                face = tuple(int(token.split("/", 1)[0]) - 1 for token in line.split()[1:])
                if len(face) >= 3:
                    faces.append(face)
    return np.array(verts, dtype=np.float64).reshape(-1, 3), faces


def read_tri_obj(path):
    verts, faces = read_obj(path)
    tris = np.array([face[:3] for face in faces], dtype=np.int64).reshape(-1, 3)
    return verts, tris


def read_patches(path):
    """Per-triangle patch index, as written by the tracing stage."""
    with open(path, "r") as handle:
        values = handle.read().split()
    count = int(values[0])
    return np.array(values[1:1 + count], dtype=np.int64)


def write_sizes(path, multipliers):
    with open(path, "w", newline="\n") as handle:
        handle.write("\n".join("%.6f" % value for value in multipliers))
        handle.write("\n")


def triangle_areas(verts, tris):
    a = verts[tris[:, 0]]
    b = verts[tris[:, 1]]
    c = verts[tris[:, 2]]
    return 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)


def mean_edge_length(verts, tris):
    a = verts[tris[:, 0]]
    b = verts[tris[:, 1]]
    c = verts[tris[:, 2]]
    total = (
        np.linalg.norm(b - a, axis=1).sum()
        + np.linalg.norm(c - b, axis=1).sum()
        + np.linalg.norm(a - c, axis=1).sum()
    )
    return float(total / max(len(tris) * 3, 1))
