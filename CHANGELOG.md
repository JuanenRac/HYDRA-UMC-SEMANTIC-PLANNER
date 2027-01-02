# Changelog

All notable changes to this project are documented here.

## [Unreleased]

## [0.2.6] - Checked plans and capabilities

### Added

- `POST /release` takes an optional `operation_id` and, when it releases and `HYDRA_UMC_RELEASE_KEY_FILE` names a key,
  answers `approval_proof` (task, plan, approver, expiry, signature). The orchestrator and the job dispatcher refuse an
  operation that requires an approval without it.
- A record of releases: every decision of `POST /release` and every revocation is one line in the journal and, with
  `plan_approval.audit_file`, in an append-only file. A release that cannot be written to that file is refused.
- `POST /release/revoke`: no approval of the plan signed until then releases it again.
- `plan_approval.capabilities`: what the robot can do; every release is checked against it.
- `POST /decompose` takes an optional `request_id`.
- `serve --allow-open-network`.

### Changed

- A goal is planned only when every word of it is understood: conditions, second objects, origins, counts and adjectives
  give no plan.
- `serve` refuses an address beyond this machine without `--identity-key-file` unless `--allow-open-network` is given.
- The operation id depends on the plan, the target and the `request_id`; without `request_id` each request is a new
  operation.
- `POST /plan/simulate` answers `incomplete`, with `unchecked`, when a workspace limit cannot be checked for lack of a
  location catalogue. `POST /plan/trajectory` answers `unchecked` when other robots or an orientation were not checked.

### Fixed

- The container image started no service: it now starts without a key and refuses every release until one is set.
  `serve` with nothing configured does the same.
- A plan declared invalid for the capabilities given is not released by leaving the list out.
- `recover --repeatable` was ignored.
- An answer that is not HTTP from another service is handled as a failure of that service.

## [0.2.5] - Edge tests of the trajectory check and a command line screenshot

### Added

- A screenshot of the command line in the README, in the eight languages, from a real run with made-up sample data.

### Changed

- The README files in the eight languages state the current number of automated tests, 759.
- The identity module is the current shared copy.
- The SDK is pinned to its release 0.8.0.2: every reference to HYDRA-UMC-SDK in this repository names the tag v0.8.0.2.
- The copy of the document policy takes the canonical text of the SDK: a `package.json` that does not hold what is expected is refused with a message instead of raising.
- The lock of the shared tools records the current text of the shared files.
- The lock of the shared tools records the current text of `tools/status_lights.py` and `tools/universal_readme_check.py`.
- The name and e-mail of the author are now in the file headers.

### Tests

- **Edge tests for the trajectory check:** values that are not objects, NaN, infinity and booleans in the starting joints, the orientations and every policy value; the refusals and the odd answers of the physics replica (a pose without a usable rotation, joints that are not numbers, violations that are not a list, a `complete` or `ok` that is not the boolean `true`); the segment named for each kind of sample index; the limit of moves; the configuration file read from the environment; and the HTTP client (error answers, a redirect never followed, an answer that is not a JSON object, the size limit, a replica that does not answer). The module is now covered at 99 %.

## [0.2.4] - Hardening and fixes

- **The SDK is pinned to its release 0.8.0.1:** every reference to HYDRA-UMC-SDK in this repository (dependency pins, workflow downloads and the lock file where there is one) names the tag v0.8.0.1.
- **The shared project tool is refreshed:** `doctor` counts a CHANGELOG note written right under the version heading, and the ecosystem release check reports a clear problem when `repositories` is not a list.
- **The README is regenerated from its source:** the iOS app is listed as SwiftUI in the related repositories, in the eight languages.

- **The shared tool lock no longer names the removed workflow:** `tools/shared_tools.lock.json` drops `dashboard-dispatch.yml`, which is not part of the repository any more.

- **No workflow runs on a timer any more:** the scheduled triggers (and the notice sent to the central dashboard, where there was one) are removed, so GitHub Actions only works on the software of this repository when it changes or when a person starts it.

## [0.2.3] - Hardening and fixes

- **The SDK is pinned to its release 0.8.0.0:** every reference to HYDRA-UMC-SDK in this repository (dependency and workflows) names that tag.

- **A timeout is no longer retried unless the caller says the step can be repeated (behaviour change):** a motion that gave no answer may have run, and repeating it can run it twice. `POST /recover` now answers `ESCALATE_TO_OPERATOR` for `TIMEOUT`; with `"repeatable": true` (`recover --repeatable`) it offers one retry, as before.

- **The limit of automatic retries holds even when the caller does not count:** `POST /recover` took `attempt` from the caller, so one that always sent 1 was offered a retry every time. The service now counts the reports of each component and error code for `recovery.attempt_window_s` seconds (600 by default; 0 turns it off) and uses the larger number; a reported success starts the count again.

