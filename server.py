"""网上虚拟实验室后端。

启动：
    uvicorn server:app --host 0.0.0.0 --port 8000

接口：
    GET  /             Monaco 前端页面
    GET  /api/health   健康检查
    POST /api/run      编译并运行 C/C++ 代码
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from sandbox import COMPILERS, SAFE_NAME, run_code

BASE_DIR = Path(__file__).resolve().parent
MAX_FILES = 5
MAX_TOTAL_BYTES = 128 * 1024
MAX_STDIN_BYTES = 16 * 1024

app = FastAPI(title="Online Virtual Laboratory", version="0.1.0")

# 本地联调允许跨端口；部署到同源后可删掉 CORS。
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class FileIn(BaseModel):
    name: str
    content: str


class RunRequest(BaseModel):
    files: list[FileIn] = Field(default_factory=list)
    stdin: str = ""


class RunResponse(BaseModel):
    verdict: str
    stdout: str
    stderr: str
    exit_code: int
    duration_ms: int = 0


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(BASE_DIR / "index.html")


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/run", response_model=RunResponse)
def run(req: RunRequest) -> RunResponse:
    if not req.files:
        raise HTTPException(status_code=400, detail="请至少提交一个代码文件")

    if len(req.files) > MAX_FILES:
        raise HTTPException(status_code=400, detail=f"最多提交 {MAX_FILES} 个文件")

    total = len(req.stdin.encode("utf-8"))
    for item in req.files:
        name = item.name
        if not SAFE_NAME.fullmatch(name) or name in {".", ".."}:
            raise HTTPException(status_code=400, detail=f"非法文件名: {name!r}")
        if Path(name).suffix.lower() not in COMPILERS:
            raise HTTPException(
                status_code=400,
                detail=f"只支持 C/C++ 文件: {name}",
            )
        total += len(item.content.encode("utf-8"))

    if total > MAX_TOTAL_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"提交内容过大，最多 {MAX_TOTAL_BYTES // 1024}KB",
        )
    if len(req.stdin.encode("utf-8")) > MAX_STDIN_BYTES:
        raise HTTPException(status_code=413, detail="stdin 过大")

    timeout = float(os.getenv("RUN_TIMEOUT", "6"))
    try:
        result = run_code(
            [item.model_dump() for item in req.files],
            stdin=req.stdin,
            timeout=timeout,
        )
    except Exception as exc:  # noqa: BLE001 - 返回给前端，便于现场排查
        raise HTTPException(status_code=500, detail=f"执行器内部错误: {exc}") from exc

    return RunResponse(**result)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)
