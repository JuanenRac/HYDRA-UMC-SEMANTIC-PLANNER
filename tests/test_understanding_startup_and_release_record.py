# =============================================================================
# HYDRA-UMC-SEMANTIC-PLANNER - tests/test_understanding_startup_and_release_record.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""Goals understood in full, how the service starts and listens, the record of releases, and what was not checked."""
from __future__ import annotations

import json
import threading
from contextlib import contextmanager
from pathlib import Path

import pytest
from test_api import _post

import hydra_umc_semantic_planner.main as main_module
from hydra_umc_semantic_planner.api import SemanticPlannerServer
from hydra_umc_semantic_planner.approval_policy import load_approval_policy
from hydra_umc_semantic_planner.decompose import decompose_goal
from hydra_umc_semantic_planner.plan_simulation import SimulationPolicy, simulate_plan
from hydra_umc_semantic_planner.release_log import ReleaseLog

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("goal", [
    "we mustn't assemble the housing",
    "abort: assemble the housing",
    "do nothing, refuse to assemble the pcb",
    "assemble the pcb if the guard is closed",
    "assemble the pcb unless someone is inside the cell",
    "assemble the pcb when the door is shut",
    "assemble the red housing",
    "inspect the two motors",
    "inspect the weld and the motor",
    "pick the bolt from trayB and place it in the bin",
    "pick the bolts and place them in the bin then stop",
    "should we assemble the housing?",
])
def test_a_goal_with_anything_not_understood_has_no_plan(goal: str) -> None:
    assert decompose_goal(goal) is None


@pytest.mark.parametrize(("goal", "target"), [
    ("assemble the pcb", "pcb"),
    ("Please assemble the gearbox carefully.", "gearbox"),
    ("inspect the motor now", "motor"),
    ("pick up the bracket and place it", "bracket"),
])
def test_a_goal_understood_in_full_keeps_its_plan(goal: str, target: str) -> None:
    plan = decompose_goal(goal)
    assert plan is not None
    assert any(target in str(step.params) for step in plan.steps)


def test_the_destination_of_plural_objects_is_kept() -> None:
    plan = decompose_goal("pick the bolts and place them in the bin")
    assert plan is not None and any(step.params.get("location") == "bin" for step in plan.steps)


@contextmanager
def _server(**kwargs):
    server = SemanticPlannerServer(("127.0.0.1", 0), "test role", **kwargs)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


class _Started(Exception):
    def __init__(self, args: tuple, kwargs: dict) -> None:
        super().__init__("started")
        self.server_args, self.server_kwargs = args, kwargs


def _start(monkeypatch: pytest.MonkeyPatch, *args, **kwargs) -> _Started:
    def fake(*a, **k):
        raise _Started(a, k)

    monkeypatch.delenv("HYDRA_UMC_SEMANTIC_PLANNER_CONFIG", raising=False)
    monkeypatch.setattr(main_module, "SemanticPlannerServer", fake)
    with pytest.raises(_Started) as started:
        main_module._run_serve(*args, **kwargs)  # noqa: SLF001
    return started.value


def test_the_container_command_starts_and_releases_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    command = json.loads(next(line for line in dockerfile.splitlines() if line.startswith("CMD "))[4:])
    assert "COPY configs/container.json" in dockerfile
    assert command[:3] == ["serve", "--config", "/app/configs/container.json"] and "--allow-open-network" in command
    config = str(ROOT / "configs" / "container.json")
    started = _start(monkeypatch, "0.0.0.0", 8109, config=config, allow_open_network=True)
    assert started.server_args[2] is None and started.server_kwargs["require_signed"] is True
    assert started.server_kwargs["require_identity"] is True


def test_serve_with_nothing_configured_starts_signed_and_keyless(monkeypatch: pytest.MonkeyPatch) -> None:
    started = _start(monkeypatch, "127.0.0.1", 8109)
    assert started.server_args[2] is None and started.server_kwargs["require_signed"] is True


@pytest.mark.parametrize("addr", ["0.0.0.0", "192.168.1.20", "::", "planner.local"])
def test_the_network_needs_an_identity_or_the_explicit_switch(monkeypatch: pytest.MonkeyPatch, capsys, addr: str) -> None:
    monkeypatch.delenv("HYDRA_UMC_SEMANTIC_PLANNER_CONFIG", raising=False)
    assert main_module._run_serve(addr, 0) == 2  # noqa: SLF001
    assert "--allow-open-network" in capsys.readouterr().err