- **A web page can no longer use this service through the browser of its own machine:** with no token configured, a page opened on the same computer could point its domain at 127.0.0.1 (DNS rebinding) and read from and post to the API. While the service listens on loopback with no token, a request whose `Host` or `Origin` header does not name this machine now gets `421`; `HYDRA_UMC_SEMANTIC_PLANNER_ALLOWED_HOSTS` lists other names to accept (comma separated). A service with a token is not affected.

- **The visibility check reads the answer of the vision service with the `VisibleDetections` contract of the SDK** (pinned to 0.7.9): an answer with unknown fields or a detection that does not follow the contract is refused whole. The check stays off as shipped.

- **An integer too large for a float is refused instead of failing with an overflow:** JSON allows integers of any size, and the check for a finite number raised an overflow error in the grasp verification, the plan simulation, the plan trajectory and the claims of a signed token.

- **The refusals of a signed approval are covered by tests:** key files that cannot be used, a validity out of range, every signed field, a window that is too long, a different plan or robot, and the Ed25519 key files.

## [0.2.2] - The verdict after a grip never assumes success

- **The verdict after a grip never assumes success (`POST /grasp/verify`, `grasp_verification`):** off by default (the route does not exist while it is off). The orchestrator sends what it measured (vacuum, width and current of the gripper, each with its age, and what the camera sees) and gets `verified` with the action `continue` only when every sensor the configuration asks for was read, fresh and inside its window; `failed` (`stop`) when a reading is outside its window or the camera says the object is not in the gripper, even when the sensors passed; and `unverified` (`stop`, or `ask_confirmation` with `on_unverified`) when a reading is missing, old or not a number, or when only the camera speaks and `allow_vision_only` is false. The reasons are stable codes. Tests drop every piece of good evidence and check that the action never becomes `continue`.
- **A plan is released only for an object the camera sees now (`target_visibility`):** off by default. With it on, once the approval has passed, `POST /release` reads the current detections of the vision service and refuses (`target visibility: the target X is not visible`) when an object the plan will grip or inspect is not among them, is seen with a confidence below `min_confidence`, is seen only in a detection older than `max_age_ms`, or the service does not answer with a list of detections. `labels` maps an object word of a goal to the label the vision service uses. The answer of a release that passes carries `target_visibility`. The check never raises: any failure is a refusal.
- **Token and password files saved with a byte order mark are read:** a file written by an editor of Windows as "UTF-8 with BOM" kept the mark in front of the secret, so the credential was refused or could not be sent in a header. The mark is dropped now; a file in another encoding (UTF-16) is refused with a clear message. The same holds for the identity key file of the server (shared module of the SDK).
- **A signed approval can be made good for one release (`plan_approval.single_use`):** off by default. With it on, the approval that released a plan is remembered until it would have expired and a second presentation answers `released: false` (`the approval was already used`); a repeat within two seconds of the first gets the first answer again, so a reply lost on the network can be asked for once more. The list is in memory and bounded.

- **`GET /settings` tells the state of the safety gate:** the answer carries `safetyGate` with `configured`, `closedReason` (the reason when the gate exists but cannot verify verdicts, otherwise null) and `lastCounter` (the highest signature counter seen), without any key, token, path or address.


## [0.2.1]

- **Comments describe what the code does, not what it used to do:** the notes in the source and the tests say the present behaviour and the reason for it. Comments only: no behaviour changes.
- **The SDK pin and the shared tools are up to date:** the SDK dependency names the newest release tag, and the shared tools are the canonical copies again.
- **The unit finds the Python SDK it imports:** the unit had only its own `src` on the `PYTHONPATH`, so a service that imports `hydra_umc_sdk` started and died with `ModuleNotFoundError` when the SDK was not installed system-wide. It now also lists `/opt/hydra-umc/sdk-python`, the folder where the installer of the operating system package puts the SDK. `tests/test_unit_sdk_path.py` (4 tests) fails when the code imports the SDK and the unit does not list the folder. `tests/test_unit_configs.py` also checks that every file the unit names inside the folder of the service is in the repository (the unit points at `configs/deploy-cm5.json`).
- **A simulation bench for the planner:** `tests/test_simulation_bench.py` runs the real safety gate (with its real HTTP fetch) against a stand-in of the safety service that sends signed verdicts and can send old, forged, replayed, oversized, redirected and garbled ones or not answer, the real goal decomposition against goals drawn from a fixed seed, and the real memory of recoveries against a stream of failures. The workflow "Simulation bench" runs it on every change and `docs/SIMULATION.md` describes it. The manifest now declares the evidence level `simulator`.
- **The coverage of the tests is measured on every change:** the workflow "Coverage floor" runs the whole suite under line and branch coverage and fails when it falls under 91 %.
- **The start of the service is tested at its edges:** `tests/test_main_serve_edges.py` checks every configuration that stops the start with exit 2 and says why, the deployment profile that starts without a key and refuses every release, and what a start that passes every check says is on.
- **The identity of the server and the metrics text are tested at their edges:** `tests/test_server_identity_edges.py` and `tests/test_service_metrics_edges.py`.

