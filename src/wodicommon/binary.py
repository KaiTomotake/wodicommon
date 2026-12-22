"""CommonEvent.dat のバイト列を扱う層。

整数はすべてリトルエンディアン、文字列は「長さ(終端の0を含む)+UTF-8+0」。
"""
import collections.abc
import struct

from .command import Command, Step
from .errors import EventError, FormatError

MAGIC = bytes.fromhex("005700004f4c55464300")
VERSION = 0x93
FILE_END = 0x92


def lz4_decompress(src: bytes, size: int) -> bytes:
    """LZ4ブロックを展開する。size は展開後のサイズ。"""
    out = bytearray()
    pos = 0

    def length(nibble: int) -> int:
        nonlocal pos
        if nibble == 15:
            while True:
                byte = src[pos]
                pos += 1
                nibble += byte
                if byte != 255:
                    break
        return nibble

    try:
        while pos < len(src):
            token = src[pos]
            pos += 1
            n = length(token >> 4)
            out += src[pos:pos + n]
            pos += n
            if pos >= len(src):
                break
            offset = src[pos] | src[pos + 1] << 8
            pos += 2
            n = length(token & 15) + 4
            if not 0 < offset <= len(out):
                raise FormatError("圧縮データが壊れています")
            start = len(out) - offset
            if offset >= n:
                out += out[start:start + n]
            else:
                pattern = bytes(out[start:])
                out += (pattern * (n // offset + 1))[:n]
    except IndexError:
        raise FormatError("圧縮データが途中で終わっています") from None
    if len(out) != size:
        raise FormatError(f"展開後のサイズが一致しません ({len(out)} != {size})")
    return bytes(out)


def lz4_wrap(raw: bytes) -> bytes:
    """リテラル1個だけのLZ4ブロックにする。サイズは縮まないが、正しいLZ4である。"""
    n = len(raw)
    head = bytearray([min(n, 15) << 4])
    if n >= 15:
        n -= 15
        head += b"\xff" * (n // 255)
        head.append(n % 255)
    return bytes(head) + raw


def unpack_file(data: bytes) -> bytes:
    """ファイル全体からヘッダを外し、展開後のデータを返す。"""
    if len(data) < 19 or data[:10] != MAGIC:
        raise FormatError("ウディタのCommonEvent.datではありません")
    if data[10] != VERSION:
        raise FormatError(
            f"未対応のバージョンです: {data[10]:#x} (対応しているのは {VERSION:#x})")
    size, packed = struct.unpack_from("<II", data, 11)
    if packed != len(data) - 19:
        raise FormatError("圧縮後のサイズが一致しません")
    return lz4_decompress(data[19:], size)


def pack_file(raw: bytes) -> bytes:
    """展開後のデータにヘッダを付け、ファイル全体の内容を返す。"""
    packed = lz4_wrap(raw)
    return MAGIC + bytes([VERSION]) + struct.pack("<II", len(raw), len(packed)) + packed


class Reader:
    """バイト列を先頭から順に読む。"""
    def __init__(self, data: bytes) -> None:
        self.data = data
        self.pos = 0

    def raw(self, n: int) -> bytes:
        """nバイトをそのまま読む。"""
        value = self.data[self.pos:self.pos + n]
        if n < 0 or len(value) != n:
            raise FormatError(f"データが途中で終わっています (位置 {self.pos})")
        self.pos += n
        return value

    def u8(self) -> int:
        """符号なし8bit整数を読む。"""
        return self.raw(1)[0]

    def i8(self) -> int:
        """符号付き8bit整数を読む。"""
        return struct.unpack("<b", self.raw(1))[0]

    def i32(self) -> int:
        """符号付き32bit整数を読む。"""
        return struct.unpack("<i", self.raw(4))[0]

    def text(self) -> str:
        """文字列を読む。"""
        value = self.raw(self.i32())
        if not value or value[-1] != 0:
            raise FormatError(f"文字列の終端がありません (位置 {self.pos})")
        try:
            return value[:-1].decode("utf-8")
        except UnicodeDecodeError as e:
            raise FormatError(f"文字列がUTF-8ではありません (位置 {self.pos})") from e

    def many[T](self, item: collections.abc.Callable[[], T]) -> list[T]:
        """個数を読み、その回数だけ item を呼んだ結果を並べて返す。"""
        return [item() for _ in range(self.i32())]

    def tag(self, expected: int) -> None:
        """区切りの1バイトを読み、expected と違えば FormatError にする。"""
        value = self.u8()
        if value != expected:
            raise FormatError(
                f"区切り {expected:#x} があるべき位置 {self.pos - 1} に {value:#x} があります")


class Writer:
    """バイト列を順に書き足す。"""
    def __init__(self) -> None:
        self.data = bytearray()

    def raw(self, value: bytes) -> None:
        """バイト列をそのまま書く。"""
        self.data += value

    def u8(self, value: int) -> None:
        """符号なし8bit整数を書く。"""
        self._pack("<B", value)

    def i8(self, value: int) -> None:
        """符号付き8bit整数を書く。"""
        self._pack("<b", value)

    def i32(self, value: int) -> None:
        """符号付き32bit整数を書く。"""
        self._pack("<i", value)

    def _pack(self, fmt: str, value: int) -> None:
        try:
            self.data += struct.pack(fmt, value)
        except struct.error as e:
            raise EventError(f"値 {value!r} はファイルに書ける範囲を超えています") from e

    def text(self, value: str) -> None:
        """文字列を書く。"""
        if "\0" in value:
            raise EventError(f"文字列にNUL文字は使えません: {value!r}")
        encoded = value.encode("utf-8") + b"\0"
        self.i32(len(encoded))
        self.data += encoded

    def many[T](self, items: collections.abc.Iterable[T], item: collections.abc.Callable[[T], None]) -> None:
        """個数を書き、それぞれの要素に item を呼ぶ。"""
        items = list(items)
        self.i32(len(items))
        for value in items:
            item(value)


def read_command(r: Reader) -> Command:
    """コマンド1個を読む。"""
    n = r.u8()
    if n == 0:
        raise FormatError(f"コマンドの引数の数が0です (位置 {r.pos - 1})")
    code = r.i32()
    args = [r.i32() for _ in range(n - 1)]
    indent = r.i8()
    texts = [r.text() for _ in range(r.u8())]
    command = Command(code, args, texts, indent)
    if r.u8():
        command.route_head = r.raw(5)
        command.route_flags = r.u8()
        command.route = r.many(lambda: _read_step(r))
    command.ext = r.raw(r.u8())
    return command


def _read_step(r: Reader) -> Step:
    kind = r.u8()
    args = tuple(r.i32() for _ in range(r.u8()))
    r.tag(1)
    r.tag(0)
    return kind, args


def write_command(w: Writer, c: Command) -> None:
    """コマンド1個を書く。"""
    w.u8(len(c.args) + 1)
    w.i32(c.code)
    for value in c.args:
        w.i32(value)
    w.i8(c.indent)
    w.u8(len(c.texts))
    for text in c.texts:
        w.text(text)
    w.u8(c.route is not None)
    if c.route is not None:
        w.raw(c.route_head)
        w.u8(c.route_flags)
        w.i32(len(c.route))
        for kind, args in c.route:
            w.u8(kind)
            w.u8(len(args))
            for value in args:
                w.i32(value)
            w.raw(b"\x01\x00")
    w.u8(len(c.ext))
    w.raw(c.ext)