def test_recover_passes_repeatable_on(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict = {}
    monkeypatch.setattr(main_module, "_run_recover", lambda *a: seen.setdefault("args", a) and 0)
    main_module.main(["recover", "--component", "gripper", "--error-code", "E1", "--repeatable"])
    assert seen["args"][-1] is True


@pytest.mark.parametrize("module", ["docs_qa", "recovery_export", "plan_trajectory"])
def test_an_answer_that_is_not_http_is_handled_by_every_client(module: str) -> None:
    source = (ROOT / "src" / "hydra_umc_semantic_planner" / f"{module}.py").read_text(encoding="utf-8")
    handlers = [line for line in source.splitlines() if "except (" in line and "URLError" in line]
    assert handlers and all("http.client.HTTPException" in line for line in handlers)


def _release(base: str, goal: str = "inspect the weld", **extra):
    fingerprint = _post(f"{base}/decompose", {"goal": goal})[1]["fingerprint"]
    return fingerprint, _post(f"{base}/release", {"goal": goal, "approved_by": "ana", "plan_fingerprint": fingerprint, **extra})[1]


def test_every_decision_is_recorded_and_a_revocation_survives_a_restart(tmp_path: Path) -> None:
    record = tmp_path / "releases.jsonl"
    with _server(release_log=ReleaseLog(str(record))) as base:
        fingerprint, first = _release(base)
        assert first["released"] is True
        status, answer = _post(f"{base}/release/revoke", {"plan_fingerprint": fingerprint, "revoked_by": "ana"})
        assert status == 200 and answer["revoked"] is True and answer["persisted"] is True
        assert _release(base)[1] == {"released": False, "reason": "the approval of this plan was revoked"}
        assert _post(f"{base}/release/revoke", {"plan_fingerprint": "zz", "revoked_by": "ana"})[0] == 400
    lines = [json.loads(line) for line in record.read_text(encoding="utf-8").splitlines()]
    assert [(line["event"], line.get("released")) for line in lines] == [("release", True), ("revoke", None), ("release", False)]
    assert all(line["plan_fingerprint"] == fingerprint and line["at_ms"] > 0 for line in lines)
    with _server(release_log=ReleaseLog(str(record))) as base:
        assert _release(base)[1]["released"] is False


def test_a_release_that_cannot_be_recorded_does_not_happen(tmp_path: Path) -> None:
    with _server(release_log=ReleaseLog(str(tmp_path / "missing" / "releases.jsonl"))) as base:
        answer = _release(base)[1]
        assert answer["released"] is False and "record" in answer["reason"]


def test_the_capabilities_of_the_robot_are_not_for_the_caller_to_skip(tmp_path: Path) -> None:
    with _server() as base:
        goal = "pick the bolt and place it in the bin"
        status, body = _post(f"{base}/decompose", {"goal": goal, "capabilities": ["INSPECT"]})
        assert body["valid"] is False
        # leaving the list out does not make the same plan pass
        assert _release(base, goal)[1]["released"] is False
        assert _release(base, goal, capabilities=["INSPECT"])[1]["released"] is False
    with _server(capabilities=["INSPECT"]) as base:
        assert _release(base, goal)[1]["released"] is False
        assert _release(base, goal, capabilities=["MOVE_TO", "GRIP", "RELEASE", "INSPECT", "WAIT"])[1]["released"] is False
    config = tmp_path / "c.json"
    config.write_text(json.dumps({"plan_approval": {"capabilities": ["INSPECT"], "audit_file": "r.jsonl"}}), encoding="utf-8")
    policy = load_approval_policy(str(config))
    assert policy.capabilities == ["INSPECT"] and policy.audit_file == "r.jsonl"


def test_a_limit_that_could_not_be_checked_is_not_accepted() -> None:
    body = {"steps": [{"primitive": "MOVE_TO", "robot": "r1", "params": {"location": "far"}}],
            "constraints": {"workspace": {"min": [0, 0, 0], "max": [1, 1, 1]}}}
    verdict = simulate_plan(body, SimulationPolicy(enabled=True))
    assert verdict["verdict"] == "incomplete" and verdict["violations"] == [] and "far" in verdict["unchecked"][0]["message"]
