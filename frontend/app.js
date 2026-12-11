/* ============================================================
   前端 D · app.js
   USE_REAL_API = false → 假数据版（W1 演示）
   USE_REAL_API = true  → 真接口版（已按后端实测字段适配）

   后端实测返回字段（2026-12-01 验证）：
   { ok, phase, exit_code, stdout, stderr, elapsed_ms }
   与旧文档的 exitCode / time / stage 不同，下面代码做了兼容。
   ============================================================ */
const USE_REAL_API = false;

// 后端地址（已实测可用）。联调时保持这个值；
// 若前后端部署到同一域名（Nginx 反代 /api），改成 "" 走相对路径
const API_BASE = "http://182.92.231.167";

// C 的编辑器接进来后，getCode() 由 C 提供；现在先用 textarea 占位
function getCode() {
  return document.getElementById("code").value || "";
}

/* ---------------- 假数据版（W1，你现在用这个） ---------------- */
function runFake() {
  document.getElementById("stdout").textContent = "Hello World\n";
  document.getElementById("stderr").textContent = "";
  document.getElementById("status").textContent = "完成（假数据）";
}

/* ---------------- 真接口版（W2 联调用这个） ---------------- */
async function runReal() {
  const btn = document.getElementById("btn");
  const stdoutEl = document.getElementById("stdout");
  const stderrEl = document.getElementById("stderr");
  const statusEl = document.getElementById("status");

  btn.disabled = true;      // 防狂点
  btn.textContent = "运行中...";
  statusEl.textContent = "运行中...";

  try {
    // 用相对路径（API_BASE 为空时）或完整后端地址
    const res = await fetch(API_BASE + "/api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        files: [{ name: "main.cpp", content: getCode() }],
        stdin: document.getElementById("stdin").value,
      }),
    });

    if (!res.ok) {
      // HTTP 400/500 不会进 catch，必须手动判断
      const err = await res.json();
      stderrEl.textContent = "请求失败：" + (err.error || err.message || res.status);
      statusEl.textContent = "失败";
      return;   // return 也会走 finally，按钮照样恢复
    }

    const data = await res.json();
    renderResult(data);
    // 实测字段是 elapsed_ms；兼容旧文档的 time
    const elapsed = data.elapsed_ms ?? data.time ?? 0;
    statusEl.textContent = "完成 · " + elapsed + "ms";

    // 把 stderr 交给 C 做编辑器标红（C 的接口就绪后才有）
    if (typeof window.applyErrors === "function") {
      window.applyErrors(data.stderr || "");
    }
  } catch (e) {
    stderrEl.textContent = "网络错误：" + e.message;
    statusEl.textContent = "网络错误";
  } finally {
    btn.disabled = false;   // 无论成功失败都恢复按钮！
    btn.textContent = "运行";
  }
}

// 统一读字段：实测用 exit_code/phase，兼容旧文档的 exitCode/stage
function readFields(data) {
  return {
    code: data.exit_code ?? data.exitCode,
    phase: data.phase ?? data.stage,
    elapsed: data.elapsed_ms ?? data.time ?? 0,
  };
}

// 按 code + phase 分类渲染，别把所有错误糊成一片红字
function renderResult(data) {
  const out = document.getElementById("stdout");
  const err = document.getElementById("stderr");
  const { code, phase } = readFields(data);
  err.className = "";

  if (code === 0) {
    out.textContent = data.stdout || "（无输出）";
    err.textContent = "";
    return;
  }
  if (code === 124) {
    err.className = "warn";   // CSS 里 .warn 是黄字
    err.textContent = "运行超时（超过 2 秒）";
    return;
  }
  // 实测 phase 值是 "compile_error"，旧文档是 "compile"，两个都认
  const isCompile = phase === "compile" || phase === "compile_error";
  const label = isCompile ? "编译失败" : "程序异常退出";
  err.textContent = label + "\n" + (data.stderr || "");
}

/* ---------------- 入口：按开关分发 ---------------- */
document.getElementById("btn").onclick = () => {
  if (USE_REAL_API) runReal();
  else runFake();
};
