# =============================================================================
# HYDRA-UMC-SEMANTIC-PLANNER - src/hydra_umc_semantic_planner/main.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0 - see LICENSE
# =============================================================================
"""Entry point for HYDRA-UMC-SEMANTIC-PLANNER.

Bare invocation prints identity/version/role, unchanged from the
scaffolding stage. The real v0 work lives behind two subcommands: real
rule-based task decomposition (decompose.py) and real rule-based
semantic error recovery over structured failure codes (recovery.py) -
neither is the local-LLM reasoning the README's own roadmap describes.
"""
from __future__ import annotations

import argparse
import ipaddress
import json
import os
import sys

from . import __version__
from .health_route import health_open_requested
from .server_identity import identity_key_from
from .api import SemanticPlannerServer
from .approval_policy import CONFIG_ENV, ApprovalConfigError, load_approval_policy
from .approval_signing import ED25519, ApprovalKeyError, load_ed25519_key, load_key, sign_approval
from .decompose import decompose_goal
from .docs_qa import DocsQaClient, DocsQaConfigError, load_docs_qa_policy
from .recovery_export import ExportConfigError, RecoveryExporter
from .failure_memory import FailureMemory, FailureMemoryConfigError, load_memory_policy
from .plan_simulation import SimulationConfigError, load_simulation_policy
from .plan_trajectory import ReplicaClient, TrajectoryConfigError, load_trajectory_policy
from .grasp_verification import GraspVerificationConfigError, load_grasp_policy
from .recovery import FailureContext, PolicyError, load_policy, propose_recovery
from .release_log import ReleaseLog, ReleaseLogError
from .safety_gate import SafetyGate, SafetyGateConfigError, load_gate_policy
from .target_visibility import TargetVisibility, TargetVisibilityConfigError, load_visibility_policy
from .symbolic import SymbolicConfigError, load_symbolic_policy
from .validation import validate_plan
from .voice_intents import VoiceIntentConfigError, load_voice_policy

PROJECT_NAME = "HYDRA-UMC-SEMANTIC-PLANNER"
ROLE = (
    "Semantic Planner (Hailo-10) - decomposes high-level goals into "
    "robotic primitives and recovers from execution failures."
)


def _print_identity() -> None:
    print(f"{PROJECT_NAME} v{__version__}")
    print(ROLE)


# Exit status for a goal that did not decompose: 0 is a plan, 1 a failed validation.
EXIT_NO_PLAN = 3


def _run_decompose(goal: str) -> int:
    plan = decompose_goal(goal)
    if plan is None:
        print(f'No matching task template for: "{goal}"')
        print("(v0 is a real rule-based planner over a small template vocabulary - an honest miss, not a guess.)")
        return EXIT_NO_PLAN

    issues = validate_plan(plan)
    if issues:
        # A real, honest refusal: never hand off a plan that fails its
        # own preconditions as if it were execution-ready. decompose_goal()
        # never actually produces one of these today (its templates
        # always fill the right params) - this is the contract a future
        # LLM-based planner (this project's own roadmap) would have to
        # satisfy, since it cannot guarantee well-formed params the way a
        # fixed template can.
        print(f'Plan for: "{goal}" FAILED precondition validation:')
        for issue in issues:
            print(f"  step {issue.step_index} ({issue.primitive}): {issue.issue}")
        return 1

    print(f'Plan for: "{goal}"')
    for index, step in enumerate(plan.steps, start=1):
        params = ", ".join(f"{key}={value}" for key, value in step.params.items())
        print(f"  {index}. {step.primitive}({params})")
    return 0


def _run_recover(component: str, error_code: str, detail: str, config: str | None = None, repeatable: bool = False) -> int:
    try:
        policy = load_policy(config)
    except PolicyError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    failure = FailureContext(component=component, error_code=error_code, detail=detail, repeatable=repeatable)
    strategy = propose_recovery(failure, policy)
    print(f"Failure: {component} reported {error_code}" + (f" ({detail})" if detail else ""))
    print(f"Recovery: {strategy.action} - {strategy.reason}")
    return 0


