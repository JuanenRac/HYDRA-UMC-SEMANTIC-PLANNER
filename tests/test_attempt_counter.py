# =============================================================================
# HYDRA-UMC-SEMANTIC-PLANNER - tests/test_attempt_counter.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""The service counts the attempts itself, so a caller that never raises its count does not get a retry for ever."""
from __future__ import annotations

import json
import threading
import unittest
import urllib.request

from hydra_umc_semantic_planner.api import SemanticPlannerServer
from hydra_umc_semantic_planner.recovery import ESCALATE_TO_OPERATOR, RETRY, TIMEOUT, AttemptCounter, PolicyError, RecoveryPolicy


class CounterTests(unittest.TestCase):
    def test_it_counts_by_component_and_code_and_forgets_after_the_window(self) -> None:
        now = [0.0]
        counter = AttemptCounter(10.0, clock=lambda: now[0])
        self.assertEqual([counter.count("arm", TIMEOUT), counter.count("arm", TIMEOUT)], [1, 2])
        self.assertEqual(counter.count("gripper", TIMEOUT), 1)
        now[0] = 11.0
        self.assertEqual(counter.count("arm", TIMEOUT), 1)
        counter.forget("arm", TIMEOUT)
        self.assertEqual(counter.count("arm", TIMEOUT), 1)

    def test_it_can_be_switched_off_and_is_bounded(self) -> None:
        off = AttemptCounter(0.0)
        self.assertEqual([off.count("arm", TIMEOUT) for _ in range(3)], [1, 1, 1])
        small = AttemptCounter(10.0, max_keys=2)
        for name in ("a", "b", "c"):
            small.count(name, TIMEOUT)
        self.assertEqual(small.count("a", TIMEOUT), 1)

    def test_the_window_is_checked(self) -> None:
        for bad in (-1, 100_000, True, "600"):
            with self.subTest(bad=bad), self.assertRaises(PolicyError):
                RecoveryPolicy(attempt_window_s=bad)  # type: ignore[arg-type]


class ServiceTests(unittest.TestCase):
    def test_the_same_report_with_attempt_1_is_escalated_the_second_time(self) -> None:
        server = SemanticPlannerServer(("127.0.0.1", 0), "all")
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        def recover() -> str:
            body = json.dumps({"component": "arm", "error_code": TIMEOUT, "attempt": 1, "repeatable": True}).encode()
            request = urllib.request.Request(f"http://127.0.0.1:{server.server_address[1]}/recover", data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(request, timeout=5) as response:
                return json.load(response)["action"]

        self.assertEqual([recover(), recover(), recover()], [RETRY, ESCALATE_TO_OPERATOR, ESCALATE_TO_OPERATOR])


if __name__ == "__main__":
    unittest.main()
