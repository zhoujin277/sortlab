"""MiniC —— 极简 C 子集解释器（排序算法可视化专用）

记录每一次比较 / 交换 / 写入事件，
前端只负责把事件流画成动画。

支持：函数定义与递归、数组/指针形参、if/while/for/do-while、复合赋值、
自增自减、& 与 *、关系/算术/逻辑运算、printf、typedef 别名、常见 C99 写法。
"""
from __future__ import annotations

import math
import re

TYPE_WORDS = {
    "void", "char", "short", "int", "long", "float", "double", "bool", "_Bool",
    "size_t", "ssize_t", "int8_t", "int16_t", "int32_t", "int64_t",
    "uint8_t", "uint16_t", "uint32_t", "uint64_t", "byte",
}
QUAL_WORDS = {"const", "static", "extern", "register", "volatile", "auto", "inline", "signed", "unsigned", "typedef"}
CONTROL_WORDS = {"if", "else", "for", "while", "do", "switch", "case", "default", "break", "continue", "return", "goto"}
KEYWORDS = TYPE_WORDS | QUAL_WORDS | CONTROL_WORDS | {"struct", "union", "enum", "sizeof"}
THREE_OPS = {"<<=", ">>="}
TWO_OPS = {"++", "--", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "==", "!=", "<=", ">=", "&&", "||", "<<", ">>", "->"}


class CParseError(Exception):
    def __init__(self, message: str, line: int = 0):
        super().__init__(message)
        self.user_message = message
        self.line = line
        self.kind = "syntax"


class CRuntimeError(Exception):
    def __init__(self, message: str, line: int = 0):
        super().__init__(message)
        self.user_message = message
        self.line = line
        self.kind = "runtime"


class _Control(Exception):
    def __init__(self, kind: str, value=None):
        self.kind = kind
        self.value = value


class Token:
    __slots__ = ("type", "value", "line")

    def __init__(self, type_: str, value, line: int):
        self.type = type_
        self.value = value
        self.line = line

    def __repr__(self):  # pragma: no cover
        return f"Token({self.type},{self.value!r},{self.line})"


# ---------------------------------------------------------------- 词法
def _is_ident_start(ch: str) -> bool:
    return ch == "_" or ch.isalpha() or ord(ch) > 127


def _is_ident_char(ch: str) -> bool:
    return ch == "_" or ch.isalnum() or ord(ch) > 127


def tokenize(src: str) -> list[Token]:
    toks: list[Token] = []
    i, n, line = 0, len(src), 1
    while i < n:
        c = src[i]
        if c == "\n":
            line += 1
            i += 1
            continue
        if c in " \t\r\f\v":
            i += 1
            continue
        # 预处理指令整行跳过
        if c == "#":
            while i < n and src[i] != "\n":
                i += 1
            continue
        if src.startswith("//", i):
            while i < n and src[i] != "\n":
                i += 1
            continue
        if src.startswith("/*", i):
            i += 2
            while i < n and not src.startswith("*/", i):
                if src[i] == "\n":
                    line += 1
                i += 1
            i += 2
            continue
        # 数字
        if c.isdigit() or (c == "." and i + 1 < n and src[i + 1].isdigit()):
            start, buf = line, ""
            if c == "0" and i + 1 < n and src[i + 1] in "xX":
                buf = src[i:i + 2]
                i += 2
                while i < n and src[i] in "0123456789abcdefABCDEF":
                    buf += src[i]
                    i += 1
            else:
                while i < n and src[i].isdigit():
                    buf += src[i]
                    i += 1
                if i < n and src[i] == ".":
                    buf += "."
                    i += 1
                    while i < n and src[i].isdigit():
                        buf += src[i]
                        i += 1
                if i < n and src[i] in "eE":
                    buf += src[i]
                    i += 1
                    if i < n and src[i] in "+-":
                        buf += src[i]
                        i += 1
                    while i < n and src[i].isdigit():
                        buf += src[i]
                        i += 1
            while i < n and src[i] in "uUlLfF":
                i += 1
            try:
                val = int(buf, 16) if buf[:2].lower() == "0x" else float(buf)
            except ValueError:
                val = 0
            toks.append(Token("num", val, start))
            continue
        # 标识符
        if _is_ident_start(c):
            start = line
            buf = ""
            while i < n and _is_ident_char(src[i]):
                buf += src[i]
                i += 1
            toks.append(Token("kw" if buf in KEYWORDS else "id", buf, start))
            continue
        # 字符串
        if c == '"':
            start = line
            buf = ""
            i += 1
            while i < n and src[i] != '"':
                if src[i] == "\\" and i + 1 < n:
                    esc = src[i + 1]
                    buf += {"n": "\n", "t": "\t", "r": "\r", "0": "\0"}.get(esc, esc)
                    i += 2
                else:
                    buf += src[i]
                    i += 1
            i += 1
            toks.append(Token("str", buf, start))
            continue
        # 字符
        if c == "'":
            start = line
            i += 1
            if i < n and src[i] == "\\":
                esc = src[i + 1] if i + 1 < n else ""
                val = {"n": 10, "t": 9, "r": 13, "0": 0}.get(esc, ord(esc[0]) if esc else 0)
                i += 2
            else:
                val = ord(src[i]) if i < n else 0
                i += 1
            while i < n and src[i] != "'":
                i += 1
            i += 1
            toks.append(Token("num", val, start))
            continue
        # 运算符
        three = src[i:i + 3]
        if three in THREE_OPS:
            toks.append(Token("op", three, line))
            i += 3
            continue
        two = src[i:i + 2]
        if two in TWO_OPS:
            toks.append(Token("op", two, line))
            i += 2
            continue
        toks.append(Token("op", c, line))
        i += 1
    toks.append(Token("eof", "", line))
    return toks


