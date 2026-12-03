"""Print the release notes for one version, taken from CHANGELOG.md.

    python tools/release_notes.py 1.1.0
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FEED = "https://github.com/vKazune/quadweave/releases/latest/download/index.json"


def main():
    version = sys.argv[1]
    lines = []
    inside = False
    with open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8") as handle:
        for line in handle:
            if line.startswith("## "):
                if inside:
                    break
                inside = line[3:].strip().split()[0] == version
                continue
            if inside:
                lines.append(line.rstrip())
    if not inside and not lines:
        sys.exit("CHANGELOG.md has no section for %s" % version)
    print("\n".join(lines).strip())
    print()
    print("### Install")
    print()
    print("To get updates inside Blender, add this address under Preferences > Get Extensions >")
    print("Repositories > + > Add Remote Repository:")
    print()
    print("`%s`" % FEED)
    print()
    print("Or download `quadweave-%s.zip` below and use Install from Disk." % version)


if __name__ == "__main__":
    main()
