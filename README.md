# 网上虚拟实验室

一个基于 Docker 沙箱的在线 C/C++ 代码执行平台：学生在浏览器里的 Monaco 编辑器写代码，点击运行后，后端在隔离容器中编译运行，并把输出和编译错误返回页面。

当前版本目标是**最小联通链路**：

```text
Monaco 编辑器
  → POST /api/run
  → FastAPI（server.py）
  → Docker 沙箱（sandbox-gcc:1.0）
  → stdout / stderr / verdict
  → 页面显示结果 + Monaco 错误标红
```

## 项目结构

```text
.
├── index.html                 # Monaco 前端（由 server.py 同源托管）
├── server.py                  # FastAPI：页面 + /api/health + /api/run
├── sandbox.py                 # Docker 沙箱执行器
├── sandbox-images/
│   └── gcc/
│       └── Dockerfile         # sandbox-gcc:1.0
├── tests/
│   └── test_server.py
├── requirements.txt
├── requirements-dev.txt
├── .github/workflows/ci.yml
└── *.html                     # 设计文档
```

## 快速开始

### 1. 安装 Docker

需要 Docker Desktop（Windows/macOS）或 Docker Engine（Linux）。验证：

```bash
docker run --rm hello-world
```

### 2. 构建沙箱镜像

```bash
docker build -t sandbox-gcc:1.0 sandbox-images/gcc
```

国内网络如果拉取 Alpine 包很慢，可以加镜像参数：

```bash
docker build \
  --build-arg APK_MIRROR=mirrors.aliyun.com \
  -t sandbox-gcc:1.0 sandbox-images/gcc
```

验证镜像：

```bash
docker run --rm sandbox-gcc:1.0 g++ --version
```

### 3. 启动后端

```bash
python -m venv .venv

# Windows PowerShell
.\.venv\Scripts\Activate.ps1

# Linux / macOS
source .venv/bin/activate

pip install -r requirements.txt
uvicorn server:app --reload --port 8000
```

打开：

```text
http://127.0.0.1:8000
```

### 4. 用 curl 验收

```bash
curl http://127.0.0.1:8000/api/health
```

```bash
curl -X POST http://127.0.0.1:8000/api/run \
  -H "Content-Type: application/json" \
  -d '{
    "files": [
      {"name": "main.cpp", "content": "#include <iostream>\nint main(){std::cout<<42;}"}
    ],
    "stdin": ""
  }'
```

预期：

```json
{
  "verdict": "OK",
  "stdout": "42",
  "stderr": "",
  "exit_code": 0,
  "duration_ms": 500
}
```

## 接口

### `POST /api/run`

请求：

```json
{
  "files": [{"name": "main.cpp", "content": "..."}],
  "stdin": ""
}
```

响应：

```json
{
  "verdict": "OK | ERROR | TIME_LIMIT | MEMORY_LIMIT | DOCKER_ERROR",
  "stdout": "...",
  "stderr": "...",
  "exit_code": 0,
  "duration_ms": 123
}
```

### `GET /api/health`

```json
{"status": "ok"}
```

## 测试

```bash
pip install -r requirements-dev.txt
pytest -q
```

测试不会真的执行 Docker，而是 mock 掉 `run_code`，所以 CI 里不需要 Docker daemon。

## 安全说明

`/api/run` 本质上是远程代码执行接口。当前沙箱已加：

- `--network=none`：禁止联网
- `--memory=128m`：限制内存
- `--cpus=0.5`：限制 CPU
- `--pids-limit=50`：限制进程数，防 fork 炸弹
- `--read-only` + `--tmpfs /tmp`：根文件系统只读
- `--cap-drop=ALL` + `--security-opt=no-new-privileges`：去能力、防提权
- 超时后 `docker rm -f` 删除容器
- 文件名校验、大小限制、临时目录清理

这仍然不是强安全边界。**不要在没有额外隔离的情况下直接暴露公网**；生产环境建议使用 gVisor、Firecracker 或托管代码执行服务，并加限流、鉴权、审计。

## 设计文档

- [三天学习教程-Docker沙箱基础.html](三天学习教程-Docker沙箱基础.html)
- [沙箱执行器-阿里云部署设计.html](沙箱执行器-阿里云部署设计.html)
- [虚拟实验室-实现步骤设计.html](虚拟实验室-实现步骤设计.html)
- [GitHub多人协作方案.html](GitHub多人协作方案.html)
- [技术方案.html](技术方案.html)

## 协作约定

- `main` 保持可运行，所有改动走 PR
- 至少 1 人 Review + CI 通过
- 提交信息使用 Conventional Commits
- 不提交 `.env`、密钥、镜像、大文件