# ---------------------------------------------------------------- 语法
class Parser:
    def __init__(self, tokens: list[Token]):
        self.ts = tokens
        self.i = 0
        self.type_aliases: set[str] = set()

    # -- 基础
    def peek(self, k: int = 0) -> Token:
        return self.ts[min(self.i + k, len(self.ts) - 1)]

    def next(self) -> Token:
        t = self.ts[self.i]
        self.i += 1
        return t

    def at(self, v) -> bool:
        t = self.peek()
        return t.value == v and t.type != "eof"

    def eat(self, v):
        return self.next() if self.at(v) else None

    def expect(self, v):
        if not self.at(v):
            self.fail(f"这里应该有 '{v}'")
        return self.next()

    def expect_id(self, what="标识符") -> Token:
        t = self.peek()
        if t.type != "id":
            self.fail(f"这里应该是一个{what}")
        self.i += 1
        return t

    def fail(self, msg: str):
        raise CParseError(msg, self.peek().line)

    def is_type_start(self, tok: Token) -> bool:
        if tok.type == "kw":
            return tok.value in TYPE_WORDS or tok.value in QUAL_WORDS or tok.value in ("struct", "union", "enum")
        if tok.type == "id":
            return tok.value in self.type_aliases
        return False

    # -- 类型说明符 + 星号
    def parse_specifiers(self):
        base, stars, saw = "int", 0, False
        while True:
            t = self.peek()
            if t.type == "id" and t.value in self.type_aliases:
                self.next()
                base, saw = t.value, True
                while self.at("*"):
                    self.next()
                    stars += 1
                continue
            if t.type != "kw":
                break
            if t.value in ("struct", "union", "enum"):
                self.next()
                if self.peek().type == "id":
                    self.next()
                base, saw = "struct", True
                continue
            if t.value in TYPE_WORDS:
                self.next()
                saw = True
                if t.value not in ("signed", "unsigned", "void", "bool", "_Bool"):
                    base = t.value
                elif t.value == "unsigned":
                    base = "unsigned"
                continue
            if t.value in QUAL_WORDS:
                self.next()
                continue
            break
        while self.at("*"):
            self.next()
            stars += 1
        return base, stars, saw

    # -- 顶层
    def parse_program(self):
        functions: dict[str, dict] = {}
        order: list[str] = []
        globals_: list[dict] = []
        while self.peek().type != "eof":
            if self.at("typedef"):
                self.next()
                last = None
                while self.peek().type != "eof" and not self.at(";"):
                    t = self.next()
                    if t.type == "id":
                        last = t.value
                self.expect(";")
                if last:
                    self.type_aliases.add(last)
                continue
            if not self.is_type_start(self.peek()):
                self.fail("无法识别的代码结构（顶层只支持函数和全局变量声明）")
            line = self.peek().line
            self.parse_specifiers()
            if self.peek().type != "id":
                self.fail("这里应该有函数名或变量名")
            name_tok = self.next()

            if self.at("("):
                self.next()
                params = self.parse_params()
                self.expect(")")
                if self.at(";"):
                    self.next()
                    continue
                body = self.parse_block()
                functions[name_tok.value] = {
                    "name": name_tok.value, "params": params, "body": body, "line": name_tok.line,
                }
                if name_tok.value not in order:
                    order.append(name_tok.value)
                continue

            decls = self.parse_declarators(name_tok, 0)
            self.expect(";")
            globals_.extend(decls)
        return {"functions": functions, "order": order, "globals": globals_}

    def parse_params(self):
        params: list[dict] = []
        if self.at(")"):
            return params
        if self.at("void") and self.peek(1).value == ")":
            self.next()
            return params
        while True:
            if self.at("..."):
                self.next()
                break
            _, stars, _ = self.parse_specifiers()
            name, is_array = None, False
            if self.peek().type == "id":
                name = self.next().value
            while self.at("["):
                self.next()
                if not self.at("]"):
                    self.parse_expr()
                self.expect("]")
                is_array = True
            params.append({"name": name or f"arg{len(params)}", "is_ptr": stars > 0 or is_array})
            if self.at(","):
                self.next()
                continue
            break
        return params

    def parse_declarators(self, name_tok: Token, stars: int):
        decls = []
        cur_name, cur_stars = name_tok, stars
        while True:
            size, init = None, None
            if self.at("["):
                self.next()
                if not self.at("]"):
                    size = self.parse_expr()
                self.expect("]")
            if self.at("="):
                self.next()
                if self.at("{"):
                    self.next()
                    items = []
                    while not self.at("}"):
                        if self.at("{"):
                            self.next()
                            sub = []
                            while not self.at("}"):
                                sub.append(self.parse_assign())
                                if self.at(","):
                                    self.next()
                                else:
                                    break
                            self.expect("}")
                            items.append({"type": "InitList", "items": sub})
                        else:
                            items.append(self.parse_assign())
                        if self.at(","):
                            self.next()
                        else:
                            break
                    self.expect("}")
                    init = {"type": "InitList", "items": items}
                else:
                    init = self.parse_assign()
            decls.append({
                "name": cur_name.value, "stars": cur_stars, "size": size,
                "init": init, "line": cur_name.line,
            })
            if self.at(","):
                self.next()
                while self.at("*"):
                    self.next()
                    cur_stars += 1
                cur_name = self.expect_id("变量名")
                cur_stars = 0
                continue
            break
        return decls

    def parse_block(self):
        line = self.expect("{").line
        body = []
        while not self.at("}"):
            if self.peek().type == "eof":
                self.fail("代码块没有闭合，缺少 }")
            body.append(self.parse_statement())
        self.expect("}")
        return {"type": "Block", "body": body, "line": line}

    def parse_statement(self):
        t = self.peek()
        line = t.line
        if self.at("{"):
            return self.parse_block()
        if self.at(";"):
            self.next()
            return {"type": "Empty", "line": line}

        if t.type == "kw":
            kw = t.value
            if kw == "if":
                self.next()
                self.expect("(")
                cond = self.parse_expr()
                self.expect(")")
                then = self.parse_statement()
                els = None
                if self.at("else"):
                    self.next()
                    els = self.parse_statement()
                return {"type": "If", "cond": cond, "then": then, "els": els, "line": line}
            if kw == "while":
                self.next()
                self.expect("(")
                cond = self.parse_expr()
                self.expect(")")
                return {"type": "While", "cond": cond, "body": self.parse_statement(), "line": line}
            if kw == "do":
                self.next()
                body = self.parse_statement()
                self.expect("while")
                self.expect("(")
                cond = self.parse_expr()
                self.expect(")")
                self.expect(";")
                return {"type": "DoWhile", "cond": cond, "body": body, "line": line}
            if kw == "for":
                self.next()
                self.expect("(")
                init = None
                if not self.at(";"):
                    if self.is_type_start(self.peek()):
                        init = self.parse_declaration()
                    else:
                        init = {"type": "ExprStmt", "expr": self.parse_expr(), "line": self.peek().line}
                        self.expect(";")
                else:
                    self.next()
                cond = None
                if not self.at(";"):
                    cond = self.parse_expr()
                self.expect(";")
                update = None
                if not self.at(")"):
                    update = self.parse_expr()
                self.expect(")")
                return {"type": "For", "init": init, "cond": cond, "update": update, "body": self.parse_statement(), "line": line}
            if kw == "return":
                self.next()
                expr = None
                if not self.at(";"):
                    expr = self.parse_expr()
                self.expect(";")
                return {"type": "Return", "expr": expr, "line": line}
            if kw == "break":
                self.next()
                self.expect(";")
                return {"type": "Break", "line": line}
            if kw == "continue":
                self.next()
                self.expect(";")
                return {"type": "Continue", "line": line}
            if kw == "switch":
                self.fail("暂不支持 switch 语句，请改用 if / else")
            if kw == "goto":
                self.fail("暂不支持 goto 语句")

        if self.is_type_start(t):
            return self.parse_declaration()

        expr = self.parse_expr()
        self.expect(";")
        return {"type": "ExprStmt", "expr": expr, "line": line}

    def parse_declaration(self):
        line = self.peek().line
        self.parse_specifiers()
        if self.peek().type != "id":
            self.fail("变量声明缺少变量名")
        name_tok = self.next()
        decls = self.parse_declarators(name_tok, 0)
        self.expect(";")
        return {"type": "VarDecl", "decls": decls, "line": line}

    # -- 表达式
    def parse_expr(self):
        return self.parse_assign()

    def parse_assign(self):
        left = self.parse_ternary()
        t = self.peek()
        if t.type == "op" and t.value in ("=", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "<<=", ">>="):
            self.next()
            value = self.parse_assign()
            return {"type": "Assign", "op": t.value, "target": left, "value": value, "line": left["line"]}
        return left

    def parse_ternary(self):
        cond = self.parse_binary(0)
        if self.at("?"):
            self.next()
            a = self.parse_expr()
            self.expect(":")
            b = self.parse_assign()
            return {"type": "Cond", "cond": cond, "a": a, "b": b, "line": cond["line"]}
        return cond

    BIN_LEVELS = (("||",), ("&&",), ("|",), ("^",), ("&",), ("==", "!="), ("<", ">", "<=", ">="),
                  ("<<", ">>"), ("+", "-"), ("*", "/", "%"))

    def parse_binary(self, level: int):
        if level >= len(self.BIN_LEVELS):
            return self.parse_unary()
        left = self.parse_binary(level + 1)
        while True:
            t = self.peek()
            if t.type == "op" and t.value in self.BIN_LEVELS[level]:
                self.next()
                right = self.parse_binary(level + 1)
                left = {"type": "Binary", "op": t.value, "left": left, "right": right, "line": left["line"]}
            else:
                break
        return left

    def parse_unary(self):
        t = self.peek()
        if t.type == "op" and t.value in ("++", "--"):
            self.next()
            return {"type": "Update", "op": t.value, "target": self.parse_unary(), "prefix": True, "line": t.line}
        if t.type == "op" and t.value in ("!", "~", "-", "+"):
            self.next()
            return {"type": "Unary", "op": t.value, "expr": self.parse_unary(), "line": t.line}
        if t.type == "op" and t.value == "*":
            self.next()
            return {"type": "Deref", "expr": self.parse_unary(), "line": t.line}
        if t.type == "op" and t.value == "&":
            self.next()
            return {"type": "Addr", "expr": self.parse_unary(), "line": t.line}
        if t.type == "kw" and t.value == "sizeof":
            self.next()
            if self.at("("):
                self.next()
                if self.is_type_start(self.peek()):
                    self.parse_specifiers()
                    self.expect(")")
                    return {"type": "Num", "value": 4, "line": t.line}
                e = self.parse_expr()
                self.expect(")")
                return {"type": "Unary", "op": "sizeof", "expr": e, "line": t.line}
            return {"type": "Unary", "op": "sizeof", "expr": self.parse_unary(), "line": t.line}
        if t.value == "(" and self.is_type_start(self.peek(1)):
            self.next()
            self.parse_specifiers()
            self.expect(")")
            return self.parse_unary()
        return self.parse_postfix()

    def parse_postfix(self):
        node = self.parse_primary()
        while True:
            if self.at("["):
                self.next()
                idx = self.parse_expr()
                self.expect("]")
                node = {"type": "Index", "obj": node, "idx": idx, "line": node["line"]}
                continue
            if self.at("("):
                self.next()
                args = []
                while not self.at(")"):
                    args.append(self.parse_assign())
                    if self.at(","):
                        self.next()
                    else:
                        break
                self.expect(")")
                node = {"type": "Call", "fn": node, "args": args, "line": node["line"]}
                continue
            if self.at("++") or self.at("--"):
                op = self.next().value
                node = {"type": "Update", "op": op, "target": node, "prefix": False, "line": node["line"]}
                continue
            break
        return node

    def parse_primary(self):
        t = self.peek()
        if t.type == "num":
            self.next()
            return {"type": "Num", "value": t.value, "line": t.line}
        if t.type == "str":
            self.next()
            return {"type": "Str", "value": t.value, "line": t.line}
        if t.type == "id":
            self.next()
            if t.value in ("NULL", "nullptr"):
                return {"type": "Num", "value": 0, "line": t.line}
            if t.value == "true":
                return {"type": "Num", "value": 1, "line": t.line}
            if t.value == "false":
                return {"type": "Num", "value": 0, "line": t.line}
            return {"type": "Var", "name": t.value, "line": t.line}
        if self.at("("):
            self.next()
            e = self.parse_expr()
            self.expect(")")
            return e
        self.fail(f"无法解析的符号 '{t.value or '行尾'}'")


