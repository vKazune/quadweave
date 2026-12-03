# Third-party software

The programs in `bin/` are builds of the QuadWild Bi-MDF remeshing engine,
licensed under the GNU General Public License v3. Their complete source,
the build recipe and every change made to upstream code are in the
QuadWeave repository: https://github.com/vKazune/quadweave (`engine/` and
`third_party/`).

| Component | Version | Licence | Source |
| --- | --- | --- | --- |
| QuadWild Bi-MDF | commit e722c7e | GPL-3.0 | https://github.com/cgg-bern/quadwild-bimdf |
| QuadWild | (base of the above) | GPL-3.0 | https://github.com/nicopietroni/quadwild |
| xfield_tracer | commit 2913b67 | GPL-3.0 | https://github.com/cgg-bern/xfield_tracer_fork |
| libSatsuma | commit 4e96979 | MIT | https://github.com/cgg-bern/libsatsuma |
| libTimekeeper | commit f4f4866 | MIT | https://github.com/cgg-bern/libTimekeeper |
| LEMON | commit 3c6aa54 | Boost Software License 1.0 | https://github.com/cgg-bern/lemon |
| VCGlib | commit 5cae2ab | GPL-3.0 | https://github.com/cnr-isti-vclab/vcglib |
| libigl | commit f68e055 | MPL-2.0 / GPL-3.0 | https://github.com/libigl/libigl |
| CoMISo | commit 562efe3 (libigl mirror) | GPL-3.0 | https://github.com/libigl/CoMISo |
| GMM++ | 4.2 | LGPL | bundled in the CoMISo repository, `ext/gmm-4.2` |
| OpenMesh (Core) | 9.0 | BSD-3-Clause | https://www.graphics.rwth-aachen.de:9000/OpenMesh/OpenMesh |
| Eigen | 3.4.0 | MPL-2.0 | https://gitlab.com/libeigen/eigen |
| lp_solve | 5.5.2.11 | LGPL | bundled in the QuadWild Bi-MDF repository, `libs/lpsolve` |
| JSON for Modern C++ | commit 55f9368 | MIT | https://github.com/nlohmann/json |

Changes made to the upstream engine sources are described in
`engine/src/README.md` in the repository.
