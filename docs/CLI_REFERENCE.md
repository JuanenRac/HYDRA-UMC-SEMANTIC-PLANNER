# HYDRA-UMC-SEMANTIC-PLANNER — CLI Reference

`hydra-umc-semantic-planner` is a Python console script
(`src/hydra_umc_semantic_planner/main.py`, installed as an entry point
via `pyproject.toml`). Real v0 is two rule-based (not local-LLM) engines:
`decompose` turns a high-level goal into a sequence of robotic
primitives over a small known template vocabulary, and `recover`
proposes a recovery strategy for a structured MCU-adapter failure code
via an explicit lookup table. The local-LLM reasoning the project
README's own roadmap describes isn't wired up yet — both subcommands are
real, testable kernels a future LLM-based planner can replace behind the
same function contracts. Every example below was captured from a real
run of the installed CLI — not written from memory.

## Usage

```
$ hydra-umc-semantic-planner -h
usage: hydra-umc-semantic-planner [-h] {decompose,recover,serve} ...

Semantic Planner (Hailo-10) - decomposes high-level goals into robotic
primitives and recovers from execution failures.

positional arguments:
  {decompose,recover,serve}
    decompose          Real rule-based task decomposition into robotic
                       primitives.
    recover            Real rule-based semantic recovery for a structured
                       failure code.
    serve              Run 'decompose'/'recover' as a JSON/HTTP API - the
                       exact same decompose_goal()/validate_plan()/
                       propose_recovery() functions the CLI already runs.

options:
  -h, --help           show this help message and exit
```

Bare invocation (no subcommand) prints identity/version/role and exits `0`:

```
$ hydra-umc-semantic-planner
HYDRA-UMC-SEMANTIC-PLANNER v0.1.2
Semantic Planner (Hailo-10) - decomposes high-level goals into robotic primitives and recovers from execution failures.
```

## Commands

### `decompose <goal>`

```
$ hydra-umc-semantic-planner decompose -h
usage: hydra-umc-semantic-planner decompose [-h] goal

positional arguments:
  goal        High-level goal, e.g. "assemble the pcb".

options:
  -h, --help  show this help message and exit
```

Three real templates are matched by keyword, first match wins:
`assemble` (contains "assemble"), `pick_and_place` (contains "pick" ...
"place"), and `inspect` (contains "inspect"). The target is a real,
simple heuristic — the goal's **last** word:

```
$ hydra-umc-semantic-planner decompose "assemble the pcb"
Plan for: "assemble the pcb"
  1. MOVE_TO(location=pickup)
  2. GRIP(target=pcb)
  3. MOVE_TO(location=assembly_point)
  4. RELEASE(target=pcb)
```

```
$ hydra-umc-semantic-planner decompose "inspect the weld"
Plan for: "inspect the weld"
  1. MOVE_TO(location=weld)
  2. INSPECT(target=weld)
```

The object is read from the words that follow the verb (an optional article is skipped), and for a pick-and-place goal the destination is read after `place`:

```
$ hydra-umc-semantic-planner decompose "pick up the bolt and place it in the bin"
Plan for: "pick up the bolt and place it in the bin"
  1. MOVE_TO(location=pickup)
  2. GRIP(target=bolt)
  3. MOVE_TO(location=bin)
  4. RELEASE(target=bolt)
```

A goal that is negated or cancelled ("do not pick ...", "never assemble ..."), that fits more than one template, that has no object ("assemble it") or that is longer than 512 characters returns no plan.

**A real, honest miss** — a goal outside the small known vocabulary
returns no plan rather than guessing one, and exits `3`:

```
$ hydra-umc-semantic-planner decompose "make me a sandwich"
No matching task template for: "make me a sandwich"
(v0 is a real rule-based planner over a small template vocabulary - an honest miss, not a guess.)
```

### `recover --component COMPONENT --error-code ERROR_CODE [--detail DETAIL] [--config FILE]`