- **README: the platform statement:** a note says that where the README speaks of the CM5 it means the pilot bench that runs today, and that the target platform of HYDRA-UMC, an NVIDIA Jetson Orin NX 16 GB, is a design that has not been built or tested.
- **The documentation of an error code rides along with a recovery proposal (off by default, `docs_qa` in the configuration file):** with `docs_qa.enabled` set to `true`, `POST /recover` also answers a `documentation` block with what HYDRA-UMC-DOCS-QA says about the code (`GET /error?code=`) and its citation. It is advice for the person reading the proposal: the action and the reason are the ones of the fixed table with or without it, and a DOCS-QA that is down, slow, oversized, redirecting or odd gives `unavailable` instead of an error. Only the configured address is contacted (loopback unless `docs_qa.allow_remote`, no credentials in the address, no redirect followed), the text is cleaned and cut, and the token comes from a file. 38 tests, including a real local server, the failure modes and the proof that the proposal never changes.

- **An orientation asked for is compared, never assumed, in the trajectory check:** `POST /plan/trajectory-check` accepts `orientations` (location name -> quaternion `[w, x, y, z]`). The replica solves only the position, so the planner reads the rotation of the tool frame at the reached joints with `POST /fk` and compares it with the one asked for (`plan_trajectory.orientation_tolerance_rad`, 0.05 by default). A match is counted in `orientations_verified`; a mismatch goes to `unchecked` and the verdict is `unchecked`, never `accepted` (a broken limit or an unreachable goal is still `rejected`). 7 tests.

- Build version synchronized with `hydra-umc.project.json` and the repository-native version source.

## [0.2.0] - A plan as a trajectory, checked by the physics replica before anyone approves it (POST /plan/trajectory-check, off by default, plantrajectory in the configuration file): each MOVETO of the configured robot becomes a goal for... (and 7 more changes)

- **A plan as a trajectory, checked by the physics replica before anyone approves it (`POST /plan/trajectory-check`, off by default, `plan_trajectory` in the configuration file):** each MOVE_TO of the configured robot becomes a goal for the position of the tool frame (the locations of the request, in millimetres), `POST /ik` of HYDRA-UMC-PHYSICS-REPLICA solves it starting from the joints reached by the previous move, the joint positions are joined by straight lines in joint space and sampled over the time of the step, and `POST /check-trajectory` checks limits of position, speed and acceleration. The verdict is `accepted` only when every goal was reached and the replica says the trajectory is `ok` and `complete`; a goal out of reach, a limit broken (with the step it belongs to) or a check that could not run is `rejected`, and the replica not answering is a `502`, never a verdict. It executes and releases nothing. Address, bearer token file, tool joint, starting joints, sampling and timeout are configuration values. 14 tests.

- **The build test of the repository compiles only on CI or when allowed:** for the stacks that compile (`rust`, `go`, `android`, `flutter`, `firmware-c`), `tools/build_test.py` prints `BUILD_TEST=SKIPPED` with exit status 2 on a plain PC, never a pass; `ALLOW_LOCAL_BUILD=1` allows it and a CI runner always may. The `python` and `node` stacks are not locked.

- **An administrator reads and changes the identity switch of the approval while the planner runs (`GET /settings`, `POST /settings`):** `GET /settings` answers `requireIdentity`, `verifiesTokens` and `persisted` to anyone signed in; `POST /settings` takes `{"requireIdentity": true|false, "confirm": true}` from an administrator with a signed token of HYDRA-UMC-SERVER only (an operator or a viewer is refused), needs `confirm: true` to relax it, writes the change to the configuration file (`plan_approval.require_identity`, atomically, the rest of the file kept) and prints a notice. Tightening it again needs no confirmation. The default stays `true`; without the identity key nothing can be changed. HYDRA-UMC-SERVER relays the two routes for STUDIO.

- **The approval of a plan is made by a person who is signed in (on by default, `plan_approval.require_identity`):** `POST /release` needs the signed token of HYDRA-UMC-SERVER of an operator or an administrator (`serve --identity-key-file FILE`) and `approved_by` must be that person, so the body cannot name somebody else. Without the identity key every release is refused with the reason. `plan_approval.require_identity` set to `false` relaxes it for a bench without the SERVER; it is read from the configuration file like the rest of `plan_approval`.

- **The identity of HYDRA-UMC-SERVER, off by default (`serve --identity-key-file FILE`, or `HYDRA_UMC_SEMANTIC_PLANNER_IDENTITY_KEY_FILE`):** the service verifies the signed token (HS256 JWT with `exp`, `username` and `role`) that the server issues at login and accepts it next to its own token. A viewer may read but not change, and a request with no credential is refused even on loopback, `GET /health` and `GET /stats` included: nothing is open. An address that is not loopback no longer needs a token of the service. The key is the signing key of the server, read from a file that only the group of the service may read, at least 32 characters; without the switch nothing changes. `server_identity.py` is the canonical copy of the SDK, and `python -m hydra_umc_semantic_planner.server_identity probe --port PORT` is the probe of a container, which signs a short-lived token of its own with the same key file.

