# Contributing

Proposed branches: `main` for reviewed checkpoints, `feat/backend-autonomy` for backend development and `feat/sovereign-desktop-frontend` for frontend development.

Use focused commits and reviewed pull requests. Preserve authorization boundaries, add regression tests and report actual measured results. Never force-push shared branches or commit private runtime artifacts.

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
git diff --check
```

Clarify contribution licensing with maintainers before accepting external contributions.
