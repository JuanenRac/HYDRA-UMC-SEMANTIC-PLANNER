import json
import os
import tempfile
import threading
import urllib.request
import unittest
from pathlib import Path
from unittest import mock

from hydra_umc_semantic_planner.api import SemanticPlannerServer
from hydra_umc_semantic_planner.approval import propose
from hydra_umc_semantic_planner.approval_signing import sign_approval
from hydra_umc_semantic_planner.decompose import decompose_goal
from hydra_umc_semantic_planner.release_proof import RELEASE_KEY_ENV, release_proof, sign_release

KEY = b"release-key-of-the-test-0123456789"


class ReleaseProofTest(unittest.TestCase):
    def test_the_signature_matches_the_common_vector(self):
        # The same vector is checked by the orchestrator and by the job dispatcher.
        self.assertEqual(sign_release(KEY, "plan-a", "f1", "ana", 1000), "4a3fd608cf4bc972c9ecaf85a5331f19e4827e82788ec799b7049c90c9a6279c")

    def test_without_a_key_there_is_no_proof(self):
        with mock.patch.dict(os.environ, {RELEASE_KEY_ENV: ""}):
            self.assertIsNone(release_proof("plan-a", "f1", "ana"))

    def test_the_proof_names_task_person_and_expiry_and_does_not_outlive_the_approval(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "release.key"
            path.write_bytes(KEY + b"\n")
            with mock.patch.dict(os.environ, {RELEASE_KEY_ENV: str(path)}):
                proof = release_proof("plan-a", "f1", "ana", not_after_ms=2000, now_ms=1000)
        self.assertEqual((proof["operation_id"], proof["approved_by"], proof["expires_at_ms"]), ("plan-a", "ana", 2000))
        self.assertEqual(proof["signature"], sign_release(KEY, "plan-a", "f1", "ana", 2000))

    def test_the_release_route_answers_the_proof_of_the_operation_it_is_given(self):
        server = SemanticPlannerServer(("127.0.0.1", 0), "test role", KEY, "robot-1")
        plan = decompose_goal("inspect the weld", server.symbolic)
        fingerprint = propose(plan).fingerprint
        approval = sign_approval(KEY, fingerprint, "ana", "robot-1", validity_ms=60_000)
        body = {"goal": "inspect the weld", "approved_by": "ana", "plan_fingerprint": fingerprint, "robot_id": "robot-1",
                "signature": approval.signature, "issued_at_ms": approval.issued_at_ms,
                "expires_at_ms": approval.expires_at_ms, "operation_id": "plan-a"}
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "release.key"
                path.write_bytes(KEY)
                with mock.patch.dict(os.environ, {RELEASE_KEY_ENV: str(path)}):
                    request = urllib.request.Request(
                        f"http://127.0.0.1:{server.server_address[1]}/release", data=json.dumps(body).encode(), method="POST"
                    )
                    with urllib.request.urlopen(request, timeout=5) as response:
                        answer = json.loads(response.read())
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)
        self.assertTrue(answer["released"], answer)
        self.assertEqual(answer["approval_proof"]["operation_id"], "plan-a")
        self.assertLessEqual(answer["approval_proof"]["expires_at_ms"], approval.expires_at_ms)


if __name__ == "__main__":
    unittest.main()
