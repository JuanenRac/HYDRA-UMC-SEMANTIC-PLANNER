# =============================================================================
# HYDRA-UMC-SEMANTIC-PLANNER - tests/test_recovery.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0 - see LICENSE
# =============================================================================
from __future__ import annotations

from hydra_umc_semantic_planner.recovery import (
    ABORT,
    ESCALATE_TO_OPERATOR,
    ESTOP_ACTIVE,
    GRIP_LOST_SEAL,
    INCREASE_PRESSURE,
    INVALID_STATE,
    RETRY,
    SWAP_TOOL,
    TIMEOUT,
    TOOL_INCOMPATIBLE,
    FailureContext,
    propose_recovery,
)


def test_grip_lost_seal_increases_pressure() -> None:
    strategy = propose_recovery(FailureContext(component="gripper", error_code=GRIP_LOST_SEAL))

    assert strategy.action == INCREASE_PRESSURE


def test_a_timeout_retries_only_when_the_caller_says_the_step_can_be_repeated() -> None:
    assert propose_recovery(FailureContext(component="mcu", error_code=TIMEOUT)).action == ESCALATE_TO_OPERATOR
    assert propose_recovery(FailureContext(component="mcu", error_code=TIMEOUT, repeatable=True)).action == RETRY


def test_tool_incompatible_swaps_tool() -> None:
    strategy = propose_recovery(FailureContext(component="urtc", error_code=TOOL_INCOMPATIBLE))

    assert strategy.action == SWAP_TOOL


def test_invalid_state_aborts() -> None:
    strategy = propose_recovery(FailureContext(component="arm", error_code=INVALID_STATE))

    assert strategy.action == ABORT


def test_estop_active_never_auto_retries() -> None:
    # Real safety rule: a physical E-STOP is never silently cleared by
    # this planner - it must always escalate to a human.
    strategy = propose_recovery(FailureContext(component="mcu", error_code=ESTOP_ACTIVE))

    assert strategy.action == ESCALATE_TO_OPERATOR


def test_unknown_error_code_escalates_conservatively() -> None:
    strategy = propose_recovery(FailureContext(component="arm", error_code="SOMETHING_NEW"))

    assert strategy.action == ESCALATE_TO_OPERATOR
    assert "SOMETHING_NEW" in strategy.reason


def test_a_repeated_timeout_escalates_instead_of_retrying_forever():
    from hydra_umc_semantic_planner.recovery import ESCALATE_TO_OPERATOR, RETRY, TIMEOUT, FailureContext, propose_recovery

    assert propose_recovery(FailureContext("arm", TIMEOUT, repeatable=True)).action == RETRY
    assert propose_recovery(FailureContext("arm", TIMEOUT, attempt=2, repeatable=True)).action == ESCALATE_TO_OPERATOR


def test_gripper_pressure_is_only_raised_a_bounded_number_of_times():
    from hydra_umc_semantic_planner.recovery import (
        ESCALATE_TO_OPERATOR,
        GRIP_LOST_SEAL,
        INCREASE_PRESSURE,
        FailureContext,
        propose_recovery,
    )

    assert propose_recovery(FailureContext("grip", GRIP_LOST_SEAL, attempt=3)).action == INCREASE_PRESSURE
    assert propose_recovery(FailureContext("grip", GRIP_LOST_SEAL, attempt=4)).action == ESCALATE_TO_OPERATOR


def test_out_of_range_aborts_by_default() -> None:
    from hydra_umc_semantic_planner.recovery import OUT_OF_RANGE

    assert propose_recovery(FailureContext("arm", OUT_OF_RANGE)).action == ABORT


def test_out_of_range_keeps_the_earlier_contract_when_the_configuration_asks_for_it(tmp_path) -> None:
    import json

    from hydra_umc_semantic_planner.recovery import OUT_OF_RANGE, load_policy

    config = tmp_path / "planner.json"
    config.write_text(json.dumps({"recovery": {"out_of_range_action": "swap_tool"}}), encoding="utf-8")
    policy = load_policy(config)

    assert propose_recovery(FailureContext("arm", OUT_OF_RANGE), policy).action == SWAP_TOOL
    assert propose_recovery(FailureContext("arm", OUT_OF_RANGE)).action == ABORT


def test_the_policy_file_is_read_from_the_environment_and_rejects_unknown_actions(tmp_path, monkeypatch) -> None:
    import json

    import pytest

    from hydra_umc_semantic_planner.recovery import CONFIG_ENV, PolicyError, load_policy

    config = tmp_path / "planner.json"
    config.write_text(json.dumps({"recovery": {"out_of_range_action": "RETRY"}}), encoding="utf-8")
    monkeypatch.setenv(CONFIG_ENV, str(config))
    with pytest.raises(PolicyError):
        load_policy()
    config.write_text("{}", encoding="utf-8")
    assert load_policy().out_of_range_action == ABORT
    with pytest.raises(PolicyError):
        load_policy(tmp_path / "missing.json")
