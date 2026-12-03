cmake_minimum_required(VERSION 3.20)
project(quadweave_engine VERSION 1.0.0 LANGUAGES C CXX)

# Self-contained build recipe for the QuadWild Bi-MDF remeshing engine.
# It lists every source explicitly instead of delegating to the build
# scripts of the individual libraries, so one file describes the build
# for every platform and toolchain.
#
#   QW_ROOT  checkout of https://github.com/cgg-bern/quadwild-bimdf (with submodules)
#   QW_DEPS  folder holding eigen/, gmm/, OpenMesh/ and CoMISo/

set(QW_ROOT "" CACHE PATH "quadwild-bimdf source checkout")
set(QW_DEPS "" CACHE PATH "folder with eigen, gmm, OpenMesh, CoMISo")
if(NOT EXISTS "${QW_ROOT}/quadwild/quadwild.cpp")
  message(FATAL_ERROR "QW_ROOT must point at a quadwild-bimdf checkout")
endif()
if(NOT EXISTS "${QW_DEPS}/eigen/Eigen/Core")
  message(FATAL_ERROR "QW_DEPS must contain eigen, gmm, OpenMesh and CoMISo")
endif()

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_C_STANDARD 99)
set(BUILD_SHARED_LIBS OFF)
set(CMAKE_RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin")
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()

set(GEN "${CMAKE_BINARY_DIR}/gen")
set(LIBS "${QW_ROOT}/libs")

find_package(Threads REQUIRED)

add_library(qw_common INTERFACE)
target_compile_definitions(qw_common INTERFACE _USE_MATH_DEFINES NOMINMAX)
if(NOT MSVC)
  target_compile_options(qw_common INTERFACE -w)
endif()
if(WIN32)
  # MSVC defines WIN32 implicitly and several libraries rely on it.
  add_compile_definitions(WIN32)
  if(NOT CMAKE_HOST_WIN32)
    # MinGW ships <windows.h>; some sources spell it <Windows.h>, which
    # only resolves on a case-insensitive file system.
    file(WRITE "${GEN}/win_case/Windows.h" "#include <windows.h>\n")
    include_directories("${GEN}/win_case")
  endif()
endif()

# --- header-only -----------------------------------------------------------

add_library(eigen INTERFACE)
target_include_directories(eigen SYSTEM INTERFACE "${QW_DEPS}/eigen")

add_library(gmm INTERFACE)
target_include_directories(gmm SYSTEM INTERFACE "${QW_DEPS}/gmm/include")

add_library(json INTERFACE)
target_include_directories(json SYSTEM INTERFACE "${LIBS}/json/include")

add_library(igl INTERFACE)
target_include_directories(igl SYSTEM INTERFACE "${LIBS}/libigl/include")
target_link_libraries(igl INTERFACE eigen Threads::Threads)

set(TIMEKEEPER_VERSION "0.0.1")
set(TIMEKEEPER_VERSION_MAJOR 0)
set(TIMEKEEPER_VERSION_MINOR 0)
set(TIMEKEEPER_VERSION_PATCH 1)
configure_file("${LIBS}/timekeeper/src/libTimekeeper/Config/Version.hh.in"
               "${GEN}/libTimekeeper/Config/Version.hh")
add_library(timekeeper INTERFACE)
target_include_directories(timekeeper INTERFACE "${LIBS}/timekeeper/src" "${GEN}")

# --- lemon -----------------------------------------------------------------

set(LEMON_WIN32_DEFINE "")
set(LEMON_THREAD_DEFINE "#define LEMON_USE_PTHREAD 1")
if(WIN32)
  set(LEMON_WIN32_DEFINE "#define LEMON_WIN32 1")
  set(LEMON_THREAD_DEFINE "#define LEMON_USE_WIN32_THREADS 1")
endif()
configure_file("${CMAKE_CURRENT_SOURCE_DIR}/cmake/lemon_config.h.in" "${GEN}/lemon/config.h")
file(WRITE "${GEN}/lemon/export.h"
  "#ifndef LEMON_EXPORT_H\n#define LEMON_EXPORT_H\n#define LEMON_EXPORT\n#define LEMON_NO_EXPORT\n#endif\n")
add_library(lemon STATIC
  "${LIBS}/lemon/lemon/arg_parser.cc"
  "${LIBS}/lemon/lemon/base.cc"
  "${LIBS}/lemon/lemon/color.cc"
  "${LIBS}/lemon/lemon/lp_base.cc"
  "${LIBS}/lemon/lemon/lp_skeleton.cc"
  "${LIBS}/lemon/lemon/random.cc"
  "${LIBS}/lemon/lemon/bits/windows.cc")
target_include_directories(lemon PUBLIC "${LIBS}/lemon" "${GEN}")
target_link_libraries(lemon PUBLIC qw_common Threads::Threads)

# --- satsuma (Bi-MDF solver) -----------------------------------------------

set(SATSUMA_VERSION "0.0.2")
set(SATSUMA_VERSION_MAJOR 0)
set(SATSUMA_VERSION_MINOR 0)
set(SATSUMA_VERSION_PATCH 2)
set(HAVE_GUROBI 0)
set(HAVE_BLOSSOM5 0)
set(SAT "${LIBS}/satsuma/src/libsatsuma")
configure_file("${SAT}/Config/Version.hh.in" "${GEN}/libsatsuma/Config/Version.hh")
configure_file("${SAT}/Config/Gurobi.hh.in" "${GEN}/libsatsuma/Config/Gurobi.hh")
configure_file("${SAT}/Config/Blossom5.hh.in" "${GEN}/libsatsuma/Config/Blossom5.hh")
file(WRITE "${GEN}/libsatsuma/Config/Export.hh"
  "#pragma once\n#define SATSUMA_EXPORT\n#define SATSUMA_NO_EXPORT\n")
add_library(satsuma STATIC
  "${SAT}/Extra/Highlevel.cc"
  "${SAT}/Problems/BMatching.cc"
  "${SAT}/Problems/MCF.cc"
  "${SAT}/Problems/CostFunction.cc"
  "${SAT}/Problems/BiFlowGraph.cc"
  "${SAT}/Problems/Matching.cc"
  "${SAT}/Problems/BiMCF.cc"
  "${SAT}/Problems/BiMDF.cc"
  "${SAT}/Reductions/BiMCF_to_MCF.cc"
  "${SAT}/Reductions/BiMCF_to_BMatching.cc"
  "${SAT}/Reductions/BMatching_to_Matching.cc"
  "${SAT}/Reductions/BiMDF_to_BiMCF.cc"
  "${SAT}/Reductions/BiMDF_Simplification.cc"
  "${SAT}/Reductions/OrientableBiMCF_to_MCF.cc"
  "${SAT}/Solvers/BiMDFDoubleCover.cc"
  "${SAT}/Solvers/BiMDFGuess.cc"
  "${SAT}/Solvers/BiMDFRefinement.cc"
  "${SAT}/Solvers/EvenBiMDF.cc"
  "${SAT}/Solvers/Matching.cc"
  "${SAT}/Solvers/MCF.cc"
  "${SAT}/Solvers/TJoinMST.cc"
  "${SAT}/Solvers/OrientBinet.cc"
  "${SAT}/IO/read_bimdf.cc"
  "${SAT}/IO/write_bimdf.cc")
target_include_directories(satsuma PUBLIC "${LIBS}/satsuma/src" "${GEN}")
target_link_libraries(satsuma PUBLIC lemon timekeeper json)

# --- lp_solve --------------------------------------------------------------

set(LPS "${LIBS}/lpsolve/lp_solve_5.5")
add_library(lpsolve STATIC
  "${LPS}/lp_presolve.c" "${LPS}/lp_price.c" "${LPS}/lp_crash.c" "${LPS}/lp_pricePSE.c"
  "${LPS}/shared/mmio.c" "${LPS}/shared/myblas.c" "${LPS}/shared/commonlib.c"
  "${LPS}/lp_mipbb.c" "${LPS}/lp_MDO.c" "${LPS}/lp_Hash.c" "${LPS}/lp_params.c"
  "${LPS}/ini.c" "${LPS}/yacc_read.c" "${LPS}/lp_utils.c" "${LPS}/lp_wlp.c"
  "${LPS}/lp_matrix.c" "${LPS}/fortify.c" "${LPS}/lp_lib.c" "${LPS}/lp_MPS.c"
  "${LPS}/lp_simplex.c" "${LPS}/lp_scale.c" "${LPS}/lp_report.c"
  "${LPS}/colamd/colamd.c" "${LPS}/lp_SOS.c" "${LPS}/lp_rlp.c"
  "${LPS}/bfp/bfp_LUSOL/LUSOL/lusol.c" "${LPS}/bfp/bfp_LUSOL/lp_LUSOL.c")
target_compile_definitions(lpsolve PRIVATE
  LoadInverseLib=FALSE LoadLanguageLib=FALSE LoadableBlasLib=0
  INVERSE_ACTIVE=INVERSE_LUSOL RoleIsExternalInvEngine NOFORTIFY
  CHECK_SOLUTION YY_NEVER_INTERACTIVE PARSER_LP LP_MAXLINELEN=0)
target_include_directories(lpsolve PRIVATE "${LPS}/shared")
target_include_directories(lpsolve PUBLIC
  "${LPS}" "${LPS}/colamd" "${LPS}/bfp" "${LPS}/bfp/bfp_LUSOL" "${LPS}/bfp/bfp_LUSOL/LUSOL")
if(NOT MSVC)
  # lp_solve picks MSVC-style "__inline" on Windows, which GCC and Clang
  # turn into duplicate external definitions. "static" is what it already
  # uses on every other platform.
  target_compile_definitions(lpsolve PRIVATE INLINE=static)
  target_compile_options(lpsolve PRIVATE -w -std=gnu89)
endif()

# --- OpenMesh core ---------------------------------------------------------

file(GLOB_RECURSE OPENMESH_SRC "${QW_DEPS}/OpenMesh/src/OpenMesh/Core/*.cc")
add_library(openmesh STATIC ${OPENMESH_SRC})
target_include_directories(openmesh PUBLIC "${QW_DEPS}/OpenMesh/src")
target_compile_definitions(openmesh PUBLIC OM_STATIC_BUILD)
target_link_libraries(openmesh PUBLIC qw_common)

# --- CoMISo (mixed-integer solver used for the cross field) ---------------

# The sources are copied into the build tree so two files can be adjusted:
# the LAPACK switch (gmm's own dense routines are used instead, which keeps
# the binaries free of a BLAS dependency), a Visual Studio 2012 workaround
# that breaks newer compilers, and the feature config header.
file(COPY "${QW_DEPS}/CoMISo/CoMISo" DESTINATION "${GEN}/comiso"
     PATTERN "Examples" EXCLUDE PATTERN "QtWidgets" EXCLUDE)
set(COMISO "${GEN}/comiso/CoMISo")
file(READ "${COMISO}/Solver/GMM_Tools.cc" GMM_TOOLS_SRC)
string(REPLACE "#define GMM_USES_LAPACK" "" GMM_TOOLS_SRC "${GMM_TOOLS_SRC}")
file(WRITE "${COMISO}/Solver/GMM_Tools.cc" "${GMM_TOOLS_SRC}")
file(READ "${COMISO}/Utils/VSToolsT.hh" VSTOOLS_SRC)
string(REPLACE "#ifdef WIN32" "#if defined(_MSC_VER) && _MSC_VER < 1800" VSTOOLS_SRC "${VSTOOLS_SRC}")
file(WRITE "${COMISO}/Utils/VSToolsT.hh" "${VSTOOLS_SRC}")
file(WRITE "${COMISO}/Config/config.hh"
  "#define COMISO_BLAS_AVAILABLE 0\n#define COMISO_GMM_AVAILABLE 1\n#define COMISO_EIGEN3_AVAILABLE 1\n")
add_library(comiso STATIC
  "${COMISO}/Solver/EigenLDLTSolver.cc"
  "${COMISO}/Solver/MISolver.cc"
  "${COMISO}/Solver/ConstrainedSolver.cc"
  "${COMISO}/Solver/IterativeSolverT.cc"
  "${COMISO}/Solver/GMM_Tools.cc")
target_include_directories(comiso PUBLIC "${GEN}/comiso")
target_compile_definitions(comiso PUBLIC INCLUDE_TEMPLATES)
target_link_libraries(comiso PUBLIC eigen gmm qw_common)
set_target_properties(comiso PROPERTIES CXX_STANDARD 14)

# --- vcglib ----------------------------------------------------------------

add_library(vcg STATIC "${LIBS}/vcglib/wrap/ply/plylib.cpp")
target_include_directories(vcg SYSTEM PUBLIC "${LIBS}/vcglib")
target_link_libraries(vcg PUBLIC eigen igl qw_common)

# --- quadretopology --------------------------------------------------------

set(WITH_GUROBI 0)
set(QR "${LIBS}/quadretopology")
configure_file("${QR}/quadretopology/includes/config/gurobi.hh.in"
               "${GEN}/quadretopology/includes/config/gurobi.hh")
add_library(quadretopology STATIC
  "${QR}/quadretopology/includes/qr_mapping.cpp"
  "${QR}/quadretopology/includes/qr_ilp_nogurobi.cpp"
  "${QR}/quadretopology/qr_flow.cpp"
  "${QR}/quadretopology/qr_eval_quantization.cpp"
  "${QR}/quadretopology/qr_singularity_pairs.cpp"
  "${QR}/quadretopology/quadretopology.cpp"
  "${QR}/patterns/patterns/generate_patch.cpp"
  "${QR}/patterns/patterns/determine_geometry.cpp"
  "${QR}/patterns/patterns/patchgen/adjust_parameter.cpp"
  "${QR}/patterns/patterns/patchgen/get_boundary_geometry.cpp"
  "${QR}/patterns/patterns/patchgen/get_constraint_matrix.cpp"
  "${QR}/patterns/patterns/patchgen/get_constraint_rhs.cpp"
  "${QR}/patterns/patterns/patchgen/get_default_parameter.cpp"
  "${QR}/patterns/patterns/patchgen/get_param_str.cpp"
  "${QR}/patterns/patterns/patchgen/get_variable.cpp"
  "${QR}/patterns/patterns/patchgen/get_variable_indicators.cpp"
  "${QR}/patterns/patterns/patchgen/switch_pattern.cpp")
target_include_directories(quadretopology PUBLIC
  "${QR}" "${GEN}" "${QR}/patterns" "${QR}/patterns/patterns")
target_link_libraries(quadretopology PUBLIC
  satsuma timekeeper eigen igl vcg lpsolve openmesh json)

# --- executables -----------------------------------------------------------

set(QFP "${QW_ROOT}/components/quad_from_patches")
add_library(qfp_io STATIC "${QFP}/load_save.cpp")
target_compile_definitions(qfp_io PUBLIC COMISO_FIELD)
target_include_directories(qfp_io PUBLIC "${QFP}")
target_link_libraries(qfp_io PUBLIC timekeeper quadretopology)

# Three adjustments to the preprocessing step, applied to copies of the
# upstream headers in the build tree (src/README.md has the details):
#
# 1. mesh_manager.h: upstream drops every feature edge flatter than 25
#    degrees after its first remeshing pass. That is right for detected
#    edges, but it also discards edges the user marked on purpose (seams,
#    material borders, loops on a smooth surface), and it ignores a
#    detection angle set below 25 degrees.
# 2. AutoRemesher.h: the edge length of the internal working mesh can be
#    scaled through the QUADWEAVE_DETAIL environment variable, and it has a
#    lower bound so flat or thin open surfaces cannot drive it to zero.
# 3. triangle_mesh_type.h: Volume() summed into an uninitialised variable,
#    so the working mesh resolution depended on whatever was in memory.
set(QW_FIELD "${QW_ROOT}/components/field_computation")

file(REMOVE_RECURSE "${GEN}/override")

# Replaces one anchor in a header. The first patch of a header starts from
# the upstream file, later ones build on the copy already patched.
function(qw_patch_header name anchor replacement)
  if(EXISTS "${GEN}/override/${name}")
    file(READ "${GEN}/override/${name}" content)
  else()
    file(READ "${QW_FIELD}/${name}" content)
  endif()
  string(FIND "${content}" "${anchor}" position)
  if(position EQUAL -1)
    message(FATAL_ERROR "${name} changed upstream; update its patch in CMakeLists.txt")
  endif()
  string(REPLACE "${anchor}" "${replacement}" content "${content}")
  file(WRITE "${GEN}/override/${name}" "${ARGN}${content}")
endfunction()

qw_patch_header(triangle_mesh_type.h "ScalarType Vol;" "ScalarType Vol=0;")

file(READ "${CMAKE_CURRENT_SOURCE_DIR}/src/feature_patch.inc" FEATURE_PATCH)
set(FEATURE_ANCHOR "RemPar.surfDistCheck = BPar.surf_dist_check;")
qw_patch_header(mesh_manager.h "${FEATURE_ANCHOR}" "${FEATURE_ANCHOR}\n${FEATURE_PATCH}")

file(READ "${CMAKE_CURRENT_SOURCE_DIR}/src/field_patch.inc" FIELD_PATCH)
set(FIELD_ANCHOR "MeshFieldSmoother<MeshType>::AutoSetupParam(mesh,FieldParam,BPar.SharpFactor);")
qw_patch_header(mesh_manager.h "${FIELD_ANCHOR}" "${FIELD_ANCHOR}\n${FIELD_PATCH}")

file(READ "${CMAKE_CURRENT_SOURCE_DIR}/src/detail_patch.inc" DETAIL_PATCH)
qw_patch_header(AutoRemesher.h
  "ScalarType edgeL = ExpectedEdgeL(m);"
  "ScalarType edgeL = quadweaveEdgeLength(m, ExpectedEdgeL(m));"
  "${DETAIL_PATCH}")

# Both entry points are lightly modified copies of the upstream ones; see
# src/README.md for the exact changes.
add_executable(quadwild "${CMAKE_CURRENT_SOURCE_DIR}/src/quadwild_main.cpp" "${QW_ROOT}/quadwild/trace.cpp")
target_compile_definitions(quadwild PRIVATE COMISO_FIELD)
target_include_directories(quadwild PRIVATE
  "${GEN}/override" "${QW_ROOT}/quadwild" "${QW_FIELD}" "${LIBS}/xfield_tracer")
target_link_libraries(quadwild PRIVATE quadretopology comiso qfp_io)

add_executable(quad_from_patches "${CMAKE_CURRENT_SOURCE_DIR}/src/quad_from_patches_main.cpp")
target_link_libraries(quad_from_patches PRIVATE qfp_io json)

foreach(exe quadwild quad_from_patches)
  if(MINGW OR (WIN32 AND NOT MSVC))
    target_link_options(${exe} PRIVATE -static)
  elseif(QW_STATIC)
    target_link_options(${exe} PRIVATE -static)
  elseif(UNIX AND NOT APPLE)
    target_link_options(${exe} PRIVATE -static-libstdc++ -static-libgcc)
  endif()
endforeach()
