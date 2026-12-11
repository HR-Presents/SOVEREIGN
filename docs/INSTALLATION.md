# Development installation

Windows x64, Python 3.12, Git and Ollama are required. Docker Desktop with its Linux engine is required for isolated engineering execution.

```powershell
git clone https://github.com/HR-Presents/SOVEREIGN.git
cd SOVEREIGN
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m playwright install chromium
ollama pull qwen3.5:2b
```

Local speech assets are not included in Git. Provision compatible Whisper Base assets in `models/whisper` and Kokoro assets in `models/kokoro` (`kokoro-v1.0.onnx`, `voices-v1.0.bin`). Configured voice: `bm_george`. Check `sovereign/config.py` for paths. Reproducible model provisioning and license review are pending.

For isolated execution, start Docker Desktop and pull the pinned image:

```powershell
docker --context desktop-linux pull python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
```

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
.\.venv\Scripts\python.exe -m sovereign.main
```

This is a development setup, not a complete automated installer.

See the [development guide](DEVELOPMENT_GUIDE.md) for native build prerequisites. The Tauri release host expects a staged runtime resource tree. Packaging that tree and provisioning models for customers remain release work.