def _is_loopback(addr: str) -> bool:
    if addr.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(addr).is_loopback
    except ValueError:
        return False


def _run_serve(
    addr: str, port: int, approval_key_file: str | None = None, robot_id: str = "", config: str | None = None, health_open: bool = False,
    identity_key_file: str | None = None, allow_open_network: bool = False,
) -> int:
    try:
        identity_key = identity_key_from(identity_key_file)
        policy = load_policy(config)
        simulation = load_simulation_policy(config)
        trajectory = load_trajectory_policy(config)
        replica = ReplicaClient.from_policy(trajectory)
        gate = SafetyGate.from_policy(load_gate_policy(config))
        visibility = TargetVisibility.from_policy(load_visibility_policy(config))
        grasp = load_grasp_policy(config)
        voice = load_voice_policy(config)
        symbolic = load_symbolic_policy(config)
        memory_policy = load_memory_policy(config)
        approval_policy = load_approval_policy(config)
        docs_qa = DocsQaClient.from_policy(load_docs_qa_policy(config))
        release_log = ReleaseLog(approval_policy.audit_file)
    except (
        ReleaseLogError,
        PolicyError, SimulationConfigError, TrajectoryConfigError, SafetyGateConfigError, VoiceIntentConfigError, SymbolicConfigError, FailureMemoryConfigError,
        ExportConfigError, ApprovalConfigError, DocsQaConfigError, TargetVisibilityConfigError, GraspVerificationConfigError,
    ) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    if identity_key is None and not _is_loopback(addr) and not allow_open_network:
        print(
            f"error: listening on {addr} without an identity would let anyone on the network use the planner: give "
            "--identity-key-file, listen on 127.0.0.1, or accept it with --allow-open-network",
            file=sys.stderr,
        )
        return 2
    # With nothing configured at all the planner still proposes; it starts and refuses every release.
    unconfigured = not (config or os.environ.get(CONFIG_ENV) or approval_key_file or robot_id)
    # Approvals are signed unless the configuration switches that off (development only). The command line can name the key and the robot.
    key_file = approval_key_file or approval_policy.key_file
    robot_id = robot_id or approval_policy.robot_id
    require_signed = approval_policy.require_signed or bool(approval_key_file)
    approval_key = None
    if require_signed:
        try:
            if not robot_id.strip():
                raise ApprovalKeyError("a signed approval is for one robot: set plan_approval.robot_id (or --robot-id)")
            if not key_file:
                raise ApprovalKeyError("signed approvals need a key: set plan_approval.key_file (or --approval-key-file), or set plan_approval.require_signed to false for development")
            approval_key = (
                load_ed25519_key(key_file, private=False) if approval_policy.algorithm == ED25519 else load_key(key_file)
            )
        except ApprovalKeyError as error:
            if (approval_policy.start_without_key or unconfigured) and not approval_key_file:
                print(f"[semantic-planner] warning: {error}; every release is refused until the key is in place", file=sys.stderr)
            else:
                print(f"error: {error}", file=sys.stderr)
                return 2
    memory = FailureMemory(memory_policy) if memory_policy.enabled else None
    exporter = None
    if memory is not None:
        try:
            exporter = RecoveryExporter.from_policy(memory_policy.export)
        except ExportConfigError as error:
            print(f"error: {error}", file=sys.stderr)
            return 2
    if memory is not None and exporter is not None:
        if memory_policy.export.load_on_start:
            added = memory.merge_failures(exporter.load(memory_policy.ttl_s, memory_policy.max_entries))
            print(f"[semantic-planner] recovery memory: {added} failures read back from the data lake, {exporter.ignored_on_load} records ignored")
        memory.exporter = exporter
        exporter.start()
    server = SemanticPlannerServer((addr, port), ROLE, approval_key, robot_id, policy, simulation, gate, voice, symbolic, memory, require_signed=require_signed, require_identity=approval_policy.require_identity, single_use=approval_policy.single_use, settings_file=(config or os.environ.get("HYDRA_UMC_SEMANTIC_PLANNER_CONFIG") or None), trajectory=trajectory, replica=replica, docs_qa=docs_qa, target_visibility=visibility, grasp=grasp, release_log=release_log, capabilities=approval_policy.capabilities)
    print(f"[semantic-planner] HTTP API listening on {addr}:{port}")
    print("[semantic-planner] POST /decompose, POST /recover, POST /release, GET /stats")
    if simulation.enabled:
        print("[semantic-planner] POST /plan/simulate (dry run, executes nothing)")
    if docs_qa is not None:
        print(f"[semantic-planner] POST /recover also carries what the documentation says about the code ({docs_qa.policy.url}; advice only, it never changes the action)")
    if trajectory.enabled:
        print("[semantic-planner] POST /plan/trajectory-check (the plan as a trajectory, checked by the physics replica; executes nothing)")
    if voice.enabled:
        print("[semantic-planner] POST /voice/intent (an intent of the voice service becomes a proposal, never an order)")
    if symbolic.enabled:
        print("[semantic-planner] decompose_goal() takes its steps from a verified symbolic search (it only proposes)")
    if memory is not None:
        print("[semantic-planner] POST /recover/outcome (bounded, expiring memory that can only make a recovery more cautious)")
    if gate is not None:
        print("[semantic-planner] POST /release also needs the safety service to say READY (a plan is never released otherwise)")
    if require_signed:
        print(f"[semantic-planner] POST /release needs an approval signed for robot {robot_id!r}")
    else:
        print("[semantic-planner] warning: plan_approval.require_signed is false (development): the approval is the words of the request", file=sys.stderr)
    server.identity_key = identity_key
    if approval_policy.require_identity:
        print("[semantic-planner] POST /release needs the signed token of an operator of HYDRA-UMC-SERVER" + ("" if identity_key is not None else " (no --identity-key-file: every release is refused until it is given)"))
    else:
        print("[semantic-planner] warning: plan_approval.require_identity is false: the person who approves is the words of the request", file=sys.stderr)
    if identity_key is not None:
        print("[semantic-planner] tokens of HYDRA-UMC-SERVER accepted: every route needs an identity, and a viewer may read but not change")
    try:
        server.health_open = health_open_requested(health_open)
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        if exporter is not None:
            exporter.stop()
        print("[semantic-planner] shutting down")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="hydra-umc-semantic-planner", description=ROLE)
    subparsers = parser.add_subparsers(dest="command")

    decompose_parser = subparsers.add_parser(
        "decompose", help="Real rule-based task decomposition into robotic primitives."
    )
    decompose_parser.add_argument("goal", help="High-level goal, e.g. \"assemble the pcb\".")

    recover_parser = subparsers.add_parser(
        "recover", help="Real rule-based semantic recovery for a structured failure code."
    )
    recover_parser.add_argument("--component", required=True, help="Component that reported the failure.")
    recover_parser.add_argument("--error-code", required=True, help="Structured error code (e.g. TIMEOUT).")
    recover_parser.add_argument("--detail", default="", help="Optional human-readable detail.")
    recover_parser.add_argument("--repeatable", action="store_true", help="The step that timed out can be run a second time without harm; without this a TIMEOUT escalates to the operator.")
    recover_parser.add_argument("--config", default=None, help="Configuration file with the recovery policy (default: the file named by HYDRA_UMC_SEMANTIC_PLANNER_CONFIG, else the safe defaults).")

    serve_parser = subparsers.add_parser(
        "serve",
        help="Run decompose/recover as a JSON/HTTP API (POST /decompose, POST /recover) "
             "- the exact same functions the CLI subcommands above already run.",
    )
    serve_parser.add_argument("--config", default=None, help="Configuration file with the recovery policy (default: the file named by HYDRA_UMC_SEMANTIC_PLANNER_CONFIG, else the safe defaults).")
    serve_parser.add_argument("--addr", default="127.0.0.1", help="address to bind the HTTP API to")
    serve_parser.add_argument("--identity-key-file", default=None, help="file with the signing key of HYDRA-UMC-SERVER (its JWT_SECRET): a valid token of the SERVER is then accepted, every route (GET /health and GET /stats too) demands an identity and a viewer may read but not change (off by default; or set HYDRA_UMC_SEMANTIC_PLANNER_IDENTITY_KEY_FILE)")
    serve_parser.add_argument("--health-open", action="store_true", help="answer GET /health (open to loopback, to other callers only with the bearer token); closed by default, or set HYDRA_UMC_SEMANTIC_PLANNER_HEALTH_OPEN=1")
    serve_parser.add_argument("--port", type=int, default=8109, help="port for the HTTP API")
    serve_parser.add_argument("--allow-open-network", action="store_true", help="listen beyond this machine without --identity-key-file (an isolated network only)")

    serve_parser.add_argument(
        "--approval-key-file", default=None,
        help="file with the key that verifies approvals (default: plan_approval.key_file). POST /release only releases a plan "
             "whose approval is signed, current and for the robot (signed is the default; plan_approval.require_signed=false is for development only)",
    )
    serve_parser.add_argument("--robot-id", default="", help="the robot this service releases plans for (default: plan_approval.robot_id)")

    sign_parser = subparsers.add_parser(
        "sign-approval",
        help="Sign the approval of the plan of a goal, for POST /release of a service started with --approval-key-file.",
    )
    sign_parser.add_argument("goal", help="The goal whose plan is approved.")
    sign_parser.add_argument("--approved-by", required=True, help="Who approves the plan.")
    sign_parser.add_argument("--robot-id", required=True, help="The robot the approval is for.")
    sign_parser.add_argument("--key-file", required=True, help="File with the signing key (HMAC-SHA256: the shared key; Ed25519: the PEM private key).")
    sign_parser.add_argument("--algorithm", default="HMAC-SHA256", choices=["HMAC-SHA256", "Ed25519"], help="How the approval is signed; the service must verify with the same one.")
    sign_parser.add_argument("--valid-seconds", type=int, default=300, help="How long the approval is valid (default 300, at most 3600).")

    return parser


