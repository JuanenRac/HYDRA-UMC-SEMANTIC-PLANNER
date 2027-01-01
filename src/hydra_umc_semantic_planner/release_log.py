# =============================================================================
# HYDRA-UMC-SEMANTIC-PLANNER - src/hydra_umc_semantic_planner/release_log.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""What was released or refused, by whom, and what was revoked.

Every decision of `POST /release` and every revocation is one JSON line on stderr (the journal of the service) and, with
`plan_approval.audit_file`, is also appended to that file, which is only ever added to. The revocations of the file are
read back at start. A revocation covers every approval of that plan signed up to that moment.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import threading
import time
from pathlib import Path
from typing import Any


class ReleaseLogError(RuntimeError):
    """The record cannot be read or written: nothing is released on the strength of it."""


class ReleaseLog:
    def __init__(self, path: str = "") -> None:
        self.path = path
        self._lock = threading.Lock()
        self._revoked: dict[str, int] = {}
        if path and Path(path).exists():
            try:
                lines = Path(path).read_text(encoding="utf-8", errors="replace").split("\n")
            except OSError as error:
                raise ReleaseLogError(f"the release record cannot be read: {error}") from error
            for line in lines:
                try:
                    entry = json.loads(line)
                    if entry["event"] == "revoke":
                        self._revoked[str(entry["plan_fingerprint"])] = int(entry["at_ms"])
                except (ValueError, KeyError, TypeError):
                    continue  # a line cut by a power loss

    def _append(self, entry: dict[str, Any]) -> None:
        line = json.dumps(entry, sort_keys=True)
        print(f"[semantic-planner] release-record {line}", file=sys.stderr)
        if not self.path:
            return
        try:
            with self._lock, open(self.path, "a", encoding="utf-8") as handle:
                handle.write(line + "\n")
                handle.flush()
                os.fsync(handle.fileno())
        except OSError as error:
            raise ReleaseLogError(f"the release record cannot be written: {error}") from error

    def decision(self, fingerprint: str, approved_by: str, signature: str, payload: dict[str, Any]) -> None:
        self._append({
            "event": "release", "at_ms": int(time.time() * 1000), "plan_fingerprint": fingerprint, "approved_by": approved_by,
            "approval_sha256": hashlib.sha256(signature.encode("utf-8", "replace")).hexdigest() if signature else "",
            "released": payload.get("released") is True, "reason": str(payload.get("reason", "")),
        })

    def revoke(self, fingerprint: str, revoked_by: str) -> int:
        now = int(time.time() * 1000)
        self._revoked[fingerprint] = now
        self._append({"event": "revoke", "at_ms": now, "plan_fingerprint": fingerprint, "revoked_by": revoked_by})
        return now

    def is_revoked(self, fingerprint: str, issued_at_ms: int | None) -> bool:
        """An approval with no time of signature (unsigned) stays revoked."""
        at = self._revoked.get(fingerprint)
        return at is not None and (issued_at_ms is None or issued_at_ms <= at)
