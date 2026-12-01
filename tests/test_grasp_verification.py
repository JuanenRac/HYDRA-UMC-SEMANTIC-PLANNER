# =============================================================================
# HYDRA-UMC-SEMANTIC-PLANNER - tests/test_grasp_verification.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0 - see LICENSE
# =============================================================================
"""The verdict after a grip: only measured, fresh, in-window evidence continues; everything else stops or asks, and no evidence is never a pass."""
from __future__ import annotations

import itertools
import json
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from hydra_umc_semantic_planner.api import SemanticPlannerServer
from hydra_umc_semantic_planner.grasp_verification import (
    ASK,
    CONTINUE,
    FAILED,
    STOP,
    UNVERIFIED,
    VERIFIED,
    GraspVerificationConfigError,
    GraspVerificationPolicy,
    load_grasp_policy,
    verify_grasp,
)

POLICY = GraspVerificationPolicy(enabled=True, vacuum_kpa=[20, 60], gripper_width_mm=[5, 40], gripper_current_a=[0.2, 2.0])  # type: ignore[arg-type]
GOOD = {"vacuum_kpa": 35, "gripper_width_mm": 12, "gripper_current_a": 0.8, "age_ms": 50}


def _sensors(**changes: object) -> dict:
    return {"sensors": {**GOOD, **changes}}


def test_every_sensor_asked_for_inside_its_window_and_fresh_is_verified() -> None:
    result = verify_grasp(_sensors(), POLICY)
    assert (result.verdict, result.action, result.reasons) == (VERIFIED, CONTINUE, ())


@pytest.mark.parametrize("key,value", [("vacuum_kpa", 5), ("vacuum_kpa", 90), ("gripper_width_mm", 1), ("gripper_width_mm", 60), ("gripper_current_a", 0.0), ("gripper_current_a", 9)])
def test_a_reading_outside_its_window_is_a_failed_grip_that_stops(key: str, value: float) -> None:
    result = verify_grasp(_sensors(**{key: value}), POLICY)
    assert (result.verdict, result.action, result.reasons) == (FAILED, STOP, (f"{key}_outside_window",))


def test_the_edges_of_a_window_are_inside() -> None:
    assert verify_grasp(_sensors(vacuum_kpa=20, gripper_width_mm=40, gripper_current_a=0.2), POLICY).verdict == VERIFIED


@pytest.mark.parametrize("on_unverified", [STOP, ASK])
def test_a_missing_reading_is_unverified_and_never_continues(on_unverified: str) -> None:
    policy = GraspVerificationPolicy(enabled=True, vacuum_kpa=[20, 60], on_unverified=on_unverified)
    for evidence in ({}, {"sensors": {}}, {"sensors": {"age_ms": 1}}, {"sensors": {"vacuum_kpa": None, "age_ms": 1}}):
        result = verify_grasp(evidence, policy)
        assert (result.verdict, result.action) == (UNVERIFIED, on_unverified), evidence
        assert result.action != CONTINUE


@pytest.mark.parametrize("bad", [True, "35", None, float("nan"), float("inf"), [35]])
def test_a_reading_that_is_not_a_finite_number_is_unverified(bad: object) -> None:
    result = verify_grasp(_sensors(vacuum_kpa=bad), POLICY)
    assert result.verdict == UNVERIFIED and "vacuum_kpa_not_a_number" in result.reasons


@pytest.mark.parametrize("age", [501, -1, None, "1", True, float("nan")])
def test_an_old_or_undated_reading_is_unverified(age: object) -> None:
    result = verify_grasp(_sensors(age_ms=age), POLICY)
    assert result.verdict == UNVERIFIED and result.reasons == ("vacuum_kpa_stale", "gripper_width_mm_stale", "gripper_current_a_stale")


def test_one_sensor_that_cannot_be_read_keeps_the_others_from_verifying() -> None:
    evidence = {"sensors": {"vacuum_kpa": 35, "gripper_width_mm": 12, "age_ms": 10}}
    assert verify_grasp(evidence, POLICY).reasons == ("gripper_current_a_missing",)


def test_a_failed_reading_wins_over_a_reading_that_cannot_be_read() -> None:
    evidence = {"sensors": {"vacuum_kpa": 1, "age_ms": 10}}
    assert verify_grasp(evidence, POLICY).verdict == FAILED


def test_with_no_sensor_asked_for_nothing_is_ever_verified_unless_the_camera_may_decide() -> None:
    off = GraspVerificationPolicy(enabled=True)
    seen = {"vision": {"object_in_gripper": True, "age_ms": 10}}
    for evidence in ({}, seen, _sensors()):
        result = verify_grasp(evidence, off)
        assert (result.verdict, result.action) == (UNVERIFIED, STOP), evidence
    assert verify_grasp(seen, off).reasons == ("no_sensor_asked_for", "vision_alone_does_not_decide")
    on = GraspVerificationPolicy(enabled=True, allow_vision_only=True)
    assert verify_grasp(seen, on).verdict == VERIFIED
    assert verify_grasp({"vision": {"object_in_gripper": True, "age_ms": 9999}}, on).verdict == UNVERIFIED
    assert verify_grasp({"vision": {"object_in_gripper": "yes", "age_ms": 1}}, on).verdict == UNVERIFIED


