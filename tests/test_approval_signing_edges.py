# =============================================================================
# HYDRA-UMC-SEMANTIC-PLANNER - tests/test_approval_signing_edges.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0 - see LICENSE
# =============================================================================
"""The refusals of a signed approval: unusable key files, bad validity, every field that does not match, and the Ed25519 keys (with stand-ins for the package)."""
from __future__ import annotations

import sys
import types
from dataclasses import replace
from pathlib import Path

import pytest

from hydra_umc_semantic_planner import approval_signing as signing
from hydra_umc_semantic_planner.approval_signing import (
    CLOCK_SKEW_MS,
    MAX_VALIDITY_MS,
    ApprovalKeyError,
    SignedApproval,
    load_ed25519_key,
    load_key,
    sign_approval,
    verify_approval,
)

KEY = b"k" * 32
FP = "f" * 64
NOW = 1_700_000_000_000


def signed(**changes) -> SignedApproval:
    return replace(sign_approval(KEY, FP, "ana", "robot-1", validity_ms=60_000, now_ms=NOW), **changes)


def check(approval, now=NOW + 1000, fingerprint=FP, robot="robot-1", key=KEY):
    return verify_approval(key, approval, expected_fingerprint=fingerprint, expected_robot_id=robot, now_ms=now)


def test_a_key_file_is_read_stripped_and_must_be_long_enough(tmp_path: Path) -> None:
    good = tmp_path / "good.key"
    good.write_bytes(b"\n" + KEY + b"\r\n")
    assert load_key(good) == KEY
    short = tmp_path / "short.key"
    short.write_bytes(b"x" * 15 + b"\n")
    with pytest.raises(ApprovalKeyError, match="at least"):
        load_key(short)
    with pytest.raises(ApprovalKeyError, match="cannot read"):
        load_key(tmp_path / "none.key")
    with pytest.raises(ApprovalKeyError):
        load_key(tmp_path)  # a folder is not a key


def test_signing_refuses_an_unnamed_robot_or_approver_and_a_validity_out_of_range() -> None:
    for robot, who in (("", "ana"), ("  ", "ana"), ("robot-1", ""), ("robot-1", " ")):
        with pytest.raises(ValueError, match="names"):
            sign_approval(KEY, FP, who, robot, now_ms=NOW)
    for validity in (0, -1, MAX_VALIDITY_MS + 1):
        with pytest.raises(ValueError, match="validity"):
            sign_approval(KEY, FP, "ana", "robot-1", validity_ms=validity, now_ms=NOW)
    top = sign_approval(KEY, FP, "ana", "robot-1", validity_ms=MAX_VALIDITY_MS, now_ms=NOW)
    assert top.expires_at_ms - top.issued_at_ms == MAX_VALIDITY_MS


def test_a_genuine_approval_passes_and_one_instant_before_expiry_still_passes() -> None:
    approval = signed()
    assert check(approval) == (True, "")
    assert check(approval, now=approval.expires_at_ms - 1) == (True, "")
    assert check(approval, now=approval.expires_at_ms) == (False, "the approval has expired")


def test_an_approval_issued_in_the_future_is_refused_beyond_the_clock_skew() -> None:
    approval = signed()
    assert check(approval, now=NOW - CLOCK_SKEW_MS)[0] is True
    assert "future" in check(approval, now=NOW - CLOCK_SKEW_MS - 1)[1]


@pytest.mark.parametrize("name", ["issued_at_ms", "expires_at_ms"])
@pytest.mark.parametrize("value", [0, -5, True, 1.5, "1700000000000", None])
def test_a_time_that_is_not_a_positive_integer_is_refused_before_anything_else(name: str, value: object) -> None:
    ok, why = check(signed(**{name: value}))
    assert not ok and name in why


def test_an_unsigned_or_forged_approval_is_refused() -> None:
    assert check(signed(signature=""))[1] == "the approval is not signed"
    for bad in ("0" * 64, "zz", "é" * 64, signed().signature.upper()):
        assert check(signed(signature=bad))[1] == "the signature of the approval does not match", bad
    assert "does not match" in check(signed(), key=b"j" * 32)[1]


def test_every_signed_field_is_part_of_the_signature() -> None:
    for field, value in (("approved_by", "eve"), ("robot_id", "robot-2"), ("plan_fingerprint", "e" * 64), ("issued_at_ms", NOW + 1), ("expires_at_ms", NOW + 60_001)):
        assert "does not match" in check(signed(**{field: value}))[1], field


def test_the_fields_cannot_swallow_their_neighbours() -> None:
    first = sign_approval(KEY, "ab", "c", "robot-1", now_ms=NOW)
    second = sign_approval(KEY, "a", "bc", "robot-1", now_ms=NOW)
    assert first.signature != second.signature


def test_a_window_longer_than_the_limit_is_refused_even_when_it_is_signed() -> None:
    long = SignedApproval(FP, "ana", "robot-1", NOW, NOW + MAX_VALIDITY_MS + 1)
    import hashlib
    import hmac

    long = replace(long, signature=hmac.new(KEY, signing._message(long), hashlib.sha256).hexdigest())
    assert "window" in check(long)[1]
    backwards = SignedApproval(FP, "ana", "robot-1", NOW, NOW)
    backwards = replace(backwards, signature=hmac.new(KEY, signing._message(backwards), hashlib.sha256).hexdigest())
    assert "window" in check(backwards)[1]


