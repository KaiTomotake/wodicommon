"""コモンイベント1件。"""
import collections.abc
import re
import typing

from .binary import Reader, Writer, read_command, write_command
from .command import Command
from .enums import Color, Db, Trigger
from .errors import EventError
from .script import Script
from .values import NUMBER_COMPARE, Condition, Value, cself, number

_ARG_DB = {Db.SYSTEM: 0, Db.USER: 1, Db.VARIABLE: 2}


class CommonEvent(Script):
    """コモンイベント。引数や変数を宣言し、コマンドのメソッドで中身を書く。

        ev = CommonEvent("足し算")
        a = ev.num_arg("数値A")
        b = ev.num_arg("数値B")
        total = ev.var("合計")
        ev.set(total, a + b)
        ev.returns(total)
    """

    def __init__(self, name: str, *, memo: str = "", color: Color | int = Color.BLACK) -> None:
        super().__init__()
        self.name = name
        self.memo = memo
        self.color = int(color)
        self.trigger = 0x20
        self.trigger_var = 2_000_000
        self.trigger_value = 0
        self.num_args = 0
        self.str_args = 0
        self.arg_names = [""] * 11
        self.arg_types = [0] * 10
        self.choice_names: list[list[str]] = [[] for _ in range(10)]
        self.choice_values: list[list[int]] = [[] for _ in range(10)]
        self.arg_defaults = [0] * 5
        self.self_names = [""] * 100
        self.return_name = ""
        self.return_cself = -1
        self._reserved = ("", "")
        self._loaded = False
        self._taken: set[int] = set()

    def __repr__(self) -> str:
        return f"<CommonEvent {self.name!r} コマンド{len(self.commands)}個>"

    def run_when(self, trigger: Trigger, condition: Condition | None = None) -> None:
        """起動条件を設定する。AUTO と PARALLEL には条件が要る。

        ``ev.run_when(Trigger.PARALLEL, var(0) == 1)``
        """
        trigger = Trigger(trigger)
        if trigger in (Trigger.AUTO, Trigger.PARALLEL):
            if condition is None:
                raise EventError("自動実行と並列実行には条件が必要です")
            if condition.is_text:
                raise EventError("起動条件には数値の比較を使ってください")
            if isinstance(condition.right, Value):
                raise EventError("起動条件の右辺は整数にしてください")
            self.trigger = trigger | NUMBER_COMPARE[condition.compare] << 4
            self.trigger_var = condition.left.code
            self.trigger_value = number(condition.right, "起動条件の値")
        else:
            if condition is not None:
                raise EventError("この起動条件に条件は指定できません")
            self.trigger = trigger | 0x20
            self.trigger_var, self.trigger_value = 2_000_000, 0

    def num_arg(self, name: str, *, default: int = 0,
                choices: collections.abc.Mapping[str, int] | None = None,
                db: tuple[Db, int] | None = None) -> Value:
        """数値の引数を追加する(5個まで)。

        choices: エディタの入力欄に出す選択肢。{"なし": 0, "あり": 1}
        db:      DBのデータから選ばせる場合の (DB, タイプ番号)
        """
        if self.num_args == 5:
            raise EventError("数値の引数は5個までです")
        i = self.num_args
        self._name(i, name)
        self.num_args += 1
        self.arg_names[i] = name
        self.arg_defaults[i] = number(default, "初期値")
        if choices is not None and db is not None:
            raise EventError("choices と db は同時に指定できません")
        if choices is not None:
            self.arg_types[i] = 2
            self.choice_names[i] = list(choices)
            self.choice_values[i] = [number(v, "選択肢の値") for v in choices.values()]
        elif db is not None:
            if db[0] not in _ARG_DB:
                raise EventError("引数の選択肢に使えるのは、システムDB・ユーザーDB・可変DBです")
            self.arg_types[i] = 1
            self.choice_values[i] = [_ARG_DB[Db(db[0])], number(db[1], "DBのタイプ"), 0]
        return cself(i)

    def text_arg(self, name: str) -> Value:
        """文字列の引数を追加する(5個まで)。"""
        if self.str_args == 5:
            raise EventError("文字列の引数は5個までです")
        i = 5 + self.str_args
        self._name(i, name)
        self.str_args += 1
        self.arg_names[i] = name
        return cself(i)

    def var(self, name: str, index: int | None = None) -> Value:
        """数値のコモンセルフ変数に名前を付けて使う。

        index(10~99)を省くと、未使用の番号を若い順に割り当てる。
        """
        return self._allocate(name, index, range(10, 100), "数値")

    def text(self, name: str, index: int | None = None) -> Value:
        """文字列のコモンセルフ変数に名前を付けて使う。使えるのは引数と合わせて5個まで。

        index(5~9)を省くと、引数と重ならないように大きい番号から割り当てる。
        """
        return self._allocate(name, index, range(9, 4, -1), "文字列")

    def returns(self, value: Value, name: str | None = None) -> None:
        """返り値にするコモンセルフ変数を決める。その場で処理が終わるわけではない。"""
        index = value.code - 1_600_000 if isinstance(value, Value) else -1
        if not 0 <= index < 100:
            raise EventError("返り値にできるのは、このイベントのコモンセルフ変数だけです")
        self.return_cself = index
        self.return_name = self.self_names[index] if name is None else name

    def _allocate(self, name: str, index: int | None, candidates: range, kind: str) -> Value:
        if index is None:
            used = self._used_selfs()
            index = next((i for i in candidates if i not in used), None)
            if index is None:
                raise EventError(f"{kind}のコモンセルフ変数が足りません")
        elif index not in candidates:
            low, high = min(candidates), max(candidates)
            raise EventError(f"{kind}のコモンセルフ変数は{low}~{high}番です: {index}")
        self._name(index, name)
        return cself(index)

    def _name(self, index: int, name: str) -> None:
        if index in self._taken:
            raise EventError(
                f"コモンセルフ変数{index}番は「{self.self_names[index]}」として使われています")
        self._taken.add(index)
        self.self_names[index] = name

    def _used_selfs(self) -> set[int]:
        used = {i for i, name in enumerate(self.self_names) if name} | self._taken
        used.update(range(self.num_args), range(5, 5 + self.str_args))
        for command in self._written():
            route = [a for _, args in command.route or () for a in args]
            if (command.code == 121 and len(command.args) == 5 and command.args[3] & 0x10000
                    and 1_600_000 <= command.args[0] < 1_600_100):
                first = command.args[0] - 1_600_000
                used.update(range(first, min(first + command.args[4] + 1, 100)))
            for value in (*command.args, *route):
                low = value & 0x00FFFFFF if command.code == 112 else value
                if 1_600_000 <= low < 1_600_100:
                    used.add(low - 1_600_000)
            for text in command.texts:
                used.update(int(n) for n in re.findall(r"\\cself\[(\d{1,2})\]", text))
        return used

    def to_text(self) -> str:
        """コマンド列を、エディタのTXT出力と同じ書き方の文字列にする。"""
        return "\n".join(map(str, [*self.commands, Command(0)]))

    def _write(self, w: Writer, event_id: int) -> None:
        w.u8(0x8E)
        w.i32(event_id)
        w.u8(self.trigger)
        w.i32(self.trigger_var)
        w.i32(self.trigger_value)
        w.u8(self.num_args)
        w.u8(self.str_args)
        w.text(self.name)
        w.many([*self.commands, Command(0)], lambda c: write_command(w, c))
        w.text(self._reserved[0])
        w.text(self.memo)
        w.u8(0x8F)
        w.many(self.arg_names, w.text)
        w.many(self.arg_types, w.u8)
        w.many(self.choice_names, lambda v: w.many(v, w.text))
        w.many(self.choice_values, lambda v: w.many(v, w.i32))
        w.many(self.arg_defaults, w.i32)
        w.u8(0x90)
        w.i32(self.color)
        if len(self.self_names) != 100:
            raise EventError("self_names は100個にしてください")
        for name in self.self_names:
            w.text(name)
        w.u8(0x91)
        w.text(self._reserved[1])
        w.u8(0x92)
        w.text(self.return_name)
        w.i32(self.return_cself)
        w.u8(0x92)

    @classmethod
    def _read(cls, r: Reader) -> typing.Self:
        r.tag(0x8E)
        r.i32()
        self = cls("")
        self._loaded = True
        self.trigger = r.u8()
        self.trigger_var = r.i32()
        self.trigger_value = r.i32()
        self.num_args = r.u8()
        self.str_args = r.u8()
        self.name = r.text()
        self.commands = r.many(lambda: read_command(r))
        if self.commands and self.commands[-1] == Command(0):
            self.commands.pop()
        reserved = r.text()
        self.memo = r.text()
        r.tag(0x8F)
        self.arg_names = r.many(r.text)
        self.arg_types = r.many(r.u8)
        self.choice_names = r.many(lambda: r.many(r.text))
        self.choice_values = r.many(lambda: r.many(r.i32))
        self.arg_defaults = r.many(r.i32)
        r.tag(0x90)
        self.color = r.i32()
        self.self_names = [r.text() for _ in range(100)]
        r.tag(0x91)
        self._reserved = (reserved, r.text())
        r.tag(0x92)
        self.return_name = r.text()
        self.return_cself = r.i32()
        r.tag(0x92)
        return self
