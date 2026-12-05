"""Application state machine."""

from __future__ import annotations

from .enums import ApplicationState as S
from .errors import StateError

ALLOWED: dict[str, frozenset[str]] = {
    S.DISCOVERED.value: frozenset({S.SHORTLISTED.value, S.WITHDRAWN.value}),
    S.SHORTLISTED.value: frozenset({S.TAILORING.value, S.APPLIED.value, S.WITHDRAWN.value}),
    S.TAILORING.value: frozenset({S.SHORTLISTED.value, S.APPROVED.value, S.WITHDRAWN.value}),
    S.APPROVED.value: frozenset({S.APPLIED.value, S.WITHDRAWN.value}),
    S.APPLIED.value: frozenset({S.SCREENING.value, S.INTERVIEW.value, S.REJECTED.value, S.WITHDRAWN.value}),
    S.SCREENING.value: frozenset({S.INTERVIEW.value, S.REJECTED.value, S.WITHDRAWN.value}),
    S.INTERVIEW.value: frozenset({S.OFFER.value, S.REJECTED.value, S.WITHDRAWN.value}),
    S.OFFER.value: frozenset({S.WITHDRAWN.value}),
    S.REJECTED.value: frozenset(),
    S.WITHDRAWN.value: frozenset(),
}

TERMINAL = frozenset({S.REJECTED.value, S.WITHDRAWN.value})


def allowed_from(state: str) -> list[str]:
    return sorted(ALLOWED.get(state, frozenset()))


def can_transition(current: str, target: str) -> bool:
    return target in ALLOWED.get(current, frozenset())


def require_transition(current: str, target: str) -> None:
    if not can_transition(current, target):
        raise StateError(
            f"Cannot move an application from {current} to {target}.",
            **{"from": current, "to": target, "allowed": allowed_from(current)},
        )
