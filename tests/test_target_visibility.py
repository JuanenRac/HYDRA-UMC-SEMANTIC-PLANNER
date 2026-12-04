# =============================================================================
# HYDRA-UMC-SEMANTIC-PLANNER - tests/test_target_visibility.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0 - see LICENSE
# =============================================================================
"""The visibility check before a release: the object to grip or inspect must be among the current detections, and anything unclear refuses."""
from __future__ import annotations

import json
import threading
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from hydra_umc_semantic_planner.api import SemanticPlannerServer
from hydra_umc_semantic_planner.decompose import decompose_goal
from hydra_umc_semantic_planner.primitives import MOVE_TO, RELEASE, Plan, Step
from hydra_umc_semantic_planner.target_visibility import (
    TargetVisibility,
    TargetVisibilityConfigError,
    TargetVisibilityPolicy,
    judge,
    load_visibility_policy,
    plan_targets,
)

GOAL = "assemble the housing"
SEEN = {"detections": [{"label": "housing", "confidence": 0.9, "age_ms": 100}]}


def _check(body: object, goal: str = GOAL, **overrides: object):
    plan = decompose_goal(goal)
    assert plan is not None
    policy = TargetVisibilityPolicy(enabled=True, **overrides)  # type: ignore[arg-type]
    return TargetVisibility(policy, fetch=lambda url, token, timeout: body).check(plan)


def test_the_targets_are_the_objects_to_grip_or_inspect_never_the_ones_to_release() -> None:
    plan = Plan(goal="g", steps=(Step(MOVE_TO, {"location": "a"}), Step("GRIP", {"target": "bolt"}), Step("GRIP", {"target": "bolt"}), Step(RELEASE, {"target": "nut"})))
    assert plan_targets(plan) == ("bolt",)
    assert plan_targets(decompose_goal("inspect the board")) == ("board",)  # type: ignore[arg-type]


def test_a_fresh_confident_detection_allows() -> None:
    assert _check(SEEN).allowed is True


def test_the_label_is_compared_without_regard_to_case() -> None:
    assert _check({"detections": [{"label": "HOUSING", "confidence": 0.9, "age_ms": 0}]}).allowed is True


def test_an_object_that_is_not_there_names_itself_in_the_refusal() -> None:
    result = _check({"detections": [{"label": "lid", "confidence": 0.99, "age_ms": 10}]})
    assert (result.allowed, result.missing) == (False, ("housing",))
    assert result.reason == "the target housing is not visible"


def test_an_old_detection_says_nothing_about_the_cell_now() -> None:
    assert _check({"detections": [{"label": "housing", "confidence": 0.9, "age_ms": 1501}]}).allowed is False
    assert _check({"detections": [{"label": "housing", "confidence": 0.9, "age_ms": 1500}]}).allowed is True
    assert _check({"detections": [{"label": "housing", "confidence": 0.9, "age_ms": 1501}]}, max_age_ms=5000).allowed is True


def test_a_detection_without_an_age_or_with_a_negative_one_is_ignored() -> None:
    assert _check({"detections": [{"label": "housing", "confidence": 0.9}]}).allowed is False
    assert _check({"detections": [{"label": "housing", "confidence": 0.9, "age_ms": -5}]}).allowed is False


def test_a_weak_detection_is_not_a_sighting() -> None:
    weak = {"detections": [{"label": "housing", "confidence": 0.49, "age_ms": 10}]}
    assert _check(weak).allowed is False
    assert _check(weak, min_confidence=0.4).allowed is True


def test_an_answer_outside_the_contract_of_the_sdk_is_refused_even_when_the_target_is_in_it() -> None:
    seen = {"label": "housing", "confidence": 0.9, "age_ms": 1}
    assert _check({"detections": [seen]}).allowed is True
    assert _check({"detections": [seen], "extra": 1}).allowed is False
    assert _check({"detections": [seen, {"label": "lid"}]}).allowed is False


@pytest.mark.parametrize("body", [None, [], "text", {"detections": "x"}, {"detections": None}, {}, {"detections": [1, None, "a", {"label": 3}]},
                                  {"detections": [{"label": "housing", "confidence": True, "age_ms": 1}]},
                                  {"detections": [{"label": "housing", "confidence": "0.9", "age_ms": 1}]}])
def test_anything_unreadable_refuses(body: object) -> None:
    assert _check(body).allowed is False


def test_a_service_that_fails_refuses_with_the_kind_of_failure() -> None:
    def broken(url: str, token: str, timeout: float) -> object:
        raise OSError("down")

    plan = decompose_goal(GOAL)
    assert plan is not None
    result = TargetVisibility(TargetVisibilityPolicy(enabled=True), fetch=broken).check(plan)
    assert (result.allowed, result.reason) == (False, "the vision check failed (OSError)")


