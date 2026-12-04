# =============================================================================
# HYDRA-UMC-SEMANTIC-PLANNER - tests/test_huge_integers.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0 - see LICENSE
# =============================================================================
"""JSON allows an integer of any size: one too large for a float is refused by each reader, never an overflow error."""
from __future__ import annotations

import pytest

from hydra_umc_semantic_planner import grasp_verification, plan_simulation, server_identity
from hydra_umc_semantic_planner.finite import is_finite

HUGE = 10**400
KEY = b"k" * 32


def test_the_helper_agrees_with_isfinite_and_does_not_overflow() -> None:
    assert is_finite(0) and is_finite(-2.5)
    assert not is_finite(float("nan")) and not is_finite(float("inf")) and not is_finite(HUGE) and not is_finite(-HUGE)


def test_a_number_of_a_plan_request_and_a_window_of_the_grasp_check_are_refused() -> None:
    with pytest.raises(plan_simulation.PlanRequestError):
        plan_simulation._number(HUGE, "x")
    with pytest.raises(grasp_verification.GraspVerificationConfigError):
        grasp_verification._window("force", [0, HUGE])


def test_a_signed_token_with_an_expiry_that_does_not_fit_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    real = server_identity._json_part

    def with_huge_expiry(segment: str) -> dict:
        part = real(segment)
        return {**part, "exp": HUGE} if "exp" in part else part

    token = server_identity.sign_token(KEY, now=1_700_000_000)
    assert server_identity.verify_token(token, KEY, now=1_700_000_001).role == "viewer"
    monkeypatch.setattr(server_identity, "_json_part", with_huge_expiry)
    with pytest.raises(server_identity.IdentityError, match="no expiry"):
        server_identity.verify_token(token, KEY, now=1_700_000_001)
