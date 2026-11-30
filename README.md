# 网上虚拟实验室

一个基于 Docker 沙箱的在线 C/C++ 代码执行平台。学生在浏览器写代码，提交后在隔离沙箱中编译运行并返回结果。

> 分支策略与协作流程见 [`GitHub多人协作方案.html`](GitHub多人协作方案.html)

## 项目结构

```
virtual-lab/
├── backend/                  # FastAPI + 沙箱执行引擎
├── frontend/                 # Vue 3 + Monaco 编辑器
├── sandbox-images/           # 沙箱镜像 Dockerfile
├── deploy/                   # 部署配置
├── docs/                     # 设计文档
└── .github/workflows/        # CI
```

## 设计文档

| 文档 | 内容 |
| --- | --- |
| [三天学习教程-Docker沙箱基础.html](三天学习教程-Docker沙箱基础.html) | Docker / Dockerfile / 信号 / subprocess / tempfile 入门 |
| [沙箱执行器-阿里云部署设计.html](沙箱执行器-阿里云部署设计.html) | 沙箱模块的阿里云 ECS 部署方案（环境、镜像、引擎、安全、验收） |
| [虚拟实验室-实现步骤设计.html](虚拟实验室-实现步骤设计.html) | 完整项目的分阶段实现规划（含前端、后端、用户系统） |
| [GitHub多人协作方案.html](GitHub多人协作方案.html) | 分支策略、提交规范、PR 流程、权限、CI |

## 快速开始

```bash
# 1. 克隆仓库
git clone https://github.com/<用户名>/virtual-lab.git
cd virtual-lab

# 2. 后端环境
python -m venv venv
source venv/bin/activate        # Linux / macOS
pip install -r backend/requirements.txt

# 3. 构建沙箱镜像
docker build -t sandbox-gcc:1.0 sandbox-images/gcc/

# 4. 验证沙箱
python -c "from backend.app.sandbox import run_code; print(run_code('#include <stdio.h>\nint main(){printf(\"hi\");}'))"
```

## 协作约定

- **分支**：`main`（稳定版，受保护）← `develop`（集成）← `feature/xxx`（功能）
- **提交**：遵循 Conventional Commits，如 `feat(sandbox): 增加 fork 炸弹防护`
- **PR**：所有改动通过 Pull Request 合入，至少 1 人 Review + CI 通过
- **禁止**：直接 push 到 `main`、使用 `git push --force` 覆盖公共分支

## 技术栈

Docker Engine · Python 3.11 + FastAPI + Docker SDK · Vue 3 + Monaco Editor · SQLite/PostgreSQL · GitHub Actions
