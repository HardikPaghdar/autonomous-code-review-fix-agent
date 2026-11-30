from fastapi.testclient import TestClient
from app.main import app, scan_python

client = TestClient(app)

def test_detects_dynamic_execution():
    findings = scan_python("sample.py", "def run(value):\n    return eval(value)\n")
    assert any(item["rule"] == "PY-DYNAMIC-EXEC" for item in findings)

def test_detects_shell_true():
    source = "import subprocess\nsubprocess.run('echo hi', shell=True)\n"
    findings = scan_python("worker.py", source)
    assert any(item["rule"] == "PY-SUBPROCESS-SHELL" for item in findings)

def test_syntax_error_is_reported():
    findings = scan_python("broken.py", "def broken(:\n")
    assert findings[0]["rule"] == "PY-SYNTAX"

def test_review_returns_suggestions_without_applying_patch():
    response = client.post("/api/reviews", json={
        "title":"Review sample change",
        "files":[{"path":"service.py","content":"def run(x):\n    return eval(x)\n"}]
    })
    body = response.json()
    assert response.status_code == 200
    assert body["status"] == "review_required"
    assert body["patch_applied"] is False
    assert body["fix_plan"][0]["requires_human_review"] is True

def test_rules_endpoint():
    assert len(client.get("/api/rules").json()["rules"]) >= 5
