"""イベントコマンドを1行ずつ書き足すためのメソッド群。"""
import collections.abc
import contextlib
import functools
import inspect
import typing

from .command import Command
from .enums import (Anchor, Blend, CharacterInfo, Db, EffectTarget, PictureInfo,
                    SystemInfo, TileInfo)
from .errors import EventError
from .route import Route
from .values import (FIRST_REFERENCE, NUMBER_COMPARE, TEXT_COMPARE, Condition, Expr,
                     Number, Operand, Pointer, Text, Value, number)

if typing.TYPE_CHECKING:
    from .event import CommonEvent

SAME = -1_000_000
"""ピクチャの移動で「同値」(今の値を変えない)を表す値。"""

THIS_EVENT = -1
HERO = -2

_ASSIGN = {"=": 0, "+=": 1, "-=": 2, "*=": 3, "/=": 4, "%=": 5, "at_least": 6,
           "at_most": 7, "abs": 8, "angle": 9, "sin": 10, "cos": 11, "sqrt": 12}
_MAX_CONDITIONS = 4

type DbKey = int | str | Value


def _is_text(value: object) -> bool:
    return isinstance(value, str) or isinstance(value, Value) and value.is_text is True


class _Block[T]:
    """``with`` で使われたかどうかを記録するコンテキストマネージャ。"""

    def __init__(self, manager: contextlib.AbstractContextManager[T],
                 unopened: list["_Block"], place: str) -> None:
        self._manager = manager
        self._unopened = unopened
        self.place = place
        unopened.append(self)

    def __enter__(self) -> T:
        self._unopened[:] = [block for block in self._unopened if block is not self]
        return self._manager.__enter__()

    def __exit__(self, *error: typing.Any) -> bool | None:
        return self._manager.__exit__(*error)


def _needs_with[S: (Script, Choice), **P, T](
        method: collections.abc.Callable[typing.Concatenate[S, P],
                                         contextlib.AbstractContextManager[T]],
) -> collections.abc.Callable[typing.Concatenate[S, P], contextlib.AbstractContextManager[T]]:
    """``with`` を付け忘れた呼び出しを、保存時に見つけられるようにする。"""
    @functools.wraps(method)
    def wrapper(self: S, *args: P.args, **kwargs: P.kwargs) -> contextlib.AbstractContextManager[T]:
        frame = inspect.currentframe()
        caller = frame.f_back if frame else None
        place = f"{caller.f_code.co_filename}:{caller.f_lineno} の " if caller else ""
        script = self._script if isinstance(self, Choice) else self
        return _Block(method(self, *args, **kwargs), script._unopened, place + method.__name__)
    return wrapper