def test_a_camera_that_contradicts_the_sensors_makes_the_grip_failed() -> None:
    evidence = {**_sensors(), "vision": {"object_in_gripper": False, "age_ms": 20}}
    result = verify_grasp(evidence, POLICY)
    assert (result.verdict, result.action, result.reasons) == (FAILED, STOP, ("vision_object_not_in_gripper",))


def test_a_camera_that_agrees_or_is_old_changes_nothing_when_the_sensors_decide() -> None:
    assert verify_grasp({**_sensors(), "vision": {"object_in_gripper": True, "age_ms": 20}}, POLICY).verdict == VERIFIED
    assert verify_grasp({**_sensors(), "vision": {"object_in_gripper": False, "age_ms": 5000}}, POLICY).verdict == VERIFIED


@pytest.mark.parametrize("evidence", [None, [], "ok", 3, {"sensors": 5}, {"sensors": []}, {"vision": []}, {"sensors": {"vacuum_kpa": 35, "age_ms": 1}, "vision": 7}])
def test_unreadable_evidence_is_unverified_and_never_raises(evidence: object) -> None:
    result = verify_grasp(evidence, POLICY)
    assert result.action != CONTINUE


def test_no_combination_of_missing_pieces_ever_continues() -> None:
    """Degrade towards the safer answer: dropping any piece of good evidence can only take the verdict away from `verified`, never give it."""
    pieces = {key: GOOD[key] for key in ("vacuum_kpa", "gripper_width_mm", "gripper_current_a")}
    for keep in itertools.chain.from_iterable(itertools.combinations(pieces, n) for n in range(len(pieces))):
        evidence = {"sensors": {**{k: pieces[k] for k in keep}, "age_ms": 10}}
        assert verify_grasp(evidence, POLICY).action != CONTINUE, keep
    assert verify_grasp({"sensors": pieces}, POLICY).action != CONTINUE  # no age at all


def test_the_policy_is_checked_and_loaded_from_the_file(tmp_path: Path) -> None:
    assert load_grasp_policy().enabled is False
    for bad in ({"enabled": 1}, {"max_age_ms": 0}, {"max_age_ms": True}, {"on_unverified": "continue"}, {"allow_vision_only": "no"}, {"vacuum_kpa": [5]}, {"vacuum_kpa": [9, 1]},
                {"vacuum_kpa": [1, float("nan")]}, {"gripper_width_mm": "wide"}, {"gripper_current_a": [True, 2]}):
        with pytest.raises(GraspVerificationConfigError):
            GraspVerificationPolicy(**bad)  # type: ignore[arg-type]
    cfg = tmp_path / "c.json"
    cfg.write_text(json.dumps({"grasp_verification": {"enabled": True, "vacuum_kpa": [20, 60], "on_unverified": "ask_confirmation"}}), encoding="utf-8")
    policy = load_grasp_policy(str(cfg))
    assert (policy.enabled, policy.vacuum_kpa, policy.on_unverified) == (True, (20.0, 60.0), ASK)
    for text in ("[]", "{", json.dumps({"grasp_verification": 3}), json.dumps({"grasp_verification": {"typo": 1}})):
        cfg.write_text(text, encoding="utf-8")
        with pytest.raises(GraspVerificationConfigError):
            load_grasp_policy(str(cfg))


@contextmanager
def planner(**kwargs: object) -> Iterator[str]:
    server = SemanticPlannerServer(("127.0.0.1", 0), "test role", **kwargs)  # type: ignore[arg-type]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def _post(url: str, body: dict) -> tuple[int, dict]:
    request = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read())


def test_the_route_does_not_exist_while_the_switch_is_off() -> None:
    with planner() as base:
        assert _post(f"{base}/grasp/verify", {"evidence": _sensors()})[0] == 404


def test_the_route_answers_the_verdict_and_the_action() -> None:
    with planner(grasp=POLICY) as base:
        assert _post(f"{base}/grasp/verify", {"evidence": _sensors()}) == (200, {"verdict": "verified", "action": "continue", "reasons": []})
        status, body = _post(f"{base}/grasp/verify", {"evidence": _sensors(vacuum_kpa=1)})
        assert (status, body["verdict"], body["action"]) == (200, "failed", "stop")
        status, body = _post(f"{base}/grasp/verify", {"evidence": {}})
        assert (status, body["verdict"], body["action"]) == (200, "unverified", "stop")
        assert _post(f"{base}/grasp/verify", {})[0] == 400
