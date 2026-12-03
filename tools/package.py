"""Build the installable extension zip and the update feed.

    python tools/package.py --bin build/bin --out dist

``--bin`` holds one folder per platform (``windows-x64``, ``linux-x64``,
``macos-arm64``, ``macos-x64``), each with the two engine programs. Only
the platforms found there are listed in the packaged manifest, so Blender
never offers the add-on on a system it has no engine for.

Needs Blender's Python module (``pip install bpy``) for its packaging tool.
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDON = os.path.join(ROOT, "addon", "quadweave")
PLATFORMS = ("windows-x64", "linux-x64", "macos-arm64", "macos-x64")
PROGRAMS = ("quadwild", "quad_from_patches")


def blender_ext():
    import bpy

    path = os.path.join(bpy.utils.system_resource("SCRIPTS"), "addons_core", "bl_pkg", "cli", "blender_ext.py")
    if not os.path.exists(path):
        sys.exit("Blender's extension tool was not found at %s" % path)
    return path


def run_tool(tool, *args):
    subprocess.run([sys.executable, tool, *args], check=True)


def stage(bin_dir, target):
    shutil.copytree(ADDON, target, ignore=shutil.ignore_patterns("__pycache__", "bin"))
    found = []
    for platform in PLATFORMS:
        suffix = ".exe" if platform.startswith("windows") else ""
        sources = [os.path.join(bin_dir, platform, name + suffix) for name in PROGRAMS]
        if not all(os.path.isfile(path) for path in sources):
            continue
        folder = os.path.join(target, "bin", platform)
        os.makedirs(folder)
        for path in sources:
            copy = shutil.copy(path, folder)
            os.chmod(copy, 0o755)
        found.append(platform)
    if not found:
        sys.exit("No engine binaries found under %s" % bin_dir)

    manifest_path = os.path.join(target, "blender_manifest.toml")
    with open(manifest_path, "r", encoding="utf-8") as handle:
        manifest = handle.read()
    platforms = "platforms = [%s]" % ", ".join('"%s"' % name for name in found)
    manifest, count = re.subn(r"(?m)^platforms = \[.*\]$", platforms, manifest)
    if count != 1:
        sys.exit("blender_manifest.toml has no platforms line to update")
    with open(manifest_path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(manifest)
    version = re.search(r'(?m)^version = "([^"]+)"$', manifest).group(1)
    return version, found


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--bin", required=True, help="folder with one sub-folder of engine programs per platform")
    parser.add_argument("--out", default=os.path.join(ROOT, "dist"), help="output folder")
    args = parser.parse_args()

    tool = blender_ext()
    out = os.path.abspath(args.out)
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)

    with tempfile.TemporaryDirectory() as temp:
        staged = os.path.join(temp, "quadweave")
        version, platforms = stage(os.path.abspath(args.bin), staged)
        archive = os.path.join(out, "quadweave-%s.zip" % version)
        run_tool(tool, "validate", staged)
        run_tool(tool, "build", "--source-dir", staged, "--output-filepath", archive)

    run_tool(tool, "server-generate", "--repo-dir", out)
    print("QuadWeave %s for %s" % (version, ", ".join(platforms)))
    for name in sorted(os.listdir(out)):
        print("  %s  %d bytes" % (name, os.path.getsize(os.path.join(out, name))))


if __name__ == "__main__":
    main()
