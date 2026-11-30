"""沙箱执行器：接收 C 代码，在隔离容器中编译运行，返回结果。"""

import subprocess
import tempfile
import os


def run_code(code, timeout=5):
    # 1. 建一个临时文件夹，把学生代码写进去
    d = tempfile.mkdtemp(prefix="sbx_")
    with open(os.path.join(d, "main.c"), "w") as f:
        f.write(code)

    # 2. 开一个"安全的小容器"来编译运行
    cmd = [
        "docker", "run", "--rm",
        "--network=none",       # 不许上网
        "--memory=128m",        # 最多 128MB 内存
        "--cpus=0.5",           # 最多半个 CPU
        "--pids-limit=50",      # 最多 50 个进程，防 fork 炸弹
        "-v", f"{d}:/work",     # 把临时文件夹挂进容器
        "-w", "/work",
        "sandbox-gcc:1.0",      # 第 5 步做好的镜像
        "sh", "-c", "gcc main.c -o prog && ./prog",
    ]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if r.returncode == 137:
            return {"result": "内存用超了", "out": r.stdout, "err": r.stderr}
        if r.returncode == 0:
            return {"result": "运行成功", "out": r.stdout, "err": r.stderr}
        return {"result": "出错或没编译过", "out": r.stdout, "err": r.stderr}
    except subprocess.TimeoutExpired:
        return {"result": "超时了（可能有死循环）", "out": "", "err": ""}


# 直接运行本文件时，用一段示例代码自测
if __name__ == "__main__":
    test = """#include <stdio.h>
int main(){printf("Hello Sandbox!");return 0;}"""
    print(run_code(test))
