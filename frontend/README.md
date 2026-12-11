# SOVEREIGN · Intelligence Interface

A single local-first application screen by HR-Presents. The hosted build is a visual preview in its genuine disconnected state. The Windows launcher serves the same build with access to the local backend.

## Run on Windows

Install Git, Python 3.12, Node.js 24 and Ollama. Run these PowerShell commands from the repository root after checking out the frontend branch. If the repository already has a working `.venv`, reuse it.

```powershell
py -3.12 -m venv .venv
ollama pull qwen3.5:2b
$env:PYTHONPATH = (Get-Location).Path
Set-Location frontend
npm.cmd ci
npm.cmd run build
..\.venv\Scripts\python.exe launch.py
```

Open http://127.0.0.1:8765 in Chrome or Edge. Start Ollama and leave it running. The scripts use the official backend package from this checkout. Text and memory require no extra Python dependencies for this revision. To use microphone and spoken replies, install the official backend dependencies into the same virtual environment and provision its local Whisper Base and Kokoro assets as documented in the backend installation guide.

```powershell
..\.venv\Scripts\python.exe -m pip install -r ..\SOVEREIGN\requirements.txt
```

Restart after setup. The health response checks for dependency availability and asset paths. Actual initialization happens on demand and can still report an asset or audio error. Use the microphone button or Alt+M to capture and finish an utterance. The adjacent Stop button or Escape discards capture or cancels the active UI operation. Alt+K focuses the composer, Enter submits, and Shift+Enter inserts a line break. Typed memory commands use the official grammar, for example “remember that I prefer keyboard shortcuts” and “recall keyboard”. Spoken memory writes show a contextual approval. Memory deletion remains in the terminal.

To rebuild, run `npm.cmd ci` and `npm.cmd run build` from the frontend folder. On a second laptop, clone the repo, check out the same commit, and recreate the Python environment and local model assets.

## Architecture and verification

- React and TypeScript own the single-page interaction. The local, same-origin launcher delegates typed and transcribed conversation to `IntelligenceEngine.stream`, and supported memory commands to `MemoryService`. It binds to IPv4 loopback and verifies the exact Host and Origin for mutations.
- Microphone recording stays on-device. An AudioWorklet captures bounded PCM directly and Web Audio measures the actual signal, resampling to PCM16 for the existing Silero VAD and Whisper recognizer. The existing Kokoro generator supplies WAV playback. The graphic follows actual microphone and playback signals. No browser speech service is used. Voice activation is manual and capture is bounded to one utterance.
- The Core integrates tangent flow around six vortices from deterministic Fibonacci seeds. WebGL draws depth-attenuated lines and particles with GLSL deformation, counter-rotating structural layers and traveling pulses. The Canvas fallback projects the same 3D paths. Hardware concurrency informs the initial profile, and repeated slow draw calls lower internal resolution. The header control freezes the Core in place and resumes from the same angle. The choice persists in the browser and defaults to the system reduced-motion preference. Animation pauses offscreen or in a hidden tab.
- `npm.cmd test` exercises frontend stream framing, runtime detection, and geometry. `..\.venv\Scripts\python.exe verify_bridge.py` exercises the actual conversation engine against an Ollama fixture, the official SQLite memory service, origin validation and voice transport with fixture engines. The production build and all eight frontend tests passed. Cloud Chrome verified submission, streamed text, draft recovery after a rejected command, and preservation of partial text after Stop using a local contract fixture.
- Production size was about 771 kB JS, 208 kB gzip, and 6.5 kB CSS, 2.3 kB gzip. Windows microphone performance, Whisper/Kokoro inference, real GPU frame rates and target laptop measurements are unverified.

## Integration boundary

`main` and the frontend branch were inspected at `f5ae585`. Experimental branch `feat/backend-autonomy` at `31d3bab` adds pipe IPC v1, but command dispatch in its session can enter browser and engineering workflows from chat and voice despite a narrower published contract. This build uses the pinned standalone conversation, speech and memory APIs. Desktop/browser actions, workflow launch, attachments, observation, verification events, wake word and native packaging are outside the connected surface. Stop closes front-end capture/playback immediately and aborts HTTP consumption. A Python model call may continue until its next I/O or timeout. The backend remains unchanged by this frontend integration.
