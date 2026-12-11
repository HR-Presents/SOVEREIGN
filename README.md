# SOVEREIGN

**Autonomous Local Personal Intelligence System** · HR-Presents

> Intelligence without dependency.

SOVEREIGN is a Windows-first, voice-first intelligence environment designed for local inference, authorized computer operations and observable execution outcomes.

**Status: development alpha — not a production release.**

## Capabilities

| Component | Current status |
|---|---|
| Local intelligence | Ollama / Qwen 3.5 2B |
| Voice | Whisper Base, Silero VAD, Kokoro George |
| Response streaming | Sentence-based speech pipeline |
| Desktop | Constrained Windows operations and multi-step workflows |
| Browser | Navigation, observation and experimental evidence-indexed research |
| Engineering | Code generation, isolated execution, behavioral tests and bounded repair |
| Memory | Local SQLite preferences and optional conversation history |
| Native frontend | Windows Tauri debug build verified against the real backend. A live spoken question and tray menu interaction remain acceptance checks. |
| Voice controls | Explicit microphone activation and mute, with cooperative interruption in IPC |
| Runtime communication | Private, versioned native IPC for voice, chat, memory and scoped tasks |
| Installer | Pending |

## Hardware compatibility

SOVEREIGN uses CPU-only local intelligence through Ollama
and Qwen 3.5 2B. A dedicated GPU and paid inference APIs
are not required for the tested intelligence workloads.

Inference thread allocation adapts to detected CPU cores.
Context capacity adapts to installed and available RAM.
Workloads with insufficient context capacity are rejected
rather than silently reducing their generation budget.

Performance on lower-specification machines remains
subject to acceptance testing.

## Architecture

```mermaid
flowchart TD
    U[Voice or text] --> R[Command routing]
    R --> L[Local intelligence]
    L <--> M[SQLite memory]
    L --> V[Speech output]
    R --> P[Authorization and specialized controllers]
    P --> D[Windows desktop and documents]
    P --> B[Browser and research]
    P --> E[Engineering]
    E --> S[Isolated Python container]
    D --> O[Outcome checks]
    B --> O
    E --> O
```

The terminal interface retains specialized services. The native IPC worker serializes supported turns and publishes task progress and verification.

## Development

See the [development guide](docs/DEVELOPMENT_GUIDE.md) for terminal and desktop development. Runtime and model prerequisites are listed in the [installation guide](docs/INSTALLATION.md).

```powershell
.\.venv\Scripts\python.exe -m sovereign.main
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
```

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Product status](docs/PRODUCT_STATUS.md)
- [Frontend integration](docs/FRONTEND_INTEGRATION.md)
- [Local IPC contract](docs/API_CONTRACT.md)
- [Performance report](docs/PERFORMANCE_REPORT.md)
- [Release checklist](docs/RELEASE_CHECKLIST.md)
- [Security](SECURITY.md)
- [Contributing](CONTRIBUTING.md)
- [Changelog](CHANGELOG.md)

## Ownership and licensing

Developed by HR-Presents. Project licensing remains undecided; public source availability is not an open-source license. Third-party components retain their respective licenses.
