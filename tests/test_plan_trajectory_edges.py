# =============================================================================
# HYDRA-UMC-SEMANTIC-PLANNER - tests/test_plan_trajectory_edges.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""Edges of the trajectory check: values that are not objects, NaN and booleans, refusals of the replica, odd answers and the HTTP client."""
from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import pytest
from test_plan_trajectory import LOCATIONS, POLICY, START, FakeReplica, plan

from hydra_umc_semantic_planner.plan_simulation import PlanRequestError
from hydra_umc_semantic_planner.plan_trajectory import (
    MAX_RESPONSE_BYTES,
    ReplicaClient,
    TrajectoryConfigError,
    TrajectoryPolicy,
    TrajectoryServiceError,
    check_plan_trajectory,
    load_trajectory_policy,
)
from hydra_umc_semantic_planner.recovery import CONFIG_ENV

NAN = float("nan")
INF = float("inf")


# --- the starting joints of a request ---------------------------------------------------------------------------------

@pytest.mark.parametrize("bad", [None, [], "j1", 3, {}, {"": 0.0}, {"  ": 0.0}, {"j1": True}, {"j1": "0"}, {"j1": None}, {"j1": NAN}, {"j1": INF}, {"j1": -INF}])
def test_bad_start_joints_in_a_request_are_bad_requests(bad: object) -> None:
    with pytest.raises(PlanRequestError, match="start_joints"):
        check_plan_trajectory({**plan("a"), "start_joints": bad}, POLICY, FakeReplica())


@pytest.mark.parametrize("bad", [None, [], "x", 7, 1.5, True])
def test_a_body_that_is_not_an_object_is_a_bad_request(bad: object) -> None:
    with pytest.raises(PlanRequestError, match="must be an object"):
        check_plan_trajectory(bad, POLICY, FakeReplica())


# --- orientations asked for -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("bad", [None, [], "q", 1, [1, 0, 0], [1, 0, 0, 0, 0], [True, 0, 0, 0], [NAN, 0, 0, 0], [1, INF, 0, 0], ["1", 0, 0, 0], [0, 0, 0, 0], {"w": 1}])
def test_bad_quaternions_are_bad_requests(bad: object) -> None:
    with pytest.raises(PlanRequestError, match="orientation of 'a'"):
        check_plan_trajectory({**plan("a"), "orientations": {"a": bad}}, POLICY, FakeReplica())


@pytest.mark.parametrize("bad", [None, [], "a", 3, [["a", [1, 0, 0, 0]]]])
def test_orientations_that_are_not_an_object_are_bad_requests(bad: object) -> None:
    with pytest.raises(PlanRequestError, match="orientations must be an object"):
        check_plan_trajectory({**plan("a"), "orientations": bad}, POLICY, FakeReplica())


def test_an_orientation_for_a_location_outside_the_catalogue_is_a_bad_request() -> None:
    with pytest.raises(PlanRequestError, match="not in the catalogue"):
        check_plan_trajectory({**plan("a"), "orientations": {"nowhere": [1, 0, 0, 0]}}, POLICY, FakeReplica())


def test_a_quaternion_that_is_not_unit_length_is_normalised() -> None:
    verdict = check_plan_trajectory({**plan("a"), "orientations": {"a": [5, 0, 0, 0]}}, POLICY, FakeReplica())
    assert verdict["verdict"] == "accepted" and verdict["orientations_verified"] == 1


