"""イベントコマンド1個を表すデータ。"""
import dataclasses

type Step = tuple[int, tuple[int, ...]]
"""動作指定の動作1個。(種別, 引数)"""


@dataclasses.dataclass
class Command:
    """イベントコマンド1個。

    code: コード番号
    args: 数値の引数
    texts: 文字列の引数
    indent: 字下げの深さ
    route: 動作指定(コード201)の動作の並び。動作指定でなければ None
    route_flags: 動作指定のオプション(1=繰り返す、2=飛ばす、4=待つ)
    route_head, ext: ファイル上の固定値
    """
    code: int
    args: list[int] = dataclasses.field(default_factory=list)
    texts: list[str] = dataclasses.field(default_factory=list)
    indent: int = 0
    route: list[Step] | None = None
    route_flags: int = 0
    route_head: bytes = b"\x03\x03\x03\x00\x03"
    ext: bytes = b""

    def __str__(self) -> str:
        """エディタのTXT出力と同じ ``[121][4,0]<0>(1600010,1,2,0)()`` の形。"""
        args = ",".join(map(str, self.args))
        texts = ",".join(
            '"' + t.replace("\r", "").replace("\n", "<\\n>") + '"' for t in self.texts)
        line = f"[{self.code}][{len(self.args)},{len(self.texts)}]<{self.indent}>({args})({texts})"
        if self.route is not None:
            steps = "".join(
                ",[" + ",".join(map(str, (kind, *a))) + "]" for kind, a in self.route)
            line += f"({self.route_flags}{steps})"
        return line
