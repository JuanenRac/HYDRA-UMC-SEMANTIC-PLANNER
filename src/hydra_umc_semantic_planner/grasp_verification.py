# =============================================================================
# HYDRA-UMC-SEMANTIC-PLANNER - src/hydra_umc_semantic_planner/grasp_verification.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""Did the grip work? A verdict that never assumes success.

After a GRIP the orchestrator sends what it measured (`POST /grasp/verify`) and gets one of three verdicts and one action:

- `verified`: the sensors that the configuration asks for were read, were fresh and were inside their windows. Action `continue`.
- `failed`: a sensor read inside the wrong window (no vacuum, a gripper closed on nothing, no current) or the camera says the object
  is not in the gripper. Action `stop`.
- `unverified`: the evidence cannot support a verdict (no sensor asked for or none readable, a reading that is old or not a finite
  number, a camera alone when the configuration does not let it decide). This is NOT a pass: the action is the one of `on_unverified`
  (`stop`, or `ask_confirmation` so a person looks), and it is never `continue`.

The order is the one of trust: the sensors first (vacuum, width of the gripper, current of the gripper), the camera afterwards. A camera
that contradicts sensors that passed makes the verdict `failed`: when two witnesses disagree the careful answer wins. A camera alone
decides only when `allow_vision_only` is true, and then only as far as `verified` needs a fresh detection of the object in the gripper.

The switch is `grasp_verification.enabled` and is OFF by default: with it off the route does not exist (404). Every window, age limit and
the action for an unverified grip comes from the configuration file. The function never raises: unreadable evidence is `unverified`.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .recovery import CONFIG_ENV
from hydra_umc_semantic_planner.finite import is_finite

VERIFIED = "verified"
FAILED = "failed"
UNVERIFIED = "unverified"
CONTINUE = "continue"
STOP = "stop"
ASK = "ask_confirmation"
UNVERIFIED_ACTIONS = (STOP, ASK)
# The sensors a window can be asked for: the key of the reading, and the unit of the window in the configuration.
SENSORS = ("vacuum_kpa", "gripper_width_mm", "gripper_current_a")
_KNOWN_KEYS = {"enabled", "max_age_ms", "on_unverified", "allow_vision_only", "vacuum_kpa", "gripper_width_mm", "gripper_current_a"}


class GraspVerificationConfigError(ValueError):
    """The `grasp_verification` section of the configuration file cannot be used."""


def _window(name: str, value: object) -> tuple[float, float] | None:
    if value is None:
        return None
    if (not isinstance(value, (list, tuple)) or len(value) != 2 or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not is_finite(v) for v in value)
            or value[0] > value[1]):
        raise GraspVerificationConfigError(f"grasp_verification.{name} must be null or [lowest, highest] with finite numbers, lowest first")
    return float(value[0]), float(value[1])


@dataclass(frozen=True)
class GraspVerificationPolicy:
    """Settings of the verification. `enabled` is the switch. A window left at `null` is a sensor that is not asked for."""

    enabled: bool = False
    max_age_ms: int = 500
    on_unverified: str = STOP
    allow_vision_only: bool = False
    vacuum_kpa: tuple[float, float] | None = None
    gripper_width_mm: tuple[float, float] | None = None
    gripper_current_a: tuple[float, float] | None = None

    def __post_init__(self) -> None:
        for name in ("enabled", "allow_vision_only"):
            if not isinstance(getattr(self, name), bool):
                raise GraspVerificationConfigError(f"grasp_verification.{name} must be true or false")
        age = self.max_age_ms
        if isinstance(age, bool) or not isinstance(age, int) or not 1 <= age <= 60_000:
            raise GraspVerificationConfigError("grasp_verification.max_age_ms must be a whole number from 1 to 60000")
        if self.on_unverified not in UNVERIFIED_ACTIONS:
            raise GraspVerificationConfigError(f"grasp_verification.on_unverified must be one of {', '.join(UNVERIFIED_ACTIONS)}")
        for name in SENSORS:
            object.__setattr__(self, name, _window(name, getattr(self, name)))