class Script:
    """コマンド列。``CommonEvent`` がこれを継承する。

    ``commands`` には末尾の空行を含めない。空行は保存時に付く。
    """

    def __init__(self) -> None:
        self.commands: list[Command] = []
        self._indent = 0
        self._if: tuple[Command, Command, list[Condition]] | None = None
        self._unopened: list[_Block] = []
        self._choices: list[Choice] = []

    def raw(self, code: int, args: collections.abc.Sequence[int | Value] = (),
            texts: collections.abc.Sequence[str] = ()) -> Command:
        """コマンドを番号で直接書く。専用メソッドのないコマンドに使う。

        引数の範囲や意味は確認しない。
        """
        command = Command(int(code), [a.code if isinstance(a, Value) else int(a) for a in args],
                          [str(t) for t in texts], self._indent)
        self.commands.append(command)
        return command

    def _written(self) -> collections.abc.Iterator[Command]:
        """書いたコマンドすべて。書きかけの ``choice`` の中も含む。"""
        yield from self.commands
        for choice in self._choices:
            yield from choice._outer
            for body in choice._bodies.values():
                yield from body

    @contextlib.contextmanager
    def _body(self) -> collections.abc.Generator[None]:
        self._indent += 1
        try:
            yield
            self.raw(0)
        finally:
            self._indent -= 1

    def message(self, text: str) -> None:
        """文章の表示。変数は f"{値}" で埋め込める。"""
        self.raw(101, texts=[text])

    def comment(self, text: str) -> None:
        """コメント。"""
        self.raw(103, texts=[text])

    def debug(self, text: str) -> None:
        """デバッグ文の表示。"""
        self.raw(106, texts=[text])

    def clear_debug(self) -> None:
        """デバッグ文の全消去。"""
        self.raw(107)

    @_needs_with
    @contextlib.contextmanager
    def if_(self, condition: Condition) -> collections.abc.Generator[None]:
        """条件分岐。``with ev.if_(hp <= 0):`` のように書く。"""
        self._check_condition(condition)
        head = self.raw(112 if condition.is_text else 111)
        yield from self._branch(head, [condition])

    @_needs_with
    @contextlib.contextmanager
    def elif_(self, condition: Condition) -> collections.abc.Generator[None]:
        """直前の ``if_`` に条件を足す。条件は1つの分岐に4個まで。"""
        self._check_condition(condition)
        head, conditions = self._reopen("elif_")
        if len(conditions) == _MAX_CONDITIONS:
            raise EventError("1つの分岐に書ける条件は4個までです。else_ の中で if_ を使ってください")
        if condition.is_text != conditions[0].is_text:
            raise EventError(
                "数値の条件と文字列の条件は1つの分岐に混ぜられません。else_ の中で if_ を使ってください")
        self.commands.pop()
        yield from self._branch(head, [*conditions, condition])

    @_needs_with
    @contextlib.contextmanager
    def else_(self) -> collections.abc.Generator[None]:
        """直前の ``if_`` / ``elif_`` のどれにも当てはまらない場合。"""
        head, _ = self._reopen("else_")
        self.commands.pop()
        head.args[0] |= 0x10
        self._if = None
        self.raw(420, [0])
        with self._body():
            yield
        self.raw(499)
        self._if = None

    @staticmethod
    def _check_condition(condition: Condition) -> None:
        if not isinstance(condition, Condition):
            raise EventError(f"条件は「変数 >= 10」のような比較で書いてください: {condition!r}")

    def _branch(self, head: Command,
                conditions: list[Condition]) -> collections.abc.Generator[None]:
        head.args, head.texts = _condition_args(conditions)
        self._if = None
        self.raw(401, [len(conditions)])
        with self._body():
            yield
        self._if = (head, self.raw(499), conditions)

    def _reopen(self, name: str) -> tuple[Command, list[Condition]]:
        if (self._if is None or not self.commands or self.commands[-1] is not self._if[1]
                or self._if[0].indent != self._indent):
            raise EventError(f"{name} は if_ か elif_ の直後に書いてください")
        return self._if[0], self._if[2]

    @_needs_with
    @contextlib.contextmanager
    def choice(self, options: collections.abc.Sequence[str],
               cancel: int | str | None = None) -> collections.abc.Generator["Choice"]:
        """文章の選択肢。

        cancel: None=キャンセル不可、番号(0から)=その選択肢を選んだ扱い、
        "branch"=``c.cancelled()`` に書いた処理へ進む。

            with ev.choice(["はい", "いいえ"], cancel=1) as c:
                with c.option(0):
                    ev.message("「はい」が選ばれました。")
        """
        options = [str(o) for o in options]
        if not 1 <= len(options) <= 10:
            raise EventError("選択肢は1~10個にしてください")
        if cancel is None:
            mode = 1
        elif cancel == "branch":
            mode = 0
        elif isinstance(cancel, int) and 0 <= cancel < len(options):
            mode = cancel + 2
        else:
            raise EventError(f"cancel の指定が正しくありません: {cancel!r}")
        self.raw(102, [len(options) | mode << 4], options)
        start = len(self.commands)
        choice = Choice(self, len(options), mode == 0)
        self._choices.append(choice)
        try:
            yield choice
        finally:
            self._choices.remove(choice)
        if len(self.commands) != start:
            raise EventError("choice の中のコマンドは option か cancelled の中に書いてください")
        for i in range(len(options)):
            self.raw(401, [i + 2])
            self._append_body(choice._bodies.get(i))
        if mode == 0:
            self.raw(421, [0])
            self._append_body(choice._bodies.get(-1))
        self.raw(499)

    def _append_body(self, body: list[Command] | None) -> None:
        if body is None:
            with self._body():
                pass
        else:
            self.commands += body

    @_needs_with
    @contextlib.contextmanager
    def loop(self, times: Number | None = None) -> collections.abc.Generator[None]:
        """ループ。times を省くと ``break_`` するまで続く。"""
        if times is None:
            self.raw(170)
        else:
            self.raw(179, [number(times, "回数")])
        with self._body():
            yield
        self.raw(498)

    def break_(self) -> None:
        """ループを抜ける。"""
        self.raw(171)

    def continue_(self) -> None:
        """ループの開始へ戻る。"""
        self.raw(176)

    def label(self, name: str) -> None:
        """ラベル。"""
        self.raw(212, texts=[name])

    def goto(self, name: str) -> None:
        """ラベルに飛ぶ。"""
        self.raw(213, texts=[name])

    def exit(self) -> None:
        """このイベントの処理をここで終える(イベント処理中断)。"""
        self.raw(172)

    def wait(self, frames: Number = 1) -> None:
        """ウェイト。"""
        self.raw(180, [number(frames, "フレーム数")])

    def go_to_title(self) -> None:
        """タイトル画面に戻る。"""
        self.raw(174)

    def end_game(self) -> None:
        """ゲームを終了する。"""
        self.raw(175)

    def set(self, target: Value | Pointer, value: Operand | str, *,
            how: str = "=", clamp: bool = False, real: bool = False) -> None:
        """変数に代入する。

        value: 整数、変数、``a + b * 2`` のような計算式。
               target が文字列変数なら文字列も書ける。
        how:   "=" "+=" "-=" "*=" "/=" "%="、
               "at_least"(value未満なら引き上げ)、"at_most"(valueを超えたら引き下げ)、
               "abs"、"sin" "cos"(角度は0.1度単位、結果は1000倍)、"sqrt"(結果は1000倍)
        clamp: 結果を±999999に収める。
        real:  実数で計算する。

        3項以上の式は、target を途中結果の置き場に使う複数のコマンドになる。
        """
        if isinstance(target, Value) and target.is_text:
            if how not in ("=", "+="):
                raise EventError(f"文字列変数に {how} は使えません")
            if not _is_text(value):
                raise EventError("文字列変数には文字列を代入してください。数値は f\"{変数}\" で文字列にできます")
            self._text_op(target, 0 if how == "=" else 1, value)
            return
        if how not in _ASSIGN:
            raise EventError(f"how の指定が正しくありません: {how!r}")
        if isinstance(value, str):
            raise EventError(f"数値の変数に文字列は代入できません: {value!r}")
        flags = _ASSIGN[how] << 8 | clamp | real << 1
        if isinstance(value, Expr) and (isinstance(value.left, Expr) or isinstance(value.right, Expr)):
            value = self._reduce(target, value, how, clamp, real)
        self._calculate(target, value, flags)

    def _reduce(self, target: Value | Pointer, expr: Expr, how: str,
                clamp: bool, real: bool) -> Expr:
        """入れ子の式を、内側を target に計算してから使う形に直す。"""
        left, right = expr.left, expr.right
        if isinstance(left, Expr) and isinstance(right, Expr):
            raise EventError(f"式を分けてください。両側が計算式の式は1回で代入できません: {expr!r}")
        inner, other = (left, right) if isinstance(left, Expr) else (right, left)
        if how != "=" or real or isinstance(target, Pointer):
            raise EventError(f"式を分けてください。この代入方法では2項までの式しか使えません: {expr!r}")
        if isinstance(other, Pointer) or isinstance(other, Value) and other.code == target.code:
            raise EventError(
                f"式を分けてください。代入先が途中結果で上書きされるため計算できません: {expr!r}")
        self.set(target, inner, clamp=clamp)
        return Expr(target, expr.op, right) if inner is left else Expr(left, expr.op, target)

    def _calculate(self, target: Value | Pointer, value: Operand, flags: int,
                   extra: collections.abc.Sequence[int] = ()) -> None:
        if isinstance(value, Expr):
            left, right = value.left, value.right
            flags |= value.op_code << 12
        else:
            left, right = value, 0
        if isinstance(target, Pointer):
            flags |= 0x10
            target = target.value
        if not isinstance(target, Value):
            raise EventError(f"代入先には変数を指定してください: {target!r}")
        if target.is_text:
            raise EventError("文字列変数に計算結果は代入できません")
        args = [target.code]
        for side, literal, indirect in ((left, 0x4, 0x20), (right, 0x8, 0x40)):
            if isinstance(side, Pointer):
                flags |= indirect
                side = side.value
            elif type(side) is int and FIRST_REFERENCE <= side < 2**31:
                flags |= literal
                args.append(side)
                continue
            args.append(number(side))
        self.raw(121, [*args, flags, *extra])

    def add(self, target: Value | Pointer, value: Operand) -> None:
        """target += value"""
        self.set(target, value, how="+=")

    def sub(self, target: Value | Pointer, value: Operand) -> None:
        """target -= value"""
        self.set(target, value, how="-=")

    def mul(self, target: Value | Pointer, value: Operand) -> None:
        """target *= value"""
        self.set(target, value, how="*=")

    def div(self, target: Value | Pointer, value: Operand) -> None:
        """target /= value"""
        self.set(target, value, how="/=")

    def mod(self, target: Value | Pointer, value: Operand) -> None:
        """target %= value"""
        self.set(target, value, how="%=")

    def fill(self, first: Value, count: int, value: Operand, *, how: str = "=") -> None:
        """first から count 個の連続した変数へまとめて代入する。

        first がコモンセルフ変数なら、この後の ``var`` は、その count 個の番号を避けて割り当てる。
        先に割り当てた変数は避けないので、続きの番号に別の変数があると上書きする。
        """
        if count < 1:
            raise EventError("count は1以上にしてください")
        if how not in _ASSIGN:
            raise EventError(f"how の指定が正しくありません: {how!r}")
        if isinstance(value, Expr) and (isinstance(value.left, Expr) or isinstance(value.right, Expr)):
            raise EventError("fill には2項までの式を使ってください")
        self._calculate(first, value, _ASSIGN[how] << 8 | 0x10000, [count - 1])

    def angle(self, target: Value | Pointer, x: Number, y: Number) -> None:
        """傾き(x, y)の角度(0.1度単位)を求める。"""
        self.set(target, Expr(x, "angle", y), how="angle")

    def _text_op(self, target: Value, op: int, value: Text) -> None:
        if not isinstance(target, Value) or target.is_text is False:
            raise EventError(f"文字列変数を指定してください: {target!r}")
        if isinstance(value, Value):
            if value.is_text is False:
                self.raw(122, [target, op << 8], [str(value)])
            else:
                self.raw(122, [target, op << 8 | 1, value])
        elif isinstance(value, str):
            self.raw(122, [target, op << 8], [value])
        else:
            raise EventError(f"文字列を指定してください: {value!r}")

    def append_text(self, target: Value, value: Text) -> None:
        """文字列の後ろにつなげる。"""
        self._text_op(target, 1, value)

    def copy_line(self, target: Value, source: Value) -> None:
        """source の先頭の1行を target に入れる。source は変わらない。"""
        self._text_op(target, 2, source)

    def cut_line(self, target: Value, source: Value) -> None:
        """source の先頭の1行を target に移す。"""
        self._text_op(target, 3, source)

    def cut_char(self, target: Value, source: Value) -> None:
        """source の先頭の1文字を target に移す。"""
        self._text_op(target, 4, source)

    def read_file(self, target: Value, path: Text) -> None:
        """ファイルの内容を target に読み込む。"""
        self._text_op(target, 5, path)

    def write_file(self, source: Value, path: Text) -> None:
        """source の内容をファイルに書き出す。"""
        self._text_op(source, 6, path)

    def list_files(self, target: Value, folder: Text) -> None:
        """フォルダのファイル一覧を target に入れる。"""
        self._text_op(target, 7, folder)

    def remove_text(self, target: Value, text: Text) -> None:
        """target から text をすべて消す。"""
        self._text_op(target, 8, text)

    def replace_text(self, target: Value, old: str, new: str) -> None:
        """target の中の old を new に置き換える。"""
        if not isinstance(target, Value) or target.is_text is False:
            raise EventError(f"文字列変数を指定してください: {target!r}")
        self.raw(122, [target, 0x900], [old, new])

    def keep_until(self, target: Value, text: Text) -> None:
        """target を、text の手前までに切り詰める。"""
        self._text_op(target, 10, text)

    def keep_after(self, target: Value, text: Text) -> None:
        """target を、text より後ろだけにする。"""
        self._text_op(target, 11, text)

    @staticmethod
    def _db_place(type_: DbKey, data: DbKey, field: DbKey) -> tuple[list[int], int, list[str]]:
        args, flags, names = [], 0, []
        for key, flag, what in ((type_, 0x10000, "タイプ"), (data, 0x20000, "データ"),
                                (field, 0x40000, "項目")):
            if isinstance(key, Value) and key.is_text or isinstance(key, str) and "\\cself[" in key:
                raise EventError(
                    f"DBの{what}名に変数は使えません(ゲームが変数の中身に置き換えないため): {key!r}")
            if isinstance(key, str):
                args.append(0)
                names.append(key)
                flags |= flag
            else:
                args.append(number(key, f"DBの{what}"))
                names.append("")
        return args, flags, names

    def db_read(self, target: Value, db: Db, type_: DbKey, data: DbKey, field: DbKey) -> None:
        """DBの値を target に読み込む。タイプ・データ・項目は番号でも名前でもよい。"""
        if not isinstance(target, Value):
            raise EventError(f"読込先には変数を指定してください: {target!r}")
        args, flags, names = self._db_place(type_, data, field)
        self.raw(250, [*args, 0x1000 | Db(db) << 8 | flags, target], ["", *names])

    def db_write(self, db: Db, type_: DbKey, data: DbKey, field: DbKey,
                 value: Number | Text, *, how: str = "=") -> None:
        """DBに書き込む。書き込めるのは可変DB(Db.VARIABLE)とXY配列(Db.XY)。"""
        if db not in (Db.VARIABLE, Db.XY):
            raise EventError("書き込めるのは可変DB(Db.VARIABLE)とXY配列(Db.XY)だけです")
        if how not in _ASSIGN or _ASSIGN[how] > 7:
            raise EventError(f"how の指定が正しくありません: {how!r}")
        args, flags, names = self._db_place(type_, data, field)
        flags |= Db(db) << 8 | _ASSIGN[how] << 4
        if isinstance(value, str):
            self.raw(250, [*args, flags | 2], [value, *names])
        else:
            self.raw(250, [*args, flags, number(value)], ["", *names])

    def db_data_count(self, target: Value, db: Db, type_: DbKey) -> None:
        """タイプのデータ数を調べる。"""
        self.db_read(target, db, type_, -1, 0)

    def db_field_count(self, target: Value, db: Db, type_: DbKey) -> None:
        """タイプの項目数を調べる。"""
        self.db_read(target, db, type_, 0, -1)

    def db_type_name(self, target: Value, db: Db, type_: DbKey) -> None:
        """タイプ名を調べる。"""
        self.db_read(target, db, type_, -3, -3)

    def db_data_name(self, target: Value, db: Db, type_: DbKey, data: DbKey) -> None:
        """データ名を調べる。"""
        self.db_read(target, db, type_, data, -3)

    def db_field_name(self, target: Value, db: Db, type_: DbKey, field: DbKey) -> None:
        """項目名を調べる。"""
        self.db_read(target, db, type_, -3, field)

    def call(self, target: "CommonEvent | str", *args: Number | Text,
             into: Value | None = None) -> None:
        """コモンイベントを名前で呼び出す。

        数値の引数と文字列の引数は、それぞれ書いた順に渡される。
        into を指定すると、返り値をその変数で受け取る。

        target が CommonEvent なら、省いた引数に初期値(文字列は空)を補い、個数も確認する。
        名前の文字列なら補わないので、すべての引数を渡すこと。省いた引数には前回の値が残る。
        """
        numbers, texts = _split_args(args)
        name = target if isinstance(target, str) else target.name
        if not isinstance(target, str):
            for got, limit, kind in ((len(numbers), target.num_args, "数値"),
                                     (len(texts), target.str_args, "文字列")):
                if got > limit:
                    raise EventError(
                        f"「{name}」の{kind}引数は{limit}個ですが、{got}個渡されています")
            numbers += target.arg_defaults[len(numbers):target.num_args]
            texts += [""] * (target.str_args - len(texts))
            if into is not None and target.return_cself < 0:
                raise EventError(f"「{name}」は値を返しません。returns で返り値を設定してください")
        values, strings = _call_args(numbers, texts, into)
        self.raw(300, [0, *values], [name, *strings])

    def call_id(self, target: Number, *args: Number | Text, into: Value | None = None) -> None:
        """コモンイベントを番号で呼び出す。引数は省かずにすべて渡すこと。

        target が変数なら、その値が指すイベントを呼ぶ。コモンイベントn番の値は500000+n。
        """
        numbers, texts = _split_args(args)
        values, strings = _call_args(numbers, texts, into)
        code = target.code if isinstance(target, Value) else 500_000 + number(target, "番号")
        self.raw(210, [code, *values], ["", *strings] if strings else [])

    def key_input(self, target: Value, *, directions: int = 0, ok: bool = False,
                  cancel: bool = False, sub: bool = False, wait: bool = False) -> None:
        """押されているキーを調べる。

        directions: 0=方向キーを受け付けない、4=4方向、8=8方向
        wait:       押されるまで待つ
        結果はテンキーの向き(2=下、4=左、6=右、8=上)か、10=決定、11=キャンセル、12=サブ。
        """
        if directions not in (0, 4, 8):
            raise EventError("directions は 0、4、8 のどれかにしてください")
        self.raw(123, [target, {0: 0, 4: 1, 8: 2}[directions] | ok << 4 | cancel << 5
                       | sub << 6 | wait << 7])

    def keyboard(self, target: Value, key: Number) -> None:
        """キーボードのキー1個を調べる。押されていれば key の番号、押されていなければ0が入る。

        key は次の番号で指定する。

        101: Esc
        102~112: 1~9、0、-
        114、115: BackSpace、Tab
        116~127: Q W E R T Y U I O P [ ]
        128、129: Enter、左Ctrl
        130~139: A S D F G H J K L ;
        142、143: 左Shift、￥
        144~153: Z X C V B N M , . /
        154、156、157、158: 右Shift、左Alt、Space、Caps
        159~168、187、188: F1~F10、F11、F12
        170: ScrollLock
        171~173、175~177、179~181、182: テンキーの7~9、4~6、1~3、0
        155、174、178、183、281: テンキーの *、-、+、.、÷
        212、221、223、248: カタカナ・ひらがな、変換、無変換、半角全角
        225、244、245、246: \\、^、@、:
        257、284: 右Ctrl、右Alt
        283、297: PrintScreen、Pause
        299、307、301、309、311: Home、End、PageUp、PageDown、Delete
        300、303、305、308: 上、左、右、下
        """
        self.raw(123, [target, 0x1100, number(key, "キーコード")])

    def get_character(self, target: Value, who: Number, item: CharacterInfo | int) -> None:
        """キャラクターの情報。who: -1=呼び出し元のマップイベント、-2=主人公、0以上=イベント番号"""
        self.raw(124, [target, 0x1000, number(who), item])

    def get_tile(self, target: Value, x: Number, y: Number, item: TileInfo | int) -> None:
        """マップの座標(x, y)の情報。"""
        self.raw(124, [target, 0x2000 | item << 16, number(x), number(y)])

    def get_system(self, target: Value, item: SystemInfo | int) -> None:
        """マップやマウスなどの情報。"""
        self.raw(124, [target, 0x3000, item])

    def get_picture(self, target: Value, picture: Number, item: PictureInfo | int) -> None:
        """ピクチャの情報。"""
        self.raw(124, [target, 0x4000, number(picture), item])

    def save_game(self, slot: Number) -> None:
        """セーブする。"""
        self.raw(220, [0, number(slot)])

    def load_game(self, slot: Number) -> None:
        """ロードする。"""
        self.raw(220, [1, number(slot)])

    def show_picture(self, picture: Number, file: Text, x: Number = 0, y: Number = 0, *,
                     columns: Number = 1, rows: Number = 1, pattern: Number = 1,
                     **options: object) -> None:
        """画像ファイルをピクチャとして表示する。

        columns / rows / pattern: 画像の横・縦の分割数と、表示するパターン番号(1から)
        そのほかの引数は show_text と共通。
        """
        self._picture(0, picture, file, x, y, columns, rows, pattern, **options)

    def show_text(self, picture: Number, text: Text, x: Number = 0, y: Number = 0,
                  **options: object) -> None:
        """文字列をピクチャとして表示する。

        zoom: 拡大率(%)  zoom_y: 縦の拡大率を別にする場合  angle: 角度(0.1度単位)
        opacity: 不透明度(0~255)  anchor: 基準位置  blend: 合成方法
        color: (R, G, B)。100が標準  time: 処理時間  delay: 発動ディレイ
        """
        self._picture(2, picture, str(text), x, y, 1, 1, 1, **options)

    def show_window(self, picture: Number, file: Text, x: Number, y: Number,
                    width: Number, height: Number, **options: object) -> None:
        """3×3に分割した画像から、指定した大きさのウィンドウを表示する。

        file に "<SQUARE>" を指定すると単色の四角形になる。引数は show_text と共通。
        """
        self._picture(3, picture, file, x, y, width, height, 1, **options)

    def _picture(self, kind: int, picture: Number, source: Text, x: Number, y: Number,
                 div_x: Number, div_y: Number, pattern: Number, *,
                 opacity: Number = 255, zoom: Number = 100, zoom_y: Number | None = None,
                 angle: Number = 0, anchor: Anchor | int = Anchor.TOP_LEFT,
                 blend: Blend | int = Blend.NORMAL,
                 color: tuple[Number, Number, Number] | None = None,
                 time: Number = 0, delay: Number = 0) -> None:
        op = kind << 4 | blend << 8 | anchor << 12
        texts: list[str] = []
        args = [number(v) for v in (picture, time, div_x, div_y, pattern, opacity, x, y, zoom, angle)]
        if isinstance(source, Value):
            if source.is_text is False:
                raise EventError("ファイル名には文字列か文字列変数を指定してください")
            op += 0x10
            args.append(source.code)
        elif isinstance(source, str):
            texts.append(source)
        else:
            raise EventError(f"ファイル名には文字列か文字列変数を指定してください: {source!r}")
        if color is not None or zoom_y is not None or not (type(delay) is int and delay == 0):
            args += [0] * (11 - len(args))
            r, g, b = (number(v, "色") for v in (color or (100, 100, 100)))
            args += [0x02000000, number(delay), 0, r, g, b]
            if zoom_y is not None:
                op |= 3 << 20
                args.append(number(zoom_y))
        self.raw(150, [op, *args], texts)

    def move_picture(self, picture: Number, x: Number, y: Number, *, time: Number = 0,
                     relative: bool = False, pattern: Number | None = None,
                     opacity: Number | None = None, zoom: Number | None = None,
                     angle: Number | None = None, delay: Number = 0) -> None:
        """表示中のピクチャを動かす。省いた項目は今の値のまま変わらない。

        relative: x, y を今の位置からの移動量として扱う。
        """
        def keep(value: Number | None) -> int:
            return SAME if value is None else number(value)

        op = 1 | 0xF00 | relative << 16 | (4 << 20 if zoom is None else 0)
        self.raw(150, [op, number(picture), number(time), 0, 0, keep(pattern), keep(opacity),
                       number(x), number(y), keep(zoom), keep(angle), 0, 0x01000000, number(delay)])

    def erase_picture(self, picture: Number, *, last: Number | None = None,
                      time: Number = 0, delay: Number = 0) -> None:
        """ピクチャを消す。last を指定すると picture から last までをまとめて消す。"""
        args = [number(picture), number(time)]
        if last is not None:
            self.raw(150, [0x01000002, *args, number(delay), 0, number(last)])
        else:
            self.raw(150, [2, *args, number(delay)])

    def play_bgm(self, sound: Number | Text, **options: Number) -> None:
        """BGMを再生する。sound はファイル名か、システムDBのBGM番号。

        fade: 処理時間(フレーム)
        volume: 音量(%)  frequency: 周波数(%)。どちらもファイル名で指定したときだけ使える
        """
        self._sound(0, sound, options.pop("fade", 0), **options)

    def play_bgs(self, sound: Number | Text, **options: Number) -> None:
        """BGSを再生する。引数は play_bgm と同じ。"""
        self._sound(1, sound, options.pop("fade", 0), **options)

    def play_se(self, sound: Number | Text, **options: Number) -> None:
        """効果音を再生する。

        delay: 再生までの遅延(フレーム)
        volume: 音量(%)  frequency: 周波数(%)。どちらもファイル名で指定したときだけ使える
        """
        self._sound(2, sound, options.pop("delay", 0), **options)

    def _sound(self, kind: int, sound: Number | Text, time: Number, *,
               volume: Number | None = None, frequency: Number | None = None) -> None:
        op = kind << 4
        if _is_text(sound):
            self.raw(140, [op | 0x02000000, number(time), 0, 0,
                           100 if volume is None else number(volume),
                           100 if frequency is None else number(frequency), 0], [str(sound)])
        elif volume is not None or frequency is not None:
            raise EventError(
                "システムDBの番号で再生するときは volume と frequency を指定できません(DBの設定が使われます)")
        elif isinstance(sound, Value):
            self.raw(140, [op | 0x01000000, number(time), sound, 0])
        elif isinstance(sound, int) and 0 <= sound < 0xFFFF:
            self.raw(140, [op | sound << 8, number(time), 0, 0])
        else:
            raise EventError(f"音の指定が正しくありません: {sound!r}")

    def stop_bgm(self, fade: Number = 0) -> None:
        """BGMを止める。"""
        self.raw(140, [0xFFFF00, number(fade), 0, 0])

    def stop_bgs(self, fade: Number = 0) -> None:
        """BGSを止める。"""
        self.raw(140, [0xFFFF10, number(fade), 0, 0])

    def tone(self, r: int, g: int, b: int, time: Number = 0) -> None:
        """画面の色調を変える。100が標準。"""
        for value in (r, g, b):
            if not 0 <= value <= 255:
                raise EventError("色は0~255で指定してください")
        self.raw(151, [r | g << 8 | b << 16, number(time)])

    def effect(self, target_kind: EffectTarget | int, effect: int, target: Number,
               *values: Number, time: Number = 0, last: Number | None = None) -> None:
        """エフェクト。

        target: ピクチャ番号、またはキャラクター(-1=このイベント、-2=主人公、0以上=イベント番号)。
                EffectTarget.MAP では0
        time:   処理時間(フレーム)
        last:   連続したピクチャをまとめて対象にするときの終端番号

        effect の番号と、values に渡す値(かっこの中)は次のとおり。

        EffectTarget.PICTURE:
            0x00: フラッシュ (R, G, B)
            0x01: 色調整 (R, G, B)
            0x02: 描画座標シフト(最終値) (X, Y)
            0x03: シェイク (X, Y, 回数)
            0x04: ズーム (中心X, 中心Y, %)
            0x05: 明滅 (R, G, B)
            0x06: 自動フラッシュ (R, G, B)
            0x07: 自動拡大縮小 (横%, 縦%, 休止フレーム)
            0x08、0x09、0x0A: 自動パターン切替(1回、ループ、往復) (開始, 終了)
            0x0B: 描画座標シフト(角度と拡大率の反映前) (X, Y)
            0x0C: 拡大率補正 (横%, 縦%)
            0x0D: 角度補正 (値)
            0x0E: 不透明度補正 (値)
            0x0F: ピクチャコピー (コピー元)
            0x10: ID移動 (移動元)
            0x11: 明滅フラッシュ (R, G, B)
            0x12、0x13、0x14: 動画の速度、位置、音声 (%、ミリ秒、%)
            0x15: 色相彩度明度 (色, 彩, 明)
            0x16: モノトーン (色, 彩, 明)
            0x17: ぼかし (量)
            0x18: 階調反転
            0x19: エフェクト全解除
            0x1A: レベル補正 (元の下限, 元の上限, 新しい下限, 新しい上限)
            0x1B: 変換系のみ全解除
            0x1C: Zオーダー変更 (値)

        EffectTarget.CHARACTER:
            0x00: フラッシュ (R, G, B)
            0x01: シェイク (X, Y, 回数)
            0x02: 明滅 (R, G, B)
            0x03: 自動フラッシュ (R, G, B)
            0x04: 不透明度補正 (値)
            0x05: ピクチャパターンの強制上書き (値)
            0x06: 高さ変更 (値)
            0x07: ピクセル移動 (X, Y)
            0x08: 移動アニメ強制 (1=ON)
            0x09: 向き変更 (値)
            0x0A~0x0E: 待機時アニメ、移動アニメ、向き固定、すり抜け、前面表示 (1=ON)
            0x0F、0x10、0x11: 移動速度、移動頻度、アニメ頻度 (値)
            0x12: 半歩・全歩 (1=全歩)
            0x13: パターン変更 (1~5)
            0x34: ピクチャをリンク (ピクチャ番号)

        EffectTarget.MAP:
            0x00: ズーム (中心X, 中心Y, %)

        キャラチップ変更(0x32)と重ねキャラチップ変更(0x33)は画像の指定が要るため、raw を使う。
        """
        numbers = [number(v) for v in values]
        numbers += [0] * (3 - len(numbers))
        first = number(target)
        self.raw(290, [target_kind | effect << 4, number(time), first,
                       first if last is None else number(last), *numbers])

    def teleport(self, x: Number, y: Number, map_id: Number = -1, *, who: Number = -1,
                 transition: bool = False) -> None:
        """場所移動。map_id を省くと現在のマップ。who: -1=主人公、-2=このイベント"""
        self.raw(130, [number(who), number(x), number(y), number(map_id), transition << 4])

    def move_route(self, who: Number, route: Route, *, repeat: bool = False,
                   skip_blocked: bool = False, wait: bool = False) -> None:
        """動作指定。who: -1=このイベント、-2=主人公、0以上=イベント番号

        repeat: 動作を繰り返す  skip_blocked: 移動できないときは飛ばす
        wait:   動作が終わるまで待つ
        """
        if not route.steps:
            raise EventError("動作が1つもありません")
        command = self.raw(201, [number(who)])
        command.route = list(route.steps)
        command.route_flags = repeat | skip_blocked << 1 | wait << 2

    def wait_move(self) -> None:
        """動作指定が終わるまで待つ。"""
        self.raw(202)


