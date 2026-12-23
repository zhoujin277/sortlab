# C 排序算法可视化实验室

把学生自己写的 C 语言排序函数粘进来，逐帧看见每一次**比较、交换、写入**。
执行由内置的 C 子集解释器完成，结果确定、可复现。

---

## 快速开始

1. 双击项目根目录的 `start.bat`。
   首次运行会自动建 `.venv`、从国内镜像装依赖（约 2~4 分钟）；之后启动约 3 秒，浏览器自动打开 `http://127.0.0.1:8765`。
2. 左栏分上下两块：
   - **我的代码（上）**：把你自己写的 C 排序函数粘进来，点右上角「运行可视化」。切换 编辑 / 阅读，阅读模式下运行时会高亮当前执行行。
   - **参考代码（下）**：内置示例算法，只读、可切换；点「复制到我的代码」把它放进上栏，再点「▶ 运行」开始。

   两者的边界很清楚：**只有「我的代码」会被执行**，参考区永远只用来对照阅读，不会因为看示例而意外覆盖你正在写的代码。
3. 直接双击 `web/index.html` 也能用：页面自动切到**内置 JS 解释器离线模式**，动画、统计、步骤文字都在。

---

## 实现语言与技术栈

| 层次 | 语言 / 技术 | 说明 |
|---|---|---|
| 前端界面 | HTML + 原生 CSS + 原生 JavaScript | 单文件，无框架、无打包、无 npm 依赖，双击即可打开 |
| 后端服务 | Python 3 + FastAPI + Uvicorn | 第三方依赖只有这两项，见 `requirements.txt` |
| C 解释器 | Python（后端）、JavaScript（前端离线兜底） | 两套实现共用同一份事件契约，在线与离线结果一致 |
| 可视化渲染 | Canvas 2D API | 柱状图、比较/交换/写入高亮、时间轴与源码行高亮 |
| 构建脚本 | Python | `build_web.py` 把 `frame.html`、`minic.js`、`app.js` 拼成单文件 `web/index.html` |

被解释执行的代码是学生自己写的 C 语言（C89 风格子集），系统本身不依赖任何 C 编译器。

---

## 它是怎么工作的

```
浏览器（web/index.html）
  ├─ 动画引擎：canvas 柱状图、时间轴、单步/调速、源码行高亮
  ├─ 语法分析：内置 MiniC 前端，实时给出入口函数下拉与语法错误
  └─ POST /api/run → 后端 Python 解释器执行，返回事件流（确定性）
     后端不可用时自动退回浏览器内的 JS 解释器
后端（FastAPI）
  ├─ minic.py   自研 C 子集解释器（词法 / 递归下降语法 / 解释执行 / 事件采集）
  └─ tools.py   工具层：analyze_code、run_code、describe_run、event_digest
```

接口只有三个：

| 方法 | 路径 | 用途 |
|---|---|---|
| GET | `/api/health` | 探活，`{"ok":true,"interpreter":true}` |
| POST | `/api/analyze` | 只做语法分析，给出函数列表与入口候选 |
| POST | `/api/run` | 真执行，返回事件流 + 统计 + 最终数组 |

事件契约（前后端一致）：

| 事件 | 字段 |
|---|---|
| compare | `i, j, lv, rv, op, res, values, line` |
| swap | `i, j, values, line` |
| write | `i, old, nv, values, line` |
| log | `text, line`（printf 输出） |

「相邻两次互换式写入」会被合并成一个 `swap` 事件（`merge_swaps`），动画才能表现为两根柱子换位，而不是先变一次再变回来。

---

## 支持的 C 语法

- 函数定义与递归调用；`int a[]` / `int *a` 形参；`&a[i]`、`*p`、`p + k` 指针运算
- `if / else / while / for / do-while / break / continue / return`
- 局部与全局数组、初始化列表、复合赋值、前置/后置自增自减、三元、`sizeof`
- `printf`（输出进日志抽屉）、`#define` 简单替换、`typedef` 别名（`size_t` 等）
- 入口自动识别：优先名字带 `sort` 且首参为数组的函数；参数名是 `n/len` 传长度，`low/high` 传 `0/n-1`
- 也支持 `main` 入口：自动把第一个未初始化数组填成待排序数据

**不支持**：`switch`、`goto`、结构体、字符串、`malloc`、多文件、标准库函数（除 `printf`）。
这些会给出带行号的友好提示，而不是崩溃。

安全阀：`max_steps 4,000,000`、`max_events 60,000`、递归深度 140。死循环和越界都会被拦下，并保留出错前的动画。

---

## 目录

```
sort-visual-agent/
├─ start.bat            一键启动（建 venv、装依赖、开服务、开浏览器）
├─ requirements.txt     fastapi + uvicorn，仅此两项
├─ build_web.py         由 frame.html + minic.js + app.js 重新生成 web/index.html
├─ app/
│  ├─ minic.py          C 子集解释器
│  ├─ tools.py          工具层
│  └─ server.py         FastAPI：/api/run /api/analyze /api/health
└─ web/index.html       单文件前端（含内嵌 JS 解释器做离线兜底）
```

（自动化测试脚本暂时移出项目，存放在 `E:\新建文件夹\实验\tests-已移出\`：
 test_minic.py 为 12 个算法加 4 个异常用例的对拍用例。
 按项目根目录为工作目录编写，移回 `sort-visual-agent/tests/` 后即可运行。）

---

## 常见问题

**改端口**：`start.bat` 里把 `set PORT=8765` 改成想要的端口即可，前端全部用相对路径，不用动。

**端口被占用**：说明已有一个实例在跑，浏览器直接开 `http://127.0.0.1:8765`，或结束占用进程再启动。

**报 No module named uvicorn**：依赖没装全，删掉 `.venv` 重新双击 `start.bat`。

**按钮点了没反应 / 一直"等待运行"**：先看右下角输出日志；再看顶部状态灯是「Python 解释器 · 已连接」还是「内置 JS 解释器 · 离线模式」。
后者说明后端没起来，但动画仍可用。

**为什么不做成在线网页？**
执行跑在本地 Python 进程里，性能和安全阀都比浏览器里稳。`web/index.html` 是单文件，两种模式都能跑：
双击打开 = 离线 JS 解释器；由 server.py 托管 = 后端 Python 解释器。

---

> 可用于 C 语言初学者对数组、循环、函数调用、指针传参与排序算法执行过程等知识的理解。
