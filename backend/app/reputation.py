"""Reputation points (PLAN.md Phase 2, decided 2026-12-31). Like Reddit karma / Stack Overflow rep."""

VOTE_POINTS = {
    ("answer", 1): 10,  # someone found your answer helpful
    ("question", 1): 5,  # someone found your question useful
    ("answer", -1): -2,
    ("question", -1): -2,
}
BEST_ANSWER_POINTS = 15


def vote_points(target_type: str, value: int) -> int:
    return VOTE_POINTS.get((target_type, value), 0)
