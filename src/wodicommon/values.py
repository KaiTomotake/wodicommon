"""変数・式・条件。

変数は ``Value``、変数どうしの計算は ``Expr``、比較は ``Condition`` になる。
``Value`` を文章に埋め込むと ``\\cself[10]`` などの特殊文字に変わる。
"""
import dataclasses
import typing

from .errors import EventError

FIRST_REFERENCE = 1_000_000
"""数値引数では、この値以上が変数の指定(変数呼び出し値)として扱われる。"""

_OPS = {"+": 0, "-": 1, "*": 2, "/": 3, "%": 4, "&": 5, "random": 6, "|": 7,
        "^": 8, "<<": 9, "angle": 15}
NUMBER_COMPARE = {">": 0, ">=": 1, "==": 2, "<=": 3, "<": 4, "!=": 5, "bits": 6}
TEXT_COMPARE = {"==": 0, "!=": 1, "contains": 2, "startswith": 3, "not contains": 4}


type Number = int | Value
type Text = str | Value
type Operand = int | Value | Pointer | Expr


class _Arithmetic:
    """``Value`` と ``Expr`` に共通の四則演算。"""

    def __add__(self, other: Number) -> "Expr": return Expr(self, "+", other)
    def __radd__(self, other: Number) -> "Expr": return Expr(other, "+", self)
    def __sub__(self, other: Number) -> "Expr": return Expr(self, "-", other)
    def __rsub__(self, other: Number) -> "Expr": return Expr(other, "-", self)
    def __mul__(self, other: Number) -> "Expr": return Expr(self, "*", other)
    def __rmul__(self, other: Number) -> "Expr": return Expr(other, "*", self)
    def __truediv__(self, other: Number) -> "Expr": return Expr(self, "/", other)
    def __rtruediv__(self, other: Number) -> "Expr": return Expr(other, "/", self)
    def __mod__(self, other: Number) -> "Expr": return Expr(self, "%", other)
    def __rmod__(self, other: Number) -> "Expr": return Expr(other, "%", self)
    def __and__(self, other: Number) -> "Expr": return Expr(self, "&", other)
    def __rand__(self, other: Number) -> "Expr": return Expr(other, "&", self)
    def __or__(self, other: Number) -> "Expr": return Expr(self, "|", other)
    def __ror__(self, other: Number) -> "Expr": return Expr(other, "|", self)
    def __xor__(self, other: Number) -> "Expr": return Expr(self, "^", other)
    def __rxor__(self, other: Number) -> "Expr": return Expr(other, "^", self)
    def __lshift__(self, other: Number) -> "Expr": return Expr(self, "<<", other)
    def __rlshift__(self, other: Number) -> "Expr": return Expr(other, "<<", self)
    def __neg__(self) -> "Expr": return Expr(0, "-", self)


class Value(_Arithmetic):
    """変数1個。``cself()`` や ``var()`` などの関数で作る。

    code:    変数呼び出し値
    is_text: 文字列なら True、数値なら False、決まっていなければ None
    markup:  文章に埋め込むときの特殊文字
    """
    __slots__ = ("code", "is_text", "markup")

    def __init__(self, code: int, is_text: bool | None = None,
                 markup: str | None = None) -> None:
        self.code = code
        self.is_text = is_text
        self.markup = markup

    def __repr__(self) -> str:
        return f"<Value {self.markup or self.code}>"

    def __str__(self) -> str:
        if self.markup is None:
            raise EventError(f"変数 {self.code} は文章に埋め込めません。別の変数に代入してから使ってください")
        return self.markup

    def __format__(self, spec: str) -> str:
        return format(str(self), spec)

    def __hash__(self) -> int:
        return hash(self.code)

    def __eq__(self, other: object) -> "Condition":
        return Condition(self, "==", other)

    def __ne__(self, other: object) -> "Condition":
        return Condition(self, "!=", other)

    def __gt__(self, other: Number) -> "Condition": return Condition(self, ">", other)
    def __ge__(self, other: Number) -> "Condition": return Condition(self, ">=", other)
    def __lt__(self, other: Number) -> "Condition": return Condition(self, "<", other)
    def __le__(self, other: Number) -> "Condition": return Condition(self, "<=", other)

    def has_bits(self, bits: Number) -> "Condition":
        """指定したビットを満たす。"""
        return Condition(self, "bits", bits)

    def contains(self, text: Text) -> "Condition":
        """文字列に text を含む。"""
        return Condition(self, "contains", text)

    def not_contains(self, text: Text) -> "Condition":
        """文字列に text を含まない。"""
        return Condition(self, "not contains", text)

    def startswith(self, text: Text) -> "Condition":
        """文字列の先頭が text と一致する。"""
        return Condition(self, "startswith", text)


