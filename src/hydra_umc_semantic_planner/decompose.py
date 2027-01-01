# =============================================================================
# HYDRA-UMC-SEMANTIC-PLANNER - src/hydra_umc_semantic_planner/decompose.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0 - see LICENSE
# =============================================================================
"""Real, rule-based task decomposition over a small known goal vocabulary.

Honestly template-based, not a local LLM - the same reasoning as the
sibling HYDRA-UMC-VOICE-UI's real rule-based intent parser and
HYDRA-UMC-DOCS-QA's real TF-IDF index instead of an embedding model: a
real, testable kernel today that a future LLM-based planner can replace
behind the same `decompose_goal()` contract.
"""
from __future__ import annotations

import re
from typing import TYPE_CHECKING

from .primitives import GRIP, INSPECT, MOVE_TO, RELEASE, Plan, Step

if TYPE_CHECKING:
    from .symbolic import SymbolicPolicy

# Longest goal this planner will look at. A goal is a short sentence; anything
# longer is refused (an honest miss) instead of being scanned.
MAX_GOAL_CHARS = 512

# A goal that forbids, cancels or conditions the action is never turned into a plan for that action. The grammar below
# already refuses any word it does not know; these words are refused even where it expects the name of an object.
_NEGATIONS = re.compile(
    r"\b(?:not|never|don['’]?t|cannot|can['’]?t|no|without|avoid|cancel|stop|"
    r"nunca|jam[aá]s|sin|evita|cancela|para)\b",
    re.IGNORECASE,
)

_ARTICLE = r"(?:(?:the|a|an|this|that|my|our|el|la|los|las|un|una)\s+)?"
# Words that can never name an object or a place: pronouns, adverbs, connectors and the words of a condition.
_NOT_AN_OBJECT = frozenset({
    "it", "them", "this", "that", "these", "those", "anything", "something", "everything", "nothing", "none", "nobody",
    "the", "a", "an", "my", "our", "el", "la", "los", "las", "un", "una",
    "now", "then", "later", "carefully", "slowly", "quickly", "please", "again", "first",
    "and", "or", "but", "to", "in", "on", "into", "onto", "at", "up", "down", "out", "with",
    "of", "for", "from", "by", "there", "here", "next", "also", "too",
    "if", "unless", "when", "while", "until", "after", "before", "only", "except",
})
_NAME = r"[a-z0-9_-]+"
_ADVERBS = r"(?:now|carefully|slowly|quickly|please|again|first)"
_LEAD = rf"(?:{_ADVERBS}(?:\s*,)?\s+)*"
_TAIL = rf"(?:(?:\s*,)?\s+{_ADVERBS})*\s*[.!]?"
_OBJECT = rf"{_ARTICLE}(?P<target>{_NAME})"

# The whole goal has to be one of these sentences: a word that is left over is a word that was not understood, and a
# plan made without it could do something else than what was asked.
_GRAMMAR: tuple[tuple[re.Pattern[str], str], ...] = tuple(
    (re.compile(rf"\s*{_LEAD}{sentence}{_TAIL}\s*", re.IGNORECASE), template)
    for sentence, template in (
        (rf"assemble\s+{_OBJECT}", "assemble"),
        (rf"inspect\s+{_OBJECT}", "inspect"),
        (
            rf"pick\s+(?:up\s+)?{_OBJECT}(?:\s*,)?\s+(?:and\s+then|and|then)\s+place"
            rf"(?:\s+(?:it|them))?(?:\s+(?:on|in|into|onto|at|to)\s+{_ARTICLE}(?P<destination>{_NAME}))?",
            "pick_and_place",
        ),
    )
)


def _understand(goal: str) -> tuple[str, str, str | None] | None:
    """(template, target, destination) when every word of the goal is understood, else None."""
    for pattern, template in _GRAMMAR:
        match = pattern.fullmatch(goal)
        if match is None:
            continue
        target = match["target"]
        destination = match.groupdict().get("destination")
        if any(name.lower() in _NOT_AN_OBJECT for name in (target, destination) if name is not None):
            return None
        return template, target, destination
    return None


def _build_plan(template: str, target: str, destination: str | None = None) -> tuple[Step, ...]:
    if template == "assemble":
        return (
            Step(MOVE_TO, {"location": "pickup"}),  # type: ignore[arg-type]
            Step(GRIP, {"target": target}),  # type: ignore[arg-type]
            Step(MOVE_TO, {"location": "assembly_point"}),  # type: ignore[arg-type]
            Step(RELEASE, {"target": target}),  # type: ignore[arg-type]
        )
    if template == "pick_and_place":
        return (
            Step(MOVE_TO, {"location": "pickup"}),  # type: ignore[arg-type]
            Step(GRIP, {"target": target}),  # type: ignore[arg-type]
            Step(MOVE_TO, {"location": destination or "destination"}),  # type: ignore[arg-type]
            Step(RELEASE, {"target": target}),  # type: ignore[arg-type]
        )
    if template == "inspect":
        return (
            Step(MOVE_TO, {"location": target}),  # type: ignore[arg-type]
            Step(INSPECT, {"target": target}),  # type: ignore[arg-type]
        )
    raise ValueError(f"unknown template: {template}")


def decompose_goal(goal: str, symbolic: "SymbolicPolicy | None" = None) -> Plan | None:
    """Real rule-based decomposition of `goal` into a sequence of Steps.

    Returns `None` for a real, honest miss - a goal outside this v0's
    known vocabulary is never silently forced into the wrong template.
    That includes a goal that is negated, cancelled or conditioned, one with any
    word that is not understood (a second object, an origin, an adjective), one
    without a real object, and one longer than `MAX_GOAL_CHARS`.

    With an enabled `symbolic` policy the goal that the rules understood becomes a symbolic problem and the steps come from a verified
    search (see `symbolic.py`); when that search finds nothing the answer is a miss, never the template. Without it, nothing changes.
    """
    if len(goal) > MAX_GOAL_CHARS or _NEGATIONS.search(goal):
        return None
    understood = _understand(goal)
    if understood is None:
        return None
    template, target, destination = understood
    if symbolic is not None and symbolic.enabled:
        from .symbolic import plan_symbolically

        return plan_symbolically(goal, template, target, destination, symbolic)
    return Plan(goal=goal, steps=_build_plan(template, target, destination))