class Choice:
    """``choice`` の分岐。"""

    def __init__(self, script: Script, count: int, can_cancel: bool) -> None:
        self._script = script
        self._count = count
        self._can_cancel = can_cancel
        self._bodies: dict[int, list[Command]] = {}
        self._outer: list[Command] = []

    @_needs_with
    @contextlib.contextmanager
    def option(self, index: int) -> collections.abc.Generator[None]:
        """index 番目(0から)の選択肢が選ばれたときの処理。"""
        if not 0 <= index < self._count:
            raise EventError(f"選択肢の番号は0~{self._count - 1}です: {index}")
        yield from self._capture(index)

    @_needs_with
    @contextlib.contextmanager
    def cancelled(self) -> collections.abc.Generator[None]:
        """キャンセルされたときの処理。``cancel="branch"`` のときに使う。"""
        if not self._can_cancel:
            raise EventError('cancelled を使うには choice に cancel="branch" を指定してください')
        yield from self._capture(-1)

    def _capture(self, key: int) -> collections.abc.Generator[None]:
        if key in self._bodies:
            raise EventError("同じ選択肢の処理が2回書かれています")
        script = self._script
        outer, script.commands = script.commands, []
        self._outer = outer
        try:
            with script._body():
                yield
            self._bodies[key] = script.commands
        finally:
            script.commands = outer
            self._outer = []