class Pointer(_Arithmetic):
    """「変数の値が指す変数」。``pointer(v)`` で作り、``set`` で使う。"""
    __slots__ = ("value",)

    def __init__(self, value: Value) -> None:
        if not isinstance(value, Value):
            raise EventError("pointer には変数を渡してください")
        self.value = value

    def __repr__(self) -> str:
        return f"pointer({self.value!r})"


class Expr(_Arithmetic):
    """計算式。``set`` に渡す。"""
    __slots__ = ("left", "op", "right")

    def __init__(self, left: Operand, op: str, right: Operand) -> None:
        for side in (left, right):
            if not isinstance(side, (int, _Arithmetic)) or isinstance(side, bool):
                raise EventError(f"計算には整数か変数を使ってください: {side!r}")
        self.left = left
        self.op = op
        self.right = right

    @property
    def op_code(self) -> int:
        """ファイルに書く演算の番号。"""
        return _OPS[self.op]

    def __repr__(self) -> str:
        return f"({self.left!r} {self.op} {self.right!r})"

    def _compare(self, other: object) -> typing.NoReturn:
        raise EventError("計算式は直接比較できません。変数に代入してから比較してください")

    __eq__ = __ne__ = __lt__ = __le__ = __gt__ = __ge__ = _compare
    __hash__ = object.__hash__


@dataclasses.dataclass(frozen=True, eq=False)
class Condition:
    """比較。``if_`` や ``run_when`` に渡す。"""
    left: Value
    compare: str
    right: object

    def __post_init__(self) -> None:
        if not isinstance(self.left, Value):
            raise EventError("条件の左辺は変数にしてください")
        right = self.right
        if isinstance(right, bool) or not isinstance(right, (int, str, Value)):
            raise EventError(f"条件の右辺には整数・文字列・変数を使ってください: {right!r}")
        if self.is_text:
            if self.compare not in TEXT_COMPARE:
                raise EventError(f"文字列は {self.compare} で比較できません")
            if self.left.is_text is False or isinstance(right, int) or (
                    isinstance(right, Value) and right.is_text is False):
                raise EventError("文字列と数値は比較できません")
        elif self.compare not in NUMBER_COMPARE:
            raise EventError(f"数値は {self.compare} で比較できません")

    @property
    def is_text(self) -> bool:
        """文字列の比較なら True、数値の比較なら False。"""
        return (self.left.is_text is True or isinstance(self.right, str)
                or isinstance(self.right, Value) and self.right.is_text is True)

    def __bool__(self) -> typing.NoReturn:
        raise EventError(
            "条件はPythonのif・and・or・notでは使えません。ev.if_(条件) に渡し、"
            "複数の条件は入れ子か elif_ で書いてください")




def number(value: Number, what: str = "値") -> int:
    """数値引数に書く整数へ変換する。"""
    if isinstance(value, Value):
        return value.code
    if isinstance(value, bool) or not isinstance(value, int):
        raise EventError(f"{what}には整数か変数を指定してください: {value!r}")
    if value >= FIRST_REFERENCE:
        raise EventError(
            f"{what} {value} は変数の指定と解釈されるため、定数として使えません(定数は999999まで)。"
            "変数を指定する場合は reference() か cself() などを使ってください")
    if value < -2**31:
        raise EventError(f"{what} {value} は小さすぎます")
    return int(value)