```
$ hydra-umc-semantic-planner recover -h
usage: hydra-umc-semantic-planner recover [-h] --component COMPONENT
                                          --error-code ERROR_CODE
                                          [--detail DETAIL]

options:
  -h, --help            show this help message and exit
  --component COMPONENT
                        Component that reported the failure.
  --error-code ERROR_CODE
                        Structured error code (e.g. TIMEOUT).
  --detail DETAIL       Optional human-readable detail.
```

`--error-code` is looked up in a real, explicit table covering the MCU
adapter's real error vocabulary (`INVALID_STATE`, `OUT_OF_RANGE`,
`ESTOP_ACTIVE`, `TOOL_INCOMPATIBLE`, `TIMEOUT`, `UNSUPPORTED`) plus one
domain-specific gripper failure mode (`GRIP_LOST_SEAL`).

`--config FILE` (also `serve --config FILE`, or the variable
`HYDRA_UMC_SEMANTIC_PLANNER_CONFIG`) names the recovery policy; see
`docs/RECOVERY_CONTRACT.md`. `OUT_OF_RANGE` is aborted by default.

A transient failure gets a safe retry:

```
$ hydra-umc-semantic-planner recover --component gripper_mcu --error-code TIMEOUT
Failure: gripper_mcu reported TIMEOUT
Recovery: RETRY - no response within the deadline - a single retry is safe
```

`--detail` is optional, and appears in parentheses when given:

```
$ hydra-umc-semantic-planner recover --component gripper --error-code GRIP_LOST_SEAL --detail "vacuum dropped below 40kPa"
Failure: gripper reported GRIP_LOST_SEAL (vacuum dropped below 40kPa)
Recovery: INCREASE_PRESSURE - vacuum seal lost - increasing gripper pressure before a retry
```

A real physical E-STOP is never auto-cleared by this planner — it always
escalates to a human, matching the ecosystem's own safety rule that no
software layer overrides a physical safety condition:

```
$ hydra-umc-semantic-planner recover --component base_mcu --error-code ESTOP_ACTIVE
Failure: base_mcu reported ESTOP_ACTIVE
Recovery: ESCALATE_TO_OPERATOR - a physical E-STOP is active - never auto-cleared by this planner
```

An error code outside the known table gets the same conservative
default — escalate, never a silent retry loop:

```
$ hydra-umc-semantic-planner recover --component arm_mcu --error-code WARP_CORE_BREACH
Failure: arm_mcu reported WARP_CORE_BREACH
Recovery: ESCALATE_TO_OPERATOR - unrecognized error code: WARP_CORE_BREACH
```

A real usage error — a missing required flag, argparse's own error path
(exit code `2`):

```
$ hydra-umc-semantic-planner recover --component gripper
usage: hydra-umc-semantic-planner recover [-h] --component COMPONENT
                                          --error-code ERROR_CODE
                                          [--detail DETAIL]
hydra-umc-semantic-planner recover: error: the following arguments are required: --error-code
$ echo $?
2
```

### `serve [--addr ADDR] [--port PORT]`

```
$ hydra-umc-semantic-planner serve -h
usage: hydra-umc-semantic-planner serve [-h] [--addr ADDR] [--port PORT]

options:
  -h, --help   show this help message and exit
  --addr ADDR  address to bind the HTTP API to (default: 127.0.0.1)
  --port PORT  port for the HTTP API (default: 8109)
```

Runs the exact same `decompose_goal()`/`validate_plan()`/
`propose_recovery()` functions as `decompose`/`recover`, over a plain
stdlib `http.server` JSON API. Binds to loopback (`127.0.0.1:8109`) by
default, matching the `systemd/hydra-umc-semantic-planner.service` unit.

