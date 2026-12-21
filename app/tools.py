"""工具层：解释器执行与代码分析的统一入口。

所有执行都由 app/minic.py 的 Python 解释器完成，结果确定、可复现。
"""
from __future__ import annotations

import random

from .minic import analyze, run_sort


# ---------------------------------------------------------------- 工具实现
def analyze_code(code: str) -> dict:
    """静态分析：函数签名清单、推荐入口、语法错误位置。"""
    try:
        info = analyze(code)
    except Exception as e:  # CParseError
        return {
            "ok": False,
            "functions": [],
            "error": {
                "type": "syntax",
                "message": getattr(e, "user_message", str(e)),
                "line": getattr(e, "line", 0),
            },
        }
    names = [f["name"] for f in info["functions"]]
    info["has_main"] = "main" in names
    info["order"] = names
    return info


def run_code(code: str, entry: str | None = None, values: list[int] | None = None,
             n: int | None = None, data: list[int] | None = None,
             seed: int | None = None) -> dict:
    """执行代码，返回与前端约定一致的完整结果（含事件流）。"""
    if data:
        values = [int(x) for x in data]
    elif not values:
        count = max(2, min(int(n or 12), 200))
        rng = random.Random(seed)
        values = [rng.randint(1, 99) for _ in range(count)]
    values = [int(v) for v in values][:200]

    res = run_sort(code, entry, values)
    res["input_values"] = values
    res["ordered"] = (bool(res["final_values"]) and res["final_values"] == sorted(values))
    res["event_count"] = len(res["events"])
    return res


def event_digest(res: dict, limit: int = 10) -> list[str]:
    """把事件流压成人类可读的短句，便于查看执行轨迹。"""
    kinds = {"compare": "比较", "swap": "交换", "write": "写入", "log": "输出"}
    out: list[str] = []
    for ev in res.get("events", [])[:limit]:
        t = ev["type"]
        if t == "compare":
            parts = []
            if ev.get("i") is not None:
                parts.append(f"a[{ev['i']}]={ev.get('lv')}")
            if ev.get("j") is not None:
                parts.append(f"a[{ev['j']}]={ev.get('rv')}")
            left = parts[0] if parts else "某个值"
            right = parts[1] if len(parts) > 1 else "边界值"
            out.append(f"比较 {left} {ev['op']} {right} → {'真' if ev['res'] else '假'}")
        elif t == "swap":
            out.append(f"交换 a[{ev['i']}] 与 a[{ev['j']}]")
        elif t == "write":
            out.append(f"a[{ev['i']}] 由 {ev['old']} 写入 {ev['nv']}")
        elif t == "log":
            out.append(f"输出「{ev['text'].strip()[:40]}」")
        else:
            out.append(str(ev.get("text", kinds.get(t, t))))
    return out


def describe_run(res: dict) -> str:
    """执行摘要，不含事件明细。"""
    if res.get("error") and not res.get("events"):
        e = res["error"]
        return f"执行失败：{e['message']}（第 {e['line']} 行）"
    st = res.get("stats") or {}
    parts = [
        f"入口={res.get('entry')}，输入 {len(res.get('input_values', []))} 个数",
        f"比较 {st.get('compares', 0)} 次、交换 {st.get('swaps', 0)} 次、写入 {st.get('writes', 0)} 次、步骤 {st.get('steps', 0)}",
        f"结果{'已有序' if res.get('ordered') else '未排好'}：{res.get('final_values')}",
    ]
    if res.get("error"):
        e = res["error"]
        parts.append(f"中途中断于第 {e['line']} 行：{e['message']}")
    if res.get("out"):
        parts.append("printf 输出：" + res["out"].strip()[:120])
    return "；".join(parts)