def _index(value: int, limit: int, what: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= limit:
        raise EventError(f"{what}は0~{limit}の整数で指定してください: {value!r}")
    return value


def cself(index: int) -> Value:
    """このコモンイベントのセルフ変数。5~9は文字列、それ以外は数値。"""
    _index(index, 99, "コモンセルフ変数の番号")
    return Value(1_600_000 + index, 5 <= index <= 9, f"\\cself[{index}]")


def common_self(event_id: int, index: int) -> Value:
    """別のコモンイベントのセルフ変数。"""
    _index(event_id, 9999, "コモンイベントの番号")
    _index(index, 99, "コモンセルフ変数の番号")
    return Value(15_000_000 + 100 * event_id + index, 5 <= index <= 9)


def var(index: int, bank: int = 0) -> Value:
    """通常変数。bank に1~9を指定すると予備変数。"""
    _index(index, 99_999, "変数の番号")
    _index(bank, 9, "予備変数の番号")
    return Value(2_000_000 + 100_000 * bank + index, False, f"\\v{bank or ''}[{index}]")


def text_var(index: int) -> Value:
    """文字列変数。"""
    return Value(3_000_000 + _index(index, 999_999, "文字列変数の番号"), True, f"\\s[{index}]")


def system_var(index: int) -> Value:
    """システム変数。"""
    return Value(9_000_000 + _index(index, 99_999, "システム変数の番号"), False, f"\\sys[{index}]")


def system_text(index: int) -> Value:
    """システム文字列。"""
    return Value(9_900_000 + _index(index, 99_999, "システム文字列の番号"), True, f"\\sysS[{index}]")


def map_self(index: int, event_id: int | None = None) -> Value:
    """マップイベントのセルフ変数。event_id を省くと、呼び出し元のマップイベント。"""
    _index(index, 9, "セルフ変数の番号")
    if event_id is None:
        return Value(1_100_000 + index, False, f"\\self[{index}]")
    return Value(1_000_000 + 10 * _index(event_id, 9999, "マップイベントの番号") + index, False)


def _db(base: int, name: str, type_: int, data: int, field: int, is_text: bool) -> Value:
    _index(type_, 99, "DBのタイプ番号")
    _index(data, 9999, "DBのデータ番号")
    _index(field, 99, "DBの項目番号")
    return Value(base + 1_000_000 * type_ + 100 * data + field, is_text,
                 f"\\{name}[{type_}:{data}:{field}]")


def udb(type_: int, data: int, field: int, *, text: bool = False) -> Value:
    """ユーザーDBの値。文字列の項目なら text=True。"""
    return _db(1_000_000_000, "udb", type_, data, field, text)


def cdb(type_: int, data: int, field: int, *, text: bool = False) -> Value:
    """可変DBの値。文字列の項目なら text=True。"""
    return _db(1_100_000_000, "cdb", type_, data, field, text)


def sdb(type_: int, data: int, field: int, *, text: bool = False) -> Value:
    """システムDBの値。文字列の項目なら text=True。"""
    return _db(1_300_000_000, "sdb", type_, data, field, text)


def reference(code: int, *, text: bool | None = None) -> Value:
    """変数呼び出し値を直接指定する。例: ``reference(9180000)`` は主人公のX座標。"""
    if not FIRST_REFERENCE <= code < 2**31:
        raise EventError(f"変数呼び出し値は{FIRST_REFERENCE}以上で指定してください: {code}")
    return Value(code, text)


def pointer(value: Value) -> Pointer:
    """変数の値が指す変数。``set`` の代入先と右辺で使う。"""
    return Pointer(value)


def random(low: Number, high: Number) -> "Expr":
    """low以上high以下の乱数。"""
    return Expr(low, "random", high)
