# =============================================================================
# HYDRA-UMC-SEMANTIC-PLANNER - src/hydra_umc_semantic_planner/recovery.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0 - see LICENSE
# =============================================================================
"""Real, rule-based semantic error recovery over structured failure codes.

The error codes and their default actions (INVALID_STATE, OUT_OF_RANGE, ESTOP_ACTIVE,
TOOL_INCOMPATIBLE, TIMEOUT, UNSUPPORTED, GRIP_LOST_SEAL) are the MCU adapter error
vocabulary, IMPORTED from the SDK (`hydra_umc_sdk.mcu_errors`) when this module loads: the planner keeps
only the wording of the reason for each code. This module's job is the "reasons about the cause
and decides whether to increase pressure, try again, or swap tools" the
README's own Key Features describe, expressed as a real, explicit lookup
table rather than a local LLM (which isn't wired to anything yet).
"""
from __future__ import annotations

import json
import os
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from hydra_umc_sdk.mcu_errors import (
    ABORT,
    ESCALATE_TO_OPERATOR,
    INCREASE_PRESSURE,  # noqa: F401 - re-exported for the callers and tests of this module
    MCU_ERROR_CODES,
    RETRY,
    SWAP_TOOL,
    default_mcu_error_action,
)

# The codes are the ones of the SDK vocabulary; the names exist so the rest of the planner can refer to them.
INVALID_STATE = "INVALID_STATE"
OUT_OF_RANGE = "OUT_OF_RANGE"
ESTOP_ACTIVE = "ESTOP_ACTIVE"
TOOL_INCOMPATIBLE = "TOOL_INCOMPATIBLE"
TIMEOUT = "TIMEOUT"
UNSUPPORTED = "UNSUPPORTED"
GRIP_LOST_SEAL = "GRIP_LOST_SEAL"


@dataclass(frozen=True)
class FailureContext:
    component: str
    error_code: str
    detail: str = ""
    # 1 the first time this component reports the failure, 2 the second, and
    # so on. The rules keep no memory of their own; the service also counts
    # (`AttemptCounter`) and takes the larger of the two.
    attempt: int = 1
    # the caller's word that running the step that timed out a second time does no harm. A motion is not: it may have
    # run already, so without this a TIMEOUT is never retried
    repeatable: bool = False


@dataclass(frozen=True)
class RecoveryStrategy:
    action: str
    reason: str


# What an out-of-range request does. New installations abort: a motion beyond
# the real limits of the tool must not be retried with another tool by itself.
# "SWAP_TOOL" is the earlier behaviour, kept for installations that rely on it.
OUT_OF_RANGE_ACTIONS = (ABORT, SWAP_TOOL)
CONFIG_ENV = "HYDRA_UMC_SEMANTIC_PLANNER_CONFIG"


class PolicyError(ValueError):
    """The recovery policy file cannot be used."""


@dataclass(frozen=True)
class RecoveryPolicy:
    """Recovery settings; they come from the configuration file, never from the code."""

    out_of_range_action: str = ABORT
    # how long the service remembers that a component reported a failure, to count the attempts itself; 0 takes only the caller's count
    attempt_window_s: float = 600.0

    def __post_init__(self) -> None:
        if isinstance(self.attempt_window_s, bool) or not isinstance(self.attempt_window_s, (int, float)) or not 0 <= self.attempt_window_s <= 86_400:
            raise PolicyError("attempt_window_s must be a number of seconds from 0 to 86400")
        if self.out_of_range_action not in OUT_OF_RANGE_ACTIONS:
            raise PolicyError(
                f"out_of_range_action must be one of {', '.join(OUT_OF_RANGE_ACTIONS)}, got {self.out_of_range_action!r}"
            )