- **The recovery vocabulary is imported from the SDK, which is now a required dependency:** `recovery.py` takes the codes and their default actions from `hydra_umc_sdk.mcu_errors` when it loads and keeps only the wording of each reason (a code of the SDK without a reason stops the module from loading, and an action changed in the SDK changes the planner). The SDK is pinned in `pyproject.toml` to its tag `v0.5.2` (installed from the archive of the tag, so the container needs no git).

- **The recovery table is checked against the shared vocabulary of the SDK:** `tests/test_recovery_sdk_vocabulary.py` compares every code and default action of the planner with `hydra_umc_sdk.mcu_errors` (4 tests), so a code added or changed in one place and not in the other fails the CI. 

- **The manifest declares the uniform `GET /health` route:** `service.health_path` is `/health` now. The route stays closed (404) until the service switch opens it, and the health checks of the server and of the family ask `/stats` after a 404 on `/health`.

## [0.1.9] - Behaviour change: approvals are signed by default. serve now requires a signed approval (HMAC-SHA256 over the plan fingerprint, the approver, the robot and the time window; Ed25519 optional with planapproval.algorithm) and... (and 2 more changes)

- **Behaviour change: approvals are signed by default.** `serve` now requires a signed approval (HMAC-SHA256 over the plan fingerprint, the approver, the robot and the time window; Ed25519 optional with `plan_approval.algorithm`) and refuses to start without a key and a robot, instead of accepting the words of the request. The new `plan_approval` section of the configuration file sets `require_signed` (true by default; `false` is for development only and is announced at start), `algorithm`, `key_file` (outside the repository), `robot_id` and `start_without_key` (the service starts without the key and refuses every release with the reason). The deployment profile turns it on with `/etc/hydra-umc/plan-approval.key`; the general file keeps it off for a planner started by hand. `sign-approval` takes `--algorithm`. 7 new tests.

- **Property-based tests of the safety gate:** `tests/test_property_safety_gate.py` (seeded generated cases, no new dependency; the Ed25519 case is skipped where `cryptography` is not installed) checks that only the untouched, fresh, correctly signed `READY` verdict releases a plan, that any change to the state, the source, the counter, the signature, the key id or the algorithm, any missing field and any answer that is not a verdict is a refusal with a reason, that the age limit is exact in both directions, that a replayed counter is refused, that every state other than `READY` is refused even when signed, that a failure of the service never raises and never releases, and that every value outside the range of the settings is refused. A local mutation run of `safety_gate.py` left 12 of 156 mutants, all of them equivalent changes; the method and the figures are in `docs/TESTING_STRATEGY.md`. The mutation run is not part of the CI.
- **A uniform `GET /health`, closed by default:** `serve --health-open` (or `HYDRA_UMC_SEMANTIC_PLANNER_HEALTH_OPEN=1`) makes the service answer `GET /health` with `{"status": "ok", "service": ..., "version": ...}`, the same body in every service of the family, so a watchdog reads the health of any of them the same way. Without the switch the route answers `404` like a route that does not exist. This service has no bearer token, so it answers only a caller on loopback. The body carries no path, configuration or secret; the health path the manifest declares does not change.

## [0.1.8] - A safety gate before the release of a plan that is on in the deployment profile of the CM5, a memory of recoveries that can be kept in the data lake, a symbolic planner, a voice intent route and a recovery that only tightens

- **Symbolic planning behind `decompose_goal()` (off by default).** With `symbolic_planner.enabled` set to `true` in the configuration file, the goal that the rules understood becomes a small PDDL-lite problem (preconditions, negated preconditions, add and delete effects over a closed set of operators) and the steps come from a deterministic breadth-first search bounded by `max_nodes` and `max_plan_length`. The plan is replayed from the start state and discarded if any precondition breaks; when nothing is found the answer is a miss, never the template. It only proposes: validation, the fingerprint, the person's approval and the safety gate of `POST /release` are unchanged. The start, pickup, assembly and destination locations are configuration values. 11 tests.

- **A bounded memory of how recoveries ended (off by default).** With `failure_memory.enabled` set to `true`, `POST /recover/outcome` records the component, the error code, the action and SUCCESS or FAILURE of a proposed recovery, and nothing else (never the free text of a failure). The memory keeps at most `max_entries` records for at most `ttl_s` seconds and may be kept in a file (`path`). An action that failed `min_failures` times and never worked is proposed as `ESCALATE_TO_OPERATOR`; the memory can only make a recovery more cautious, never relax an escalation or an abort. Without the switch the route answers 404 and `POST /recover` is unchanged.

- **Changed: the safety gate is ON in the deployment profile.** The new profile `configs/deploy-cm5.json`, which the systemd unit selects through `HYDRA_UMC_SEMANTIC_PLANNER_CONFIG`, sets `safety_gate.enabled` to `true`: a plan is released only while HYDRA-UMC-SAFETY-ZONES answers with a fresh, READY and validly signed verdict, and the verification key is read from `/etc/hydra-umc/safety-state.key`, outside the repository. The general file `configs/semantic-planner.json` keeps the gate off, so a planner started by hand for development behaves as before; the difference between the deployment profile and development is described in the documentation. 8 tests (valid signature, no answer, invalid signature, missing key).

