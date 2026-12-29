<!-- =============================================================================
HYDRA-UMC-SEMANTIC-PLANNER - Rule-based mission planner and semantic error recovery
Copyright (C) JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
GPL-3.0-or-later - see LICENSE
============================================================================= -->

<p align="center">
  <img src="images/HYDRA_UMC_BANNER.svg" alt="HYDRA-UMC-SEMANTIC-PLANNER banner" width="100%">
</p>

# 🧭 HYDRA-UMC-SEMANTIC-PLANNER

<p align="center">🇺🇸 <b>English</b> | <a href="README_spa.md">🇪🇸 Español</a> | <a href="README_fra.md">🇫🇷 Français</a> | <a href="README_ita.md">🇮🇹 Italiano</a> | <a href="README_deu.md">🇩🇪 Deutsch</a> | <a href="README_zho.md">🇨🇳 简体中文</a> | <a href="README_jpn.md">🇯🇵 日本語</a> | <a href="README_por.md">🇵🇹 Português</a></p>

### 🧠 Rule-Based Mission Planner & Logic Recovery System (LLM planned)

<p align="center">
  <img src="https://img.shields.io/badge/License-GPL%203.0--or--later-blue.svg" alt="GPL 3.0 or later">
  <img src="https://img.shields.io/badge/Tests-581%20passing-2ea44f.svg" alt="Tests">
  <img src="https://img.shields.io/badge/Version-0.2.4-0f6cbd.svg" alt="Version">
  <img src="https://img.shields.io/badge/Maturity-functional-0F6CBD.svg" alt="Maturity">
</p>

---