def test_the_forward_kinematics_being_refused_is_an_error() -> None:
    class NoFk(FakeReplica):
        def __call__(self, path: str, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
            if path == "/fk":
                return 503, {"code": "fk_off"}
            return super().__call__(path, payload)

    with pytest.raises(TrajectoryServiceError, match="fk_off"):
        check_plan_trajectory({**plan("a"), "orientations": {"a": [1, 0, 0, 0]}}, POLICY, NoFk())


@pytest.mark.parametrize("pose", [
    {"joint": "tool", "quaternion": {"w": 1, "x": 0, "y": 0}},  # a component is missing
    {"joint": "tool", "quaternion": {"w": 0, "x": 0, "y": 0, "z": 0}},  # the zero rotation
    {"joint": "tool", "quaternion": {"w": NAN, "x": 0, "y": 0, "z": 0}},  # not a number
    {"joint": "tool", "quaternion": {"w": True, "x": 0, "y": 0, "z": 0}},  # a boolean
    {"joint": "tool", "quaternion": [1, 0, 0, 0]},  # not an object
    {"joint": "base", "quaternion": {"w": 1, "x": 0, "y": 0, "z": 0}},  # not the tool
    "tool",  # not even an object
])
def test_an_unusable_pose_from_the_replica_is_an_error(pose: object) -> None:
    class OddFk(FakeReplica):
        def __call__(self, path: str, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
            if path == "/fk":
                return 200, {"poses": [pose]}
            return super().__call__(path, payload)

    with pytest.raises(TrajectoryServiceError):
        check_plan_trajectory({**plan("a"), "orientations": {"a": [1, 0, 0, 0]}}, POLICY, OddFk())


def test_poses_that_are_not_a_list_are_an_error() -> None:
    class NoList(FakeReplica):
        def __call__(self, path: str, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
            if path == "/fk":
                return 200, {"poses": {"joint": "tool"}}
            return super().__call__(path, payload)

    with pytest.raises(TrajectoryServiceError, match="pose of the tool frame"):
        check_plan_trajectory({**plan("a"), "orientations": {"a": [1, 0, 0, 0]}}, POLICY, NoList())


# --- odd answers of the replica ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("answer", [
    {"reached": "true", "joints": {"j1": 0.0, "j2": 0.0}},
    {"reached": 1, "joints": {"j1": 0.0, "j2": 0.0}},
    {"reached": True},
    {"reached": True, "joints": [0.0, 0.0]},
    {"reached": False, "residual": 0.5},
])
def test_an_ik_answer_that_does_not_say_reached_with_joints_is_unreachable(answer: dict[str, Any]) -> None:
    verdict = check_plan_trajectory(plan("a"), POLICY, lambda path, payload: (200, answer))
    assert verdict["verdict"] == "rejected"
    assert [v["rule"] for v in verdict["violations"]] == ["goal_unreachable"]
    assert verdict["moves_checked"] == 0 and verdict["complete"] is False and verdict["samples"] == 1


@pytest.mark.parametrize("joints", [{"j1": "0", "j2": 0.0}, {"j1": True, "j2": 0.0}, {"j1": None, "j2": 0.0}, {"j1": 0.0}, {"j1": 0.0, "j2": 0.0, "j3": 1.0}])
def test_ik_joints_that_are_not_numbers_or_not_the_ones_given_are_an_error(joints: dict[str, Any]) -> None:
    with pytest.raises(TrajectoryServiceError, match="other joints"):
        check_plan_trajectory(plan("a"), POLICY, lambda path, payload: (200, {"reached": True, "joints": joints}))


def test_ik_refusal_without_a_code_says_so() -> None:
    with pytest.raises(TrajectoryServiceError, match="no code"):
        check_plan_trajectory(plan("a"), POLICY, lambda path, payload: (500, {}))


def test_the_check_of_the_trajectory_being_refused_is_an_error() -> None:
    class NoCheck(FakeReplica):
        def __call__(self, path: str, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
            if path == "/check-trajectory":
                return 422, {"code": "bad_samples"}
            return super().__call__(path, payload)

    with pytest.raises(TrajectoryServiceError, match=r"HTTP 422, bad_samples"):
        check_plan_trajectory(plan("a"), POLICY, NoCheck())


def test_not_ok_without_any_violation_is_rejected_at_the_first_move() -> None:
    verdict = check_plan_trajectory(plan("a", "b"), POLICY, FakeReplica({"ok": False, "complete": True, "violations": []}))
    assert verdict["verdict"] == "rejected"
    assert [(v["rule"], v["step_index"]) for v in verdict["violations"]] == [("trajectory_limit", 0)]


@pytest.mark.parametrize("ok", ["true", 1, None])
def test_an_ok_that_is_not_the_boolean_true_is_never_accepted(ok: object) -> None:
    verdict = check_plan_trajectory(plan("a"), POLICY, FakeReplica({"ok": ok, "complete": True, "violations": []}))
    assert verdict["verdict"] == "rejected"


@pytest.mark.parametrize("complete", ["true", 1, None])
def test_a_complete_that_is_not_the_boolean_true_is_incomplete(complete: object) -> None:
    verdict = check_plan_trajectory(plan("a"), POLICY, FakeReplica({"ok": True, "complete": complete, "violations": []}))
    assert [v["rule"] for v in verdict["violations"]] == ["check_incomplete"]


@pytest.mark.parametrize("violations", ["broken", None, {"sample": 1}, 3])
def test_violations_that_are_not_a_list_are_ignored_but_not_ok_still_rejects(violations: object) -> None:
    verdict = check_plan_trajectory(plan("a"), POLICY, FakeReplica({"ok": False, "complete": True, "violations": violations}))
    assert [v["rule"] for v in verdict["violations"]] == ["trajectory_limit"]
    assert verdict["violations"][0]["message"] == "the physics replica does not approve the trajectory"


def test_entries_of_the_violation_list_that_are_not_objects_are_skipped() -> None:
    check = {"ok": True, "complete": True, "violations": ["x", 3, None, {"kind": "position", "joint": "j1", "sample": 2, "value": 9, "limit": 1}]}
    verdict = check_plan_trajectory(plan("a"), POLICY, FakeReplica(check))
    assert len(verdict["violations"]) == 1 and verdict["violations"][0]["message"] == "position of joint 'j1' is out of its limit"


def test_a_violation_without_kind_or_joint_still_gets_a_message() -> None:
    verdict = check_plan_trajectory(plan("a"), POLICY, FakeReplica({"ok": False, "complete": True, "violations": [{}]}))
    assert verdict["violations"][0]["message"] == "limit of joint None is out of its limit"


@pytest.mark.parametrize(("sample", "expected_index"), [
    (None, 0), (True, 0), (False, 0), (0, 0), (-3, 0), ("5", 0), (2.5, 0),  # not a usable index: the first move
    (1, 0), (4, 0), (5, 1), (8, 1), (999, 1),  # inside the first segment, inside the second, past the end (the last one)
])
def test_the_segment_of_a_violation_follows_the_sample_index(sample: object, expected_index: int) -> None:
    check = {"ok": False, "complete": True, "violations": [{"kind": "velocity", "joint": "j1", "sample": sample, "value": 1, "limit": 0}]}
    verdict = check_plan_trajectory(plan("a", "b"), POLICY, FakeReplica(check))
    assert [v["step_index"] for v in verdict["violations"]] == [expected_index]


def test_a_location_that_is_not_a_name_is_unknown() -> None:
    body = plan("a")
    body["steps"][0]["params"]["location"] = ["a"]
    fake = FakeReplica()
    verdict = check_plan_trajectory(body, POLICY, fake)
    assert [v["rule"] for v in verdict["violations"]] == ["location_unknown"] and fake.calls == []


def test_the_limit_of_moves_is_enforced_and_unknown_locations_are_not_moves() -> None:
    policy = TrajectoryPolicy(enabled=True, robot="r1", start_joints=START, samples_per_segment=2, max_moves=2)
    check_plan_trajectory(plan("a", "nowhere", "b"), policy, FakeReplica())  # two moves and one unknown place: within the limit
    with pytest.raises(PlanRequestError, match="at most 2 moves"):
        check_plan_trajectory(plan("a", "b", "a"), policy, FakeReplica())


def test_only_unknown_locations_give_a_verdict_without_asking_the_replica() -> None:
    fake = FakeReplica()
    verdict = check_plan_trajectory(plan("nowhere"), POLICY, fake)
    assert verdict["verdict"] == "rejected" and fake.calls == []
    assert verdict["moves_checked"] == 0 and verdict["complete"] is False


def test_the_same_other_robot_is_named_once() -> None:
    body = plan("a")
    body["steps"] += [{"primitive": "MOVE_TO", "robot": "r2", "params": {"location": "b"}}] * 3
    assert check_plan_trajectory(body, POLICY, FakeReplica())["skipped_robots"] == ["r2"]


def test_a_plan_is_never_marked_executable_whatever_the_replica_says() -> None:
    verdict = check_plan_trajectory(plan("a", "b"), POLICY, FakeReplica({"ok": True, "complete": True, "violations": [], "executable": True}))
    assert verdict["executable"] is False and verdict["executed"] is False


# --- the policy -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("change", [
    {"enabled": 1}, {"enabled": "true"}, {"enabled": None},
    {"url": ""}, {"url": "ftp://host"}, {"url": "http://"}, {"url": "127.0.0.1:8118"}, {"url": 7}, {"url": None},
    {"token_file": 1}, {"robot": None}, {"target": 3},
    {"timeout_s": True}, {"timeout_s": 0}, {"timeout_s": -1}, {"timeout_s": 61}, {"timeout_s": NAN}, {"timeout_s": "5"}, {"timeout_s": None},
    {"samples_per_segment": True}, {"samples_per_segment": 1}, {"samples_per_segment": 501}, {"samples_per_segment": 2.0}, {"samples_per_segment": "4"},
    {"max_moves": True}, {"max_moves": 0}, {"max_moves": 1001}, {"max_moves": 1.0},
    {"mm_to_m": True}, {"mm_to_m": 0}, {"mm_to_m": -0.001}, {"mm_to_m": NAN}, {"mm_to_m": INF}, {"mm_to_m": "0.001"},
    {"orientation_tolerance_rad": True}, {"orientation_tolerance_rad": 0}, {"orientation_tolerance_rad": 3.2}, {"orientation_tolerance_rad": NAN}, {"orientation_tolerance_rad": "0.05"},
    {"start_joints": {"j1": NAN}}, {"start_joints": {"j1": True}}, {"start_joints": {"": 1.0}}, {"start_joints": [1]},
])
def test_a_policy_value_of_the_wrong_kind_is_refused(change: dict[str, Any]) -> None:
    with pytest.raises(TrajectoryConfigError):
        TrajectoryPolicy(**{"robot": "r1", **change})