# ---------------------------------------------------------------- 运行时值
class CArray:
    __slots__ = ("data", "name", "__arr__")

    def __init__(self, data, name=""):
        self.data = data
        self.name = name
        self.__arr__ = True


class CPtr:
    __slots__ = ("arr", "idx", "__ptr__")

    def __init__(self, arr: CArray, idx: int = 0):
        self.arr = arr
        self.idx = idx
        self.__ptr__ = True


class Env:
    __slots__ = ("vars", "parent")

    def __init__(self, parent=None):
        self.vars: dict = {}
        self.parent = parent

    def declare(self, name, value):
        self.vars[name] = value

    def find(self, name):
        e = self
        while e is not None:
            if name in e.vars:
                return e
            e = e.parent
        return None

    def get(self, name, line=0):
        e = self.find(name)
        if e is None:
            raise CRuntimeError(f"变量 '{name}' 未声明（是否忘记定义或拼写有误？）", line)
        return e.vars[name]

    def set(self, name, value, line=0):
        e = self.find(name)
        if e is None:
            raise CRuntimeError(f"变量 '{name}' 未声明", line)
        e.vars[name] = value


def num_of(v) -> float:
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return v
    if isinstance(v, CPtr):
        return 0
    if isinstance(v, CArray):
        return 0
    try:
        return float(v)
    except Exception:
        return 0


