import ast
import re
from typing import Any
from uuid import uuid4

from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(title="Autonomous Code Review & Fix Agent", version="1.0.0",
              description="Static checks, risk summaries, test suggestions, and reviewable fix guidance.")

class SourceFile(BaseModel):
    path: str = Field(min_length=1, max_length=240)
    content: str = Field(max_length=100_000)

class ReviewRequest(BaseModel):
    title: str = Field(default="Untitled change", max_length=200)
    files: list[SourceFile] = Field(min_length=1, max_length=20)

SEVERITY_WEIGHT = {"critical": 30, "high": 18, "medium": 10, "low": 4}

def finding(rule: str, severity: str, path: str, line: int, message: str,
            recommendation: str) -> dict[str, Any]:
    return {"id": f"F-{uuid4().hex[:8].upper()}", "rule": rule, "severity": severity,
            "path": path, "line": line, "message": message, "recommendation": recommendation}

def scan_python(path: str, source: str) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return [finding("PY-SYNTAX", "high", path, exc.lineno or 1,
                        f"Python syntax error: {exc.msg}", "Fix the syntax error before merging.")]

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = node.func.id if isinstance(node.func, ast.Name) else ""
            if name in {"eval", "exec"}:
                results.append(finding("PY-DYNAMIC-EXEC", "high", path, node.lineno,
                    f"Use of {name}() can execute untrusted input.",
                    "Replace dynamic execution with explicit parsing or a constrained operation map."))
            if name == "input":
                results.append(finding("PY-INTERACTIVE-INPUT", "low", path, node.lineno,
                    "Interactive input makes this module harder to run in automated environments.",
                    "Inject the value through a function argument or request model."))
            if isinstance(node.func, ast.Attribute) and node.func.attr in {"system", "popen"}:
                results.append(finding("PY-OS-COMMAND", "medium", path, node.lineno,
                    "OS command execution needs careful input validation.",
                    "Prefer a library API; otherwise use fixed arguments and avoid shell interpolation."))
            if isinstance(node.func, ast.Attribute) and node.func.attr == "run":
                for kw in node.keywords:
                    if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                        results.append(finding("PY-SUBPROCESS-SHELL", "high", path, node.lineno,
                            "subprocess.run(..., shell=True) increases command-injection risk.",
                            "Pass an argument list with shell=False and validate each argument."))
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            results.append(finding("PY-BARE-EXCEPT", "medium", path, node.lineno,
                "Bare except catches unexpected failures, including system-exiting exceptions.",
                "Catch the narrow exception types the caller can handle and log useful context."))

    for match in re.finditer(r"(?i)(api[_-]?key|secret|password|token)\s*[:=]\s*['\"][^'\"]{8,}['\"]", source):
        line = source.count("\n", 0, match.start()) + 1
        results.append(finding("SEC-HARDCODED-SECRET", "critical", path, line,
            "A string resembling a hard-coded credential was detected.",
            "Rotate the credential if real, remove it from source history, and load it from a secret manager."))

    return results

def build_test_suggestions(files: list[SourceFile], findings: list[dict[str, Any]]) -> list[str]:
    suggestions = ["Add a regression test for the intended behavior of each changed module."]
    if any(x["rule"] == "PY-SUBPROCESS-SHELL" for x in findings):
        suggestions.append("Test command arguments containing spaces, quotes, and shell metacharacters.")
    if any(x["rule"] == "SEC-HARDCODED-SECRET" for x in findings):
        suggestions.append("Add a repository secret-scanning check and verify secrets are not logged.")
    if any(x["rule"] == "PY-BARE-EXCEPT" for x in findings):
        suggestions.append("Test both expected exceptions and unexpected failures to confirm they remain visible.")
    if any(not f.path.startswith("tests/") for f in files):
        suggestions.append("Confirm the changed behavior is covered by unit tests and a representative integration test.")
    return list(dict.fromkeys(suggestions))

@app.get("/health")
def health():
    return {"status": "ok", "service": "autonomous-code-review-fix-agent"}

@app.post("/api/reviews")
def create_review(req: ReviewRequest):
    findings: list[dict[str, Any]] = []
    for file in req.files:
        if file.path.endswith(".py"):
            findings.extend(scan_python(file.path, file.content))
    score = min(100, sum(SEVERITY_WEIGHT[x["severity"]] for x in findings))
    if score >= 50:
        risk = "high"
    elif score >= 20:
        risk = "medium"
    else:
        risk = "low"
    return {
        "review_id": f"REV-{uuid4().hex[:10].upper()}",
        "title": req.title,
        "files_reviewed": len(req.files),
        "findings": findings,
        "risk_score": score,
        "risk_level": risk,
        "test_suggestions": build_test_suggestions(req.files, findings),
        "fix_plan": [{"finding_id": item["id"], "action": item["recommendation"],
                      "requires_human_review": True} for item in findings],
        "status": "review_required",
        "patch_applied": False,
    }

@app.get("/api/rules")
def rules():
    return {"rules": [
        {"id":"PY-DYNAMIC-EXEC","description":"Detect eval/exec usage","severity":"high"},
        {"id":"PY-SUBPROCESS-SHELL","description":"Detect subprocess shell=True","severity":"high"},
        {"id":"SEC-HARDCODED-SECRET","description":"Detect credential-like literals","severity":"critical"},
        {"id":"PY-BARE-EXCEPT","description":"Detect bare exception handlers","severity":"medium"},
        {"id":"PY-OS-COMMAND","description":"Flag direct OS command calls","severity":"medium"},
        {"id":"PY-SYNTAX","description":"Detect Python syntax errors","severity":"high"}
    ]}
