"""Tortoise: a tiny stack language with a turtle that draws SVG.

The language is deliberately small: whitespace-separated tokens, numbers,
strings in double quotes, `:`/`;` definitions, `if`/`else`/`end`,
`repeat`/`end`, and a fixed vocabulary of words. Programs are parsed into a
small AST and interpreted against a data stack.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Any


class TortoiseError(Exception):
    """A user-facing program error, always carrying a source line when known."""

    def __init__(self, message: str, line: int | None = None):
        self.message = message
        self.line = line
        super().__init__(f"line {line}: {message}" if line else message)


# --------------------------------------------------------------------------
# Lexer
# --------------------------------------------------------------------------


@dataclass
class Token:
    text: str
    line: int
    is_string: bool = False


def tokenize(src: str) -> list[Token]:
    tokens: list[Token] = []
    i, line, n = 0, 1, len(src)
    while i < n:
        ch = src[i]
        if ch == "\n":
            line += 1
            i += 1
        elif ch in " \t\r":
            i += 1
        elif ch == "#":
            while i < n and src[i] != "\n":
                i += 1
        elif ch == "(":
            # Nested comments, so prose like "F(n)" inside a ( ... ) block is safe.
            start = line
            depth = 1
            i += 1
            while i < n and depth:
                if src[i] == "(":
                    depth += 1
                elif src[i] == ")":
                    depth -= 1
                elif src[i] == "\n":
                    line += 1
                i += 1
            if depth:
                raise TortoiseError("unterminated ( comment", start)
        elif ch == '"':
            start = line
            i += 1
            buf: list[str] = []
            while i < n and src[i] != '"':
                if src[i] == "\\" and i + 1 < n:
                    esc = src[i + 1]
                    buf.append({"n": "\n", "t": "\t", '"': '"', "\\": "\\"}.get(esc, esc))
                    i += 2
                else:
                    if src[i] == "\n":
                        line += 1
                    buf.append(src[i])
                    i += 1
            if i >= n:
                raise TortoiseError("unterminated string", start)
            i += 1
            tokens.append(Token("".join(buf), start, is_string=True))
        else:
            start = i
            while i < n and not src[i].isspace() and src[i] not in '#()"':
                i += 1
            if i == start:
                raise TortoiseError(f"unexpected character {src[i]!r}", line)
            tokens.append(Token(src[start:i], line))
    return tokens


# --------------------------------------------------------------------------
# AST
# --------------------------------------------------------------------------


@dataclass
class Num:
    value: float
    line: int


@dataclass
class Str:
    value: str
    line: int


@dataclass
class Word:
    name: str
    line: int


@dataclass
class Def:
    name: str
    body: list[Any]
    line: int


@dataclass
class If:
    then: list[Any]
    otherwise: list[Any]
    line: int


@dataclass
class Repeat:
    body: list[Any]
    line: int


def _number(text: str) -> float | None:
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        return None


class Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.pos = 0

    def current(self) -> Token | None:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def take(self) -> Token:
        tok = self.current()
        if tok is None:
            raise TortoiseError("unexpected end of program")
        self.pos += 1
        return tok

    def _keyword(self, tok: Token | None) -> str:
        if tok is None or tok.is_string:
            return ""
        return tok.text.lower()

    def parse_program(self) -> list[Any]:
        nodes = self.parse_seq(())
        return nodes

    def parse_seq(self, terminators: tuple[str, ...]) -> list[Any]:
        nodes: list[Any] = []
        while True:
            tok = self.current()
            if tok is None:
                if terminators:
                    raise TortoiseError(f"missing {' or '.join(terminators)}")
                return nodes
            key = self._keyword(tok)
            if key in terminators:
                return nodes
            nodes.append(self.parse_node())

    def expect(self, keyword: str, opener: str) -> Token:
        tok = self.current()
        if tok is None or self._keyword(tok) != keyword:
            raise TortoiseError(
                f"expected '{keyword}' to close '{opener}'", tok.line if tok else None
            )
        self.pos += 1
        return tok

    def parse_node(self) -> Any:
        tok = self.take()
        if tok.is_string:
            return Str(tok.text, tok.line)
        key = tok.text.lower()
        if key == ":":
            name_tok = self.current()
            if name_tok is None or name_tok.is_string:
                raise TortoiseError("expected a name after ':'", tok.line)
            self.pos += 1
            name = name_tok.text.lower()
            if name in ("if", "else", "end", "repeat", ":"):
                raise TortoiseError(f"cannot redefine keyword '{name}'", name_tok.line)
            body = self.parse_seq((";",))
            self.expect(";", ": " + name)
            return Def(name, body, tok.line)
        if key == "if":
            then = self.parse_seq(("else", "end"))
            otherwise: list[Any] = []
            if self._keyword(self.current()) == "else":
                self.pos += 1
                otherwise = self.parse_seq(("end",))
            self.expect("end", "if")
            return If(then, otherwise, tok.line)
        if key == "repeat":
            body = self.parse_seq(("end",))
            self.expect("end", "repeat")
            return Repeat(body, tok.line)
        if key in (";", "else", "end"):
            raise TortoiseError(f"unexpected '{key}'", tok.line)
        num = _number(tok.text)
        if num is not None:
            return Num(num, tok.line)
        return Word(key, tok.line)


# --------------------------------------------------------------------------
# Rendering model
# --------------------------------------------------------------------------


@dataclass
class Stroke:
    points: list[tuple[float, float]]
    color: str
    width: float
    fill: bool = False


@dataclass
class Dot:
    x: float
    y: float
    radius: float
    color: str


@dataclass
class Drawing:
    # Items stay in creation order so later strokes and dots paint on top.
    items: list[Stroke | Dot] = field(default_factory=list)
    background: str | None = None

    @property
    def strokes(self) -> list[Stroke]:
        return [item for item in self.items if isinstance(item, Stroke)]

    @property
    def dots(self) -> list[Dot]:
        return [item for item in self.items if isinstance(item, Dot)]

    def bounds(self) -> tuple[float, float, float, float] | None:
        xs: list[float] = []
        ys: list[float] = []
        for item in self.items:
            if isinstance(item, Stroke):
                for x, y in item.points:
                    xs.append(x)
                    ys.append(y)
            else:
                xs.extend((item.x - item.radius, item.x + item.radius))
                ys.extend((item.y - item.radius, item.y + item.radius))
        if not xs:
            return None
        return min(xs), min(ys), max(xs), max(ys)


# --------------------------------------------------------------------------
# Interpreter
# --------------------------------------------------------------------------

MAX_STEPS = 3_000_000
# Each language call costs roughly three Python frames, so this stays below the
# interpreter's own recursion limit while being deep enough for fractal programs.
MAX_CALL_DEPTH = 250
MAX_REPEAT = 1_000_000


class Interpreter:
    def __init__(self, seed: int | None = None):
        self.stack: list[Any] = []
        self.dict: dict[str, list[Any]] = {}
        self.drawing = Drawing()
        self.x = 0.0
        self.y = 0.0
        self.heading = 0.0  # degrees, 0 = east, counter-clockwise positive
        self.pen = True
        self.color = "#1f2933"
        self.width = 2.0
        self.current: Stroke | None = None
        self.loops: list[int] = []
        self.rstack: list[Any] = []
        self.steps = 0
        self.call_depth = 0
        self.rng = random.Random(seed)

    # -- plumbing ---------------------------------------------------------

    def _tick(self, line: int | None) -> None:
        self.steps += 1
        if self.steps > MAX_STEPS:
            raise TortoiseError("step limit exceeded (possible infinite loop)", line)

    def _need(self, count: int, name: str, line: int) -> None:
        if len(self.stack) < count:
            raise TortoiseError(
                f"'{name}' needs {count} value(s) but the stack has {len(self.stack)}",
                line,
            )

    def _pop(self, name: str, line: int) -> Any:
        self._need(1, name, line)
        return self.stack.pop()

    def _num(self, name: str, line: int) -> float:
        value = self._pop(name, line)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TortoiseError(f"'{name}' expects a number, got {value!r}", line)
        return value

    def _int(self, name: str, line: int) -> int:
        value = self._num(name, line)
        if float(value) != int(value):
            raise TortoiseError(f"'{name}' expects a whole number, got {value}", line)
        return int(value)

    def _start_stroke(self) -> None:
        if self.current is None:
            self.current = Stroke(
                points=[(self.x, self.y)], color=self.color, width=self.width
            )
            self.drawing.items.append(self.current)

    def _end_stroke(self) -> None:
        if self.current is not None:
            if len(self.current.points) < 2 and not self.current.fill:
                self.drawing.items.remove(self.current)
            self.current = None

    def _move(self, nx: float, ny: float) -> None:
        if self.pen:
            self._start_stroke()
            assert self.current is not None
            self.current.points.append((nx, ny))
        else:
            self._end_stroke()
        self.x, self.y = nx, ny

    # -- execution -------------------------------------------------------

    def run(self, nodes: list[Any]) -> Drawing:
        self.exec_seq(nodes)
        self._end_stroke()
        return self.drawing

    def exec_seq(self, nodes: list[Any]) -> None:
        for node in nodes:
            self.exec_node(node)

    def exec_node(self, node: Any) -> None:
        line = getattr(node, "line", None)
        self._tick(line)
        if isinstance(node, Num):
            self.stack.append(node.value)
        elif isinstance(node, Str):
            self.stack.append(node.value)
        elif isinstance(node, Word):
            self.word(node.name, line or 0)
        elif isinstance(node, Def):
            self.dict[node.name] = node.body
        elif isinstance(node, If):
            cond = self._num("if", line or 0)
            self.exec_seq(node.then if cond != 0 else node.otherwise)
        elif isinstance(node, Repeat):
            count = self._int("repeat", line or 0)
            if count < 0:
                raise TortoiseError(f"repeat count must be >= 0, got {count}", line)
            if count > MAX_REPEAT:
                raise TortoiseError(f"repeat count too large: {count}", line)
            self.loops.append(count)
            try:
                for i in range(count):
                    self.loops[-1] = i
                    self.exec_seq(node.body)
            finally:
                self.loops.pop()
        else:  # pragma: no cover - parser only produces the types above
            raise TortoiseError(f"cannot execute {node!r}", line)

    # -- turtle ----------------------------------------------------------

    ALIASES = {
        "+": "add",
        "-": "sub",
        "*": "mul",
        "/": "div",
        "=": "eq",
        "<>": "not-equal",
        "<": "less",
        ">": "greater",
        "<=": "less-eq",
        ">=": "greater-eq",
        "fd": "forward",
        "bk": "back",
        "lt": "left",
        "rt": "right",
        "goto": "setxy",
        "pu": "penup",
        "pd": "pendown",
        ">r": "to-r",
        "r>": "from-r",
        "r@": "rfetch",
        "1+": "inc",
        "1-": "dec",
    }

    def word(self, name: str, line: int) -> None:
        name = self.ALIASES.get(name, name)
        fn = getattr(self, f"w_{name.replace('-', '_')}", None)
        if fn is not None:
            fn(line)
            return
        body = self.dict.get(name)
        if body is None:
            raise TortoiseError(f"unknown word '{name}'", line)
        if self.call_depth >= MAX_CALL_DEPTH:
            raise TortoiseError(
                f"call depth limit reached in '{name}' (too much recursion)", line
            )
        self.call_depth += 1
        try:
            self.exec_seq(body)
        finally:
            self.call_depth -= 1

    # -- math and stack --------------------------------------------------

    def w_add(self, line: int) -> None:
        b, a = self._num("+", line), self._num("+", line)
        self.stack.append(a + b)

    def w_sub(self, line: int) -> None:
        b, a = self._num("-", line), self._num("-", line)
        self.stack.append(a - b)

    def w_mul(self, line: int) -> None:
        b, a = self._num("*", line), self._num("*", line)
        self.stack.append(a * b)

    def w_div(self, line: int) -> None:
        b, a = self._num("/", line), self._num("/", line)
        if b == 0:
            raise TortoiseError("division by zero", line)
        self.stack.append(a / b)

    def w_mod(self, line: int) -> None:
        b, a = self._num("mod", line), self._num("mod", line)
        if b == 0:
            raise TortoiseError("modulo by zero", line)
        self.stack.append(a % b)

    def w_neg(self, line: int) -> None:
        self.stack.append(-self._num("neg", line))

    def w_abs(self, line: int) -> None:
        self.stack.append(abs(self._num("abs", line)))

    def w_floor(self, line: int) -> None:
        self.stack.append(float(math.floor(self._num("floor", line))))

    def w_round(self, line: int) -> None:
        self.stack.append(float(round(self._num("round", line))))

    def w_inc(self, line: int) -> None:
        self.stack.append(self._num("1+", line) + 1)

    def w_dec(self, line: int) -> None:
        self.stack.append(self._num("1-", line) - 1)

    def w_min(self, line: int) -> None:
        b, a = self._num("min", line), self._num("min", line)
        self.stack.append(min(a, b))

    def w_max(self, line: int) -> None:
        b, a = self._num("max", line), self._num("max", line)
        self.stack.append(max(a, b))

    def w_sqrt(self, line: int) -> None:
        value = self._num("sqrt", line)
        if value < 0:
            raise TortoiseError("sqrt of a negative number", line)
        self.stack.append(math.sqrt(value))

    def _trig(self, fn, name: str, line: int) -> None:
        self.stack.append(fn(math.radians(self._num(name, line))))

    def w_sin(self, line: int) -> None:
        self._trig(math.sin, "sin", line)

    def w_cos(self, line: int) -> None:
        self._trig(math.cos, "cos", line)

    def w_pi(self, line: int) -> None:
        self.stack.append(math.pi)

    def w_rand(self, line: int) -> None:
        self.stack.append(self.rng.random())

    def w_randint(self, line: int) -> None:
        n = self._int("randint", line)
        if n <= 0:
            raise TortoiseError("randint needs a positive bound", line)
        self.stack.append(self.rng.randrange(n))

    def w_seed(self, line: int) -> None:
        self.rng.seed(self._int("seed", line))

    def w_dup(self, line: int) -> None:
        self._need(1, "dup", line)
        self.stack.append(self.stack[-1])

    def w_drop(self, line: int) -> None:
        self._pop("drop", line)

    def w_swap(self, line: int) -> None:
        self._need(2, "swap", line)
        self.stack[-2], self.stack[-1] = self.stack[-1], self.stack[-2]

    def w_over(self, line: int) -> None:
        self._need(2, "over", line)
        self.stack.append(self.stack[-2])

    def w_rot(self, line: int) -> None:
        self._need(3, "rot", line)
        a, b, c = self.stack[-3:]
        self.stack[-3:] = [b, c, a]

    def w_nip(self, line: int) -> None:
        self._need(2, "nip", line)
        del self.stack[-2]

    def w_tuck(self, line: int) -> None:
        self._need(2, "tuck", line)
        a, b = self.stack[-2:]
        self.stack[-2:] = [b, a, b]

    def w_2dup(self, line: int) -> None:
        self._need(2, "2dup", line)
        self.stack.extend(self.stack[-2:])

    def w_eq(self, line: int) -> None:
        b, a = self._pop("=", line), self._pop("=", line)
        self.stack.append(1 if a == b else 0)

    def _compare(self, op, name: str, line: int) -> None:
        b, a = self._num(name, line), self._num(name, line)
        self.stack.append(1 if op(a, b) else 0)

    def w_less(self, line: int) -> None:
        self._compare(lambda a, b: a < b, "<", line)

    def w_greater(self, line: int) -> None:
        self._compare(lambda a, b: a > b, ">", line)

    def w_less_eq(self, line: int) -> None:
        self._compare(lambda a, b: a <= b, "<=", line)

    def w_greater_eq(self, line: int) -> None:
        self._compare(lambda a, b: a >= b, ">=", line)

    def w_not_equal(self, line: int) -> None:
        b, a = self._pop("<>", line), self._pop("<>", line)
        self.stack.append(1 if a != b else 0)

    def w_and(self, line: int) -> None:
        b, a = self._num("and", line), self._num("and", line)
        self.stack.append(1 if a != 0 and b != 0 else 0)

    def w_or(self, line: int) -> None:
        b, a = self._num("or", line), self._num("or", line)
        self.stack.append(1 if a != 0 or b != 0 else 0)

    def w_not(self, line: int) -> None:
        self.stack.append(0 if self._num("not", line) != 0 else 1)

    def w_i(self, line: int) -> None:
        if not self.loops:
            raise TortoiseError("'i' used outside of repeat", line)
        self.stack.append(self.loops[-1])

    def w_to_r(self, line: int) -> None:
        self.rstack.append(self._pop(">r", line))

    def w_from_r(self, line: int) -> None:
        if not self.rstack:
            raise TortoiseError("return stack is empty (unbalanced >r/r>)", line)
        self.stack.append(self.rstack.pop())

    def w_rfetch(self, line: int) -> None:
        if not self.rstack:
            raise TortoiseError("return stack is empty (r@)", line)
        self.stack.append(self.rstack[-1])

    def w_hsl(self, line: int) -> None:
        l = self._num("hsl", line)
        s = self._num("hsl", line)
        h = self._num("hsl", line)
        h = h % 360
        s = max(0.0, min(100.0, s))
        l = max(0.0, min(100.0, l))
        self.stack.append(f"hsl({h:g} {s:g}% {l:g}%)")

    def w_rgb(self, line: int) -> None:
        b = int(max(0, min(255, self._num("rgb", line))))
        g = int(max(0, min(255, self._num("rgb", line))))
        r = int(max(0, min(255, self._num("rgb", line))))
        self.stack.append(f"rgb({r},{g},{b})")

    # -- turtle words ----------------------------------------------------

    def w_forward(self, line: int) -> None:
        distance = self._num("fd", line)
        radians = math.radians(self.heading)
        self._move(
            self.x + distance * math.cos(radians),
            self.y + distance * math.sin(radians),
        )

    def w_back(self, line: int) -> None:
        distance = self._num("bk", line)
        radians = math.radians(self.heading)
        self._move(
            self.x - distance * math.cos(radians),
            self.y - distance * math.sin(radians),
        )

    def w_right(self, line: int) -> None:
        self.heading -= self._num("rt", line)

    def w_left(self, line: int) -> None:
        self.heading += self._num("lt", line)

    def w_seth(self, line: int) -> None:
        self.heading = self._num("seth", line)

    def w_arc(self, line: int) -> None:
        turn = self._num("arc", line)
        radius = self._num("arc", line)
        if radius == 0 or turn == 0:
            return
        if radius < 0:
            raise TortoiseError("arc radius must be positive (use a negative turn to curve right)", line)
        sign = 1.0 if turn > 0 else -1.0
        h = math.radians(self.heading)
        center_angle = h + sign * math.pi / 2
        cx = self.x + radius * math.cos(center_angle)
        cy = self.y + radius * math.sin(center_angle)
        steps = max(2, int(abs(turn) / 2) + 1)
        start = center_angle + math.pi
        heading_before = self.heading
        for k in range(1, steps + 1):
            a = start + math.radians(turn) * k / steps
            self._move(cx + radius * math.cos(a), cy + radius * math.sin(a))
        self.heading = heading_before + turn

    def w_dot(self, line: int) -> None:
        radius = self._num("dot", line)
        if radius < 0:
            raise TortoiseError("dot radius must be >= 0", line)
        if radius > 0:
            self.drawing.items.append(Dot(self.x, self.y, radius, self.color))

    def w_penup(self, line: int) -> None:
        if self.pen:
            self._end_stroke()
        self.pen = False

    def w_pendown(self, line: int) -> None:
        self.pen = True

    def w_home(self, line: int) -> None:
        self._end_stroke()
        self.x = self.y = 0.0
        self.heading = 0.0

    def w_setxy(self, line: int) -> None:
        y = self._num("setxy", line)
        x = self._num("setxy", line)
        self._move(x, y)

    def w_goto(self, line: int) -> None:
        self.w_setxy(line)

    def w_x(self, line: int) -> None:
        self.stack.append(self.x)

    def w_y(self, line: int) -> None:
        self.stack.append(self.y)

    def w_heading(self, line: int) -> None:
        self.stack.append(self.heading)

    def w_color(self, line: int) -> None:
        value = self._pop("color", line)
        if not isinstance(value, str):
            raise TortoiseError("color expects a quoted CSS colour", line)
        self._recolor(value)

    def _recolor(self, value: str) -> None:
        if value != self.color:
            if self.current is not None and len(self.current.points) > 1:
                self._end_stroke()
            self.color = value

    def w_width(self, line: int) -> None:
        value = self._num("width", line)
        if value <= 0:
            raise TortoiseError("width must be > 0", line)
        if value != self.width:
            if self.current is not None and len(self.current.points) > 1:
                self._end_stroke()
            self.width = value

    def w_fill(self, line: int) -> None:
        if self.current is None or len(self.current.points) < 3:
            raise TortoiseError("fill needs a path with at least 3 points", line)
        self.current.fill = True
        self._end_stroke()

    def w_background(self, line: int) -> None:
        value = self._pop("background", line)
        if not isinstance(value, str):
            raise TortoiseError("background expects a quoted CSS colour", line)
        self.drawing.background = value


# --------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------


def compile_source(source: str) -> list[Any]:
    return Parser(tokenize(source)).parse_program()


def render(source: str, seed: int | None = None) -> Drawing:
    return Interpreter(seed=seed).run(compile_source(source))
