# WebForge AI Studio V8 — local Agile foundation

Install into a NEW folder (e.g. D:\WebForgeStudioV8). Do not overwrite V7. Use Python 3.10+, Git for Windows, and a Groq key or a running Ollama instance. From PowerShell:

```powershell
cd D:\WebForgeStudioV8
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
python -m playwright install chromium
python dashboard.py
```

Copy the Groq key from your old project's .env locally; do not share it in chat. Open http://127.0.0.1:8765. Stop V7 before starting V8 (same port). Ollama is optional, select per project; default model qwen3.5:4b, which may be slow. No automatic provider fallback. The daily token budget is a local UTC-day policy, not a live provider credit balance; unknown outcomes retain reserved estimates. API requests use finite timeouts, no automatic retries.

## Workflow

Create a project (blank repository URL for a new local Git repo, or a trusted HTTPS GitHub repository you created manually). V8 is restricted to three-file static demos; use a new/empty static-demo repository, not an existing full-stack repo. Review Git configuration and authenticate locally first. New sprint branch -> create sprint plan -> answer clarification questions using the same requirements box and replan -> approve -> build demo -> review source in VS Code -> start preview -> open localhost:8766. Record feedback, then plan and build the next sprint. Create a new sprint branch when appropriate. QA and security are optional manual checks; DevOps advice never executes deployment. Only user commands commit or push. Git operations are bounded; push is restricted to a sprint branch and registered HTTPS remote, no force. Commit handles the three demo files only; review other files manually. Git history may contain secrets; independently audit inherited history before pushing. The secret scanner is heuristic, not a security guarantee.

## Environment manager

Checks root .env, .env.local and their .example templates, plus limited literal lookups in Python/JS/TS sources. Displays only required names and whether a non-placeholder value exists. Select a missing variable and enter its value into the dedicated password input; writes locally and protects these files with Git ignore rules. Does not overwrite configured values or tracked environment files. Actual values are not intentionally sent to the model; known values and selected secret patterns block model inputs. This is not a vault: .env files are plaintext, OS permissions matter, and unknown or transformed secrets can escape pattern checks. Do not enter production credentials. V8 static demos don't use backend environment variables; check/save configuration is explicit, not automatic runtime injection, dependency-aware pause/resume, or connection validation. No secret should be exposed to frontend code. Use mock data for demo sprint.

## Commands

`@pm plan <requirements or answers>`; `@dev build`; `/approve`; `/feedback <feedback>`; `/env`; `@qa` or `@qa review`; `@security` or `@security review`; `@devops <question>`; `/git status`; `/git diff`; `/branch`; `/commit <message>`; `/push`; `/preview`; `/stop`.

## Data

`data/studio.db`: project plans, requirements, feedback, sprint number, events, token ledger. `data/projects/<id>/repository`: isolated Git working directory. `snapshots/`: pre-edit backups. `reports/`: per-project QA/security reports. Inspect these locally. The UI shows latest workflow status/results, not a durable full task queue or streaming token output.

## Limitations

Single-user loopback dashboard with session header and origin checks; do not expose publicly. One active task at a time. Stop is cooperative: current provider/browser calls can finish or time out before cancellation; spent tokens are not reclaimed. No true process-tree termination, pause/resume checkpoints, arbitrary shell, backend runtime, package installation, Docker execution, Figma or image upload, client login portal, automated full acceptance testing, or automatic multi-agent repair in V8. Preview serves only reviewed snapshots of the three static files; CSP reduces network access but is not a full sandbox. Do not run untrusted code or clone untrusted repos; use disposable environments for risky testing. The copied legacy QA/security helpers are reused for local checks; their standalone legacy functions are not part of the dashboard workflow. Optional AI reviews use the central gateway. V8 does not migrate V7 history/workspaces automatically. Keep V7 backup. Actual Groq/Ollama, browser tests and remote Git push require local verification.

## Tests

`python -m unittest -v test_studio` (uses local temporary Git repos and mocked generation). `python -m compileall -q .`. `node --check ui/app.js` if Node is available (not required at runtime).