def to_int(v) -> int:
    if isinstance(v, CPtr):
        raise CRuntimeError("指针不能当作数字参与运算")
    return int(num_of(v))


def c_mod(a, b):
    return a - int(a / b) * b


def format_printf(fmt: str, args) -> str:
    out, ai = [], 0
    i, n = 0, len(fmt)
    while i < n:
        c = fmt[i]
        if c == "%":
            j = i + 1
            while j < n and fmt[j] in "-+ #0123456789.":
                j += 1
            while j < n and fmt[j] in "lh":
                j += 1
            conv = fmt[j] if j < n else ""
            if conv == "%":
                out.append("%")
                i = j
                continue
            a = args[ai] if ai < len(args) else 0
            ai += 1
            if conv in ("d", "i", "u"):
                out.append(str(int(num_of(a))))
            elif conv == "c":
                out.append(chr(int(num_of(a)) & 0x10FFFF))
            elif conv == "s":
                if isinstance(a, str):
                    out.append(a)
                elif isinstance(a, CPtr):
                    out.append(f"[{a.arr.name or 'array'}@{a.idx}]")
                else:
                    out.append(str(a))
            elif conv == "f":
                out.append(f"{float(num_of(a)):.2f}")
            elif conv == "x":
                out.append(format(int(num_of(a)) & 0xFFFFFFFF, "x"))
            else:
                out.append(str(num_of(a)))
            i = j
        else:
            out.append(c)
        i += 1
    return "".join(out)