def _condition_args(conditions: list[Condition]) -> tuple[list[int], list[str]]:
    args = [len(conditions)]
    if not conditions[0].is_text:
        for c in conditions:
            args += [c.left.code, number(c.right, "条件の右辺"),
                     NUMBER_COMPARE[c.compare]]
        return args, []
    texts = [""] * _MAX_CONDITIONS
    rights: list[int] = []
    for i, c in enumerate(conditions):
        code = c.left.code
        if code >= 0x01000000:
            raise EventError("文字列の条件の左辺にDBの値は使えません。変数に読み込んでから比較してください")
        if isinstance(c.right, Value):
            code |= 0x01000000
            rights += [0] * (i - len(rights)) + [c.right.code]
        else:
            texts[i] = c.right
        args.append(code | TEXT_COMPARE[c.compare] << 28)
    return args + rights, texts


def _split_args(args: collections.abc.Sequence[Number | Text]) -> tuple[list[Number], list[Text]]:
    numbers = [a for a in args if not _is_text(a)]
    texts = [a for a in args if _is_text(a)]
    if len(numbers) > 5 or len(texts) > 5:
        raise EventError("引数は数値と文字列でそれぞれ5個までです")
    return numbers, texts


def _call_args(numbers: list[Number], texts: list[Text],
               into: Value | None) -> tuple[list[int], list[str]]:
    count = len(numbers) | len(texts) << 4
    values = [number(n, "引数") for n in numbers]
    strings: list[str] = []
    for i, text in enumerate(texts):
        if isinstance(text, Value):
            values.append(text.code)
            strings.append("")
        else:
            count |= 0x1000 << i
            values.append(0)
            strings.append(text)
    while strings and strings[-1] == "" and not count & 0x1000 << (len(strings) - 1):
        strings.pop()
    if into is not None:
        if not isinstance(into, Value):
            raise EventError(f"into には変数を指定してください: {into!r}")
        count |= 0x01000000
        values.append(into.code)
    return [count, *values], strings
