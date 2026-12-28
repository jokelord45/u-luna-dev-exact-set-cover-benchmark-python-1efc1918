"""Exact set cover by memoised recursion on the uncovered set.

Think of it as dancing links without the links: the state is the set of
elements still uncovered, written as a bitmask.  ``fewest(uncovered)``
returns the exact minimum number of further subsets needed.  It picks
the uncovered element that the fewest subsets can cover (the minimum
column, as in Algorithm X), tries each of those subsets in turn, and
recurses on what remains.  Results are memoised by uncovered mask, so
different orders of picking the same subsets share one computation.

Two bounds keep the recursion small.  A packing bound (elements no two
of which occur together in a subset each need their own subset) and a
size bound (uncovered elements over the largest subset) give a lower
bound for every state; the moment a branch achieves that bound the
state is settled without trying the remaining branches, and branches
are tried largest-first so that happens early.  Before recursing,
elements occurring in a single subset force that subset into every
cover, and dominated subsets are discarded.  A greedy cover caps the
search alpha-beta style: ``fewest`` only has to distinguish values
below the cap from values at or above it, and states that fail to beat
the cap remember their proven lower bound.

The grader hands over one ``.in`` file in ``MAKEFUN_INPUT_DIR``
(default ``/input``); answers go to the same-named ``.out`` file in
``MAKEFUN_OUTPUT_DIR`` (default ``/output``), mode 0644.
"""

import os
import sys

sys.setrecursionlimit(10000)


def minimum_cover(universe, subsets):
    """Exact minimum number of subsets covering 0..universe-1, or -1."""
    everything = (1 << universe) - 1
    subsets = [s for s in set(subsets) if s]
    reachable = 0
    for s in subsets:
        reachable |= s
    if reachable != everything:
        return -1
    if not everything:
        return 0

    forced = 0
    uncovered = everything
    # Essential subsets first: while some uncovered element occurs in
    # exactly one subset, that subset belongs to every cover.
    while True:
        occurrences = [0] * universe
        holder = [0] * universe
        for s in subsets:
            rest = s & uncovered
            while rest:
                bit = rest & -rest
                e = bit.bit_length() - 1
                occurrences[e] += 1
                holder[e] = s
                rest ^= bit
        take = 0
        rest = uncovered
        while rest:
            bit = rest & -rest
            e = bit.bit_length() - 1
            if occurrences[e] == 1:
                take = holder[e]
                break
            rest ^= bit
        if not take:
            break
        forced += 1
        uncovered &= ~take
        subsets.remove(take)
        if not uncovered:
            return forced

    # Restrict to what is still uncovered, drop empties/duplicates and
    # any subset contained in another.
    subsets = [s & uncovered for s in subsets]
    subsets = sorted({s for s in subsets if s},
                     key=int.bit_count, reverse=True)
    maximal = []
    for s in subsets:
        if not any(s | big == big for big in maximal):
            maximal.append(s)
    subsets = maximal
    if subsets[0] == uncovered:
        return forced + 1

    # Column view: for each element, the subsets containing it; and the
    # neighbourhood of an element (everything sharing a subset with it),
    # which the packing bound walks.
    columns = [[] for _ in range(universe)]
    neighbourhood = [0] * universe
    for s in subsets:
        rest = s
        while rest:
            bit = rest & -rest
            e = bit.bit_length() - 1
            columns[e].append(s)
            neighbourhood[e] |= s
            rest ^= bit
    widest = subsets[0].bit_count()

    def lower_bound(state):
        bound = -(-state.bit_count() // widest)
        packed = 0
        rest = state
        while rest:
            bit = rest & -rest
            packed += 1
            rest &= ~neighbourhood[bit.bit_length() - 1]
        return max(bound, packed)

    # A plain greedy cover caps the search: we only ever need values
    # strictly below this cap, so branches that cannot beat it prune.
    cap_state = uncovered
    cap = 0
    while cap_state:
        pick = max(subsets, key=lambda s: (s & cap_state).bit_count())
        cap_state &= ~pick
        cap += 1

    memo = {0: 0}       # state -> exact minimum
    proven = {}         # state -> proven lower bound (not exact)

    def fewest(state, alpha):
        """Exact minimum if it is below `alpha`, else a lower bound
        that is at least `alpha` (fail-soft alpha-beta style)."""
        known = memo.get(state)
        if known is not None:
            return known
        floor = lower_bound(state)
        if floor >= alpha:
            return floor
        if proven.get(state, 0) >= alpha:
            return proven[state]
        # Minimum column: the uncovered element with fewest subsets.
        column = None
        rest = state
        while rest:
            bit = rest & -rest
            options = columns[bit.bit_length() - 1]
            if column is None or len(options) < len(column):
                column = options
                if len(options) <= 2:
                    break
            rest ^= bit
        # Largest fresh coverage first, skipping a subset whose fresh
        # part another option already covers, and any option covering
        # so little that even the widest subsets could not finish the
        # rest inside the alpha budget.
        need = state.bit_count()
        least_gain = need - (alpha - 2) * widest
        options = sorted((s & state for s in column),
                         key=int.bit_count, reverse=True)
        fresh_options = []
        for fresh in options:
            if fresh.bit_count() < least_gain:
                break
            if not any(fresh | other == other for other in fresh_options):
                fresh_options.append(fresh)
        best = alpha
        for fresh in fresh_options:
            value = 1 + fewest(state & ~fresh, best - 1)
            if value < best:
                best = value
                if best == floor:
                    break
        if best < alpha:
            memo[state] = best
        elif best > proven.get(state, 0):
            proven[state] = best
        return best

    return forced + fewest(uncovered, cap + 1)


def run():
    source = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    target = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(target, exist_ok=True)
    for filename in os.listdir(source):
        if not filename.endswith(".in"):
            continue
        with open(os.path.join(source, filename), "rb") as handle:
            numbers = list(map(int, handle.read().split()))
        lines = []
        cursor = 1
        for _ in range(numbers[0] if numbers else 0):
            universe, count = numbers[cursor], numbers[cursor + 1]
            cursor += 2
            subsets = []
            for _ in range(count):
                size = numbers[cursor]
                cursor += 1
                mask = 0
                for element in numbers[cursor:cursor + size]:
                    mask |= 1 << element
                cursor += size
                subsets.append(mask)
            lines.append(str(minimum_cover(universe, subsets)))
        destination = os.path.join(target, filename[:-3] + ".out")
        descriptor = os.open(destination,
                             os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
        try:
            os.write(descriptor, ("\n".join(lines) + "\n").encode())
            os.fchmod(descriptor, 0o644)
        finally:
            os.close(descriptor)


if __name__ == "__main__":
    run()