# ---------------------------------------------------------------- 解释执行
class Interp:
    def __init__(self, program, max_steps=4_000_000, max_events=60_000):
        self.program = program
        self.functions = program["functions"]
        self.events: list[dict] = []
        self.stats = {"compares": 0, "swaps": 0, "writes": 0, "reads": 0}
        self.steps = 0
        self.max_steps = max_steps
        self.max_events = max_events
        self.line = 1
        self.main_arr: CArray | None = None
        self.auto_fill: list | None = None
        self.depth = 0
        self.max_depth = 140
        self.global_env = Env()
        self.out = ""

    # -- 事件
    def push_event(self, ev: dict):
        if self.main_arr is not None:
            ev["values"] = list(self.main_arr.data)
        ev.setdefault("line", self.line)
        self.events.append(ev)
        if len(self.events) > self.max_events:
            raise CRuntimeError("产生的执行步骤过多，可能在算法里出现了死循环，或数据规模太大", self.line)

    def init_globals(self):
        for g in self.program["globals"]:
            if g["size"] is not None:
                n = to_int(self.eval_expr(g["size"], self.global_env)[0])
                self.global_env.declare(g["name"], CArray([0] * max(0, n), g["name"]))
            else:
                v = self.eval_expr(g["init"], self.global_env)[0] if g["init"] else 0
                self.global_env.declare(g["name"], num_of(v))

    # -- 表达式：返回 (值, ref)；ref = ("elem", CArray, index) 或 ("var", Env, name)
    def eval_expr(self, node, env: Env):
        self.steps += 1
        if self.steps > self.max_steps:
            raise CRuntimeError("执行步数超过上限，可能存在死循环", node.get("line", self.line))
        self.line = node.get("line", self.line)
        t = node["type"]

        if t == "Num":
            return node["value"], None
        if t == "Str":
            return node["value"], None
        if t == "Var":
            return env.get(node["name"], node["line"]), None
        if t == "Index":
            base = self.eval_expr(node["obj"], env)[0]
            idx = to_int(self.eval_expr(node["idx"], env)[0])
            self.stats["reads"] += 1
            arr, pos = self._resolve_index(base, idx, node["line"])
            if pos < 0 or pos >= len(arr.data):
                raise CRuntimeError(
                    f"数组下标越界：访问了 {arr.name or '数组'}[{pos}]，但数组长度是 {len(arr.data)}", node["line"])
            return arr.data[pos], ("elem", arr, pos)
        if t == "Deref":
            p = self.eval_expr(node["expr"], env)[0]
            if not isinstance(p, CPtr):
                raise CRuntimeError("对非指针的值使用了 * 解引用", node["line"])
            if p.idx < 0 or p.idx >= len(p.arr.data):
                raise CRuntimeError("指针解引用越界", node["line"])
            return p.arr.data[p.idx], ("elem", p.arr, p.idx)
        if t == "Addr":
            ref = self.eval_ref(node["expr"], env)
            if ref[0] != "elem":
                raise CRuntimeError("暂不支持对普通变量取地址（请对数组元素取地址，如 &a[i]）", node["line"])
            return CPtr(ref[1], ref[2]), None
        if t == "Unary":
            if node["op"] == "sizeof":
                return 4, None
            v = num_of(self.eval_expr(node["expr"], env)[0])
            op = node["op"]
            if op == "-":
                return -v, None
            if op == "+":
                return v, None
            if op == "!":
                return 0 if v else 1, None
            if op == "~":
                return ~int(v), None
            return 0, None
        if t == "Update":
            ref = self.eval_ref(node["target"], env)
            old = self._ref_get(ref)
            if isinstance(old, CPtr):
                delta = 1 if node["op"] == "++" else -1
                new = CPtr(old.arr, old.idx + delta)
            else:
                new = num_of(old) + (1 if node["op"] == "++" else -1)
            self._ref_set(ref, new, node["line"])
            return (new if node["prefix"] else old), None
        if t == "Binary":
            return self._eval_binary(node, env)
        if t == "Assign":
            ref = self.eval_ref(node["target"], env)
            if node["op"] == "=":
                val = self.eval_expr(node["value"], env)[0]
            else:
                cur = num_of(self._ref_get(ref))
                rhs = num_of(self.eval_expr(node["value"], env)[0])
                val = self._binop(node["op"][:-1], cur, rhs, node["line"])
            self._ref_set(ref, val, node["line"])
            return val, None
        if t == "Cond":
            c = num_of(self.eval_expr(node["cond"], env)[0])
            return self.eval_expr(node["a"] if c else node["b"], env)
        if t == "Call":
            return self._eval_call(node, env), None
        raise CRuntimeError(f"不支持的表达式类型：{t}", node["line"])

    def _resolve_index(self, base, idx: int, line: int):
        if isinstance(base, CArray):
            return base, idx
        if isinstance(base, CPtr):
            return base.arr, base.idx + idx
        raise CRuntimeError("对一个不是数组/指针的变量使用了 [ ] 下标访问", line)

    def _eval_binary(self, node, env: Env):
        op = node["op"]
        if op == "&&":
            if not num_of(self.eval_expr(node["left"], env)[0]):
                return 0, None
            return (1 if num_of(self.eval_expr(node["right"], env)[0]) else 0), None
        if op == "||":
            if num_of(self.eval_expr(node["left"], env)[0]):
                return 1, None
            return (1 if num_of(self.eval_expr(node["right"], env)[0]) else 0), None

        lv, lref = self.eval_expr(node["left"], env)
        rv, rref = self.eval_expr(node["right"], env)

        if op in ("<", ">", "<=", ">=", "==", "!="):
            a, b = num_of(lv), num_of(rv)
            res = {"<": a < b, ">": a > b, "<=": a <= b, ">=": a >= b, "==": a == b, "!=": a != b}[op]
            if self.main_arr is not None:
                li = lref[2] if (lref and lref[0] == "elem" and lref[1] is self.main_arr) else None
                ri = rref[2] if (rref and rref[0] == "elem" and rref[1] is self.main_arr) else None
                if li is not None or ri is not None:
                    self.stats["compares"] += 1
                    self.push_event({
                        "type": "compare", "i": li, "j": ri,
                        "lv": a if li is not None else None,
                        "rv": b if ri is not None else None,
                        "op": op, "res": bool(res), "line": node["line"],
                    })
            return (1 if res else 0), None

        if op in ("+", "-"):
            if isinstance(lv, CPtr) and not isinstance(rv, CPtr):
                delta = to_int(rv) if op == "+" else -to_int(rv)
                return CPtr(lv.arr, lv.idx + delta), None
            if isinstance(lv, str):
                return lv + (rv if isinstance(rv, str) else str(num_of(rv))), None
            return self._binop(op, num_of(lv), num_of(rv), node["line"]), None

        return self._binop(op, num_of(lv), num_of(rv), node["line"]), None

    def _binop(self, op, a, b, line):
        if op == "+":
            return a + b
        if op == "-":
            return a - b
        if op == "*":
            return a * b
        if op == "/":
            if b == 0:
                raise CRuntimeError("除以 0 了", line)
            return int(a / b)
        if op == "%":
            if b == 0:
                raise CRuntimeError("对 0 取余", line)
            return c_mod(int(a), int(b))
        if op == "&":
            return int(a) & int(b)
        if op == "|":
            return int(a) | int(b)
        if op == "^":
            return int(a) ^ int(b)
        if op == "<<":
            return int(a) << int(b)
        if op == ">>":
            return int(a) >> int(b)
        return 0

    def _ref_get(self, ref):
        if ref[0] == "var":
            return ref[1].get(ref[2], ref[3] if len(ref) > 3 else 0)
        return ref[1].data[ref[2]]

    def _ref_set(self, ref, val, line):
        if ref[0] == "var":
            ref[1].set(ref[2], val, line)
            return
        arr, idx = ref[1], ref[2]
        old = arr.data[idx]
        arr.data[idx] = val
        if self.main_arr is not None and arr is self.main_arr and old != val:
            self.stats["writes"] += 1
            self.push_event({"type": "write", "i": idx, "old": old, "nv": val, "line": line})

    def eval_ref(self, node, env: Env):
        t = node["type"]
        if t == "Var":
            env.get(node["name"], node["line"])
            return ("var", env, node["name"], node["line"])
        if t == "Index":
            base = self.eval_expr(node["obj"], env)[0]
            idx = to_int(self.eval_expr(node["idx"], env)[0])
            arr, pos = self._resolve_index(base, idx, node["line"])
            if pos < 0 or pos >= len(arr.data):
                raise CRuntimeError(
                    f"数组下标越界：访问了 {arr.name or '数组'}[{pos}]，但数组长度是 {len(arr.data)}", node["line"])
            return ("elem", arr, pos)
        if t == "Deref":
            p = self.eval_expr(node["expr"], env)[0]
            if not isinstance(p, CPtr):
                raise CRuntimeError("对非指针的值使用了 * 解引用", node["line"])
            return ("elem", p.arr, p.idx)
        raise CRuntimeError("赋值目标不是合法的变量或数组元素", node["line"])

    def _eval_call(self, node, env: Env):
        if node["fn"]["type"] != "Var":
            raise CRuntimeError("只支持按函数名调用函数", node["line"])
        name = node["fn"]["name"]
        args = [self.eval_expr(a, env)[0] for a in node["args"]]

        if name in ("printf", "fprintf"):
            fa = args
            if name == "fprintf" and args and isinstance(args[0], CPtr):
                fa = args[1:]
            fmt = fa[0] if fa and isinstance(fa[0], str) else (str(fa[0]) if fa else "")
            text = format_printf(fmt, fa[1:])
            self.out += text
            for piece in text.split("\n"):
                if piece:
                    self.push_event({"type": "log", "text": piece, "line": node["line"]})
            return 0

        if name == "putchar":
            ch = chr(int(num_of(args[0])) & 0x10FFFF) if args else ""
            self.out += ch
            self.push_event({"type": "log", "text": ch, "line": node["line"]})
            return 0

        if name in ("swap", "Swap") and name not in self.functions:
            if len(args) == 2 and isinstance(args[0], CPtr) and isinstance(args[1], CPtr):
                p, q = args[0], args[1]
                p.arr.data[p.idx], q.arr.data[q.idx] = q.arr.data[q.idx], p.arr.data[p.idx]
                if self.main_arr is not None and p.arr is self.main_arr and q.arr is self.main_arr:
                    self.stats["writes"] += 2
                    self.stats["swaps"] += 1
                    self.push_event({"type": "swap", "i": p.idx, "j": q.idx, "line": node["line"]})
                return 0
            raise CRuntimeError("swap 函数需要两个数组元素指针参数，例如 swap(&a[i], &a[j])", node["line"])

        if name == "abs":
            return abs(num_of(args[0])) if args else 0
        if name == "min":
            return min(num_of(args[0]), num_of(args[1])) if len(args) > 1 else num_of(args[0])
        if name == "max":
            return max(num_of(args[0]), num_of(args[1])) if len(args) > 1 else num_of(args[0])

        fn = self.functions.get(name)
        if fn is None:
            raise CRuntimeError(f"调用了不存在的函数 '{name}'", node["line"])

        self.depth += 1
        if self.depth > self.max_depth:
            raise CRuntimeError("函数递归调用层数过深（可能递归没有正确终止）", node["line"])
        call_env = Env(self.global_env)
        for k, p in enumerate(fn["params"]):
            av = args[k] if k < len(args) else 0
            if p["is_ptr"]:
                if isinstance(av, CArray):
                    av = CPtr(av, 0)
                if not isinstance(av, CPtr):
                    raise CRuntimeError(f"函数 {name} 的第 {k + 1} 个参数需要数组或指针", node["line"])
            else:
                av = num_of(av)
            call_env.declare(p["name"], av)

        ret = 0
        try:
            self.exec_block(fn["body"], call_env, new_scope=False)
        except _Control as c:
            if c.kind == "return":
                ret = c.value
            else:
                self.depth -= 1
                raise
        self.depth -= 1
        return ret

    # -- 语句
    def exec_block(self, node, env: Env, new_scope=True):
        scope = Env(env) if new_scope else env
        for st in node["body"]:
            self.exec_stmt(st, scope)

    def exec_stmt(self, node, env: Env):
        self.steps += 1
        if self.steps > self.max_steps:
            raise CRuntimeError("执行步数超过上限，可能存在死循环（请检查循环条件）", node.get("line", 0))
        self.line = node.get("line", self.line)
        t = node["type"]

        if t == "Block":
            self.exec_block(node, env, True)
            return
        if t == "Empty":
            return
        if t == "ExprStmt":
            self.eval_expr(node["expr"], env)
            return
        if t == "VarDecl":
            for d in node["decls"]:
                if d["size"] is not None:
                    n = to_int(self.eval_expr(d["size"], env)[0])
                    if n < 0 or n > 20000:
                        raise CRuntimeError(f"数组长度不合理：{n}", d["line"])
                    arr = CArray([0] * n, d["name"])
                    if d["init"] and d["init"]["type"] == "InitList":
                        k = 0
                        for it in d["init"]["items"]:
                            if k >= n:
                                break
                            arr.data[k] = 0 if it["type"] == "InitList" else num_of(self.eval_expr(it, env)[0])
                            k += 1
                    value = arr
                    if self.auto_fill is not None and self.main_arr is None and n >= 2:
                        for k in range(min(n, len(self.auto_fill))):
                            arr.data[k] = self.auto_fill[k]
                        self.main_arr = arr
                else:
                    if d["init"] and d["init"]["type"] != "InitList":
                        value = self.eval_expr(d["init"], env)[0]
                    else:
                        value = 0
                env.declare(d["name"], value)
            return
        if t == "If":
            if num_of(self.eval_expr(node["cond"], env)[0]):
                self.exec_stmt(node["then"], env)
            elif node["els"]:
                self.exec_stmt(node["els"], env)
            return
        if t == "While":
            while num_of(self.eval_expr(node["cond"], env)[0]):
                try:
                    self.exec_stmt(node["body"], env)
                except _Control as c:
                    if c.kind == "break":
                        break
                    if c.kind == "continue":
                        continue
                    raise
            return
        if t == "DoWhile":
            while True:
                try:
                    self.exec_stmt(node["body"], env)
                except _Control as c:
                    if c.kind == "break":
                        break
                    if c.kind != "continue":
                        raise
                if not num_of(self.eval_expr(node["cond"], env)[0]):
                    break
            return
        if t == "For":
            for_env = Env(env)
            if node["init"]:
                if node["init"]["type"] == "VarDecl":
                    self.exec_stmt(node["init"], for_env)
                else:
                    self.eval_expr(node["init"]["expr"], for_env)
            while True:
                if node["cond"] and not num_of(self.eval_expr(node["cond"], for_env)[0]):
                    break
                try:
                    self.exec_stmt(node["body"], for_env)
                except _Control as c:
                    if c.kind == "break":
                        break
                    if c.kind != "continue":
                        raise
                if node["update"]:
                    self.eval_expr(node["update"], for_env)
            return
        if t == "Return":
            raise _Control("return", self.eval_expr(node["expr"], env)[0] if node["expr"] else 0)
        if t == "Break":
            raise _Control("break")
        if t == "Continue":
            raise _Control("continue")
        raise CRuntimeError(f"不支持的语句类型：{t}", node["line"])


