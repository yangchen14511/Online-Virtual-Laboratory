import subprocess
from pathlib import Path

import sandbox


def test_build_command_has_security_flags():
    cmd = sandbox._build_docker_command(
        Path("C:/tmp/lab"),
        "lab-test",
        "g++",
        "main.cpp",
    )
    text = " ".join(str(part) for part in cmd)
    assert "docker run" in text
    assert "--network=none" in cmd
    assert "--read-only" in cmd
    assert "--cap-drop=ALL" in cmd
    assert "--pids-limit=50" in cmd
    assert "-i" in cmd
    assert "sandbox-gcc:1.0" in cmd


def test_run_code_success_and_cleanup(monkeypatch, tmp_path):
    seen = {}

    def fake_run(cmd, **kwargs):
        seen["cmd"] = cmd
        # 从挂载参数里找到临时目录，确认代码已经写进去
        source = None
        for index, part in enumerate(cmd):
            if part == "--mount":
                source = cmd[index + 1].split("source=", 1)[1].split(",", 1)[0]
            elif part == "-v":
                source = cmd[index + 1].split(":", 1)[0]
        assert source
        assert (Path(source) / "main.cpp").read_text(encoding="utf-8") == "int main(){}"
        return subprocess.CompletedProcess(cmd, 0, "42\n", "")

    monkeypatch.setattr(sandbox.subprocess, "run", fake_run)
    monkeypatch.setattr(sandbox.os, "chmod", lambda *args: None)

    result = sandbox.run_code([{"name": "main.cpp", "content": "int main(){}"}])

    assert result["verdict"] == "OK"
    assert result["stdout"] == "42\n"
    assert result["exit_code"] == 0
    assert seen["cmd"][0] == sandbox.DOCKER_BIN


def test_run_code_docker_missing(monkeypatch):
    def fake_run(cmd, **kwargs):
        raise FileNotFoundError("docker")

    monkeypatch.setattr(sandbox.subprocess, "run", fake_run)
    monkeypatch.setattr(sandbox.os, "chmod", lambda *args: None)

    result = sandbox.run_code([{"name": "main.c", "content": "int main(){}"}])

    assert result["verdict"] == "DOCKER_ERROR"
    assert result["exit_code"] == 127


def test_run_code_timeout_removes_container(monkeypatch):
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        if cmd[1] == "run":
            raise subprocess.TimeoutExpired(cmd, kwargs.get("timeout", 6))
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(sandbox.subprocess, "run", fake_run)
    monkeypatch.setattr(sandbox.os, "chmod", lambda *args: None)

    result = sandbox.run_code(
        [{"name": "main.cpp", "content": "while(1){}"}],
        timeout=1,
    )

    assert result["verdict"] == "TIME_LIMIT"
    assert any(call[1] == "rm" and call[2] == "-f" for call in calls)


def test_run_code_rejects_path_traversal(monkeypatch):
    monkeypatch.setattr(sandbox.os, "chmod", lambda *args: None)
    result = sandbox.run_code([{"name": "../main.cpp", "content": "x"}])
    assert result["verdict"] == "ERROR"
    assert "非法文件名" in result["stderr"]