- **A missing safety key no longer stops the planner in the deployment profile.** With `safety_gate.start_without_key` set to `true` (the profile does; the default is `false`), a key or token file that cannot be read leaves the planner running with a gate that refuses every `POST /release` and says why, while `POST /decompose` and the proposals keep working. Without the switch a bad file is still an error at start.

- **The memory of recoveries can be exported to a local data lake and read back (off by default).** With `failure_memory.export.enabled` set to `true`, each recorded outcome is sent to HYDRA-UMC-DATALAKE through `POST /ingest/batch` (kind `recovery_outcome`, field `component/error_code/action`, value 1 or 0; never the free text of a failure) by a thread of its own, with a bounded queue and bounded retries, so a slow or missing data lake never delays an answer. The address is loopback by default; another address needs `token_file` and https, or `allow_plaintext` set on purpose. At start (`load_on_start`) the memory reads the failures back with `GET /query`: every record is validated, a corrupt, foreign, future or expired one is ignored and counted, only failures are taken, and a record already held is not counted twice, so a reload can only make a recovery more cautious. Every value is in `failure_memory.export` of `configs/semantic-planner.json`. 8 tests against a simulated data lake.

## [0.1.7] - A fail-closed safety gate before the release of a plan and a voice intent route that only proposes

- **Safety gate before a release (off by default).** With `safety_gate.enabled` set to `true` in the configuration file, `POST /release` also asks HYDRA-UMC-SAFETY-ZONES for its last verdict (`GET /state`) and releases nothing unless that verdict is READY, fresh (`max_age_ms`, default 2000) and, by default, signed (`require_signature`; HMAC-SHA256 with `key_file`, or Ed25519 with a public key). It fails closed: a safety service that does not answer, an answer that is not a verdict, an old, unsigned, forged or replayed verdict and every state other than READY keep the plan from being released, with the reason in the answer, and a person's approval is still required. The gate is asked only after that approval has passed. A planner started with the gate on and no key refuses to start. Without the switch `/release` answers exactly as before. 28 tests, including one against the real signer of the safety service.

- **A voice intent becomes a proposal (off by default).** With `voice_intents.enabled` set to `true`, `POST /voice/intent` takes an intent already parsed by HYDRA-UMC-VOICE-UI (`{"name": "start_mission", "entities": {"mission_id": "..."}}`), looks the mission up in the catalogue `voice_intents.mission_goals` of the configuration file and answers the same proposal as `POST /decompose` (`executable` false, `requires_approval` true, `source` `voice`), which only `POST /release` can release. A mission that is not in the catalogue is a miss, never a guess; `stop`, `status` and any other intent never become plans. With the switch off the route answers 404.

- **`GET /metrics` in the text format of Prometheus:** the version, the uptime, the responses by class of status (2xx to 5xx) and the health, the aggregate of the checks of the service; only numbers about the service, never a path, an address, a token or a body. Open like `/stats`. The code is the canonical `service_metrics.py` of HYDRA-UMC-SDK, copied byte for byte. 3 tests against a real server.

## [0.1.6] - Plans that can be simulated before they are run

- **Plans can be simulated before they are run:** `POST /plan/simulate` checks a list of steps (robot, dependencies, resources, duration) against declared constraints (workspace box, catalogue of locations, robots available, maximum step and plan time) and walks it on a simulated clock with a small state per robot (position, gripper). The answer is a verdict with EVERY broken rule (rule, step, value, limit) and, where one follows, a deterministic suggestion; it never executes or releases anything (`executable: false`). The route is off by default (`plan_simulation.enabled` in the configuration file): with the switch off it answers `404` as before. An input that is not understood is a `400`, never an `accepted`. See `docs/PLAN_SIMULATION.md`.

## [0.1.5] - A plan expressed as the common Operation of the SDK, out-of-range actions aborted, signed approvals and the universal README

- **A plan is expressed as the common Operation of the SDK:** `POST /decompose` answers with `operation` (`kind` `execute_plan`, `status` `received`, the `target` and `priority` of the request, the steps, the goal and the fingerprint in `params`; the same plan is the same `operation_id`), the shape that the orchestrator and the job dispatcher take as a mission or a job. It does not release anything: `executable` stays `false` until `POST /release`.
- **An out-of-range action is aborted:** `OUT_OF_RANGE` now proposes `ABORT` instead of `SWAP_TOOL`. The earlier action stays available with `recovery.out_of_range_action` set to `SWAP_TOOL` in the configuration file (`configs/semantic-planner.json`, `--config FILE` on `recover` and `serve`, or `HYDRA_UMC_SEMANTIC_PLANNER_CONFIG`); an unknown value is refused.

