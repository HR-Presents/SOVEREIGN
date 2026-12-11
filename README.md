<div align="center">
  <img src="docs/assets/sovereign-mark.svg" width="116" height="116" alt="SOVEREIGN blue sigil">
  <h1>SOVEREIGN</h1>
  <p><strong>Autonomous Local Personal Intelligence System</strong><br>HR-Presents</p>
  <img alt="Development alpha" src="https://img.shields.io/badge/STATUS-DEVELOPMENT_ALPHA-9A6B28?style=flat-square">
  <img alt="Windows x64" src="https://img.shields.io/badge/PLATFORM-WINDOWS_X64-1677FF?style=flat-square">
  <img alt="Local inference" src="https://img.shields.io/badge/INFERENCE-LOCAL_OLLAMA-176477?style=flat-square">
</div>

SOVEREIGN brings local conversation, speech, memory and authorized computer operations into a Windows-first intelligence system. Its single-page Intelligence Interface pairs a state-driven blue 3D Core with text input, microphone capture and streamed responses. The terminal runtime exposes a wider set of operations for development and testing.

[Windows setup](#windows-quickstart) · [Capabilities](#core-capabilities) · [Architecture](#architecture) · [Development](#development-and-verification)

## Windows quickstart

**Prerequisites** · Windows x64, Git, Python 3.12, Node.js 24 with npm, and Ollama. Use PowerShell. The current development checkout for the browser interface is `feat/sovereign-desktop-frontend`.

### Install and open the Intelligence Interface

Run these commands from the directory where you want to clone the repo. If you already have a SOVEREIGN checkout, skip the clone and run the build and launcher from a checkout of that frontend branch.

```powershell
git clone --branch feat/sovereign-desktop-frontend https://github.com/HR-Presents/SOVEREIGN.git
Set-Location SOVEREIGN
py -3.12 -m venv .venv

ollama pull qwen3.5:2b

$env:PYTHONPATH = (Get-Location).Path
Set-Location frontend
npm.cmd ci
npm.cmd run build
..\.venv\Scripts\python.exe launch.py
```

Keep Ollama and the launcher running. Open [http://127.0.0.1:8765](http://127.0.0.1:8765) in Chrome or Edge. Wait for **Local runtime online**, then send a text command such as **Explain local inference in two sentences**. If Ollama is not already running, start it in a separate PowerShell window with `ollama serve`. Text conversation and supported memory commands need no extra Python packages on this branch.

**Quick checks**

| What you see | What to check |
| --- | --- |
| **Local runtime offline** | Confirm the launcher is still running and open its loopback URL. The static preview has no connected runtime. |
| **Ollama offline** | Start Ollama and run `ollama list` to confirm it responds. |
| **Local model missing** | Run `ollama pull qwen3.5:2b` and wait for the runtime status to refresh. |
| **Voice assets unavailable** | Install the optional dependencies and provision both speech assets below. |
| Port 8765 is in use | From `frontend/`, run `..\.venv\Scripts\python.exe launch.py --port 8766` and open `http://127.0.0.1:8766`. |

### Enable local voice

From the repository root in another PowerShell window, install the backend dependencies into the same virtual environment.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

Provision the compatible **Whisper Base** model under `models/whisper/` and the **Kokoro** files `models/kokoro/kokoro-v1.0.onnx` and `models/kokoro/voices-v1.0.bin`. The configured voice is `bm_george`. The speech assets are provisioned separately. Check the exact paths in [runtime configuration](sovereign/config.py) and [installation notes](docs/INSTALLATION.md). Restart the launcher and allow microphone access when prompted.

### Start the terminal runtime

After installing backend dependencies and provisioning speech assets, run from the repository root:

```powershell
.\.venv\Scripts\python.exe -m sovereign.main
```

For optional browser and isolated engineering prerequisites, see the [backend installation guide](docs/INSTALLATION.md).

## Core capabilities

| Capability | Intelligence Interface | Terminal runtime |
| --- | --- | --- |
| Local AI conversation | Text composer, streamed replies, Stop and partial-response retention | Local conversation and streamed speech |
| Voice | Manual microphone capture, local transcription and spoken replies when configured | Local speech detection, transcription and synthesis |
| Persistent memory | Typed remember and recall commands. Spoken memory writes require confirmation. | Local SQLite memory and optional conversation history |
| Adaptive 3D Core | WebGL with a Canvas fallback, Pause/Resume, reduced motion and rendering adaptation | — |
| Windows desktop operations | Awaiting frontend integration | Constrained application and document operations |
| Browser and research | Awaiting frontend integration | Navigation, observation and experimental evidence-indexed research |
| Engineering workflows | Awaiting frontend integration | Isolated execution, behavioral verification and bounded repair |

**Controls** · Enter submits, Shift+Enter adds a line break, Alt+K focuses the composer, Alt+M toggles microphone capture, and Escape stops an active operation. Try `remember that I prefer keyboard shortcuts` followed by `recall keyboard` to exercise local memory.

## Architecture

### Frontend conversation and voice

```mermaid
flowchart LR
    Inputs["Text and microphone"] --> UI["React interface"]
    UI --> Bridge["Loopback Python launcher"]
    Bridge --> Services["Ollama, SQLite and local speech"]
    Services --> Bridge
    Bridge --> Reply["Streamed text and audio"]
    Reply --> UI
```

The launcher serves the interface and handles requests on the same loopback origin. AudioWorklet captures audio for local voice detection and transcription. The browser displays text as it arrives and plays locally synthesized audio. The Core reacts to interface state and measured audio.

### Authorized terminal operations

```mermaid
flowchart TD
    Input["Terminal instruction"] --> Route["Route and plan"]
    Route --> Gate{"Authorization required?"}
    Gate -->|"Approve or already permitted"| Action["Run supported operation"]
    Gate -->|"Deny"| End["Return denied outcome"]
    Action --> Check["Observe and check outcome"]
    Check --> Report["Report result and evidence"]
```

Supported controllers can verify specific outcomes. A completed request and a verified action have different meanings. The interface Stop control stops capture, playback or browser-side response consumption. A backend model read may finish at its next I/O checkpoint or timeout.

## Tech stack

| Layer | Technology |
| --- | --- |
| Interface and build | React, TypeScript, Vite |
| Graphics and audio | Three.js, GLSL, WebGL, Canvas, Web Audio, AudioWorklet |
| Local bridge and runtime | Python 3.12, loopback HTTP, newline-delimited JSON streaming |
| Model runtime | Ollama, Qwen 3.5 2B |
| Speech | Silero VAD, faster-whisper, Whisper Base, Kokoro ONNX |
| Storage | SQLite and browser-local motion preferences |
| Windows, browser and engineering | Windows automation, Playwright, Docker |
| Tests | Vitest, Node test runner, Python unittest |

## Development and verification

From the repository root, after installing and building the interface:

```powershell
$env:PYTHONPATH = (Get-Location).Path
Push-Location frontend
npm.cmd test
npm.cmd run build
..\.venv\Scripts\python.exe verify_bridge.py
Pop-Location
```

The bridge check uses fixture model and voice responses to verify streaming, SQLite memory and origin validation. The complete backend suite requires the Windows environment and backend dependencies documented above.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
```

[Frontend implementation](https://github.com/HR-Presents/SOVEREIGN/blob/33944160026f38b2658cbc5ef9da8ca7a493d111/frontend/README.md) · [Backend architecture](docs/ARCHITECTURE.md) · [Backend status](docs/BACKEND_STATUS.md) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)

## Project status and licensing

SOVEREIGN is a development alpha. Native packaging, the automated installer, live voice and GPU acceptance on target Windows machines, and frontend control of desktop, browser and workflow operations are pending.

Developed by HR-Presents. Project licensing remains undecided. Third-party components retain their respective licenses.
