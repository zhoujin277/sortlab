"""FastAPI 服务：C 子集解释器执行 + 静态页面。

执行由 app/minic.py 完成，结果确定、可复现。
"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import tools

WEB_DIR = Path(__file__).resolve().parent.parent / "web"

app = FastAPI(title="C 排序可视化", version="2.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/api/health")
def health():
    return {"ok": True, "interpreter": True}


@app.post("/api/analyze")
async def analyze(payload: dict):
    return tools.analyze_code((payload or {}).get("code", ""))


@app.post("/api/run")
async def run(payload: dict):
    entry = payload.get("entry") or None
    if entry in ("", "auto"):
        entry = None
    res = tools.run_code(payload.get("code", ""), entry=entry, n=payload.get("n"),
                         data=payload.get("data") or payload.get("values"))
    return JSONResponse({
        "ok": res["ok"], "entry": res["entry"], "functions": res["functions"],
        "events": res["events"], "stats": res["stats"], "error": res["error"],
        "out": res["out"], "final_values": res["final_values"],
        "input_values": res["input_values"], "ordered": res["ordered"],
        "n": len(res["input_values"]),
    })


@app.get("/")
def index():
    f = WEB_DIR / "index.html"
    if not f.exists():
        return JSONResponse({"error": "web/index.html 不存在，请先运行 build_web.py"}, status_code=500)
    return HTMLResponse(f.read_text(encoding="utf-8"))


if WEB_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")