- **Approvals can be signed, with an expiry and a robot:** `serve --approval-key-file FILE --robot-id ROBOT` (off by default) makes `POST /release` ask for `robot_id`, `issued_at_ms`, `expires_at_ms` and an HMAC-SHA256 `signature` over the plan fingerprint, the approver, the robot and the time window (one hour at most). An approval that is unsigned, altered, expired, for another plan or for another robot releases nothing. The new `sign-approval` command produces the fields. Without the switch the behaviour is unchanged.

- **README in the universal layout:** the README and its seven translations follow the layout that the four families share (22 sections in a fixed order), with an architecture picture and a repository-structure picture drawn from `docs/architecture.json` and `docs/structure.json`; the CI validator checks both pictures and the file tree.

- **The layout of the README is checked in the CI:** the validator runs `tools/universal_readme_check.py` and lists, as a warning, what differs from the universal layout of the README.
- `docs/LLM_REQUIREMENTS.md` lists what must hold, and be tested, before a language model is connected to the planner: closed vocabulary, targets from the catalogue of the cell, untrusted text kept apart, limits and approval outside the model, explanation produced by code.

## [0.1.4] - The gripper is followed along the plan and the parameters of a step cannot be changed

- **The gripper is followed along the plan.** `validate_plan` walks the steps with a symbolic gripper (empty at the start): a GRIP while it already holds something, and a RELEASE with nothing held or of something other than what is held, are issues at their own step (`gripper_state_issues`). A plan may end holding its target; what the templates produce is always valid.
- **The parameters of a step cannot be changed.** `Step.params` is a read-only, hashable `Params` (a plain dict is accepted and copied; `dataclasses.asdict` and JSON give the dict they always gave; the fingerprint of a plan is unchanged), so a step can be hashed and a plan cannot be edited after it was proposed.

- The manifest declares the health route of the service (`/stats`), so the service registry, the ecosystem status of the server and the watchdog know where to probe it.
- Building no longer changes the version; raising it is the explicit `bump` command (`python tools/hydra_project_tool.py bump`). The build scripts only report the version they built, and CI fails if a build script runs a bump.
- The build and run scripts use the Python of the `.venv` directly instead of an activate script, and create the venv with the `py` launcher when there is one; CI fails if a script activates a venv.
- The banner follows the animated style of the ecosystem banners, with the name, the kind and the technologies of the project.
- Added `tools/hydra_project_tool.py`: the same `validate`, `test`, `version`, `status` and `bump` commands in every repository. The checks run with `HYDRA_UMC_CI=1` and fail if the version changes; only `bump` changes it.

## [0.1.3]

- Maturity is functional: nothing here has been verified on real hardware yet.
- The READMEs say, in the eight languages, what is planned and what has only been tested against fakes, emulators or fixtures, and carry a short safety and security status note.

## [0.1.2] - Safer goal parsing, recomputed release checks, bounded recovery

- **Negated or ambiguous goals no longer become plans:** "do not pick ...", "never assemble ..." used to produce the plan for the forbidden action, and a goal fitting several templates silently used the first one. Negated goals (English and Spanish), goals matching more than one template and goals without a real object now get no plan.
- **The object is read after the verb:** the target used to be the last word of the sentence ("bin", "now", "carefully"). It is now the word after the verb (and the destination after `place`); pronouns, adverbs and connectors are never an object.
- **Goal length is bounded:** goals longer than 512 characters are refused (`400` over HTTP), and the pick/place pattern no longer backtracks quadratically, which let a 1 MiB request keep the service busy for minutes.
- **Release recomputes what it checks:** `release_for_execution()` recomputes the cost and compares the explanation with the one derived from the plan instead of trusting the proposal, and accepts the robot's declared `capabilities`.
- **Decompositions are proposals:** `POST /decompose` answers `executable: false` with the plan fingerprint, estimated cost and explanation; the new `POST /release` checks the approval fingerprint against the plan before it is released.
- **Recovery is bounded:** `FailureContext.attempt` (and `attempt` on `POST /recover`) makes `TIMEOUT` and `GRIP_LOST_SEAL` escalate to the operator after 1 and 3 automatic attempts.
- **Stricter input and exit codes:** `goal`, `component`, `error_code` and `detail` must be text (no more `"None"`), and `decompose` exits `3` when no plan is found (71 tests).
- **Docs:** README title, badges and package description no longer claim an LLM or a Hailo-10 target that does not exist yet; the limits of the rule-based planner and the new API are documented in all languages.

## [0.1.1] - Non-object JSON bodies are a 400, idle connections dropped, Portuguese README

- **A non-object JSON body crashed the handler:** `POST /decompose` and `POST /recover` read the body with `json.loads()` and indexed it as an object, so valid JSON that is not an object (a list, a string, `null`, a number, a boolean) raised a `TypeError` nothing caught - the handler thread died with a traceback and the client got no response at all. It is now a `400` ("the JSON body must be an object"), and the server keeps answering afterwards (confirmed against the real server with five body shapes on both routes).
- **Idle connections are dropped:** the HTTP handler had no connection timeout, so a client that opened a connection and sent nothing held a handler thread forever. A silent client is now dropped after 15 seconds; the limit covers socket I/O only.
- **Tests:** new tests cover the five non-object bodies on both routes and the dropped idle connection (59 tests).
- **Docs:** the README test count and the sample version line are corrected, and a README in Portuguese (`README_por.md`) joins the other translations.