* **`GET /stats`** — `{"role": "..."}`, a liveness/identity check.
* **`POST /plan/simulate`** — only when `plan_simulation.enabled` is `true` in the configuration file (otherwise `404`). A dry run of a list of steps against declared constraints on a simulated clock; answers a verdict with every broken rule and a suggestion, and executes nothing. See `PLAN_SIMULATION.md`.
* **`POST /plan/trajectory-check`** — only when `plan_trajectory.enabled` is `true` (otherwise `404`). The MOVE_TO steps of the robot become goals for the tool position, HYDRA-UMC-PHYSICS-REPLICA solves them and checks the sampled trajectory; answers a verdict and executes nothing. See `PLAN_TRAJECTORY.md`.
* **`POST /decompose`** — body `{"goal": "...", "capabilities"?: ["..."]}`.
  Responds `200` with `{"matched", "goal", "steps", "issues", "valid"}` —
  `matched: false` for an honest miss (same as the CLI's own "no matching
  task template" case), never a `4xx`. The optional `capabilities` array
  (primitive names, e.g. `["MOVE_TO", "GRIP"]`) is the target robot/cell's
  own declared capability catalog — when supplied, a step whose primitive
  isn't in it is a real, distinct `issues` entry (`"primitive 'GRIP' is
  not in this robot/cell's declared capabilities"`), same as a missing
  param. Omitted (the default) validates exactly as before this field
  existed — params only, no capability check. A malformed `capabilities`
  (not a list of strings) responds `400`.
  The answer is a proposal: `"executable": false`, `"requires_approval": true`, plus
  `fingerprint`, `estimated_cost` and `explanation`. `goal` must be text of at
  most 512 characters (`400` otherwise).
* **`POST /release`** — body `{"goal": "...", "approved_by": "...",
  "plan_fingerprint": "...", "capabilities": [...]}` (`capabilities` optional).
  Decomposes the goal again, recomputes the cost and the explanation, and
  answers `{"released": true|false, "reason": "..."}`; a fingerprint that is not
  the one of this exact plan is never released. Approvals are signed by default: `serve` needs a key and a robot (`plan_approval.key_file` and `plan_approval.robot_id` in the configuration file, or `--approval-key-file FILE` and `--robot-id ROBOT`) and refuses to start without them, and the request must also carry `robot_id`, `issued_at_ms`, `expires_at_ms` and `signature`: an HMAC-SHA256 (or, with `plan_approval.algorithm` set to `Ed25519`, an Ed25519 signature checked against the public key in `key_file`; it needs the `cryptography` package) over the plan fingerprint, the approver, the robot and the time window, valid for at most one hour. The key file lives in the installation, never in the repository, and an HMAC key holds at least 16 bytes. A plan whose approval is unsigned, altered, expired, for another plan or for another robot is answered `released: false` with the reason. `plan_approval.start_without_key` (deployment profile) lets the service start while the key is not yet in place and refuse every release with the reason. `plan_approval.require_signed` set to `false` is a switch for development only: the approval is then the words of the request, and the service says so at start. `sign-approval GOAL --approved-by NAME --robot-id ROBOT --key-file FILE [--algorithm HMAC-SHA256|Ed25519] [--valid-seconds N]` prints the fields to send (with Ed25519 the key file is the PEM private key). An HMAC key proves that the approval comes from someone holding the installation's key; it does not tell one person from another, which Ed25519 keys per person would. The person is told by the common identity: `plan_approval.require_identity` is true by default, and then `POST /release` needs the signed token of an operator or an administrator of HYDRA-UMC-SERVER (`serve --identity-key-file FILE`) and `approved_by` must be the `username` of that token (`released: false` otherwise). Without the identity key every release is refused with the reason; `plan_approval.require_identity` set to `false` relaxes this for a bench without the SERVER, and the service says so at start. An administrator can read and change the switch while the planner runs: `GET /settings` answers `{"requireIdentity": bool, "verifiesTokens": bool, "persisted": bool, "safetyGate": {"configured": bool, "closedReason": text or null, "lastCounter": number}}` to anyone signed in (the gate block holds no key, token, path or address), and `POST /settings` with `{"requireIdentity": true|false, "confirm": true}` needs the signed token of an administrator (`403` for anyone else, and when the service has no identity key), needs `confirm: true` only to relax it (`400` with `code: CONFIRMATION_REQUIRED`), and writes the change to the configuration file (`409` with `code: SETTING_REFUSED` when it cannot be written, and then nothing changes).
* **Record of releases and revocation.** Every decision of `POST /release` and every revocation is one line of JSON in the journal (stderr) and, with `plan_approval.audit_file`, in that append-only file; a release that cannot be written to the file is refused. `POST /release/revoke` with `{"plan_fingerprint": "...", "revoked_by": "..."}` stops every approval of that plan signed until then from releasing it (with `require_identity`, `revoked_by` is the signed-in operator); revocations are read back from the file at start, and last until the restart without it.
* **Goals and capabilities.** A goal is planned only when every word of it is understood; conditions, second objects, origins, counts and adjectives give `matched: false`. `plan_approval.capabilities` (a list of primitives) is what the robot can do: every release is checked against it. Without it, a plan that `POST /decompose` declared invalid for the capabilities it was given is not released unless the request sends the capabilities.
* **Network.** `serve` refuses an address other than loopback without `--identity-key-file`, unless `--allow-open-network` is given (an isolated network, as the container of the compose file). With nothing configured at all, `serve` starts and refuses every release for lack of a key (`configs/container.json` is the same for the container).
* **Approval of a single use on `POST /release`** (off by default; `plan_approval.single_use` in the configuration file). A signed approval that released a plan is kept in memory (at most 1024, each until it would have expired) and presented again it answers `{"released": false, "reason": "the approval was already used"}`; a repeat within two seconds of the first gets the first answer again, so a lost reply can be asked for once more.
* **`POST /recover/outcome`** (off by default; `failure_memory.enabled` in the configuration file, otherwise `404`) — body `{"component": "...", "error_code": "...", "action": "...", "outcome": "SUCCESS" | "FAILURE"}`. Records how a proposed recovery ended; names are short identifiers, never free text. The memory is bounded (`max_entries`, `ttl_s`) and an action that failed `min_failures` times and never worked is then proposed as `ESCALATE_TO_OPERATOR` by `POST /recover`.
* **Symbolic planning** (off by default; `symbolic_planner.enabled`) — `POST /decompose` and `POST /release` take the steps of a goal from a verified PDDL-lite search instead of the template. The answer keeps its shape and is still only a proposal.
* **Documentation of the error code on `POST /recover`** (off by default; `docs_qa` in the configuration file: `enabled`, `url`, `allow_remote`, `timeout_s`, `token_file`, `max_answer_chars`) — the answer of `POST /recover` also carries `"documentation": {"status": "answered" | "not_found" | "unavailable", "text": "...", "sources": [...]}`, what HYDRA-UMC-DOCS-QA says about the code (`GET /error?code=`) with its citation. It is advice only: `action` and `reason` never depend on it, it is never turned into a step, and a DOCS-QA that is down, slow, oversized, redirecting or odd gives `unavailable` (no entry for the code gives `not_found`) while the proposal stays what it was. Only the configured address is contacted (loopback unless `allow_remote` is `true`, no credentials, query or fragment in the address, no redirect followed); the answer is limited to 64 KiB, cleaned of control characters and cut to `max_answer_chars` (40 to 4000, 400 by default); the bearer token is read from `token_file`, never from the configuration. A code that is not letters, digits and underscores (up to 64) is never sent.
* **`POST /voice/intent`** (off by default; `voice_intents.enabled` in the configuration file) — body `{"intent": {"name": "start_mission", "entities": {"mission_id": "..."}}}` plus the optional `capabilities`, `target` and `priority` of `POST /decompose`. It is the intent that HYDRA-UMC-VOICE-UI already parsed. The mission is looked up in `voice_intents.mission_goals` (mission id to goal text); the goal then follows `POST /decompose` and the answer is the same proposal with `"source": "voice"`, which only `POST /release` can release. Any intent but `start_mission`, a mission that is not in the catalogue and a malformed intent answer `{"matched": false, "reason": "..."}`. Without the switch the route is `404`.
* **Safety gate on `POST /release`** (off by default; `safety_gate` in the configuration file: `enabled`, `url`, `token_file`, `timeout_s`, `max_age_ms`, `require_signature`, `algorithm`, `key_file`, `key_id`). Once the approval has passed, the planner reads `GET /state` of HYDRA-UMC-SAFETY-ZONES and releases only while the verdict is READY, no older than `max_age_ms`, and (by default) signed by the configured key and not older than a verdict already seen. Anything else, including a safety service that does not answer, answers `{"released": false, "reason": "safety gate: ..."}`; a release that passes carries `"safety_gate": {"allowed": true, "state": "READY"}`. A key file is required to start with the gate on unless `require_signature` is false.
* **Target visibility on `POST /release`** (off by default; `target_visibility` in the configuration file: `enabled`, `url`, `token_file`, `timeout_s`, `max_age_ms`, `min_confidence`, `labels`). Once the approval has passed, the planner reads the current detections (`GET url`, a JSON object with `detections`: a list of `{"label", "confidence", "age_ms"}`) and releases only while every object the plan will grip or inspect is there with a confidence of at least `min_confidence` and a detection no older than `max_age_ms`. Anything else, including a vision service that does not answer, answers `{"released": false, "reason": "target visibility: the target X is not visible"}`; a release that passes carries `"target_visibility": {"allowed": true, "missing": []}`.
* **Grasp verification, `POST /grasp/verify`** (off by default; `grasp_verification` in the configuration file: `enabled`, `max_age_ms`, `on_unverified`, `allow_vision_only`, and the windows `vacuum_kpa`, `gripper_width_mm`, `gripper_current_a`, each `null` or `[lowest, highest]`). Body: `{"evidence": {"sensors": {"vacuum_kpa": 35, "age_ms": 40}, "vision": {"object_in_gripper": true, "age_ms": 80}}}`. Answer: `{"verdict": "verified"|"failed"|"unverified", "action": "continue"|"stop"|"ask_confirmation", "reasons": [codes]}`. Only a verdict `verified` continues; a missing, old or non-numeric reading is `unverified`, and a camera that says the object is not in the gripper makes the grip `failed` even when the sensors passed.
* **Deployment profile versus development.** `configs/semantic-planner.json` (development) keeps `safety_gate.enabled` at `false`. `configs/deploy-cm5.json` (deployment, selected with the variable `HYDRA_UMC_SEMANTIC_PLANNER_CONFIG`, as the systemd unit does) turns it on, reads the key from `/etc/hydra-umc/safety-state.key` and sets `safety_gate.start_without_key` to `true`: with the key missing the planner starts, `POST /decompose` and the proposals work, and `POST /release` answers `{"released": false, "reason": "safety gate: the safety gate cannot verify verdicts: ..."}`.
* **Export of the memory of recoveries** (off by default; `failure_memory.export` in the configuration file: `enabled`, `url`, `token_file`, `allow_plaintext`, `source_id`, `kind`, `timeout_s`, `queue_max`, `retries`, `retry_delay_s`, `load_on_start`). Sends `POST /ingest/batch` samples (kind `recovery_outcome`, field `component/error_code/action`, value 1 for SUCCESS and 0 for FAILURE) to a local HYDRA-UMC-DATALAKE and, at start, reads the failures back with `GET /query`; what is read is validated record by record and can only make a recovery more cautious.
* **`POST /recover`** — body `{"component": "...", "error_code": "...",
  "detail": "...", "attempt": 1, "repeatable": false}` (all but the first two
  optional; `attempt` is how many times this failure was reported, and `TIMEOUT` /
  `GRIP_LOST_SEAL` escalate to the operator after 1 / 3 automatic attempts; a
  `TIMEOUT` is only retried at all with `repeatable: true`, because a motion that
  gave no answer may have run). Responds `200` with the real
  `RecoveryStrategy`. Either route responds `400` with
  `{"error": "..."}` for a malformed JSON body or a missing required
  field.

## The plan as an Operation

`POST /decompose` answers, besides the steps, with `operation`: the same proposal expressed as the common Operation of the SDK
(`operation.schema.json`), which is what the orchestrator and the job dispatcher read. It is only present when a plan was found.

| Field | Value |
|---|---|
| `kind` | `execute_plan` |
| `status` | `received`: nothing has been authorized, queued or sent. The answer still says `executable: false`; only `POST /release` releases a plan. |
| `operation_id` | `plan-` and 32 characters that depend on the fingerprint, the `target` and the `request_id` of the request (optional text of up to 128 characters). The same request repeated with the same `request_id` is the same operation; without `request_id` every request is a new one, and the same plan for another target is another operation. |
| `correlation_id` | the fingerprint of the plan |
| `target` | the `target` of the request (`{"kind": ..., "id": ...}`, the cell or robot the plan is for), `{"kind": "cell", "id": "unassigned"}` when it has none |
| `params` | `goal`, `steps`, `fingerprint`, `requires_approval` and `priority` (the `priority` of the request, 0 by default) |

The request may carry `target` and `priority`; a `target` without a non-empty `kind` and `id`, or a `priority` that is not an integer, is a `400`.
The orchestrator (`POST /missions`) and the job dispatcher (`POST /jobs/submit`) take this object as it is: the id of the operation is the id of the
mission or job, and the `priority`, `required_tool`, `location` and `depends_on` of its `params` are the ones they use.

## Validation contract

`validate_plan()`/`validate_step()` fail closed on malformed input, not
just on a well-formed-but-incomplete plan: a required param that isn't
text (e.g. `null`, a number) is reported as `required param 'X' must be
text` rather than raising while calling `.strip()` on it, and a plan with
zero steps is always reported invalid (`plan has no steps`) rather than
being treated as trivially valid. This matters for any caller other than
`decompose_goal()` itself feeding `validate_plan()` a hand-built or
externally-sourced `Plan` — `decompose.py`'s own templates never produce
either case, so this is defensive robustness at the library boundary, not
a behavior change visible from the CLI/HTTP examples above.

Both functions also take an optional `capabilities: frozenset[str] | None`
— a real, declared capability catalog for the specific robot/cell a Plan
would run on. A step whose primitive isn't in it is reported the same way
a missing param is, alongside any param issues on that same step. `None`
(the default, and every pre-existing caller) validates params only, exactly
as before this parameter existed. This is deliberately the bounded half of
"is this plan actually executable" this project can answer *before*
execution — real POSTcondition verification (did `GRIP` actually end up
holding its target) needs live feedback from a real executor
(HYDRA-UMC-ORCHESTRATOR) this project doesn't have yet, so it is not
attempted here.

## Exit codes

| Code | Meaning |
|------|---------|
| `0` | a plan was produced, or `recover` answered |
| `1` | the plan failed its own precondition validation |
| `3` | `decompose` found no plan for the goal (an honest miss) |
| `2` | argparse usage error — a missing/malformed required flag |

## Not yet implemented

The real local-LLM reasoning the project README's roadmap describes —
open-vocabulary goal decomposition and free-form failure diagnosis — is
not wired up. Both subcommands here are real, explicit, rule-based
kernels (a small goal-template table, an explicit error-code lookup
table) that a future LLM-based planner is meant to sit behind, not
replace at the CLI surface.


## `GET /health` (off by default)

A uniform health route, the same in every service of the family. It is closed unless the operator opens it with `serve --health-open` or `HYDRA_UMC_SEMANTIC_PLANNER_HEALTH_OPEN=1`: closed, it answers `404 {"error": "not found"}` like any route that does not exist.

`serve --identity-key-file FILE` (or `HYDRA_UMC_SEMANTIC_PLANNER_IDENTITY_KEY_FILE`; off by default) accepts the signed token of HYDRA-UMC-SERVER next to the token of the service: a viewer may read but not change, and a request with no credential is refused even on loopback, `GET /health` and `GET /stats` included. A container health check then runs `python -m hydra_umc_semantic_planner.server_identity probe --port PORT --key-file FILE`, which presents a short-lived token signed with the same key file.

Open, it answers `200` with `{"status": "ok", "service": "hydra-umc-semantic-planner", "version": "<version>"}` to a caller on loopback. This service has no bearer token, so it answers only a caller on loopback. The body never carries a path, a setting or a secret. The health path of the project manifest (`health_path`) is unchanged.