def _run_sign(args: argparse.Namespace) -> int:
    from .approval import propose

    plan = decompose_goal(args.goal)
    if plan is None:
        print(f'error: no plan for "{args.goal}"', file=sys.stderr)
        return 1
    try:
        key = load_ed25519_key(args.key_file, private=True) if args.algorithm == ED25519 else load_key(args.key_file)
        signed = sign_approval(
            key, propose(plan).fingerprint, args.approved_by, args.robot_id, validity_ms=args.valid_seconds * 1000
        )
    except (ApprovalKeyError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps({
        "goal": args.goal, "plan_fingerprint": signed.plan_fingerprint, "approved_by": signed.approved_by,
        "robot_id": signed.robot_id, "issued_at_ms": signed.issued_at_ms, "expires_at_ms": signed.expires_at_ms,
        "signature": signed.signature,
    }, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "decompose":
        return _run_decompose(args.goal)
    if args.command == "recover":
        return _run_recover(args.component, args.error_code, args.detail, args.config, args.repeatable)
    if args.command == "serve":
        return _run_serve(args.addr, args.port, args.approval_key_file, args.robot_id, args.config, health_open=args.health_open, identity_key_file=args.identity_key_file, allow_open_network=args.allow_open_network)
    if args.command == "sign-approval":
        return _run_sign(args)

    _print_identity()
    return 0


if __name__ == "__main__":
    sys.exit(main())
