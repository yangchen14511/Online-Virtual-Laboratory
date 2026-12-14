from fastapi.testclient import TestClient

import server

client = TestClient(server.app)


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_index_contains_output_panel():
    response = client.get("/")
    assert response.status_code == 200
    assert 'id="output"' in response.text
    assert "/api/run" in response.text


def test_run_ok(monkeypatch):
    captured = {}

    def fake_run_code(files, stdin, timeout):
        captured["files"] = files
        captured["stdin"] = stdin
        captured["timeout"] = timeout
        return {
            "verdict": "OK",
            "stdout": "42\n",
            "stderr": "",
            "exit_code": 0,
            "duration_ms": 12,
        }

    monkeypatch.setattr(server, "run_code", fake_run_code)

    response = client.post(
        "/api/run",
        json={
            "files": [{"name": "main.cpp", "content": "int main(){}"}],
            "stdin": "hello",
        },
    )

    assert response.status_code == 200
    assert response.json()["verdict"] == "OK"
    assert response.json()["stdout"] == "42\n"
    assert captured["files"][0]["name"] == "main.cpp"
    assert captured["stdin"] == "hello"


def test_run_timeout(monkeypatch):
    monkeypatch.setattr(
        server,
        "run_code",
        lambda files, stdin, timeout: {
            "verdict": "TIME_LIMIT",
            "stdout": "",
            "stderr": "Time limit exceeded",
            "exit_code": -1,
            "duration_ms": 6000,
        },
    )

    response = client.post(
        "/api/run",
        json={"files": [{"name": "main.cpp", "content": "while(1){}"}]},
    )

    assert response.status_code == 200
    assert response.json()["verdict"] == "TIME_LIMIT"


def test_reject_path_traversal():
    response = client.post(
        "/api/run",
        json={"files": [{"name": "../main.cpp", "content": "int main(){}"}]},
    )
    assert response.status_code == 400


def test_reject_unsupported_language():
    response = client.post(
        "/api/run",
        json={"files": [{"name": "main.py", "content": "print(1)"}]},
    )
    assert response.status_code == 400


def test_reject_empty_files():
    response = client.post("/api/run", json={"files": []})
    assert response.status_code == 400