def test_policy_limits_are_inclusive() -> None:
    TrajectoryPolicy(timeout_s=60, samples_per_segment=2, max_moves=1, orientation_tolerance_rad=3.141592653589793)
    TrajectoryPolicy(samples_per_segment=500, max_moves=1000, timeout_s=0.001, mm_to_m=1e-9)


def test_an_enabled_policy_needs_a_robot_and_a_target() -> None:
    with pytest.raises(TrajectoryConfigError, match="robot"):
        TrajectoryPolicy(enabled=True, robot="   ")
    with pytest.raises(TrajectoryConfigError, match="target"):
        TrajectoryPolicy(enabled=True, robot="r1", target=" ")
    TrajectoryPolicy(enabled=False, robot="", target="")  # a switched off policy asks for nothing


def _write(path: Path, content: str) -> str:
    path.write_text(content, encoding="utf-8")
    return str(path)


def test_the_policy_is_read_from_the_file_named_by_the_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = _write(tmp_path / "c.json", json.dumps({"plan_trajectory": {"enabled": True, "robot": "r9", "samples_per_segment": 3}}))
    monkeypatch.setenv(CONFIG_ENV, config)
    policy = load_trajectory_policy()
    assert policy.enabled and policy.robot == "r9" and policy.samples_per_segment == 3
    monkeypatch.delenv(CONFIG_ENV)
    assert load_trajectory_policy().enabled is False


