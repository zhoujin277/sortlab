# -*- coding: utf-8 -*-
"""把 sortdev 里的 frame.html + minic.js + app.js 拼成 web/index.html，
并把「运行时」从内嵌 JS 解释器改成后端 FastAPI 的 Python 解释器。
内嵌解释器保留，作为后端未启动时的兜底。
"""
import io
import os
import re
from pathlib import Path

SRC = Path(r"C:\Users\86130\AppData\Local\Doubao\User Data\Default\.doubao\agent_mode\workspace\sortdev")
OUT = Path(__file__).resolve().parent / "web" / "index.html"
OUT.parent.mkdir(parents=True, exist_ok=True)

frame = (SRC / "frame.html").read_text(encoding="utf-8")
minic = (SRC / "minic.js").read_text(encoding="utf-8")
app = (SRC / "app.js").read_text(encoding="utf-8")
app = app.replace("    const padL = 20, padR = 20, padT = 46, padB = 42;",
                  "    const padL = Math.round(W * 0.055), padR = Math.round(W * 0.055), padT = 86, padB = 58;", 1)
assert "W * 0.055" in app, "柱状图留白替换失败：app.js 里没找到 padding 常量"

# ---------------- 1. app.js：改为后端执行 ----------------
if "const res = MiniC.runSort(state.code, entry, state.values.slice());" not in app:
    raise SystemExit("找不到 runSort 调用点，源码可能已变化")

app = app.replace(
    "  function runVisualization() {",
    "  async function runVisualization() {", 1)

app = app.replace(
    "    const res = MiniC.runSort(state.code, entry, state.values.slice());",
    "    const res = await runBackend(state.code, entry, state.values);", 1)

RUN_BACKEND = r"""
  /* ===== 后端执行（失败则退回内嵌解释器） ===== */
  let backendOK = null;
  async function runBackend(code, entry, values) {
    try {
      const r = await fetch('/api/run', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ code: code, entry: entry, values: values })
      });
      if (!r.ok) throw new Error('HTTP ' + r.status);
      const d = await r.json();
      if (backendOK !== true) { backendOK = true; setPill('Python 解释器 · 已连接', 'var(--write)'); }
      return {
        ok: d.ok, entry: d.entry, functions: d.functions || [], events: d.events || [],
        stats: d.stats, error: d.error, out: d.out || '',
        finalValues: d.final_values, n: d.n
      };
    } catch (e) {
      if (backendOK !== false) { backendOK = false; setPill('内置 JS 解释器 · 离线模式', 'var(--cmp)'); }
      return MiniC.runSort(code, entry, values.slice());
    }
  }
  function setPill(text, color) {
    pillText.textContent = text;
    if (color) pillDot.style.background = color;
  }
"""
app = app.replace("  function showAlert(title, msg) {", RUN_BACKEND + "\n  function showAlert(title, msg) {", 1)


# ---------------- 2. CSS ----------------
LAYOUT_CSS = r'''/* ===================== 布局微调 ===================== */
/* 舞台留白加大：柱状图整体缩小、居中更透气 */
.stage{padding:12px 16px 0}
/* 底部"当前步骤"文字放大 */
.statusline{min-height:86px;padding:16px 24px;font-size:17px;line-height:1.55;
  color:#dbe7ff;justify-content:center;gap:12px;letter-spacing:.2px;
  background:linear-gradient(180deg,rgba(0,0,0,.20),rgba(0,0,0,.30))}
.statusline .dot{width:11px;height:11px}
#statusText{white-space:normal;overflow:visible;text-overflow:clip;font-weight:500}
/* 进度计数跟着放大 */
.step-label{font-size:15px;min-width:104px;color:#cfe0fb}
.legend{font-size:12px;gap:14px}
'''

frame = frame.replace("</style>", LAYOUT_CSS + "</style>", 1)

# ---------------- 3. 拼装 ----------------
html = frame.replace("/*MINIC_PLACEHOLDER*/", minic).replace("/*APP_PLACEHOLDER*/", app)
html = html.replace("本地 C 解释器 · 无需编译", "本地 C 解释器 · 逐帧可视化")
OUT.write_text(html, encoding="utf-8")
print("written:", OUT, len(html), "bytes")
