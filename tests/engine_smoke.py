"""Run both engine stages on a generated torus and check the result.

    python tests/engine_smoke.py <folder with the engine programs> [launcher ...]

Needs nothing but Python. Extra arguments are put in front of each engine
command, for example ``arch -x86_64`` to run an Intel build on Apple
silicon.
"""

import math
import os
import subprocess
import sys
import tempfile

PREP = "do_remesh 1\nsharp_feature_thr -1\nalpha 0.01\nscaleFact 1\n"
QUAD = """alpha 0.005
ilpMethod 1
timeLimit 200
gapLimit 0.0
callbackTimeLimit 8 3.00 5.000 10.0 20.0 30.0 60.0 90.0 120.0
callbackGapLimit 8 0.005 0.02 0.05 0.10 0.15 0.20 0.25 0.3
minimumGap 0.4
isometry 1
regularityQuadrilaterals 1
regularityNonQuadrilaterals 1
regularityNonQuadrilateralsWeight 0.9
alignSingularities 1
alignSingularitiesWeight 0.1
repeatLosingConstraintsIterations 1
repeatLosingConstraintsQuads 0
repeatLosingConstraintsNonQuads 0
repeatLosingConstraintsAlign 1
hardParityConstraint 1
scaleFact 2.000000
fixedChartClusters 0
useFlowSolver 1
flow_config_filename "flow.json"
satsuma_config_filename "satsuma.json"
"""
FLOW = """{"paired_half_target": "simple", "paired_resolve_new_targets": true,
 "paired_initial": {"iso_weight": 1, "iso_objective": "quad", "unalign_weight": 2.0},
 "paired_resolve": {"iso_weight": 1, "iso_objective": "abs", "unalign_weight": 4.0}}
"""
SATSUMA = """{"double_cover": {"max_deviation": 5, "matching_solver": "Lemon", "evening_mode": "MST",
 "method": "HalfAsymmetric", "verbosity": 0}, "refine_with_matching": true, "matching_solver": "Lemon",
 "refinement_maxdev_min": 2, "refinement_maxdev_max": 2, "deviation_limit": "NodeThroughflow", "verbosity": 0}
"""


def write_torus(path, major=48, minor=20):
    lines = []
    for i in range(major):
        u = 2.0 * math.pi * i / major
        for j in range(minor):
            v = 2.0 * math.pi * j / minor
            radius = 1.0 + 0.35 * math.cos(v)
            lines.append("v %.6f %.6f %.6f" % (radius * math.cos(u), radius * math.sin(u), 0.35 * math.sin(v)))
    for i in range(major):
        for j in range(minor):
            a = i * minor + j
            b = ((i + 1) % major) * minor + j
            c = ((i + 1) % major) * minor + (j + 1) % minor
            d = i * minor + (j + 1) % minor
            lines.append("f %d %d %d" % (a + 1, b + 1, c + 1))
            lines.append("f %d %d %d" % (a + 1, c + 1, d + 1))
    with open(path, "w", newline="\n") as handle:
        handle.write("\n".join(lines) + "\n")


def main():
    folder = os.path.abspath(sys.argv[1])
    launcher = sys.argv[2:]
    suffix = ".exe" if os.name == "nt" else ""
    prep = os.path.join(folder, "quadwild" + suffix)
    quad = os.path.join(folder, "quad_from_patches" + suffix)

    with tempfile.TemporaryDirectory() as work:
        write_torus(os.path.join(work, "mesh.obj"))
        for name, text in (("prep.txt", PREP), ("main.txt", QUAD), ("flow.json", FLOW), ("satsuma.json", SATSUMA)):
            with open(os.path.join(work, name), "w", newline="\n") as handle:
                handle.write(text)
        for args in ([prep, "mesh.obj", "2", "prep.txt"], [quad, "mesh_rem_p0.obj", "1", "main.txt"]):
            done = subprocess.run(launcher + args, cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if done.returncode != 0:
                print(done.stdout.decode("utf-8", "replace")[-3000:])
                sys.exit("%s failed with exit code %d" % (os.path.basename(args[0]), done.returncode))
        faces = []
        with open(os.path.join(work, "mesh_rem_p0_1_quadrangulation_smooth.obj")) as handle:
            for line in handle:
                if line.startswith("f "):
                    faces.append(len(line.split()) - 1)
    quads = sum(1 for size in faces if size == 4)
    assert faces and quads == len(faces), "expected only quads, got %d of %d" % (quads, len(faces))
    assert 300 < quads < 6000, "unexpected quad count %d" % quads
    print("engine ok: %d quads" % quads)


if __name__ == "__main__":
    main()