def test_a_file_without_the_section_gives_the_default(tmp_path: Path) -> None:
    assert load_trajectory_policy(_write(tmp_path / "c.json", "{}")) == TrajectoryPolicy()


@pytest.mark.parametrize("text", ["", "{", "[]", "3", "null", '"x"', '{"plan_trajectory": []}', '{"plan_trajectory": null}', '{"plan_trajectory": 3}',
                                  '{"plan_trajectory": {"enabled": true}}', '{"plan_trajectory": {"surprise": 1}}', '{"plan_trajectory": {"timeout_s": NaN}}'])
def test_a_configuration_file_that_cannot_be_used_is_refused(tmp_path: Path, text: str) -> None:
    with pytest.raises(TrajectoryConfigError):
        load_trajectory_policy(_write(tmp_path / "c.json", text))


def test_a_missing_configuration_file_is_refused(tmp_path: Path) -> None:
    with pytest.raises(TrajectoryConfigError, match="cannot read the configuration file"):
        load_trajectory_policy(tmp_path / "nothing.json")


def test_unknown_keys_are_listed_sorted(tmp_path: Path) -> None:
    with pytest.raises(TrajectoryConfigError, match="unknown keys: a, z"):
        load_trajectory_policy(_write(tmp_path / "c.json", '{"plan_trajectory": {"z": 1, "a": 2}}'))


def test_a_file_that_is_not_utf8_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "c.json"
    path.write_bytes(b"\xff\xfe\x00{")
    with pytest.raises(TrajectoryConfigError):
        load_trajectory_policy(path)


# --- the client -------------------------------------------------------------------------------------------------------

def test_no_client_for_a_switched_off_policy() -> None:
    assert ReplicaClient.from_policy(TrajectoryPolicy()) is None


