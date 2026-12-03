// -- QuadWeave: see src/README.md --
#ifndef QUADWEAVE_EDGE_LENGTH
#define QUADWEAVE_EDGE_LENGTH
#include <cmath>
#include <cstdlib>

static inline double quadweaveDetailFactor()
{
    const char *value = std::getenv("QUADWEAVE_DETAIL");
    const double factor = value ? std::atof(value) : 1.0;
    return (factor >= 0.2 && factor <= 4.0) ? factor : 1.0;
}

// Upstream derives the working edge length from how sphere-like the shape
// is, using its enclosed volume. Flat or thin open surfaces enclose next to
// none, which sends the estimate to zero. Keep it above the length that
// gives roughly 20000 working triangles (this also catches NaN).
template <class MeshType>
static inline typename MeshType::ScalarType quadweaveEdgeLength(
        const MeshType &mesh, typename MeshType::ScalarType expected)
{
    typedef typename MeshType::ScalarType ScalarType;
    const ScalarType shortest = (ScalarType)std::sqrt(mesh.Area() * 2.309 / 20000.0);
    if (!(expected > shortest))
        expected = shortest;
    return expected * (ScalarType)quadweaveDetailFactor();
}
#endif

