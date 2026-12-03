"""Locating and running the bundled remeshing engine."""

import collections
import os
import platform
import stat
import subprocess
import sys
import threading
import time

ADDON_DIR = os.path.dirname(os.path.abspath(__file__))

PREP_NAME = "quadwild"
QUAD_NAME = "quad_from_patches"

# Feature edges are found by the add-on and passed in explicitly, so the
# engine's own detection stays off (threshold -1).
PREP_CONFIG = "do_remesh 1\nsharp_feature_thr -1\nalpha 0.01\nscaleFact 1\n"

QUAD_CONFIG = """alpha {alpha:g}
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
alignSingularities {align:d}
alignSingularitiesWeight 0.1
repeatLosingConstraintsIterations 1
repeatLosingConstraintsQuads 0
repeatLosingConstraintsNonQuads 0
repeatLosingConstraintsAlign {align:d}
hardParityConstraint 1
scaleFact {scale:.6f}
fixedChartClusters 0
useFlowSolver 1
flow_config_filename "flow.json"
satsuma_config_filename "satsuma.json"
"""

FLOW_JSON = """{
    "paired_half_target": "simple",
    "paired_resolve_new_targets": true,
    "paired_initial": {"iso_weight": 1, "iso_objective": "quad", "unalign_weight": 2.0},
    "paired_resolve": {"iso_weight": 1, "iso_objective": "abs", "unalign_weight": 4.0}
}
"""

SATSUMA_JSON = """{
    "double_cover": {
        "max_deviation": 5,
        "matching_solver": "Lemon",
        "evening_mode": "MST",
        "method": "HalfAsymmetric",
        "verbosity": 0
    },
    "refine_with_matching": true,
    "matching_solver": "Lemon",
    "refinement_maxdev_min": 2,
    "refinement_maxdev_max": 2,
    "deviation_limit": "NodeThroughflow",
    "verbosity": 0
}
"""


DETAIL_FACTORS = {"NORMAL": 1.0, "HIGH": 0.7, "ULTRA": 0.5}

# How the flow field follows curvature where no edge loops are forced. The
# engine's own defaults (weight 0.3, 3-ring estimate) chase every small bump,
# which puts stray poles and swirls on lumpy, flat-ish surfaces. A wider
# estimate and a slightly lower weight keep the flow on the real shape.
FIELD_CURVATURE = 0.2
FIELD_RING = 8


class EngineError(RuntimeError):
    pass


def platform_tag():
    system = platform.system()
    machine = platform.machine().lower()
    if system == "Windows":
        return "windows-x64"
    if system == "Darwin":
        return "macos-arm64" if machine in ("arm64", "aarch64") else "macos-x64"
    if machine in ("x86_64", "amd64"):
        return "linux-x64"
    return "linux-" + machine


def binary_dir(custom_dir=""):
    if custom_dir:
        return os.path.abspath(os.path.expanduser(custom_dir))
    return os.path.join(ADDON_DIR, "bin", platform_tag())


def find_binaries(custom_dir=""):
    folder = binary_dir(custom_dir)
    suffix = ".exe" if os.name == "nt" else ""
    paths = [os.path.join(folder, name + suffix) for name in (PREP_NAME, QUAD_NAME)]
    for path in paths:
        if not os.path.isfile(path):
            raise EngineError(
                "The remeshing engine for this system (%s) was not found in %s. "
                "Set a custom engine folder in the add-on preferences, or build "
                "the engine from the sources linked in the documentation."
                % (platform_tag(), folder)
            )
        if os.name != "nt" and not os.access(path, os.X_OK):
            try:
                os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
            except OSError as error:
                raise EngineError("Cannot make %s executable: %s" % (path, error))
    return paths[0], paths[1]


def write_prep_config(workdir):
    with open(os.path.join(workdir, "prep.txt"), "w", newline="\n") as handle:
        handle.write(PREP_CONFIG)


def write_quad_config(workdir, scale, alpha, align_singularities):
    with open(os.path.join(workdir, "main.txt"), "w", newline="\n") as handle:
        handle.write(QUAD_CONFIG.format(alpha=alpha, align=int(bool(align_singularities)), scale=scale))
    for name, text in (("flow.json", FLOW_JSON), ("satsuma.json", SATSUMA_JSON)):
        path = os.path.join(workdir, name)
        if not os.path.exists(path):
            with open(path, "w", newline="\n") as handle:
                handle.write(text)


class EngineProcess:
    """A running engine stage. Output is drained on a thread so the pipe never fills."""

    def __init__(self, args, cwd, log_path, env=None):
        self.tail = collections.deque(maxlen=60)
        self.markers = []
        self.started = time.monotonic()
        self._log = open(log_path, "a", errors="replace")
        self._log.write("\n$ %s\n" % " ".join(args))
        flags = 0
        if os.name == "nt":
            flags = subprocess.CREATE_NO_WINDOW
        environment = None
        if env:
            environment = dict(os.environ)
            environment.update(env)
        try:
            self._process = subprocess.Popen(
                args,
                cwd=cwd,
                env=environment,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                creationflags=flags,
            )
        except OSError as error:
            self._log.close()
            raise EngineError("Could not start the remeshing engine: %s" % error)
        self._reader = threading.Thread(target=self._drain, daemon=True)
        self._reader.start()

    def _drain(self):
        for raw in self._process.stdout:
            line = raw.decode("utf-8", "replace").rstrip()
            self._log.write(line + "\n")
            if line:
                self.tail.append(line)
                if line.startswith("-----"):
                    self.markers.append(line)
        self._process.stdout.close()

    @property
    def elapsed(self):
        return time.monotonic() - self.started

    def poll(self):
        """None while running, otherwise the exit code."""
        code = self._process.poll()
        if code is None:
            return None
        self._reader.join(timeout=5.0)
        if not self._log.closed:
            self._log.write("[exit %d after %.1fs]\n" % (code, self.elapsed))
            self._log.close()
        return code

    def kill(self):
        if self._process.poll() is None:
            try:
                self._process.kill()
            except OSError:
                pass
        try:
            self._process.wait(timeout=5.0)
        except (subprocess.TimeoutExpired, OSError):
            pass
        self._reader.join(timeout=2.0)
        if not self._log.closed:
            self._log.write("[stopped]\n")
            self._log.close()

    def failure_text(self, code):
        lines = [line for line in self.tail if line.strip()][-4:]
        detail = " | ".join(lines) if lines else "no output"
        if code is not None and (code < 0 or code > 255):
            return "the engine crashed (%s)" % detail
        return detail


def describe_platform():
    return "%s, Python %d.%d" % (platform_tag(), sys.version_info[0], sys.version_info[1])