def test_the_plan_and_the_robot_must_be_the_expected_ones() -> None:
    approval = signed()
    assert check(approval, fingerprint="0" * 64) == (False, "the approval is for a different plan")
    assert check(approval, robot="robot-2") == (False, "the approval is for a different robot")
    assert check(approval, robot="") == (False, "the approval is for a different robot")


class FakeKey:
    """What the cryptography package gives for a key: `sign` and `verify` (which raises for a bad signature)."""

    def __init__(self, secret: bytes) -> None:
        self.secret = secret

    def sign(self, message: bytes) -> bytes:
        import hashlib

        return hashlib.sha512(self.secret + message).digest()

    def verify(self, signature: bytes, message: bytes) -> None:
        if signature != self.sign(message):
            raise ValueError("bad signature")


def test_the_asymmetric_branch_signs_and_verifies_through_the_key_object() -> None:
    key = FakeKey(b"one")
    approval = sign_approval(key, FP, "ana", "robot-1", validity_ms=60_000, now_ms=NOW)
    assert check(approval, key=key) == (True, "")
    assert "does not match" in check(approval, key=FakeKey(b"two"))[1]
    assert "does not match" in check(replace(approval, approved_by="eve"), key=key)[1]
    for garbage in ("not hex", "ab", "é"):
        assert "does not match" in check(replace(approval, signature=garbage), key=key)[1]


def fake_cryptography(monkeypatch: pytest.MonkeyPatch, private_class: type, public_class: type, *, loader_error: Exception | None = None, loads: tuple[type, type] | None = None):
    serialization = types.ModuleType("cryptography.hazmat.primitives.serialization")

    def load_private(raw, password=None):
        if loader_error:
            raise loader_error
        return (loads[0] if loads else private_class)()

    def load_public(raw):
        if loader_error:
            raise loader_error
        return (loads[1] if loads else public_class)()

    serialization.load_pem_private_key = load_private  # type: ignore[attr-defined]
    serialization.load_pem_public_key = load_public  # type: ignore[attr-defined]
    ed25519 = types.ModuleType("cryptography.hazmat.primitives.asymmetric.ed25519")
    ed25519.Ed25519PrivateKey = private_class  # type: ignore[attr-defined]
    ed25519.Ed25519PublicKey = public_class  # type: ignore[attr-defined]
    asymmetric = types.ModuleType("cryptography.hazmat.primitives.asymmetric")
    asymmetric.ed25519 = ed25519  # type: ignore[attr-defined]
    primitives = types.ModuleType("cryptography.hazmat.primitives")
    primitives.serialization = serialization  # type: ignore[attr-defined]
    primitives.asymmetric = asymmetric  # type: ignore[attr-defined]
    hazmat = types.ModuleType("cryptography.hazmat")
    hazmat.primitives = primitives  # type: ignore[attr-defined]
    package = types.ModuleType("cryptography")
    package.hazmat = hazmat  # type: ignore[attr-defined]
    for name, module in (("cryptography", package), ("cryptography.hazmat", hazmat), ("cryptography.hazmat.primitives", primitives),
                         ("cryptography.hazmat.primitives.serialization", serialization),
                         ("cryptography.hazmat.primitives.asymmetric", asymmetric), ("cryptography.hazmat.primitives.asymmetric.ed25519", ed25519)):
        monkeypatch.setitem(sys.modules, name, module)


def test_an_ed25519_key_file_is_loaded_as_private_or_public(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    class Private: ...

    class Public: ...

    fake_cryptography(monkeypatch, Private, Public)
    path = tmp_path / "key.pem"
    path.write_bytes(b"-----BEGIN-----")
    assert isinstance(load_ed25519_key(path, private=True), Private)
    assert isinstance(load_ed25519_key(path, private=False), Public)
    with pytest.raises(ApprovalKeyError, match="cannot be read"):
        load_ed25519_key(tmp_path / "none.pem", private=True)


def test_a_pem_that_holds_another_kind_of_key_or_is_damaged_is_refused(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    class Private: ...

    class Public: ...

    path = tmp_path / "key.pem"
    path.write_bytes(b"x")
    fake_cryptography(monkeypatch, Private, Public, loads=(Public, Private))  # the loaders give the wrong class
    with pytest.raises(ApprovalKeyError, match="does not hold an Ed25519 key"):
        load_ed25519_key(path, private=True)
    for error in (ValueError("bad"), TypeError("encrypted")):
        fake_cryptography(monkeypatch, Private, Public, loader_error=error)
        with pytest.raises(ApprovalKeyError, match="private key file cannot be read as PEM"):
            load_ed25519_key(path, private=True)
        with pytest.raises(ApprovalKeyError, match="public key file cannot be read as PEM"):
            load_ed25519_key(path, private=False)


def test_without_the_package_an_ed25519_key_says_what_to_install(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for name in ("cryptography", "cryptography.hazmat", "cryptography.hazmat.primitives", "cryptography.hazmat.primitives.serialization",
                 "cryptography.hazmat.primitives.asymmetric", "cryptography.hazmat.primitives.asymmetric.ed25519"):
        monkeypatch.setitem(sys.modules, name, None)  # an import of it raises ImportError
    with pytest.raises(ApprovalKeyError, match="pip install cryptography"):
        load_ed25519_key(tmp_path / "key.pem", private=True)
    with pytest.raises(ApprovalKeyError, match="cryptography"):
        load_ed25519_key(tmp_path / "key.pem", private=False)