## [0.1.0] - Approval, cost limits and explanation before execution

- `approval.py`: `propose()` turns a plan into a proposal with a stable fingerprint, a
  step-by-step explanation and an estimated cost. `release_for_execution()` releases it only
  when the plan validates, has an explanation, is within the step and cost limits and carries
  an approval by a named person for *that exact plan* (the approval holds the fingerprint, so
  it cannot release another plan and a tampered proposal is detected). Ten new tests.

## [0.0.9] - stricter untrusted plan validation

- **New `Dockerfile`**, closing the real gap HYDRA-UMC-COGNITIVE-NODE's
  own `docker-compose.yml` named ("do not have published Dockerfiles
  yet"). Same `--addr`/`--port` CLI the real CM5 systemd unit
  (`systemd/hydra-umc-semantic-planner.service`) already runs, bound to
  `0.0.0.0` instead of `127.0.0.1` - a container's own network namespace
  is the real isolation boundary here, not the loopback bind, and
  `127.0.0.1` inside a container would be unreachable from
  HYDRA-UMC-COGNITIVE-NODE's own container over the compose network.
  Non-root. Not build-tested (no Docker runtime on this dev machine) -
  every path/flag matches the one already verified live on the real CM5.
- **`api.py`'s `_read_json_body()` now caps request bodies** (`MAX_BODY_BYTES`,
  1 MiB) - found on code review: this
  endpoint used to read `Content-Length` bytes with no upper bound before
  parsing, so a malformed or oversized header let a caller force unbounded
  memory buffering. An over-limit request is drained (up to `DRAIN_CAP_BYTES`)
  before the clean 400 is sent, avoiding a real `ConnectionAbortedError` race
  where the client's own send() is still in flight when the handler closes
  the connection - same root cause and same fix already shipped for this
  exact gap in HYDRA-UMC-ANOMALY-DETECTOR. New end-to-end regression test
  against a live server, not just the helper function in isolation.
- Required primitive parameters must now be text; invalid external plan data
  is reported as a `PlanIssue` rather than raising while calling `.strip()`.
- Empty plans are explicitly invalid and cannot be presented as executable.
- **`.github/workflows/ci.yml`** - the real `tests/` pytest suite is now
  actually installed and run in CI. The baseline workflow's Python
  handling previously only compile-checked (`py_compile`) every `.py`
  file and validated the manifest/docs - it never ran `pytest`, so a
  regression in `tests/` could be merged without CI ever failing.
  CI-only fix, no runtime code changed, no version bump.

## [0.0.8]

- **An optional, real declared-capability catalog reaches
  `validate_plan()`/`validate_step()`/`POST /decompose`.** A well-formed
  step (right params) was never enough on its own - a fixed template
  producing a real `GRIP` step doesn't know whether the robot that would
  actually run it ever declared it has a gripper at all. New optional
  `capabilities: frozenset[str] | None` parameter (`"capabilities"` in
  the `POST /decompose` JSON body, a list of primitive names): when
  supplied, a step whose primitive isn't declared is a real, distinct
  issue (`"primitive 'X' is not in this robot/cell's declared
  capabilities"`), reported alongside any param issues on that same
  step. Omitted (the default, and every pre-existing caller) validates
  params only, exactly as before this parameter existed.

  Deliberately NOT attempted here: real POSTcondition verification (did
  `GRIP` actually end up holding its target) - that needs live feedback
  from a real executor (HYDRA-UMC-ORCHESTRATOR) this project doesn't
  have yet; fabricating a postcondition schema nobody could verify would
  be worse than not having one. See `validation.py`'s own updated header
  comment.

  10 new tests (6 in `test_validation.py`, 4 real end-to-end HTTP tests
  in `test_api.py`), 47 total. Confirmed via a real git-stash-based
  regression check that they fail against the pre-fix source.
  `docs/CLI_REFERENCE.md` updated with the new field's real contract.

## [0.0.7] - Real v0: JSON/HTTP server mode, plus CM5 deployment

- **`api.py`** (new) - `POST /decompose` and `POST /recover` reach the
  exact same `decompose_goal()`/`validate_plan()`/`propose_recovery()`
  functions the CLI's own subcommands already run. Real gap this closes:
  this project's own rule-based decomposition/recovery logic was only
  ever reachable as a one-shot CLI.
- **`main.py`** - new `serve` subcommand (`--addr`/`--port`, default
  `127.0.0.1:8109`).
- **`systemd/hydra-umc-semantic-planner.service`** (new) - loopback-only
  unit for `HYDRA-UMC-OS/provisioning/install_semantic_planner.sh` (new,
  that repo), same stdlib "copy src/ + PYTHONPATH" shape as
  `install_datalake.sh`.
