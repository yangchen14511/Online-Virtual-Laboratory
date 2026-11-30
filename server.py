"""网上实验室后端：接收队友前端的请求，在 Docker 沙箱中编译运行代码。

启动: uvicorn server:app --host 0.0.0.0 --port 8000
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import subprocess
import tempfile
import os

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class RunRequest(BaseModel):
    files: list
    stdin: str = ""


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/run")
def run(req: RunRequest):
    if not req.files:
        return {"verdict": "ERROR", "stdout": "", "stderr": "no files", "exit_code": -1}

    d = tempfile.mkdtemp(prefix="lab_")
    for f in req.files:
        with open(os.path.join(d, f["name"]), "w") as fp:
            fp.write(f["content"])

    name = req.files[0]["name"]
    if name.endswith(".cpp"):
        compiler, src = "g++", name
    else:
        compiler, src = "gcc", name

    cmd = [
        "docker", "run", "--rm",
        "--network=none",
        "--memory=128m",
        "--cpus=0.5",
        "--pids-limit=50",
        "-v", f"{d}:/work",
        "-w", "/work",
        "sandbox-gcc:1.0",
        "sh", "-c", f"{compiler} {src} -o prog && ./prog",
    ]
    try:
        r = subprocess.run(
            cmd, input=req.stdin, capture_output=True, text=True, timeout=6
        )
        if r.returncode == 0:
            verdict = "OK"
        elif r.returncode == 137:
            verdict = "MEMORY_LIMIT"
        else:
            verdict = "ERROR"
        return {
            "verdict": verdict,
            "stdout": r.stdout,
            "stderr": r.stderr,
            "exit_code": r.returncode,
        }
    except subprocess.TimeoutExpired:
        return {
            "verdict": "TIME_LIMIT",
            "stdout": "",
            "stderr": "Time limit exceeded",
            "exit_code": -1,
        }
