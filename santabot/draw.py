"""The Secret Santa draw: who gives a present to whom (pure functions, no I/O)."""
from __future__ import annotations

import random
from collections.abc import Iterable, Sequence


def build_forbidden(exclusions: Iterable[Sequence[int]]) -> set[tuple[int, int]]:
    """Exclusion pairs work both ways: A must not give to B and B must not give to A."""
    forbidden: set[tuple[int, int]] = set()
    for pair in exclusions:
        if len(pair) != 2:
            continue
        a, b = pair
        forbidden.add((a, b))
        forbidden.add((b, a))
    return forbidden


def make_assignment(
    participants: Sequence[int],
    exclusions: Iterable[Sequence[int]] = (),
    rng: random.Random | None = None,
    cycle_attempts: int = 500,
) -> dict[int, int] | None:
    """Return ``{giver: recipient}`` or ``None`` if no valid assignment exists.

    Nobody gives to themselves and excluded pairs never give to each other.
    First we try to build one big random cycle (A -> B -> C -> ... -> A): it makes it
    impossible to guess anything from a small closed loop and keeps the chain intact
    when someone leaves. If exclusions make a cycle hard to find, we fall back to a
    randomised perfect matching, which always finds a solution when one exists.
    """
    rng = rng or random.SystemRandom()
    ids = list(dict.fromkeys(participants))
    n = len(ids)
    if n < 2:
        return None
    forbidden = build_forbidden(exclusions)

    order = ids[:]
    for _ in range(cycle_attempts):
        rng.shuffle(order)
        if all((order[i], order[(i + 1) % n]) not in forbidden for i in range(n)):
            return {order[i]: order[(i + 1) % n] for i in range(n)}

    return _random_matching(ids, forbidden, rng)


def _random_matching(
    ids: list[int], forbidden: set[tuple[int, int]], rng: random.Random
) -> dict[int, int] | None:
    """Kuhn's augmenting-path bipartite matching with randomised order."""
    candidates = {g: [r for r in ids if r != g and (g, r) not in forbidden] for g in ids}
    for options in candidates.values():
        rng.shuffle(options)
    givers = ids[:]
    rng.shuffle(givers)

    giver_of: dict[int, int] = {}  # recipient -> giver

    def augment(giver: int, seen: set[int]) -> bool:
        for recipient in candidates[giver]:
            if recipient in seen:
                continue
            seen.add(recipient)
            if recipient not in giver_of or augment(giver_of[recipient], seen):
                giver_of[recipient] = giver
                return True
        return False

    for giver in givers:
        if not augment(giver, set()):
            return None
    return {giver: recipient for recipient, giver in giver_of.items()}


def is_valid_assignment(
    mapping: dict[int, int], participants: Sequence[int], exclusions: Iterable[Sequence[int]] = ()
) -> bool:
    forbidden = build_forbidden(exclusions)
    people = set(participants)
    return (
        set(mapping) == people
        and set(mapping.values()) == people
        and all(giver != recipient for giver, recipient in mapping.items())
        and all((giver, recipient) not in forbidden for giver, recipient in mapping.items())
    )