**Honesty check - what actually runs today:** the closed primitive vocabulary (`primitives.py`), the rule-based task decomposition (`decompose.py`), the rule-based semantic error recovery over a fixed MCU error-code table (`recovery.py`), the precondition validator that refuses a malformed plan rather than passing it on (`validation.py`), and the plain stdlib `http.server` JSON/HTTP surface over the same logic (`api.py`: `POST /decompose`, `POST /recover`, `GET /stats`) are real and tested (581 tests, `pytest`), including a fuzz test that runs `decompose_goal()` against hundreds of random/invalid goals with a fixed seed and asserts it never crashes or returns a malformed plan. What is NOT real yet: there is no local LLM anywhere in this codebase - `decompose.py` is regex/template matching over a small, fixed goal vocabulary (assemble/pick-and-place/inspect), not language understanding, and it has never been run against a real Hailo-10 module (this environment doesn't have one). The "Agentic Workflow" and "Hailo-10 Optimized" bullets below are explicitly marked `(planned)` in this same README - they describe the eventual replacement for `decompose_goal()`'s current rule-based kernel, not something that exists today. See `CHANGELOG.md` for exactly what has shipped so far, and the ROADMAP below for what remains open.

**Known limits of the rule-based planner:** a goal that is negated or cancelled ("do not ...", "never ..."), that fits more than one template, that has no object, or that is longer than 512 characters gets no plan. The object is read from the words after the verb, not from the end of the sentence. A decomposition is a proposal, not an order: `POST /decompose` answers `executable: false` with a fingerprint, the estimated cost and a plain-language explanation, and `POST /release` (or `release_for_execution()`) recomputes the cost and the explanation from the plan and checks the approval fingerprint before anything may be executed. The approval is not signed yet: it names a person but is not a credential. `FailureContext.attempt` makes `TIMEOUT` and `GRIP_LOST_SEAL` recoveries escalate to an operator after 1 and 3 automatic attempts.

---

> **Safety and security status:** this ecosystem is not a certified safety system. There is no hardware E-STOP path, no firmware-enforced limits or interlocks; motion commands have moved real machines only on a 3D printer and a pick and place machine (not on a CNC or a laser), and no stop here is a safety function; firmware images are checked with CRC-32 and an Ed25519 signature, and a release build refuses the published development keys (the URTC bootloaders behind the relay no longer take a shared key: the main board verifies an Ed25519 record against a table of public keys, and an expansion board installs an image only when the main board has confirmed that exact image to it); TLS and mutual TLS are optional and off by default; no custom board has been populated or tested yet. Read the [security baseline](https://github.com/JuanenRac/HYDRA-UMC-DOCS/blob/main/docs/SECURITY_BASELINE.md) and the [threat model](https://github.com/JuanenRac/HYDRA-UMC-DOCS/blob/main/docs/THREAT_MODEL.md) before relying on any statement here for the safety of a person.

---

## 📋 At a glance

| | |
|---|---|
| Version | `0.2.4` |
| Maturity | Functional |
| Tests | 581 (`python -m pytest -q tests`) |
| Stack | Python / local LLM (Llama-3 class) |
| Target | The Raspberry Pi CM5 of a HYDRA-UMC cell |
| On real hardware | Not applicable: nothing here runs on hardware |

**Jump to:** [Overview](#-overview) · [Architecture](#-architecture) · [Security & Safety](#-security--safety) · [Configuration](#-configuration) · [Quick start](#-quick-start) · [Testing](#-testing) · [Repository Structure](#-repository-structure) · [Related Projects](#-related-projects)

## 🚦 Project status

Each line is one part of this repository and the light says how far it is today. It is written from what the repository can show (tests, builds, runs), not from what is planned.

🟢 Done and verified · 🟡 Works, with known limits · 🟠 Partly done or not verified yet · 🔴 Not done or not working · ⚪ Not applicable

| Area | State | What it means here |
|---|---|---|
| Software | 🟡 | Works for its main purpose; the honesty check of this README lists what is still missing |
| Tests | 🟢 | 581 automated tests, run on every change |
| Real hardware | ⚪ | Not applicable: nothing here runs on hardware |
| Interface and protocols | 🟡 | The routes or messages it offers are documented and tested with a client; not every client has used them yet |
| Integration | 🟡 | It runs together with the other services on the CM5 test bench and its messages follow the shared contracts of the SDK |
| Security | 🟡 | Access control, input limits or signatures are implemented and tested on a computer; nobody outside the project has reviewed them |
| Deployment | 🟡 | Installed as a service on the CM5 test bench with its installer and unit; restarted on every update |
| Operation | 🟡 | Exposes /metrics in the Prometheus text format with a health summary; it is not wired to a monitoring dashboard yet |
| Updates | 🟡 | Updated through HYDRA-UMC-UPDATER (signed trains, backups and rollback tested on a computer) |
| Planning | 🟠 | The planner works on simulated scenes and scripted goals; it has never planned for a real robot |
| Documentation | 🟢 | README in eight languages, checked against the manifest on every change |

## 🎯 Overview

**HYDRA-UMC-SEMANTIC-PLANNER** is the "Logic Orchestrator" of the Cognitive AI Node. It uses local LLMs (Large Language Models) to decompose complex goals into actionable robotic primitives.

It handles high-level ambiguity and provides semantic error recovery: if a task fails (e.g., "vacuum gripper lost seal"), the planner reasons about the cause and decides whether to increase pressure, try again, or swap for a mechanical tool.

### Key Features:
* 🧩 **Task Decomposition (v0):** Real rule-based breakdown of a small known goal vocabulary (e.g., "assemble PCB") into sequential robot commands. *(implemented as real template rules, not yet an LLM - see Build & Release below)*
* 🛡️ **Semantic Recovery (v0):** Real rule-based lookup from structured MCU error codes to a recovery action. *(implemented as a real, explicit table over a known code vocabulary; unknown codes always escalate to a human)*
* ✅ **Precondition Validation:** Every decomposed plan is checked against what each real primitive genuinely needs before being handed off - a plan that fails is refused, never silently passed on as execution-ready. An optional, real declared-capability catalog for the target robot/cell (`capabilities` in `validate_plan()`/`POST /decompose`) also catches a well-formed step for a primitive that robot never declared support for. *(implemented)*
* ✅ **Gripper state along the plan:** the plan is walked with a symbolic gripper (empty at the start): a GRIP while it already holds something, and a RELEASE with nothing held or of something else than what is held, are errors of the plan at their own step, found before anything moves. A plan may end holding its target. The parameters of a step are read-only and hashable (`Params`), so a plan cannot be changed after it was proposed. *(implemented)*
* 🌐 **JSON/HTTP API (v0.0.8):** the `serve` subcommand exposes `decompose`/`recover`'s exact same logic over a plain stdlib `http.server` (`POST /decompose`, `POST /recover`, `GET /stats`) for callers that aren't the CLI itself - loopback-only by default, matching the `systemd/hydra-umc-semantic-planner.service` unit. See [`docs/CLI_REFERENCE.md`](docs/CLI_REFERENCE.md) for every real command, flag and exit code, and [`docs/RECOVERY_CONTRACT.md`](docs/RECOVERY_CONTRACT.md) for the full public error-code vocabulary.
* 🎲 **Deterministic + Property-Tested:** `decompose_goal()` is proven deterministic (same goal, same plan, always) and fuzz-tested against hundreds of random/invalid goals - never crashes, never returns a malformed plan. *(implemented)*
* 🤖 **Agentic Workflow:** Operates as a local agent capable of querying system state and tools. *(planned)*
* ⚡ **Hailo-10 Optimized:** Leverages 40 TOPS for fast multi-step reasoning. *(planned - needs the real local LLM)*
* 👨‍👩‍👧 **Cognitive AI Node Child:** Runs as one of four sibling services
  under [HYDRA-UMC-COGNITIVE-NODE](https://github.com/JuanenRac/HYDRA-UMC-COGNITIVE-NODE)
  (alongside VLA-Engine, Voice-UI and Docs-QA), sharing its parent's
  HydraOS image and model weights instead of keeping its own copies.
* 🩺 **A uniform `GET /health`, closed by default:** `serve --health-open` (or `HYDRA_UMC_SEMANTIC_PLANNER_HEALTH_OPEN=1`) makes the service answer `GET /health` with `{"status": "ok", "service": ..., "version": ...}`, the same body in every service of the family; without the switch the route answers `404` like a route that does not exist. A caller that is not on loopback must present the bearer token of the service, and the body carries no path, configuration or secret.
* 🪪 **The identity of HYDRA-UMC-SERVER, off by default:** `serve --identity-key-file FILE` (or `HYDRA_UMC_SEMANTIC_PLANNER_IDENTITY_KEY_FILE=FILE`) makes the service accept the signed token that the server issues at login, next to its own token: a viewer may read but not change, and a request with no credential is refused even on loopback. Without the switch nothing changes.

## 🧩 Role in HYDRA-UMC

**HYDRA-UMC-SEMANTIC-PLANNER** turns a high-level goal into a plan made of a closed vocabulary of robot primitives and proposes a recovery when a step fails. Today it is rule-based, not a language model; a plan is only a proposal until a named person approves that exact plan.

> **Platform:** where this README says CM5, it means the pilot bench that runs today; the target platform of HYDRA-UMC is an NVIDIA Jetson Orin NX 16 GB, a design that has not been built or tested.

## 🏛️ Architecture

<p align="center">
  <img src="images/architecture.svg" alt="HYDRA-UMC-SEMANTIC-PLANNER architecture" width="100%">
</p>

<details>
<summary>Text version of the diagram (Mermaid)</summary>

```mermaid
flowchart TB
    GOAL["High-Level Goal"] --> LLM["Semantic LLM (Hailo-10)"]
    LLM --> SUB["Sub-task Generation"]
    SUB --> EXEC["Execution (Orchestrator)"]
    EXEC -- Failure --> FB["Error Context"]
    FB --> LLM
    LLM --> REC["Recovery Strategy"]
    REC --> EXEC
```

</details>

### ARCHITECTURE & DESIGN DECISIONS

This repository is a **child** of the Cognitive AI Node family - its
parent, [HYDRA-UMC-COGNITIVE-NODE](https://github.com/JuanenRac/HYDRA-UMC-COGNITIVE-NODE),
owns the shared HydraOS image and quantized model weights, and wires this
service into `docker-compose.yml` alongside its three siblings
(VLA-Engine, Voice-UI, Docs-QA):

* **Why this child has no hardware/firmware/`os/`/`models/` of its
  own.** It runs entirely on the CM5 + Hailo-10 M.2 module already owned
  by the parent - keeping model weights and the HydraOS image
  centralized in one place avoids four divergent multi-gigabyte copies
  across the family.
* **Why a `src/` layout.** Keeps the installable package
  (`hydra_umc_semantic_planner`) separate from repo-root tooling
  (`bump_version.py`), matching the layout used by every other Python
  project across the ecosystem.
* **Why the entry point started out only printing identity/version/role.**
  The andamiaje (scaffolding) stage proved the package installs, compiles
  and imports cleanly - on the actual target Python version - before any
  real LLM-based planning/recovery logic was added, keeping that later
  work isolated from packaging concerns. `main.py` has since grown real
  `decompose`/`recover`/`serve` subcommands (see Build & Release below) - the
  bare `run.sh` with no arguments still only prints identity/version/role,
  which is intentional (a quick "did the package install correctly"
  smoke check), not a sign the CLI itself is still a stub.
* **How this fits the rest of the ecosystem.** This planner is the
  decision-making core of the Cognitive AI Node: it consumes intent from
  its sibling HYDRA-UMC-VOICE-UI and action tokens from its sibling
  HYDRA-UMC-VLA-ENGINE, and sends the resulting mission decisions
  downstream to HYDRA-UMC-ORCHESTRATOR for physical execution.
* **Why `decompose.py` is real regex templates, not a local LLM.** A
  small, real goal vocabulary (assemble/pick-and-place/inspect) is fully
  and honestly covered by rules today - the same reasoning as the
  sibling HYDRA-UMC-DOCS-QA's real TF-IDF index instead of an embedding
  model: a real, testable kernel now that a future LLM-based planner can
  replace behind the same `decompose_goal()` contract.
* **Why `recovery.py`'s error codes match the public recovery contract.**
  `INVALID_STATE`/
  `OUT_OF_RANGE`/`ESTOP_ACTIVE`/`TOOL_INCOMPATIBLE`/`TIMEOUT`/
  `UNSUPPORTED` are the real structured errors that adapter is designed
  to return - recovery logic built against that real vocabulary today
  stays valid once the adapter itself exists, instead of inventing a
  parallel error taxonomy that would need reconciling later.
* **Why `ESTOP_ACTIVE`/`UNSUPPORTED`/unknown codes always escalate to a
  human.** Matches the ecosystem-wide safety rule that IA, UI and cloud
  layers never override a physical safety condition - this planner
  proposes a recovery action, it never clears an E-STOP or guesses at an
  error it doesn't recognize.
* **Why `validation.py` exists even though `decompose.py`'s real
  templates never actually produce an invalid plan.** A fixed template
  can guarantee well-formed params by construction - a future LLM-based
  planner cannot. `validate_plan()` is the real, explicit contract that
  planner would have to satisfy, checked here and now against the only
  planner that exists today so the contract itself is proven correct
  before anything harder ever has to meet it. Its optional `capabilities`
  argument is deliberately the bounded half of "is this plan actually
  executable" answerable *before* execution - real POSTcondition
  verification (did `GRIP` actually end up holding its target) needs
  live feedback from a real executor (HYDRA-UMC-ORCHESTRATOR) this
  project doesn't have yet, so it isn't attempted here.
* **Why `decompose_goal()` is fuzz-tested with a fixed random seed
  instead of `hypothesis`.** This project (like the rest of the
  ecosystem) stays stdlib-only - a reproducible, seeded `random.Random`
  loop over hundreds of synthetic goals gets the same real property
  (never crashes, never returns a malformed plan) without a new
  dependency.

**A plan as an Operation.** `POST /decompose` also answers with `operation`: the proposal expressed as the common Operation of the SDK (`kind` `execute_plan`, `status` `received`, the `target` and `priority` of the request, the steps, the goal and the fingerprint in `params`; the same plan is the same `operation_id`). It is the shape that the orchestrator and the job dispatcher take as a mission or a job. It releases nothing: `executable` stays `false` until `POST /release`.

## 🖼️ Screenshots

Captured on a test bench with made-up sample data and no real installation behind them.

<p align="center">
  <img src="images/screenshots/decompose.png" alt="Plan and recovery" width="100%">
</p>

<p align="center"><em>A goal broken down into steps, and what to do when a step times out.</em></p>

## 🔒 Security & Safety

Approvals are signed by default: `serve` needs `plan_approval.key_file` and `plan_approval.robot_id` (or `--approval-key-file FILE --robot-id ROBOT`) and makes `POST /release` require `robot_id`, `issued_at_ms`, `expires_at_ms` and an HMAC-SHA256 (or, with `plan_approval.algorithm` set to `Ed25519`, an Ed25519) `signature` over the plan fingerprint, the approver, the robot and a time window of one hour at most, so an unsigned, altered, expired or other-robot approval releases nothing; `sign-approval` produces the fields. The key (at least 16 bytes) lives in a file of the installation, never in the repository; `plan_approval.require_signed` set to `false` is a switch for development only. The approval is also made by a person who is signed in: with the identity of HYDRA-UMC-SERVER (`--identity-key-file`), `POST /release` needs the signed token of an operator or an administrator and `approved_by` must be that person; without the key every release is refused with the reason. `plan_approval.require_identity` set to `false` relaxes this (a bench without the SERVER). An administrator can change it while the planner runs (`GET`/`POST /settings`, with a confirmation to relax it), and STUDIO shows the switch.

## ⚙️ Configuration

Plan simulation (off by default): with `plan_simulation.enabled` set to `true` in the configuration file, `POST /plan/simulate` checks a list of steps against declared constraints (workspace box, catalogue of locations, robots available, maximum step and plan time, resources held by one step at a time, order of dependencies, the gripper of each robot) and walks it on a simulated clock. It answers a verdict that lists EVERY broken rule with its step, value and limit and, where one follows, a deterministic suggestion; it never executes or releases anything, and an input it cannot understand is a 400, never an "accepted". With the switch off the route answers 404 as before. See `docs/PLAN_SIMULATION.md`.

Safety gate before a release (off by default): with `safety_gate.enabled` set to `true`, `POST /release` also asks HYDRA-UMC-SAFETY-ZONES for its last verdict (`GET /state`) and releases nothing unless it is READY, fresh (`max_age_ms`) and, by default, signed (`require_signature`, `algorithm`, `key_file`). It fails closed: a safety service that does not answer, an answer that is not a verdict, an old, unsigned, forged or replayed verdict, and every state other than READY keep the plan from being released, with the reason; the person's approval is still needed. Voice intents (off by default): with `voice_intents.enabled` set to `true`, `POST /voice/intent` takes an intent already parsed by HYDRA-UMC-VOICE-UI and, for `start_mission`, looks the mission up in `voice_intents.mission_goals`; the goal then follows the path of `POST /decompose` and the answer is a proposal that still needs `POST /release`. `stop` and `status` never become plans. With the switches off both behave as before. Every value lives in `configs/semantic-planner.json`.

Symbolic planning (off by default): with `symbolic_planner.enabled` set to `true`, the goal that the rules understood becomes a small PDDL-lite problem (preconditions, negated preconditions, add and delete effects) and `decompose_goal()` takes its steps from a deterministic breadth-first search bounded by `max_nodes` and `max_plan_length`; the plan is replayed from the start state and discarded if any precondition breaks. It only proposes: validation, the fingerprint and the person's approval of `POST /release` are unchanged, and when it finds nothing the answer is a miss, never the template. Memory of recoveries (off by default): with `failure_memory.enabled` set to `true`, `POST /recover/outcome` records how a proposed recovery ended (component, error code, action, SUCCESS or FAILURE, and nothing else - never the free text of a failure) in a memory bounded by `max_entries` and `ttl_s`; an action that failed `min_failures` times and never worked becomes `ESCALATE_TO_OPERATOR`. The memory can only make a recovery more cautious. Every value lives in `configs/semantic-planner.json`.

Deployment profile versus development (safety gate): the general file `configs/semantic-planner.json` keeps `safety_gate.enabled` at `false`, so a planner started by hand for development behaves as it always did. The profile `configs/deploy-cm5.json`, which the systemd unit selects through `HYDRA_UMC_SEMANTIC_PLANNER_CONFIG`, turns the gate ON: a plan is released only while HYDRA-UMC-SAFETY-ZONES answers with a fresh, READY and validly signed verdict, and the verification key is read from a file outside the repository (`/etc/hydra-umc/safety-state.key`, never printed). With `safety_gate.start_without_key` set to `true` (the profile does), a missing or unusable key file does not stop the planner: `/decompose` and the proposals keep working, and `POST /release` refuses with the reason. Memory export (off by default): with `failure_memory.export.enabled` set to `true`, every recorded outcome is sent to a local HYDRA-UMC-DATALAKE (`POST /ingest/batch`, kind `recovery_outcome`, field `component/error_code/action`, value 1 or 0; nothing else leaves the machine) by a thread of its own with a bounded queue and bounded retries; at start the memory reads back the failures the data lake still holds (`load_on_start`), validating every record and ignoring the corrupt ones, so a reload can only make a recovery more cautious. A data lake that is not on this machine needs `token_file` and https, or `allow_plaintext` said on purpose.

Documentation of an error code (off by default): with `docs_qa.enabled` set to `true`, `POST /recover` also answers a `documentation` block with what HYDRA-UMC-DOCS-QA says about the error code (`GET /error?code=`), with its citation. It is advice for the person reading the proposal: the action and the reason never depend on it, and when DOCS-QA is down, slow or does not know the code the block says `unavailable` or `not_found`. Only the configured address is contacted (loopback unless `docs_qa.allow_remote` is `true`, no credentials in the address, no redirect followed), the answer is limited in size and cleaned of control characters, and the token is read from `docs_qa.token_file`.

## 🚀 Quick start

Requires Python 3.10 or newer.

```bash
./build.sh  # Linux, macOS (build.bat on Windows)
./run.sh decompose "assemble the pcb"
./run.sh recover --component gripper --error-code TIMEOUT
./run.sh serve --port 8110
```

## 🧪 Testing

581 automated tests run with `python -m pytest -q tests`. They need no hardware and nothing outside this machine.

The CI runs `HYDRA_UMC_CI=1 python tools/ci_validate.py`, which checks the manifest, the documents, the eight READMEs and the pictures.

## 🏗️ Build & Release

Requires Python >= 3.10.

```bash
# Linux / macOS / Git Bash
./build.sh   # creates .venv, installs the package (editable), verifies import
./run.sh     # runs the entry point

# Windows (cmd)
build.bat
run.bat
```

`build.sh`/`build.bat` never change the version (only `python tools/hydra_project_tool.py bump` raises it), and run the real test suite
(`pytest tests/`). Expected output of a bare `run.sh`:

```text
HYDRA-UMC-SEMANTIC-PLANNER v0.2.4
Semantic Planner (Hailo-10) - decomposes high-level goals into robotic primitives and recovers from execution failures.
```

The real subcommands decompose a goal or propose a recovery:

```bash
./run.sh decompose "assemble the pcb"
./run.sh recover --component gripper --error-code GRIP_LOST_SEAL --detail "vacuum gripper lost seal"

# Windows
run.bat decompose "assemble the pcb"
run.bat recover --component gripper --error-code GRIP_LOST_SEAL --detail "vacuum gripper lost seal"
```

Every real decomposed plan is checked against `validation.py`'s real
preconditions before being printed. `decompose.py`'s own templates
always pass; a plan that failed would be refused instead:

```text
Plan for: "broken" FAILED precondition validation:
  step 1 (GRIP): missing required param 'target'
```

The same `decompose`/`recover` logic is also reachable over HTTP, for
callers that aren't the CLI itself:

```bash
./run.sh serve --addr 127.0.0.1 --port 8109
# in another terminal:
curl -s -X POST http://127.0.0.1:8109/decompose -d '{"goal": "assemble the pcb"}'
```

See [`docs/CLI_REFERENCE.md`](docs/CLI_REFERENCE.md) for the full command/flag/exit-code reference, and [`docs/RECOVERY_CONTRACT.md`](docs/RECOVERY_CONTRACT.md) for the public recovery error-code vocabulary.

### 🩺 Troubleshooting

* **`python: command not found` / build fails at step 1.** Requires
  Python >= 3.10 on `PATH`. On Windows, install from
  [python.org](https://python.org) and make sure "Add to PATH" was
  checked during setup; `python3` is the usual name on Linux/macOS.
* **`build.sh` fails to activate the venv.** `python3 -m venv .venv`
  lays out the activate script differently per platform:
  `.venv/bin/activate` on Linux/macOS, `.venv/Scripts/activate` on
  Windows (also true for a Windows Python venv used from Git Bash).
  `build.sh` already checks both paths - if it still fails, delete
  `.venv/` and re-run `./build.sh` to rebuild it from scratch.
* **`pip install -e .` fails.** Usually a stale `.venv/`. Delete the
  `.venv/` folder and re-run `./build.sh`/`build.bat` to recreate it.
* **`import OK` never prints.** Means `python -c "import
  hydra_umc_semantic_planner"` itself failed - re-run with the venv
  active to see the real traceback.

## 📂 Repository Structure

<p align="center">
  <img src="images/repository-structure.svg" alt="Repository structure of HYDRA-UMC-SEMANTIC-PLANNER" width="100%">
</p>

<details>
<summary>Text version of the tree</summary>

```text
HYDRA-UMC-SEMANTIC-PLANNER/
├── src/hydra_umc_semantic_planner/   source code
│   ├── __init__.py                   Package description and version
│   ├── primitives.py                 Real closed vocabulary of robot command primitives
│   ├── decompose.py                  Real rule-based task decomposition
│   ├── recovery.py                   Real rule-based semantic error recovery
│   ├── validation.py                 Real precondition validation over a decomposed Plan
│   ├── api.py                        Plain JSON/HTTP surface (stdlib http.server) over decompose/recover
│   ├── main.py                       Entry point + real `decompose`/`recover` subcommands
│   └── approval.py                   What must be true before a plan may reach an executing layer
├── tests/                            Real tests: decomposition, recovery, validation, api, property tests, end-to-end CLI
├── docs/                             Documentation and knowledge base
├── images/                           README banner and screenshots
├── configs/                          configuration of the recovery policy
├── systemd/                          service unit
├── tools/                            project tools and CI checks
├── .github/                          CI workflow and issue templates
├── pyproject.toml                    Package metadata (version raised only by the explicit bump command)
├── bump_version.py                   explicit version bump
├── bump_manifest_version.py          Syncs hydra-umc.project.json's version to the native one (--sync)
├── build.sh / build.bat              Create venv, install (with dev extras), run tests, verify import
├── run.sh / run.bat                  Run the entry point (forwards args, e.g. `decompose`)
├── CHANGELOG.md                      what changed in each version
├── Dockerfile                        container image
├── build-test.sh                     non-mutating build check
├── hydra-umc.project.json            manifest: version, maturity, family
└── test.sh                           runs the tests
```

</details>

## 🗺️ Roadmap & Known limits

**Known limits today**

* **Phase 1:** VLA engine deployment and multi-modal input processing on Hailo-10.
* **Phase 2:** Semantic planner integration with swarm behavioral models and long-term memory.
* **Phase 3:** Voice UI low-latency local execution and industrial noise cancellation.
* **Phase 4:** Multi-agent coordination for shared goal decomposition and semantic recovery optimization.

## 🌍 Languages

This README and the documents of the repository exist in eight languages: English, Spanish, German, French, Italian, Japanese, Chinese and Portuguese (Portugal). They are written together and checked in the CI so that the eight files have the same sections and the same links. This repository has no screen or message catalogue of its own, so there are no interface strings to translate.

## 🔗 Related Projects

This project is part of the HYDRA-UMC robotics ecosystem by the same author (JuanenRac / Electro Hobby 3D). Worth knowing about, since a request might actually be about one of these rather than this repository.

**Parent Project**
- **[HYDRA-UMC-COGNITIVE-NODE](https://github.com/JuanenRac/HYDRA-UMC-COGNITIVE-NODE)** — integration hub for the Hailo-10 cognitive pipeline (LLM/VLA/voice orchestration); the parent this repo is one specific stage or consumer of, within its own cognitive pipeline.

**Sibling Projects** — the other stages/consumers of HYDRA-UMC-COGNITIVE-NODE's own Hailo-10 cognitive pipeline
- **[HYDRA-UMC-VOICE-UI](https://github.com/JuanenRac/HYDRA-UMC-VOICE-UI)** — real voice front-end (VAD + intent parser) with a bounded, confirmation-gated Watch relay.
- **[HYDRA-UMC-VLA-ENGINE](https://github.com/JuanenRac/HYDRA-UMC-VLA-ENGINE)** — real action-token encoding/decoding and trajectory generation for a Vision-Language-Action model.
- **[HYDRA-UMC-DOCS-QA](https://github.com/JuanenRac/HYDRA-UMC-DOCS-QA)** — real stdlib-only TF-IDF document search over this ecosystem's own Markdown docs.
- **[HYDRA-UMC-LOCAL-TECHNICIAN](https://github.com/JuanenRac/HYDRA-UMC-LOCAL-TECHNICIAN)** — local, policy-gated AI maintenance technician for the ecosystem itself - observes, diagnoses and proposes fixes; the two highest risk levels are deliberately not implemented yet.

**Directly Related**
- **[HYDRA-UMC-ORCHESTRATOR](https://github.com/JuanenRac/HYDRA-UMC-ORCHESTRATOR)** — integration hub with a real gRPC/Protobuf health-report contract and mission state machine; receives this planner's own mission decisions.

**Also Part of the Ecosystem**

*Core Hardware & Platform*
- **[HYDRA-UMC](https://github.com/JuanenRac/HYDRA-UMC)** — the robot-arm motherboard design: NVIDIA Jetson Orin NX host + dual-core STM32H757 (the CM5 stays as the pilot bench), meant to orchestrate up to 8 tool arms over CAN-OTA/SPI-OTA (firmware at an early stage; no populated board yet).
- **[HYDRA-UMC-OS](https://github.com/JuanenRac/HYDRA-UMC-OS)** — reproducible Raspberry Pi OS product layer for the CM5: read-only agent, validated config/profiles, WiFi first-contact provisioning.
- **[HYDRA-UMC-SDK](https://github.com/JuanenRac/HYDRA-UMC-SDK)** — the shared JSON-Schema contract and software job-gate boundary every bridge validates its commands against (not a certified safety function).
- **[HYDRA-UMC-CONNECTOR-HUB](https://github.com/JuanenRac/HYDRA-UMC-CONNECTOR-HUB)** — declarative adapter-manifest registry and validator for external-machine connectors; extends the SDK's own contract idea to external machines without replacing the industrial-gateway projects.

*Core Backend & Clients*
- **[HYDRA-UMC-SERVER](https://github.com/JuanenRac/HYDRA-UMC-SERVER)** — the real headless backend (REST/WebSocket) every control client actually talks to.
- **[HYDRA-UMC-STUDIO](https://github.com/JuanenRac/HYDRA-UMC-STUDIO)** — web control dashboard with real-time multi-robot 3D visualization.
- **[HYDRA-UMC-SUITE](https://github.com/JuanenRac/HYDRA-UMC-SUITE)** — desktop (PySide6) swarm command center for multiple servers at once, packaged as a standalone executable.
- **[HYDRA-UMC-ANDROID-CONTROL](https://github.com/JuanenRac/HYDRA-UMC-ANDROID-CONTROL)** — native Android control app with biometric login and a paired Wear OS companion.
- **[HYDRA-UMC-IOS-CONTROL](https://github.com/JuanenRac/HYDRA-UMC-IOS-CONTROL)** — iOS/iPadOS control app (SwiftUI) with real-time WebSocket sync.
- **[HYDRA-UMC-DSI](https://github.com/JuanenRac/HYDRA-UMC-DSI)** — native touch UI for the onboard 7" DSI touchscreen, embedded on the CM5 itself.
- **[HYDRA-UMC-EDITOR-URDF](https://github.com/JuanenRac/HYDRA-UMC-EDITOR-URDF)** — desktop graphical URDF creator/editor that pushes finished models into STUDIO's own catalog.
- **[HYDRA-UMC-EDITOR-STL](https://github.com/JuanenRac/HYDRA-UMC-EDITOR-STL)** — desktop STL model editor, transforming/replacing/removing/adding real parts in the same model catalog HYDRA-UMC-EDITOR-URDF also edits.
- **[HYDRA-UMC-BRIDGE-AMR](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-AMR)** — coordination boundary for AGV/AMR fleets via a VDA 5050 MQTT publisher (tested against an emulated fleet only).
- **[HYDRA-UMC-BRIDGE-CNC](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-CNC)** — high-level CNC-cell coordinator with GRBL status/control-byte access (tested against an emulator only).
- **[HYDRA-UMC-BRIDGE-DROIDS](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-DROIDS)** — coordination boundary for legged/humanoid droids, with a Boston Dynamics Spot command sender (tested against an emulator only).
- **[HYDRA-UMC-BRIDGE-LASER](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-LASER)** — laser-cell coordinator reading 3 key/enclosure/interlock GPIO signals (tested against a fake chip only; it cannot arm or fire a laser).
- **[HYDRA-UMC-BRIDGE-OPENPNP](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-OPENPNP)** — safe high-level board-flow coordinator for OpenPnP pick-and-place.
- **[HYDRA-UMC-BRIDGE-PRINTER3D](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-PRINTER3D)** — safe coordination boundary for Moonraker/Klipper 3D printers, with real gated job commands.
- **[HYDRA-UMC-BRIDGE-ROS2](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-ROS2)** — coordinator with a lazily imported rclpy ROS 2 transport (not yet run against a ROS 2 installation).
- **[HYDRA-UMC-BRIDGE-UAV](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-UAV)** — coordination boundary for camera-equipped UAVs, with a MAVLink command sender (tested against an emulator only).

*URTC Tool Platform*
- **[URTC](https://github.com/JuanenRac/URTC)** — firmware for the physical Universal Robot Tool Controller PCB, 25+ tool profiles over CAN bus.
- **[URTC-FLASHER](https://github.com/JuanenRac/URTC-FLASHER)** — desktop GUI flashing tool for URTC boards, CAN-OTA plus full-chip SWD/JTAG.
- **[URTC-TESTER](https://github.com/JuanenRac/URTC-TESTER)** — desktop live CAN-bus diagnostic tool for URTC boards, one panel per tool profile.
- **[URTC-WEB-STUDIO](https://github.com/JuanenRac/URTC-WEB-STUDIO)** — browser-based alternative to URTC-TESTER via the Web Serial API, no local install needed.
- **[URTC-GATEWAY](https://github.com/JuanenRac/URTC-GATEWAY)** — gateway in front of the URTC CAN bus: an allowed list of identifiers, a rate limit and a session key; software tested on a computer, not yet on a real bus.

*Vision AI Node (Hailo-8)*
- **[HYDRA-UMC-VISION-NODE](https://github.com/JuanenRac/HYDRA-UMC-VISION-NODE)** — integration hub for the Hailo-8 vision pipeline, with a real per-stage hardware-readiness check.
- **[HYDRA-UMC-DETECTION-HEF](https://github.com/JuanenRac/HYDRA-UMC-DETECTION-HEF)** — real compiled-model registry with Hailo-architecture/checksum safe-load verification.
- **[HYDRA-UMC-VISION-STREAMER](https://github.com/JuanenRac/HYDRA-UMC-VISION-STREAMER)** — real GStreamer pipeline + MediaMTX config generator with a real HailoRT integration boundary.
- **[HYDRA-UMC-VISUAL-SERVOING-API](https://github.com/JuanenRac/HYDRA-UMC-VISUAL-SERVOING-API)** — Position-Based Visual Servoing correction law with authorisation gated on the zone state; no camera pose estimation yet.
- **[HYDRA-UMC-SAFETY-ZONES](https://github.com/JuanenRac/HYDRA-UMC-SAFETY-ZONES)** — v0 zone-breach, calibration-freshness and E-STOP-request logic that takes object positions from a file; no detector feeds it and no physical E-STOP is wired to it yet.

*Orchestration & Swarm*
- **[HYDRA-UMC-JOB-DISPATCHER](https://github.com/JuanenRac/HYDRA-UMC-JOB-DISPATCHER)** — real priority-based job queue with deduplication, over a real HTTP API.
- **[HYDRA-UMC-NODE-HEALING](https://github.com/JuanenRac/HYDRA-UMC-NODE-HEALING)** — real gRPC-based fleet health watchdog with retry/backoff and identity-mismatch detection.
- **[HYDRA-UMC-PATH-PLANNER-3D](https://github.com/JuanenRac/HYDRA-UMC-PATH-PLANNER-3D)** — real RRT-based 3D path planner with real obstacle/workspace collision validation.
- **[HYDRA-UMC-SWARM-SYNC](https://github.com/JuanenRac/HYDRA-UMC-SWARM-SYNC)** — real CRDT LWW-Element-Map state sync, property-tested for multi-cell convergence.

*Digital Twin & Simulation*
- **[HYDRA-UMC-TWIN](https://github.com/JuanenRac/HYDRA-UMC-TWIN)** — integration hub for the digital-twin engine, with a real version-compatibility sync contract.
- **[HYDRA-UMC-HIL-BRIDGE](https://github.com/JuanenRac/HYDRA-UMC-HIL-BRIDGE)** — hardware-in-the-loop router with a software collision interlock between simulation and real hardware (tested without real hardware).
- **[HYDRA-UMC-PHYSICS-REPLICA](https://github.com/JuanenRac/HYDRA-UMC-PHYSICS-REPLICA)** — real forward kinematics and joint-limit validation over a real URDF subset.
- **[HYDRA-UMC-SYNTHETIC-DATA-GEN](https://github.com/JuanenRac/HYDRA-UMC-SYNTHETIC-DATA-GEN)** — real procedural 2D scene generator with YOLO/COCO annotation export.

*Data & Analytics*
- **[HYDRA-UMC-DATALAKE](https://github.com/JuanenRac/HYDRA-UMC-DATALAKE)** — real sqlite3-backed time-series store with a real ingest/query HTTP API.
- **[HYDRA-UMC-ANOMALY-DETECTOR](https://github.com/JuanenRac/HYDRA-UMC-ANOMALY-DETECTOR)** — real FFT + statistical baseline anomaly detector with drift monitoring.
- **[HYDRA-UMC-PRODUCTION-REPORTS](https://github.com/JuanenRac/HYDRA-UMC-PRODUCTION-REPORTS)** — real OEE/availability calculation over DATALAKE history, with reproducible CSV export.
- **[HYDRA-UMC-TELEMETRY-COLLECTOR](https://github.com/JuanenRac/HYDRA-UMC-TELEMETRY-COLLECTOR)** — real CAN/WebSocket ingestion pipeline into DATALAKE, with sequence deduplication.

*Industrial Gateway*
- **[HYDRA-UMC-GATEWAY-INDUSTRIAL](https://github.com/JuanenRac/HYDRA-UMC-GATEWAY-INDUSTRIAL)** — integration hub relaying to industrial protocols, with a real command allowlist/backpressure layer.
- **[HYDRA-UMC-OPCUA-SERVER](https://github.com/JuanenRac/HYDRA-UMC-OPCUA-SERVER)** — real OPC-UA address space, verified with a real binary-protocol client session.
- **[HYDRA-UMC-MQTT-BROKER](https://github.com/JuanenRac/HYDRA-UMC-MQTT-BROKER)** — real MQTT broker with optional per-client authentication and topic ACLs.
- **[HYDRA-UMC-MTCONNECT-ADAPTER](https://github.com/JuanenRac/HYDRA-UMC-MTCONNECT-ADAPTER)** — real MTConnect `/probe` and `/current` XML endpoints with degraded-mode output.

*Complementary Tools & Ecosystem Operations*
- **[HYDRA-UMC-DASHBOARD-AI](https://github.com/JuanenRac/HYDRA-UMC-DASHBOARD-AI)** — Smart Summaries and Anomaly Highlighting panels over DATALAKE/ANOMALY-DETECTOR, with an honest statistical fallback.
- **[HYDRA-UMC-TOOL-CLI](https://github.com/JuanenRac/HYDRA-UMC-TOOL-CLI)** — fleet CLI with a real, stable exit-code contract, a genuine live client of HYDRA-UMC-SERVER's own API.
- **[HYDRA-UMC-WATCH](https://github.com/JuanenRac/HYDRA-UMC-WATCH)** — WearOS companion app with haptic alert patterns and a paired-phone voice relay (not yet run on a physical watch).
- **[URTC-SMART-RACK](https://github.com/JuanenRac/URTC-SMART-RACK)** — firmware for a board-mounting rack with real tool-ID decoding and Smart Idle pre-heating logic.
- **[URTC-VISION-TOOL](https://github.com/JuanenRac/URTC-VISION-TOOL)** — firmware plus a real Python vision companion for a thermal/RGB inspection tool head.
- **[HYDRA-UMC-UPDATER](https://github.com/JuanenRac/HYDRA-UMC-UPDATER)** — administrative desktop tool that discovers, clones and updates every repo in this ecosystem.
- **[HYDRA-UMC-OS-REBUILDER](https://github.com/JuanenRac/HYDRA-UMC-OS-REBUILDER)** — Windows/Linux desktop tool that builds a ready-to-flash CM5 image pre-loaded with the ecosystem's most current versions, with Raspberry-Pi-Imager-style first-boot Wi-Fi/user/SSH configuration.
- **[HYDRA-UMC-OPS-AGENT](https://github.com/JuanenRac/HYDRA-UMC-OPS-AGENT)** — maintenance-incident coordinator: a low-privilege edge role collects a sanitized inventory/health snapshot, a control-plane role renders it read-only and asks an AI provider to suggest a diagnosis - never applies a patch or deploys anything.
- **[HYDRA-UMC-DEV-SERVER](https://github.com/JuanenRac/HYDRA-UMC-DEV-SERVER)** — reproducible development host (Raspberry Pi 5 / CM5) that stores the ecosystem's source and runs bounded build/test tasks under a durable queue; a dedicated dev role, explicitly not an operational CM5.

## 📚 Documentation

Where to read more:

* [Security baseline of the ecosystem](https://github.com/JuanenRac/HYDRA-UMC-DOCS/blob/main/docs/SECURITY_BASELINE.md)
* [Threat model of the ecosystem](https://github.com/JuanenRac/HYDRA-UMC-DOCS/blob/main/docs/THREAT_MODEL.md)
* [Changelog of this repository](CHANGELOG.md)
* [License of this repository](LICENSE.md)

## 🤝 Contributing & Community

* Before a pull request run `HYDRA_UMC_CI=1 py -3 tools/ci_validate.py` (or `HYDRA_UMC_CI=1 python3 tools/ci_validate.py`): it must print `CI_VALIDATION=PASS`. Do not run `build.sh` or `build.bat` for this check; building is not a check.
* The eight READMEs are written from one source in HYDRA-UMC-DOCS; do not edit them by hand. Change the source and write them again with `tools/make_readmes.py`.
* Do not state in a README what has not run: say "simulated" or "not tried on hardware" where that is the truth.
* See [CONTRIBUTING.md](CONTRIBUTING.md), the [code of conduct](CODE_OF_CONDUCT.md), [SECURITY.md](SECURITY.md) and [SUPPORT.md](SUPPORT.md).

## 👤 AUTHOR

**JuanenRac (Electro Hobby 3D)** · electrohobby3d@gmail.com

## 📜 LICENSE

GPL-3.0-or-later - [LICENSE](LICENSE).
