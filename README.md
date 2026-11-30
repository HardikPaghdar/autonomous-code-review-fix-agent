# Autonomous AI Code Review & Fix Agent

A review assistant prototype that analyzes submitted source files, flags risky Python patterns, estimates change risk, recommends regression tests, and prepares a reviewable fix plan.

> **Demo scope:** Deterministic AST and pattern-based checks for Python. This is not an LLM coding agent, a full security scanner, or a replacement for peer review. Suggested fixes are guidance only; the service never edits files, pushes commits, or merges pull requests.

## Review workspace preview

![Illustrative code review dashboard](docs/screenshots/review-dashboard-preview.svg)

*Illustrative dashboard concept. The runnable demo exposes a FastAPI service and Swagger UI, not a browser dashboard.*

## Business scenario

A team receives a pull request that changes an export handler and a parser. Reviewers need to identify high-risk patterns quickly, understand why they matter, and know which tests should be added before approval.

The demo helps answer:
- Are there risky code patterns in the submitted files?
- Which findings should be reviewed first?
- What remediation guidance is available?
- Which regression tests would improve confidence?
- Has a human reviewer approved the change?

## Features

- **Python AST analysis** for dynamic execution, broad exception handling, and command execution patterns.
- **Secret-like string detection** using a simple heuristic pattern.
- **Severity and risk score** to summarize the findings.
- **Actionable remediation guidance** linked to each finding.
- **Regression test suggestions** based on detected patterns.
- **Review-required status** and explicit `patch_applied: false` to keep humans in control.
- FastAPI, synthetic pull-request fixture, automated tests, Docker, and GitHub Actions CI for Python 3.11/3.12.

## Workflow

![Code review workflow](docs/architecture.svg)

```mermaid
flowchart TD
  A[Changed source files] --> B[Python AST and pattern checks]
  B --> C[Findings and severity]
  C --> D[Risk summary]
  C --> E[Fix guidance]
  C --> F[Regression test suggestions]
  D --> G[Human reviewer]
  E --> G
  F --> G
  G --> H[Approve, request changes, or investigate]
```

## Quick start

Requires Python 3.11+.

```bash
git clone https://github.com/HardikPaghdar/autonomous-code-review-fix-agent.git
cd autonomous-code-review-fix-agent
python -m venv .venv
source .venv/bin/activate
# Windows: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs. No API key is required.

## Run a sample review

Send source content in the request body:

```bash
curl -X POST http://127.0.0.1:8000/api/reviews \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Harden report export handler",
    "files": [
      {
        "path": "app/exporter.py",
        "content": "import subprocess\\nsubprocess.run(command, shell=True)\\n"
      },
      {
        "path": "app/parser.py",
        "content": "def parse(value):\\n    return eval(value)\\n"
      }
    ]
  }'
```

The response includes a review ID, findings, severity, risk score, test suggestions, and a fix plan. Each fix item requires human review; no patch is applied.

A larger example is available at [examples/pull_request_sample.json](examples/pull_request_sample.json).

## API reference

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Health check |
| GET | `/api/rules` | List implemented rule identifiers |
| POST | `/api/reviews` | Analyze one or more submitted source files |

## Current rule set

| Rule | Severity | What it checks |
|---|---|---|
| `PY-DYNAMIC-EXEC` | High | `eval()` and `exec()` |
| `PY-SUBPROCESS-SHELL` | High | `subprocess.run(..., shell=True)` |
| `SEC-HARDCODED-SECRET` | Critical | Credential-like string assignments |
| `PY-BARE-EXCEPT` | Medium | Bare `except:` handlers |
| `PY-OS-COMMAND` | Medium | Direct OS command calls |
| `PY-SYNTAX` | High | Python syntax errors |

## Risk scoring

The risk score is a simple weighted sum, capped at 100:

| Severity | Points per finding |
|---|---:|
| Critical | 30 |
| High | 18 |
| Medium | 10 |
| Low | 4 |

Risk bands: low (0–19), medium (20–49), and high (50+). These are triage heuristics, not calibrated security or defect probabilities. A finding is a prompt for investigation—not proof of exploitability.

## Project structure

```text
app/main.py                              # API, AST checks, scoring and test suggestions
examples/pull_request_sample.json       # Synthetic review request
tests/test_api.py                       # Scanner and API tests
docs/architecture.svg                   # Review workflow diagram
docs/screenshots/review-dashboard-preview.svg
.github/workflows/ci.yml                # Python 3.11 / 3.12 CI
pyproject.toml
Dockerfile
```

## Tests and Docker

```bash
pytest -q
docker build -t autonomous-code-review-fix-agent .
docker run --rm -p 8000:8000 autonomous-code-review-fix-agent
```

Then open http://127.0.0.1:8000/docs.

## Limitations and safe use

- Static checks are intentionally narrow and currently target Python files only.
- Pattern matching can produce false positives and miss complex vulnerabilities.
- The secret detector is heuristic; it is not a complete secret scanner.
- The service does not clone repositories, fetch pull requests, execute tests, or run code.
- It does not generate or apply patches, commit changes, or merge pull requests.
- No authentication, persistent review history, or production-grade security controls are included.
- Do not submit proprietary code or credentials to a publicly exposed instance.

## Possible extensions

- GitHub App integration with least-privilege repository permissions.
- Diff-aware review so unchanged legacy code is not re-reported.
- Ruff, Bandit, Semgrep, and type-checker adapters.
- LLM-generated explanations grounded in deterministic findings.
- Sandboxed test execution with resource and network limits.
- Reviewer feedback, finding suppression policies, and historical regression tracking.

## Related projects

- [AI Automated QA Test Generator](https://github.com/HardikPaghdar/ai-automated-qa-test-generator) — test generation workflows.
- [Codebase RAG AI Developer](https://github.com/HardikPaghdar/codebase-rag-ai-developer) — codebase-aware developer assistant.
- [LLM Security & Prompt Injection Lab](https://github.com/HardikPaghdar/llm-security-prompt-injection-lab) — AI application security scenarios.
- [More projects on my portfolio](https://hardikpaghdar.netlify.app/).

## License

MIT — see [LICENSE](LICENSE).
