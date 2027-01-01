# =============================================================================
# HYDRA-UMC-SEMANTIC-PLANNER - src/hydra_umc_semantic_planner/release_proof.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0 - see LICENSE
# =============================================================================
"""The proof of a release that the orchestrator and the job dispatcher check: which task, who approved it and until when.

HMAC-SHA256 with a key of the installation named by HYDRA_UMC_RELEASE_KEY_FILE. With no key no proof is made, and the
consumers refuse an operation that requires an approval.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import time

from .approval_signing import DEFAULT_VALIDITY_MS, ApprovalKeyError, load_key

RELEASE_KEY_ENV = "HYDRA_UMC_RELEASE_KEY_FILE"


def sign_release(key: bytes, operation_id: str, fingerprint: str, approved_by: str, expires_at_ms: int) -> str:
    parts = ("hydra-umc-release-proof-v1", operation_id, fingerprint, approved_by, str(expires_at_ms))
    message = b"".join(str(len(p.encode("utf-8"))).encode("ascii") + b":" + p.encode("utf-8") for p in parts)
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def release_proof(
    operation_id: str, fingerprint: str, approved_by: str, *, not_after_ms: int | None = None, now_ms: int | None = None
) -> dict | None:
    """The proof for this task, or None when no usable key is configured. It never outlives the approval it comes from."""
    path = os.environ.get(RELEASE_KEY_ENV, "")
    if not path:
        return None
    try:
        key = load_key(path)
    except ApprovalKeyError:
        return None
    expires = (int(time.time() * 1000) if now_ms is None else now_ms) + DEFAULT_VALIDITY_MS
    if not_after_ms is not None:
        expires = min(expires, not_after_ms)
    return {
        "operation_id": operation_id,
        "plan_fingerprint": fingerprint,
        "approved_by": approved_by,
        "expires_at_ms": expires,
        "signature": sign_release(key, operation_id, fingerprint, approved_by, expires),
    }
