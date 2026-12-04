# =============================================================================
# HYDRA-UMC-SEMANTIC-PLANNER - src/hydra_umc_semantic_planner/target_visibility.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""A visibility check before a plan is released: the object the plan will grip or inspect must be among the CURRENT detections.

When the check is on, the planner asks the vision service for its detections (`GET <url>`, a JSON object with a `detections` list of
`{"label": text, "confidence": number, "age_ms": number}`) and releases nothing for an object that is not there: not seen at all,
seen with a confidence below the floor, seen only in a detection that is older than `max_age_ms`, or no answer / an answer that is
not a list of detections. The refusal names the object ("the target X is not visible") so the person can look at the cell, not at
the planner. A person's approval is still required: this is a second condition, never a replacement of the first.

The switch is `target_visibility.enabled` in the configuration file and is OFF by default: a planner without a vision service behaves
as it always did. Every value (address, timeout, age limit, confidence floor, label aliases) comes from the configuration file; the
bearer token is read from a file and never printed. The check never raises: any failure is a refusal.
"""
from __future__ import annotations

import json
import os
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, cast
from urllib.parse import urlparse

from hydra_umc_sdk.validation import ContractValidationError
from hydra_umc_sdk.visible_detections import validate_visible_detections

from .primitives import GRIP, INSPECT, Plan
from .recovery import CONFIG_ENV

MAX_RESPONSE_BYTES = 256 * 1024
MAX_ALIASES = 200
# The primitives whose `target` is an object that must be seen first (a RELEASE target is already in the gripper).
CHECKED_PRIMITIVES = (GRIP, INSPECT)
_KNOWN_KEYS = {"enabled", "url", "token_file", "timeout_s", "max_age_ms", "min_confidence", "labels"}


class TargetVisibilityConfigError(ValueError):
    """The `target_visibility` section of the configuration file, or a token file it names, cannot be used."""


@dataclass(frozen=True)
class TargetVisibilityPolicy:
    """Settings of the check. `enabled` is the switch: off (the default) the check does not exist and /release answers as before."""

    enabled: bool = False
    url: str = "http://127.0.0.1:8104/detections"
    token_file: str = ""
    timeout_s: float = 2.0
    max_age_ms: int = 1500
    min_confidence: float = 0.5
    # Object word of a goal -> label the vision service uses for it, for the objects that are named differently in the two places.
    labels: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.enabled, bool):
            raise TargetVisibilityConfigError("target_visibility.enabled must be true or false")
        if not isinstance(self.url, str) or urlparse(self.url).scheme not in ("http", "https") or not urlparse(self.url).hostname:
            raise TargetVisibilityConfigError("target_visibility.url must be an http(s) address")
        if not isinstance(self.token_file, str):
            raise TargetVisibilityConfigError("target_visibility.token_file must be text")
        timeout = self.timeout_s
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not 0 < timeout <= 30:
            raise TargetVisibilityConfigError("target_visibility.timeout_s must be a number above 0 and at most 30")
        age = self.max_age_ms
        if isinstance(age, bool) or not isinstance(age, int) or not 1 <= age <= 60_000:
            raise TargetVisibilityConfigError("target_visibility.max_age_ms must be a whole number from 1 to 60000")
        floor = self.min_confidence
        if isinstance(floor, bool) or not isinstance(floor, (int, float)) or not 0 <= floor <= 1:
            raise TargetVisibilityConfigError("target_visibility.min_confidence must be a number from 0 to 1")
        if not isinstance(self.labels, dict) or len(self.labels) > MAX_ALIASES:
            raise TargetVisibilityConfigError(f"target_visibility.labels must be an object with at most {MAX_ALIASES} entries")
        for word, label in self.labels.items():
            if not isinstance(word, str) or not word.strip() or not isinstance(label, str) or not label.strip():
                raise TargetVisibilityConfigError("target_visibility.labels maps object words to labels, both non-empty text")


def load_visibility_policy(path: str | os.PathLike[str] | None = None) -> TargetVisibilityPolicy:
    """The `target_visibility` policy of the file `path`, or of the file named by the planner's configuration variable, or the default (off)."""
    chosen = str(path) if path else os.environ.get(CONFIG_ENV, "")
    if not chosen:
        return TargetVisibilityPolicy()
    try:
        data = json.loads(Path(chosen).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise TargetVisibilityConfigError(f"cannot read the configuration file {chosen}: {error}") from error
    if not isinstance(data, dict):
        raise TargetVisibilityConfigError(f"{chosen} must hold a JSON object")
    section = data.get("target_visibility", {})
    if not isinstance(section, dict):
        raise TargetVisibilityConfigError("target_visibility must be a JSON object")
    unknown = sorted(set(section) - _KNOWN_KEYS)
    if unknown:
        raise TargetVisibilityConfigError(f"target_visibility has unknown keys: {', '.join(unknown)}")
    return TargetVisibilityPolicy(**section)


@dataclass(frozen=True)
class VisibilityResult:
    allowed: bool
    reason: str
    missing: tuple[str, ...] = ()


def plan_targets(plan: Plan) -> tuple[str, ...]:
    """The objects the plan needs to see before it starts, in order of first use and without repeats."""
    found: list[str] = []
    for step in plan.steps:
        if step.primitive in CHECKED_PRIMITIVES:
            target = step.params.get("target")
            if isinstance(target, str) and target and target not in found:
                found.append(target)
    return tuple(found)


def judge(detections: object, targets: tuple[str, ...], policy: TargetVisibilityPolicy) -> VisibilityResult:
    """Pure decision: every target must be in `detections` with enough confidence and a recent enough age. Anything unreadable is a refusal."""
    if not isinstance(detections, list):
        return VisibilityResult(False, "the vision service did not answer with a list of detections", targets)
    seen: set[str] = set()
    for item in detections:
        if not isinstance(item, dict):
            continue
        label, confidence, age = item.get("label"), item.get("confidence"), item.get("age_ms")
        if not isinstance(label, str) or isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
            continue
        if isinstance(age, bool) or not isinstance(age, (int, float)) or not 0 <= age <= policy.max_age_ms:
            continue  # a detection of unknown or old age says nothing about the cell now
        if confidence >= policy.min_confidence:
            seen.add(label.casefold())
    missing = tuple(t for t in targets if policy.labels.get(t, t).casefold() not in seen)
    if missing:
        return VisibilityResult(False, f"the target {', '.join(missing)} is not visible", missing)
    return VisibilityResult(True, "", ())


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:  # noqa: ARG002
        return None


def _http_fetch(url: str, token: str, timeout_s: float) -> object:
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.build_opener(_NoRedirect).open(request, timeout=timeout_s) as response:  # noqa: S310 - scheme checked by the policy
        raw = response.read(MAX_RESPONSE_BYTES + 1)
    if len(raw) > MAX_RESPONSE_BYTES:
        raise ValueError("the answer is too large")
    return json.loads(raw)


class TargetVisibility:
    """Asks the vision service for the current detections. `check()` never raises: any failure is a refusal."""

    def __init__(self, policy: TargetVisibilityPolicy, *, token: str = "", fetch: Callable[[str, str, float], object] | None = None) -> None:
        self.policy = policy
        self._token = token
        self._fetch = fetch or _http_fetch

    @classmethod
    def from_policy(cls, policy: TargetVisibilityPolicy) -> "TargetVisibility | None":
        """The check of a policy, or None while the switch is off. A token file that cannot be read is an error at start."""
        if not policy.enabled:
            return None
        token = ""
        if policy.token_file:
            try:
                token = Path(policy.token_file).read_text(encoding="utf-8-sig").splitlines()[0].strip()
            except (OSError, UnicodeDecodeError, IndexError) as error:
                raise TargetVisibilityConfigError("cannot read the vision token file") from error
        return cls(policy, token=token)

    def check(self, plan: Plan) -> VisibilityResult:
        targets = plan_targets(plan)
        if not targets:
            return VisibilityResult(True, "", ())
        try:
            body = self._fetch(self.policy.url, self._token, self.policy.timeout_s)
            try:
                validate_visible_detections(cast("dict[str, Any]", body))  # the closed VisibleDetections contract of the SDK: any other answer is no knowledge
            except ContractValidationError:
                return VisibilityResult(False, "the vision service did not answer with a list of detections", targets)
            return judge(cast("dict[str, Any]", body)["detections"], targets, self.policy)
        except Exception as error:  # noqa: BLE001 - fail closed: whatever went wrong is a refusal
            return VisibilityResult(False, f"the vision check failed ({type(error).__name__})", targets)