def test_a_plan_without_objects_to_see_does_not_ask() -> None:
    asked: list[str] = []
    plan = Plan(goal="g", steps=(Step(MOVE_TO, {"location": "a"}),))
    result = TargetVisibility(TargetVisibilityPolicy(enabled=True), fetch=lambda u, t, s: asked.append(u)).check(plan)
    assert result.allowed is True and asked == []


def test_the_label_the_vision_service_uses_can_differ_from_the_word_of_the_goal() -> None:
    body = {"detections": [{"label": "case-a", "confidence": 0.9, "age_ms": 1}]}
    assert _check(body).allowed is False
    assert _check(body, labels={"housing": "case-a"}).allowed is True


def test_every_target_of_a_plan_must_be_seen() -> None:
    policy = TargetVisibilityPolicy(enabled=True)
    both = {"detections": [{"label": "a", "confidence": 1, "age_ms": 1}]}
    result = judge(both["detections"], ("a", "b"), policy)
    assert (result.allowed, result.missing) == (False, ("b",))


def test_the_switch_is_off_by_default_and_the_policy_is_checked(tmp_path: Path) -> None:
    assert TargetVisibility.from_policy(TargetVisibilityPolicy()) is None
    assert load_visibility_policy().enabled is False
    for bad in ({"enabled": "yes"}, {"url": "ftp://x"}, {"url": ""}, {"timeout_s": 0}, {"timeout_s": True}, {"max_age_ms": 0}, {"max_age_ms": 1.5},
                {"min_confidence": 2}, {"labels": []}, {"labels": {"a": ""}}, {"token_file": 3}):
        with pytest.raises(TargetVisibilityConfigError):
            TargetVisibilityPolicy(**bad)  # type: ignore[arg-type]
    cfg = tmp_path / "c.json"
    cfg.write_text(json.dumps({"target_visibility": {"enabled": True, "typo": 1}}), encoding="utf-8")
    with pytest.raises(TargetVisibilityConfigError):
        load_visibility_policy(str(cfg))
    cfg.write_text(json.dumps({"target_visibility": {"enabled": True, "max_age_ms": 800}}), encoding="utf-8")
    assert load_visibility_policy(str(cfg)).max_age_ms == 800
    cfg.write_text("[]", encoding="utf-8")
    with pytest.raises(TargetVisibilityConfigError):
        load_visibility_policy(str(cfg))
    cfg.write_text("{", encoding="utf-8")
    with pytest.raises(TargetVisibilityConfigError):
        load_visibility_policy(str(cfg))
    cfg.write_text(json.dumps({"target_visibility": 3}), encoding="utf-8")
    with pytest.raises(TargetVisibilityConfigError):
        load_visibility_policy(str(cfg))


def test_the_token_is_read_from_a_file_with_or_without_a_byte_order_mark(tmp_path: Path) -> None:
    token = tmp_path / "t"
    token.write_bytes(b"\xef\xbb\xbfsecret-token\n")
    built = TargetVisibility.from_policy(TargetVisibilityPolicy(enabled=True, token_file=str(token)))
    assert built is not None and built._token == "secret-token"  # noqa: SLF001
    with pytest.raises(TargetVisibilityConfigError):
        TargetVisibility.from_policy(TargetVisibilityPolicy(enabled=True, token_file=str(tmp_path / "missing")))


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


def _post(url: str, body: dict) -> dict:
    request = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(request, timeout=5) as response:
        return json.loads(response.read())


def _release(base: str) -> dict:
    proposal = _post(f"{base}/decompose", {"goal": GOAL})
    return _post(f"{base}/release", {"goal": GOAL, "approved_by": "ana", "plan_fingerprint": proposal["fingerprint"]})


def test_release_without_the_check_is_unchanged() -> None:
    with planner() as base:
        body = _release(base)
        assert body["released"] is True and "target_visibility" not in body


def test_release_follows_what_the_camera_sees_now() -> None:
    answers = [SEEN, {"detections": []}]
    check = TargetVisibility(TargetVisibilityPolicy(enabled=True), fetch=lambda u, t, s: answers[0])
    with planner(target_visibility=check) as base:
        body = _release(base)
        assert body["released"] is True and body["target_visibility"] == {"allowed": True, "missing": []}
        answers[0] = answers[1]
        body = _release(base)
        assert body["released"] is False and body["reason"] == "target visibility: the target housing is not visible"
        assert body["target_visibility"] == {"allowed": False, "missing": ["housing"]}


def test_the_camera_is_not_asked_when_the_person_has_not_approved() -> None:
    asked: list[str] = []
    check = TargetVisibility(TargetVisibilityPolicy(enabled=True), fetch=lambda u, t, s: asked.append(u) or SEEN)
    with planner(target_visibility=check) as base:
        body = _post(f"{base}/release", {"goal": GOAL, "approved_by": "ana", "plan_fingerprint": "0" * 64})
        assert body["released"] is False and asked == []