- 7 new tests (`tests/test_api.py`, real end-to-end HTTP, reusing this
  repo's own `tests/test_cli.py` fixture shapes) - 36 total.

## [0.0.6] - Removed a private-document reference from public source/README

- **`recovery.py`/`README.md`** - both named a private internal design
  document (section D.4) as the source of the recovery error-code
  vocabulary. New `docs/RECOVERY_CONTRACT.md` makes that vocabulary
  public and self-contained instead - no private document is needed to
  encode or interpret a recovery request.
- **`tools/ci_validate.py`** - the public/private documentation boundary
  check only ever looked for one private marker; extended to also reject
  the private design document's own name, so this class of leak is
  caught automatically going forward. New `validate_local_markdown_links()`
  also rejects a relative Markdown link whose target file doesn't exist.
  `CI_VALIDATION=PASS`.
- 27/27 tests passing.

- Build version synchronized with `hydra-umc.project.json` and the repository-native version source.

## [0.0.5] - Deterministic-plan guarantees, precondition validation, property tests

- **Real precondition validation** (`validation.py`, new) - `REQUIRED_PARAMS` defines what each real primitive genuinely needs (`MOVE_TO` needs `location`; `GRIP`/`RELEASE`/`INSPECT` need `target`; `WAIT` needs nothing), and `validate_plan()`/`validate_step()`/`is_plan_valid()` check every step of a `Plan` against it. Wired into the `decompose` subcommand: a plan that fails its own preconditions is now refused (exit 1, every issue listed) instead of being handed off as execution-ready. `decompose.py`'s real templates never actually trigger this today - a regression test proves it - but it is the real contract a future LLM-based planner (this project's own roadmap) would have to satisfy, since it can't guarantee well-formed params the way a fixed template can.
- **Real property tests for `decompose_goal()`** - a determinism property (the same goal decomposed twice always produces the identical plan), a fuzz property (500 random strings, fixed seed for reproducibility, over 0-40 characters: never crashes, and any plan it does return always passes its own precondition check), and a fixed corpus of real invalid-goal edge cases (empty/whitespace-only, punctuation noise, and near-miss words that contain a known keyword only as a substring of a longer word, verified directly against the real compiled patterns rather than assumed).
- 13 new tests (`test_validation.py` new, plus additions to `test_decompose.py`/`test_cli.py`) = 27 total.
- Real verification: ran `decompose` live against a real goal (passes validation unchanged) and an unmatched goal (unchanged honest miss).

## [0.0.4] - Real v0 rule-based decomposition and recovery
- `primitives.py` - a real, closed vocabulary of robotic command primitives (`MOVE_TO`/`GRIP`/`RELEASE`/`INSPECT`/`WAIT`) a `Plan` is made of.
- `decompose.py` - real rule-based task decomposition (`decompose_goal()`) over a small known goal vocabulary (assemble/pick-and-place/inspect). Honestly template-based, not a local LLM - same reasoning as the sibling HYDRA-UMC-VOICE-UI's real rule-based intent parser and HYDRA-UMC-DOCS-QA's real TF-IDF index instead of an embedding model.
- `recovery.py` - real rule-based semantic recovery (`propose_recovery()`) over the MCU adapter error-code vocabulary (`INVALID_STATE`/`OUT_OF_RANGE`/`ESTOP_ACTIVE`/`TOOL_INCOMPATIBLE`/`TIMEOUT`/`UNSUPPORTED`), plus the README's own worked example (`GRIP_LOST_SEAL` -> increase pressure). `ESTOP_ACTIVE`/`UNSUPPORTED`/unknown codes always escalate to a human, matching the ecosystem safety rule that AI/UI never overrides a physical safety condition.
- `main.py` - two new subcommands: `decompose "<goal>"` and `recover --component X --error-code Y [--detail "..."]`. Bare invocation is unchanged: identity/version/role.
- 14 new real tests (`tests/`) - decomposition coverage for every template plus an unmatched-goal case, recovery coverage for every rule including the safety-critical `ESTOP_ACTIVE` case and an unknown-code fallback, and a real end-to-end CLI round-trip for both subcommands.

## [0.0.3]
- Copyright/license header on every source file and build/run script.
- `CHANGELOG.md` (this file).
- Extended documentation across `README.md` and its 4 translations:
  advanced technical/architecture section, detailed build/run
  troubleshooting, and a full "Related Projects" section.

- Inline comments explaining the *why* behind non-obvious decisions
  (versioning scheme, src-layout, why this child has no hardware/
  firmware/os/models of its own).

## [0.0.0]
- Initial Python scaffolding: `pyproject.toml` (setuptools, src-layout),
  `src/hydra_umc_semantic_planner/__init__.py` + `main.py` (real entry
  point - prints identity/version/role, exits 0).
- `bump_version.py` - version bump applied to
  `pyproject.toml` and mirrored into `__init__.py`.
- `build.sh` / `build.bat` - create/activate a venv, install the package
  editable, verify it compiles and imports.
- `run.sh` / `run.bat` - run the entry point.
