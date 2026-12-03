# Building the QuadWeave engine

The engine is QuadWild with the Bi-MDF solver, built as two command-line
programs: `quadwild` (surface analysis and patch layout) and
`quad_from_patches` (quad layout). The add-on looks for them in
`quadweave/bin/<platform>/`, or in the custom engine folder set in its
preferences.

The repository contains everything needed:

```
engine/                      build recipe and the modified source files
third_party/quadwild-bimdf/  upstream engine sources, commit e722c7e
third_party/deps/            Eigen 3.4.0, GMM++ 4.2, OpenMesh 9.0 (Core), CoMISo
```

`engine/CMakeLists.txt` lists every source explicitly and does not run the
build scripts of the individual libraries. `engine/src/README.md` describes
each change made to upstream code.

## Requirements

CMake 3.20 or newer, Ninja (or Make), and a C++20 compiler. GCC 13 is what
the shipped binaries were built with. The largest file needs about 3 GB of
RAM to compile; use `-j1` on machines with less than 8 GB.

## Linux

```
cmake -S engine -B build/linux-x64 -G Ninja \
  -DQW_ROOT=$PWD/third_party/quadwild-bimdf \
  -DQW_DEPS=$PWD/third_party/deps \
  -DQW_STATIC=ON
ninja -C build/linux-x64
```

`QW_STATIC=ON` links everything statically so the binaries run on any
x86-64 distribution. Leave it out for a normal dynamic build.

## Windows (cross-compiled from Linux with MinGW-w64)

```
sudo apt install g++-mingw-w64-x86-64-posix
cmake -S engine -B build/windows-x64 -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE=$PWD/engine/toolchains/mingw-w64-x86_64.cmake \
  -DQW_ROOT=$PWD/third_party/quadwild-bimdf \
  -DQW_DEPS=$PWD/third_party/deps
ninja -C build/windows-x64
```

The result depends only on `KERNEL32.dll` and `msvcrt.dll`.

## macOS

With the Xcode command line tools:

```
cmake -S engine -B build/macos -G Ninja \
  -DQW_ROOT=$PWD/third_party/quadwild-bimdf \
  -DQW_DEPS=$PWD/third_party/deps \
  -DCMAKE_OSX_DEPLOYMENT_TARGET=11.0
ninja -C build/macos
```

Add `-DCMAKE_OSX_ARCHITECTURES=x86_64` on Apple silicon to build for Intel.

All of these builds run in CI on every push; `.github/workflows/build.yml`
is the reference.

## Installing a build

Point the add-on's **Custom Engine Folder** preference at the `bin` folder
of your build, or package it into a zip with `tools/package.py`.

## Command line

```
quadwild mesh.obj 2 prep.txt [mesh.sharp]
quad_from_patches mesh_rem_p0.obj <run number> main.txt
```

The first writes `mesh_rem_p0.obj` and its `.patch`, `.corners`, `.feature`
and `.c_feature` files. The second writes
`mesh_rem_p0_<run number>_quadrangulation_smooth.obj`. The add-on's
`engine.py` shows the config files both expect.

## Where the third-party sources came from

- `quadwild-bimdf`: `git clone --recursive
  https://github.com/cgg-bern/quadwild-bimdf` at commit `e722c7e`, with the
  GitHub-hosted submodules at their pinned commits. Unused folders (GUI
  libraries, documentation, tests) were removed to keep the repository small.
- Eigen 3.4.0: Ubuntu 24.04 package `libeigen3-dev`.
- OpenMesh 9.0 (`src/OpenMesh/Core`): Ubuntu 24.04 source package
  `openmesh`.
- CoMISo and GMM++ 4.2: https://github.com/libigl/CoMISo at commit
  `562efe3` (GMM++ is its `ext/gmm-4.2`).

Upstream pins CoMISo, OpenMesh and Eigen as submodules from other hosts.
The versions above are close equivalents rather than the identical
commits; the engine was tested with exactly these.
