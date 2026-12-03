"""Cleaning up edges that were detected by angle.

On a clean hard-surface model, sharp edges form closed loops and meet at
corners. On a soft or sculpted shape the same test only catches pieces of
each rounded edge, and edge loops forced along those pieces give a far
worse layout than following the surface's own curvature.
"""

from collections import defaultdict

FRAGMENT_LENGTH = 0.05
UNRELIABLE_SHARE = 0.2


def _open_chains(edges, alive, anchors):
    """Chains of edges walked from each dangling end to the next junction or end.

    An end on an anchor vertex is not dangling: it stops at the border of
    the mesh, which is a feature line itself.
    """
    by_vert = defaultdict(list)
    for index in alive:
        a, b = edges[index]
        by_vert[a].append(index)
        by_vert[b].append(index)
    seen = set()
    chains = []
    for vert, linked in by_vert.items():
        if len(linked) != 1 or linked[0] in seen or vert in anchors:
            continue
        chain = []
        current = vert
        edge = linked[0]
        while True:
            chain.append(edge)
            seen.add(edge)
            a, b = edges[edge]
            current = b if current == a else a
            onward = [other for other in by_vert[current] if other != edge]
            if len(onward) != 1 or onward[0] in seen:
                break
            edge = onward[0]
        chains.append(chain)
    return chains


def clean(edges, lengths, size, anchors=frozenset()):
    """Filter detected edges.

    ``edges`` is a list of (vertex, vertex) pairs, ``lengths`` their lengths,
    ``size`` the diagonal of the object and ``anchors`` the vertices on the
    border of the mesh. Short loose ends are dropped
    first. Returns ``(kept, reliable)``: the indices that survive, and False
    when too much of what is left still dangles, in which case ``kept`` is
    empty.
    """
    alive = set(range(len(edges)))
    shortest = size * FRAGMENT_LENGTH
    while True:
        chains = _open_chains(edges, alive, anchors)
        short = [chain for chain in chains if sum(lengths[index] for index in chain) < shortest]
        if not short:
            break
        for chain in short:
            alive.difference_update(chain)
    total = sum(lengths[index] for index in alive)
    dangling = sum(lengths[index] for chain in chains for index in chain)
    if total > 0.0 and dangling > total * UNRELIABLE_SHARE:
        return [], False
    return sorted(alive), True
