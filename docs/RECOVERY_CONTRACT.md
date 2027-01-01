<!-- =============================================================================
HYDRA-UMC-SEMANTIC-PLANNER - Public recovery error contract
Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
GPL-3.0-or-later - see LICENSE
============================================================================= -->

# Public Recovery Contract

## Purpose

This document defines the public error vocabulary consumed by
`recovery.py`. It is intentionally self-contained: callers do not need a
private design document to encode or interpret a recovery request.

## Error codes and default action

| Error code | Meaning | Planner action |
|---|---|---|
| `INVALID_STATE` | The reported component state is incompatible with the plan. | `ABORT` |
| `OUT_OF_RANGE` | The request exceeds the declared tool range. | `ABORT` (`SWAP_TOOL` by configuration) |
| `ESTOP_ACTIVE` | A physical emergency stop is active. | `ESCALATE_TO_OPERATOR` |
| `TOOL_INCOMPATIBLE` | The mounted tool cannot perform the request. | `SWAP_TOOL` |
| `TIMEOUT` | No response arrived before the declared deadline. | `ESCALATE_TO_OPERATOR`; `RETRY` once only when the caller says the step is `repeatable` |
| `UNSUPPORTED` | The downstream component does not implement the request. | `ESCALATE_TO_OPERATOR` |
| `GRIP_LOST_SEAL` | A declared gripper vacuum seal was lost. | `INCREASE_PRESSURE`, then evaluate again |

Unknown codes always produce `ESCALATE_TO_OPERATOR`. The planner proposes a
recovery; it never clears an emergency stop, changes a physical safety system
or sends motion directly.

## Shared vocabulary

The seven codes and their default actions are defined once in the SDK (`hydra_umc_sdk.mcu_errors`). The planner IMPORTS them when it starts: the action of each code is the one of the SDK, and the planner only keeps the wording of the reason of each code (a code the SDK adds without a reason here stops the module from loading). The SDK is therefore a required dependency, pinned in `pyproject.toml` to its published tag `v0.5.2` and installed from the archive of that tag (no git needed, also inside the container), and `tests/test_recovery_sdk_vocabulary.py` checks that the table and the vocabulary agree.

## Configuration

`configs/semantic-planner.json` holds the recovery policy. It is read from the
file given with `--config` (`recover`, `serve`) or named by the variable
`HYDRA_UMC_SEMANTIC_PLANNER_CONFIG`; without either, the safe defaults apply.

| Key | Values | Default |
|---|---|---|
| `recovery.out_of_range_action` | `ABORT`, `SWAP_TOOL` | `ABORT` |
| `recovery.attempt_window_s` | seconds the service remembers a failure to count the attempts itself (`0`: only the caller's `attempt`) | `600` |

`ABORT` stops the action: a motion beyond the real limits of the tool is not
retried by itself. `SWAP_TOOL` restores the earlier contract for installations
that rely on it. Any other value is refused and the command exits with an error.

## Compatibility rules

- New codes require a documented meaning, a deterministic default action and
  a negative test for unrecognised consumers.
- Existing code meanings and safe defaults are immutable within a minor
  release line; the only change is the default action of `OUT_OF_RANGE`,
  which is now `ABORT` and can be set back to `SWAP_TOOL` in the configuration.
- Callers must treat an unknown code as unsafe and await an operator or a
  versioned adapter update.

## Proof of a release

To hand a released plan to the orchestrator or the job dispatcher, send its `operation_id` to `POST /release` and copy the
`approval_proof` of the answer into `params.approval_proof` of the operation. It names the task, the plan, who approved it
and when it expires (at most 5 minutes). The three programs read the same key file from `HYDRA_UMC_RELEASE_KEY_FILE`;
without it no proof is made and operations that require an approval are refused.