# ---------------------------------------------------------------- 后处理
def merge_swaps(events: list[dict]) -> list[dict]:
    """相邻两次"互换式"写入合并为一次 swap 事件，动画才能表现为换位。"""
    out: list[dict] = []
    i = 0
    while i < len(events):
        e = events[i]
        n = events[i + 1] if i + 1 < len(events) else None
        if (e["type"] == "write" and n is not None and n["type"] == "write"
                and e["i"] != n["i"] and e["nv"] == n["old"] and n["nv"] == e["old"]):
            out.append({"type": "swap", "i": e["i"], "j": n["i"], "values": n.get("values"), "line": e["line"]})
            i += 2
            continue
        out.append(e)
        i += 1
    return out


def pick_entry(program) -> str | None:
    names = program["order"]
    sort_like = [n for n in names if "sort" in n.lower()]
    for n in sort_like:
        f = program["functions"][n]
        if f["params"] and f["params"][0]["is_ptr"]:
            return n
    if sort_like:
        return sort_like[0]
    for n in names:
        f = program["functions"][n]
        if n != "main" and f["params"] and f["params"][0]["is_ptr"]:
            return n
    return "main" if "main" in names else (names[0] if names else None)


def entry_args(fn, n: int) -> list:
    p = fn["params"]
    slots = []
    for k, item in enumerate(p):
        slots.append(None if item["is_ptr"] else {"name": item["name"].lower(), "i": k})
    numeric = [x for x in slots if x is not None]
    for idx, x in enumerate(numeric):
        nm = x["name"]
        if re.match(r"^(low|l|lo|left|start|begin|first|head|from)$", nm):
            x["val"] = 0
        elif re.match(r"^(high|h|hi|right|end|last|tail|to)$", nm):
            x["val"] = n - 1
        elif re.match(r"^(n|len|size|count|length|num|total)$", nm):
            x["val"] = n
        elif len(numeric) == 1:
            x["val"] = n
        elif len(numeric) == 2 and idx == 0:
            x["val"] = 0
        elif len(numeric) == 2 and idx == 1:
            x["val"] = n - 1
        else:
            x["val"] = n
    return ["arr" if s is None else s["val"] for s in slots]