def load_policy(path: str | os.PathLike[str] | None = None) -> RecoveryPolicy:
    """The policy of the file `path`, or of the file named by HYDRA_UMC_SEMANTIC_PLANNER_CONFIG, or the safe default."""
    chosen = str(path) if path else os.environ.get(CONFIG_ENV, "")
    if not chosen:
        return RecoveryPolicy()
    try:
        data = json.loads(Path(chosen).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise PolicyError(f"cannot read the configuration file {chosen}: {error}") from error
    if not isinstance(data, dict):
        raise PolicyError(f"{chosen} must hold a JSON object")
    recovery = data.get("recovery", {})
    if not isinstance(recovery, dict):
        raise PolicyError("recovery must be a JSON object")
    action = recovery.get("out_of_range_action", ABORT)
    if not isinstance(action, str):
        raise PolicyError("out_of_range_action must be text")
    return RecoveryPolicy(out_of_range_action=action.strip().upper(), attempt_window_s=recovery.get("attempt_window_s", 600.0))


class AttemptCounter:
    """How many times each component reported each failure lately, counted by the service.

    A caller that always says `attempt: 1` would be offered the same retry for ever. A report counts for `window_s` seconds after the
    last one of its kind; a success reported for that component and code starts the count again. At most `max_keys` are held (the one
    heard longest ago goes first)."""

    def __init__(self, window_s: float, clock: Callable[[], float] = time.monotonic, max_keys: int = 1024) -> None:
        self.window_s, self._clock, self._max_keys = window_s, clock, max_keys
        self._lock = threading.Lock()
        self._seen: dict[tuple[str, str], tuple[int, float]] = {}

    def count(self, component: str, error_code: str) -> int:
        """Records one report and returns how many there have been, this one included (1 when the counting is off)."""
        if not self.window_s:
            return 1
        with self._lock:
            now = self._clock()
            times, last = self._seen.pop((component, error_code), (0, now))
            times = times + 1 if now - last <= self.window_s else 1
            while len(self._seen) >= self._max_keys:
                del self._seen[next(iter(self._seen))]
            self._seen[(component, error_code)] = (times, now)
            return times

    def forget(self, component: str, error_code: str) -> None:
        with self._lock:
            self._seen.pop((component, error_code), None)


# A real, explicit lookup - ESTOP_ACTIVE and UNSUPPORTED always escalate to
# a human rather than being retried automatically, matching the ecosystem's
# own safety rule that IA/UI never overrides a physical safety condition.
_REASONS: dict[str, str] = {
    GRIP_LOST_SEAL: "vacuum seal lost - increasing gripper pressure before a retry",
    TIMEOUT: "no response within the deadline and the caller says the step can be repeated - a single retry",
    OUT_OF_RANGE: "requested motion exceeds this tool's real limits - the action is aborted, not retried",
    TOOL_INCOMPATIBLE: "the mounted tool cannot perform this action - swap for a compatible one",
    INVALID_STATE: "the component reported a state this plan didn't account for",
    ESTOP_ACTIVE: "a physical E-STOP is active - never auto-cleared by this planner",
    UNSUPPORTED: "the firmware doesn't recognize this command at all",
}

# The action of each code is the one of the SDK vocabulary (a code the SDK adds and this table has no reason for
# is refused when the module loads, so the two can never silently differ).
_RULES: dict[str, RecoveryStrategy] = {
    entry.code: RecoveryStrategy(default_mcu_error_action(entry.code), _REASONS[entry.code]) for entry in MCU_ERROR_CODES
}


# Most times an automatic recovery is proposed for the same failure before a
# person has to look at it.
MAX_AUTOMATIC_ATTEMPTS: dict[str, int] = {TIMEOUT: 1, GRIP_LOST_SEAL: 3}


_NOT_REPEATABLE = RecoveryStrategy(
    ESCALATE_TO_OPERATOR,
    "no response within the deadline - the step may have run, so it is not repeated: stop and let a person look",
)

_LEGACY_OUT_OF_RANGE = RecoveryStrategy(
    SWAP_TOOL, "requested motion exceeds this tool's real limits - a different tool may not"
)


def propose_recovery(failure: FailureContext, policy: RecoveryPolicy | None = None) -> RecoveryStrategy:
    """Real rule-based recovery proposal for a real, known error code.

    An error code outside this v0's known table gets the same
    conservative default a real safety-first system should: escalate to
    a human, never a silent retry loop.
    """
    if failure.error_code == OUT_OF_RANGE and policy is not None and policy.out_of_range_action == SWAP_TOOL:
        return _LEGACY_OUT_OF_RANGE
    limit = MAX_AUTOMATIC_ATTEMPTS.get(failure.error_code)
    if limit is not None and failure.attempt > limit:
        return RecoveryStrategy(
            ESCALATE_TO_OPERATOR,
            f"{failure.error_code} repeated {failure.attempt} times - automatic recovery is limited to {limit}",
        )
    strategy = _RULES.get(
        failure.error_code,
        RecoveryStrategy(ESCALATE_TO_OPERATOR, f"unrecognized error code: {failure.error_code}"),
    )
    if failure.error_code == TIMEOUT and strategy.action == RETRY and not failure.repeatable:
        return _NOT_REPEATABLE
    return strategy
