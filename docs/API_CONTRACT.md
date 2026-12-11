# SOVEREIGN local IPC v1

The native process launches `python -m sovereign.ipc` and passes anonymous pipes as stdin and stdout. The worker requires pipes on both handles. Possession of the inherited handles is the local transport credential. The worker opens no IPC listener. Keep the handles private to the process owner. The worker isolates protocol streams from library stdin and sends diagnostics to stderr.

Each frame contains one UTF-8 JSON object followed by LF. The request limit is 16,384 bytes including LF. Malformed UTF-8, duplicate fields and nonstandard JSON constants are invalid. Oversized or unterminated frames close the session. Request IDs are strings containing 1–64 ASCII letters, digits, underscores or hyphens. Use a unique ID for each request. IDs correlate responses and do not deduplicate side effects.

```json
{"v":1,"id":"1","method":"turn.start","params":{"mode":"task","text":"What is the local time?"}}
{"v":1,"id":"1","result":{"turn_id":"e3e641cc10e04cb39cf348289da194fb"}}
{"v":1,"event":"turn.state","turn_id":"e3e641cc10e04cb39cf348289da194fb","data":{"state":"planning"}}
```

A request contains exactly `v`, `id`, `method` and `params`. A reply contains `v`, `id` and exactly one of `result` or `error`. Errors contain a stable `code`. If a request could not be correlated, `id` is null. Events contain exactly `v`, `event`, `turn_id` and `data`.

## Methods

| Method | Params | Result |
| --- | --- | --- |
| `runtime.health` | `{}` | Product version, process uptime and CPU time (seconds), logical CPU count, active turn ID or null, microphone mute state |
| `runtime.capabilities` | `{}` | Supported turn modes, exact-scope tool descriptors, voice activation and cancellation modes |
| `turn.start` | `{mode, text?}` | New turn ID |
| `turn.cancel` | `{turn_id}` | The active turn ID for which cancellation was requested |
| `voice.mute` | `{muted: boolean}` | Current mute state |
| `permission.resolve` | `{turn_id, permission_id, allow: boolean}` | Empty object |
| `runtime.shutdown` | `{}` | Empty object before intake closes |

The worker accepts one turn at a time. A start reply precedes all events for that turn. Each accepted turn emits one `turn.finished` if the connection remains open. The acknowledgment indicates queue admission. On EOF or shutdown, the owner should discard unfinished UI state and let the child exit. After a short grace period the owner can terminate its process tree. Never replay tasks automatically after a lost acknowledgment or connection.

The `chat`, `task` and `memory` modes require nonblank `text` of at most 2,000 Unicode code points, with no NUL or unpaired surrogate. `voice`, `speaker`, `history`, `reset` and `models` take no text.

| Mode | Behavior and terminal payload |
| --- | --- |
| `chat` | Streams local conversation. The model response has no execution authority. |
| `task` | Accepts independently resolved instructions for supported desktop, workspace and informational operations. Returns `task_id`, `steps` and `summary` when a plan runs. An unsupported instruction returns `unsupported`. |
| `voice` | Opens the microphone for one utterance, transcribes locally and routes supported task and memory requests or local conversation. State and data events are shared with the relevant mode. |
| `speaker` | Synthesizes and plays a fixed test phrase. The turn reports completion after the Windows audio stream finishes playback. |
| `memory` | Uses the existing remember, recall, forget and list grammar. Returns `memory` for these operations. Also supports `memory status`, `enable conversation history`, `disable conversation history` and `clear task history`, which return `settings`. |
| `history` | Returns up to 50 recent persistent task summaries in `tasks`. |
| `reset` | Clears conversation context and stored turns. |
| `models` | Returns bounded local inventory information in `models`. Ollama reports `installed`, `missing` or `unavailable`. Speech asset flags record file presence. |

## Events

| Event | Data |
| --- | --- |
| `turn.state` | `state` and optional `step`, `tool`, `total`. States include `initializing_voice`, `listening`, `transcribing`, `thinking`, `planning`, `waiting_for_authorization`, `executing`, `verifying` and `speaking`. |
| `voice.amplitude` | `peak`, measured input peak between zero and one, at most about 10 updates per second, followed by zero when capture ends |
| `voice.transcript` | `text`, the local transcript |
| `voice.output_failed` | Empty object. The UI should preserve any transcript, response text or valid task result. |
| `chat.delta` | `text`, append to the response in arrival order |
| `permission.request` | `permission_id`, `transcript`, scoped `actions` and `expires_in_seconds` |
| `task.step` | `step`, `tool`, `status`, emitted after independent verification or failure |
| `turn.finished` | `status` and optional mode-specific result fields |

Terminal statuses include `completed`, `denied`, `failed`, `unverified`, `unsupported`, `not_found`, `no_speech`, `cancelled` and `timed_out`. For scoped tasks, inspect the individual step results before offering a retry. A completed chat turn means the model response stream finished. A completed scoped task requires positive tool-specific evidence.

Valid request error codes are `invalid_request`, `invalid_json`, `invalid_frame`, `unsupported_version`, `unknown_method`, `invalid_params`, `busy`, `microphone_muted`, `turn_not_active` and `permission_not_pending`.

## Authority and interruption

Submitting a typed task through the native client gives authority only for the exact actions independently resolved from the submitted text. Voice tasks that would change desktop, workspace or memory state wait up to 30 seconds for a one-time native decision tied to the turn. Render the transcript and action list as text. Only an explicit local user action should send an allow decision. Denial, expiry, mute, cancellation and owner disconnect prevent pending permission from authorizing new work.

Cancellation and the 180-second turn budget are cooperative. They stop capture, playback and future scoped steps at checkpoints. A blocking system call, model read or native inference may take time to return. An action in progress may have side effects and remain in the result if it was verified. The client should show cancellation as pending until a terminal result or a worker exit.

The worker handles browser, research and engineering input in chat as conversation. Those modules have no execution entry point through v1. Their existing terminal entry points remain available during development.