def load_grasp_policy(path: str | os.PathLike[str] | None = None) -> GraspVerificationPolicy:
    """The `grasp_verification` policy of the file `path`, or of the file named by the planner's configuration variable, or the default (off)."""
    chosen = str(path) if path else os.environ.get(CONFIG_ENV, "")
    if not chosen:
        return GraspVerificationPolicy()
    try:
        data = json.loads(Path(chosen).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise GraspVerificationConfigError(f"cannot read the configuration file {chosen}: {error}") from error
    if not isinstance(data, dict):
        raise GraspVerificationConfigError(f"{chosen} must hold a JSON object")
    section = data.get("grasp_verification", {})
    if not isinstance(section, dict):
        raise GraspVerificationConfigError("grasp_verification must be a JSON object")
    unknown = sorted(set(section) - _KNOWN_KEYS)
    if unknown:
        raise GraspVerificationConfigError(f"grasp_verification has unknown keys: {', '.join(unknown)}")
    return GraspVerificationPolicy(**section)


@dataclass(frozen=True)
class GraspVerdict:
    verdict: str
    action: str
    # Stable machine codes, not sentences, so every front end can say them in its own language.
    reasons: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        return {"verdict": self.verdict, "action": self.action, "reasons": list(self.reasons)}


def _fresh_number(block: object, key: str, max_age_ms: int) -> tuple[float | None, str]:
    """(value, "") for a finite reading no older than the limit, or (None, reason code)."""
    if not isinstance(block, dict) or key not in block:
        return None, f"{key}_missing"
    value, age = block[key], block.get("age_ms")
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not is_finite(value):
        return None, f"{key}_not_a_number"
    if isinstance(age, bool) or not isinstance(age, (int, float)) or not is_finite(age) or not 0 <= age <= max_age_ms:
        return None, f"{key}_stale"
    return float(value), ""


def verify_grasp(evidence: object, policy: GraspVerificationPolicy) -> GraspVerdict:
    """The verdict for the evidence `{"sensors": {key: number, "age_ms": number}, "vision": {"object_in_gripper": bool, "age_ms": number}}`."""
    try:
        return _verify(evidence, policy)
    except Exception:  # noqa: BLE001 - fail closed: whatever went wrong is not a pass
        return GraspVerdict(UNVERIFIED, policy.on_unverified, ("evidence_unreadable",))


def _verify(evidence: object, policy: GraspVerificationPolicy) -> GraspVerdict:
    if not isinstance(evidence, dict):
        return GraspVerdict(UNVERIFIED, policy.on_unverified, ("evidence_not_an_object",))
    sensors = evidence.get("sensors")
    asked = [(name, getattr(policy, name)) for name in SENSORS if getattr(policy, name) is not None]
    failed: list[str] = []
    unreadable: list[str] = []
    for name, window in asked:
        value, why = _fresh_number(sensors, name, policy.max_age_ms)
        if value is None:
            unreadable.append(why)
        elif not window[0] <= value <= window[1]:  # type: ignore[index]
            failed.append(f"{name}_outside_window")
    vision = evidence.get("vision")
    seen = _vision(vision, policy.max_age_ms)
    if seen is False:
        failed.append("vision_object_not_in_gripper")
    if failed:
        return GraspVerdict(FAILED, STOP, tuple(failed))
    if asked and not unreadable:
        return GraspVerdict(VERIFIED, CONTINUE, ())
    if not asked and seen is True and policy.allow_vision_only:
        return GraspVerdict(VERIFIED, CONTINUE, ())
    reasons = list(unreadable) or ["no_sensor_asked_for"]
    if seen is None and vision is not None:
        reasons.append("vision_unreadable")
    elif seen is True and not policy.allow_vision_only:
        reasons.append("vision_alone_does_not_decide")
    return GraspVerdict(UNVERIFIED, policy.on_unverified, tuple(reasons))


def _vision(block: object, max_age_ms: int) -> bool | None:
    """True or False for a fresh answer of the camera, None when there is none or it cannot be read."""
    if not isinstance(block, dict):
        return None
    seen, age = block.get("object_in_gripper"), block.get("age_ms")
    if not isinstance(seen, bool):
        return None
    if isinstance(age, bool) or not isinstance(age, (int, float)) or not is_finite(age) or not 0 <= age <= max_age_ms:
        return None
    return seen
