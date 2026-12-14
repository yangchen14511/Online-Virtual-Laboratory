"""Docker 沙箱执行器：把 C/C++ 代码放进隔离容器里编译运行。

安全基线：
- 不联网：--network=none
- 限制内存 / CPU / 进程数
- 根文件系统只读，/tmp 用临时内存盘
- 去掉 Linux capabilities，禁止提权
- 超时后强制删除容器
- 每次运行使用独立临时目录，结束即清理

注意：这仍然是一个教学项目的最小沙箱，不是强安全边界。
生产环境应使用 gVisor / Firecracker / 托管代码执行服务。
"""

from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

SANDBOX_IMAGE = os.getenv("SANDBOX_IMAGE", "sandbox-gcc:1.0")
DOCKER_BIN = os.getenv("DOCKER_BIN", "docker")
MAX_OUTPUT = 64 * 1024
SAFE_NAME = re.compile(r"^[A-Za-z0-9_.-]+$")
COMPILERS = {
    ".c": "gcc",
    ".cc": "g++",
    ".cpp": "g++",
    ".cxx": "g++",
}


def _truncate(text: str) -> str:
    if len(text) <= MAX_OUTPUT:
        return text
    return text[:MAX_OUTPUT] + "\n...[输出已截断]...\n"


def _remove_container(name: str) -> None:
    """超时后确保容器被删除；容器不存在时忽略错误。"""
    try:
        subprocess.run(
            [DOCKER_BIN, "rm", "-f", name],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired):
        pass


def _build_docker_command(
    workdir: Path,
    container_name: str,
    compiler: str,
    source_name: str,
) -> list[str]:
    if os.name == "nt":
        # Windows 下 --mount 对盘符路径更稳
        mount_args = [
            "--mount",
            f"type=bind,source={workdir},target=/work",
        ]
    else:
        mount_args = ["-v", f"{workdir}:/work"]

    return [
        DOCKER_BIN,
        "run",
        "--rm",
        "--name",
        container_name,
        "-i",  # 让 stdin 能传进容器
        "--network=none",
        "--read-only",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,size=64m",
        "--memory=128m",
        "--cpus=0.5",
        "--pids-limit=50",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--user",
        "1000:1000",
        *mount_args,
        "-w",
        "/work",
        SANDBOX_IMAGE,
        "sh",
        "-c",
        f"{compiler} {shlex.quote(source_name)} -O2 -o prog && ./prog",
    ]


def run_code(files: list[dict], stdin: str = "", timeout: float = 6.0) -> dict:
    """编译并运行提交的文件，返回前端约定的结果字典。"""
    if not files:
        return {
            "verdict": "ERROR",
            "stdout": "",
            "stderr": "没有提交文件",
            "exit_code": -1,
            "duration_ms": 0,
        }

    workdir = Path(tempfile.mkdtemp(prefix="lab_"))
    container_name = f"lab-{uuid.uuid4().hex[:12]}"
    started = time.monotonic()

    try:
        # 允许容器内的 sandbox 用户写挂载目录
        if os.name == "posix":
            try:
                os.chmod(workdir, 0o777)
            except OSError:
                pass

        for item in files:
            name = item.get("name", "")
            content = item.get("content", "")
            if not SAFE_NAME.fullmatch(name) or name in {".", ".."}:
                return {
                    "verdict": "ERROR",
                    "stdout": "",
                    "stderr": f"非法文件名: {name!r}",
                    "exit_code": -1,
                    "duration_ms": 0,
                }
            (workdir / name).write_text(content, encoding="utf-8")

        source = files[0]["name"]
        compiler = COMPILERS.get(Path(source).suffix.lower())
        if compiler is None:
            return {
                "verdict": "ERROR",
                "stdout": "",
                "stderr": f"不支持的文件类型: {source}",
                "exit_code": -1,
                "duration_ms": 0,
            }

        cmd = _build_docker_command(workdir, container_name, compiler, source)

        try:
            result = subprocess.run(
                cmd,
                input=stdin,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=max(1.0, min(float(timeout), 10.0)),
            )
        except subprocess.TimeoutExpired:
            _remove_container(container_name)
            return {
                "verdict": "TIME_LIMIT",
                "stdout": "",
                "stderr": "Time limit exceeded",
                "exit_code": -1,
                "duration_ms": int((time.monotonic() - started) * 1000),
            }
        except FileNotFoundError:
            return {
                "verdict": "DOCKER_ERROR",
                "stdout": "",
                "stderr": "未找到 docker 命令，请先安装并启动 Docker。",
                "exit_code": 127,
                "duration_ms": int((time.monotonic() - started) * 1000),
            }
        except OSError as exc:
            return {
                "verdict": "DOCKER_ERROR",
                "stdout": "",
                "stderr": f"启动 Docker 失败: {exc}",
                "exit_code": 125,
                "duration_ms": int((time.monotonic() - started) * 1000),
            }

        if result.returncode == 0:
            verdict = "OK"
        elif result.returncode == 137:
            verdict = "MEMORY_LIMIT"
        elif result.returncode in (125, 126, 127):
            verdict = "DOCKER_ERROR"
        else:
            verdict = "ERROR"

        return {
            "verdict": verdict,
            "stdout": _truncate(result.stdout or ""),
            "stderr": _truncate(result.stderr or ""),
            "exit_code": result.returncode,
            "duration_ms": int((time.monotonic() - started) * 1000),
        }
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


if __name__ == "__main__":
    sample = """#include <iostream>
int main() {
    std::cout << "Hello, Sandbox!" << std::endl;
    return 0;
}
"""
    print(run_code([{"name": "main.cpp", "content": sample}]))
