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
| Native frontend | Planned integration; not yet connected |
| Hands-free activation and interruption | Pending |
| Installer | Pending |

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

Logical component view; not a claim that a unified autonomous engine already exists.

## Development

See [installation](docs/INSTALLATION.md) for dependencies and model prerequisites. The current interface is terminal-driven.

```powershell
.\.venv\Scripts\python.exe -m sovereign.main
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
```

Baseline `3921d8d`: 239 automated tests passed. This does not establish production readiness or independent security assurance.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Backend status](docs/BACKEND_STATUS.md)
- [Frontend integration](docs/FRONTEND_INTEGRATION.md)
- [Security](SECURITY.md)
- [Contributing](CONTRIBUTING.md)
- [Changelog](CHANGELOG.md)

## Ownership and licensing

Developed by HR-Presents. Project licensing remains undecided; public source availability is not an open-source license. Third-party components retain their respective licenses.

## Frontend

See [frontend setup](frontend/README.md) for the local Intelligence Interface, Windows setup, and tests.