def analyze(code: str) -> dict:
    program = Parser(tokenize(code)).parse_program()
    funcs = []
    for name in program["order"]:
        f = program["functions"][name]
        sig = ", ".join((p["name"] + "[]") if p["is_ptr"] else ("int " + p["name"]) for p in f["params"])
        funcs.append({"name": name, "signature": f"{name}({sig})", "params": len(f["params"]), "line": f["line"]})
    return {"ok": True, "functions": funcs, "entry": pick_entry(program)}


def run_sort(code: str, entry: str | None, values: list[int]) -> dict:
    result = {"ok": False, "entry": None, "functions": [], "events": [], "stats": None,
              "error": None, "out": "", "final_values": None, "n": len(values)}
    try:
        program = Parser(tokenize(code)).parse_program()
    except CParseError as e:
        result["error"] = {"type": "syntax", "message": e.user_message, "line": e.line}
        return result

    result["functions"] = program["order"]
    entry = entry or pick_entry(program)
    result["entry"] = entry
    if not entry or entry not in program["functions"]:
        result["error"] = {"type": "entry", "message": "没有找到可执行的排序函数，请指定入口函数", "line": 0}
        return result

    fn = program["functions"][entry]
    n = len(values)
    arr = CArray(list(values), "a")
    interp = Interp(program)
    if entry == "main":
        interp.auto_fill = list(values)
    else:
        interp.main_arr = arr

    try:
        interp.init_globals()
    except CRuntimeError as e:
        result["error"] = {"type": "runtime", "message": e.user_message, "line": e.line}
        return result

    try:
        if entry == "main":
            interp.exec_block(fn["body"], Env(interp.global_env), new_scope=False)
        else:
            spec = entry_args(fn, n)
            call_env = Env(interp.global_env)
            for k, p in enumerate(fn["params"]):
                av = arr if spec[k] == "arr" else spec[k]
                if p["is_ptr"]:
                    av = CPtr(av, 0) if isinstance(av, CArray) else (av if isinstance(av, CPtr) else CPtr(arr, 0))
                else:
                    av = num_of(av)
                call_env.declare(p["name"], av)
            interp.exec_block(fn["body"], call_env, new_scope=False)
    except _Control:
        pass
    except CRuntimeError as e:
        result["error"] = {"type": "runtime", "message": e.user_message, "line": e.line}
        result["events"] = merge_swaps(interp.events)
        result["stats"] = dict(interp.stats)
        result["out"] = interp.out
        return result

    events = merge_swaps(interp.events)
    result["ok"] = True
    result["events"] = events
    result["stats"] = dict(interp.stats)
    result["stats"]["swaps"] = sum(1 for e in events if e["type"] == "swap")
    result["stats"]["steps"] = interp.steps
    result["out"] = interp.out
    result["final_values"] = list(interp.main_arr.data) if interp.main_arr else None
    return result


if __name__ == "__main__":  # 简单自测
    demo = """
    void bubbleSort(int a[], int n) {
        int i, j, t;
        for (i = 0; i < n - 1; i++)
            for (j = 0; j < n - 1 - i; j++)
                if (a[j] > a[j + 1]) { t = a[j]; a[j] = a[j + 1]; a[j + 1] = t; }
    }
    """
    r = run_sort(demo, None, [5, 2, 9, 1, 7])
    print(r["ok"], r["entry"], r["stats"], r["final_values"], len(r["events"]))