def test_an_empty_token_file_is_refused_and_a_bom_and_spaces_are_trimmed(tmp_path: Path) -> None:
    empty = tmp_path / "empty"
    empty.write_text("", encoding="utf-8")
    with pytest.raises(TrajectoryConfigError, match="token file"):
        ReplicaClient.from_policy(TrajectoryPolicy(enabled=True, robot="r1", token_file=str(empty)))
    bad = tmp_path / "bad"
    bad.write_bytes(b"\xff\xfe\xfa")
    with pytest.raises(TrajectoryConfigError, match="token file"):
        ReplicaClient.from_policy(TrajectoryPolicy(enabled=True, robot="r1", token_file=str(bad)))
    good = tmp_path / "good"
    good.write_bytes("\ufeff  secret-value  \nsecond line\n".encode())
    client = ReplicaClient.from_policy(TrajectoryPolicy(enabled=True, robot="r1", token_file=str(good)))
    assert client is not None and client._token == "secret-value"


@contextmanager
def serve(status: int = 200, body: bytes = b"{}", location: str | None = None) -> Iterator[tuple[str, list[dict[str, str]]]]:
    seen: list[dict[str, str]] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            self.rfile.read(int(self.headers.get("Content-Length", "0")))
            seen.append({"path": self.path, "auth": self.headers.get("Authorization", "")})
            self.send_response(status)
            if location:
                self.send_header("Location", location)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args: object) -> None:
            return None

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}/", seen
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _client(url: str, token: str = "") -> ReplicaClient:
    return ReplicaClient(TrajectoryPolicy(enabled=True, robot="r1", url=url, timeout_s=5), token)


def test_the_client_returns_the_status_and_body_of_an_error_answer() -> None:
    with serve(status=409, body=b'{"code": "busy"}') as (url, seen):
        assert _client(url)("/ik", {}) == (409, {"code": "busy"})
    assert seen[0]["path"] == "/ik" and seen[0]["auth"] == ""  # the trailing slash of the address does not double


def test_the_client_sends_the_token_only_when_there_is_one() -> None:
    with serve() as (url, seen):
        _client(url, "tok")("/fk", {})
    assert seen[0]["auth"] == "Bearer tok"


@pytest.mark.parametrize("body", [b"", b"not json", b"[1, 2]", b"3", b"null", b'"text"', b"\xff\xfe"])
def test_an_answer_that_is_not_a_json_object_is_a_service_error(body: bytes) -> None:
    with serve(body=body) as (url, _seen), pytest.raises(TrajectoryServiceError, match="did not send"):
        _client(url)("/ik", {})


def test_an_answer_over_the_size_limit_is_a_service_error() -> None:
    body = b'{"x": "' + b"a" * MAX_RESPONSE_BYTES + b'"}'
    with serve(body=body) as (url, _seen), pytest.raises(TrajectoryServiceError, match="too large"):
        _client(url)("/ik", {})


def test_an_answer_of_exactly_the_size_limit_is_read() -> None:
    padding = MAX_RESPONSE_BYTES - len(b'{"x": ""}')
    body = b'{"x": "' + b"a" * padding + b'"}'
    assert len(body) == MAX_RESPONSE_BYTES
    with serve(body=body) as (url, _seen):
        status, answer = _client(url)("/ik", {})
    assert status == 200 and len(answer["x"]) == padding


def test_a_redirect_is_never_followed() -> None:
    with serve(status=302, body=b'{"code": "moved"}', location="http://127.0.0.1:1/elsewhere") as (url, seen):
        assert _client(url, "tok")("/ik", {}) == (302, {"code": "moved"})
    assert len(seen) == 1


def test_a_replica_that_does_not_answer_is_a_service_error() -> None:
    with serve() as (url, _seen):
        pass  # the server is closed again: nothing listens on that port
    with pytest.raises(TrajectoryServiceError, match="did not answer"):
        _client(url)("/ik", {})


def test_the_whole_check_works_through_the_real_client() -> None:
    answers = {"/ik": {"reached": True, "joints": {"j1": 0.5, "j2": 0.0}}, "/check-trajectory": {"ok": True, "complete": True, "violations": []}}

    class Router(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            self.rfile.read(int(self.headers.get("Content-Length", "0")))
            data = json.dumps(answers[self.path]).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args: object) -> None:
            return None

    server = HTTPServer(("127.0.0.1", 0), Router)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        client = _client(f"http://127.0.0.1:{server.server_address[1]}")
        verdict = check_plan_trajectory(plan("a"), POLICY, client)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
    assert verdict["verdict"] == "accepted" and LOCATIONS["a"] == [100, 0, 0]
