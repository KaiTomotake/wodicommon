"""CommonEvent.dat 全体。"""
import collections
import collections.abc
import pathlib
import typing

from .binary import FILE_END, Reader, Writer, pack_file, unpack_file
from .errors import EventError, FormatError
from .event import CommonEvent


class CommonEventFile:
    """CommonEvent.dat の内容。イベントの番号は並び順で決まる。

        events = CommonEventFile.load("Data/BasicData/CommonEvent.dat")
        events.put(ev)
        events.save("Data/BasicData/CommonEvent.dat")
    """

    def __init__(self, events: collections.abc.Iterable[CommonEvent] = ()) -> None:
        self.events: list[CommonEvent] = list(events)

    def __len__(self) -> int:
        return len(self.events)

    def __iter__(self) -> collections.abc.Iterator[CommonEvent]:
        return iter(self.events)

    def __getitem__(self, key: int | str) -> CommonEvent:
        """番号か名前で取り出す。"""
        return self.events[self.index(key) if isinstance(key, str) else key]

    def __contains__(self, name: object) -> bool:
        return any(e.name == name for e in self.events)

    def index(self, name: str) -> int:
        """名前からイベントの番号を調べる。"""
        found = [i for i, e in enumerate(self.events) if e.name == name]
        if not found:
            raise KeyError(name)
        if len(found) > 1:
            raise EventError(f"「{name}」という名前のイベントが複数あります: {found}")
        return found[0]

    def add(self, event: CommonEvent) -> int:
        """末尾に追加し、番号を返す。同じ名前のイベントがあればエラーにする。"""
        if event.name in self:
            raise EventError(f"「{event.name}」はすでにあります。置き換える場合は put を使ってください")
        self.events.append(event)
        return len(self.events) - 1

    def put(self, event: CommonEvent) -> int:
        """同じ名前のイベントがあれば置き換え、なければ末尾に追加し、番号を返す。"""
        if event.name not in self:
            return self.add(event)
        index = self.index(event.name)
        self.events[index] = event
        return index

    @classmethod
    def from_bytes(cls, data: bytes) -> typing.Self:
        """ファイルの内容(bytes)から読み込む。"""
        raw = unpack_file(data)
        r = Reader(raw)
        events = r.many(lambda: CommonEvent._read(r))
        r.tag(FILE_END)
        if r.pos != len(raw):
            raise FormatError("終端の後にデータが残っています")
        return cls(events)

    def to_bytes(self) -> bytes:
        """check で確認し、ファイルの内容を bytes で返す。"""
        self.check()
        w = Writer()
        w.i32(len(self.events))
        for i, event in enumerate(self.events):
            try:
                event._write(w, i)
            except EventError as e:
                raise EventError(f"「{event.name}」: {e}") from e
        w.u8(FILE_END)
        return pack_file(bytes(w.data))

    @classmethod
    def load(cls, path: str | pathlib.Path) -> typing.Self:
        """ファイルを読み込む。"""
        return cls.from_bytes(pathlib.Path(path).read_bytes())

    def save(self, path: str | pathlib.Path, *, backup: bool = True) -> None:
        """ファイルに保存する。

        backup: 上書きするとき、元のファイルを「ファイル名.bak」に残す。
                .bak がすでにあれば、それを残して新しくは作らない。
        """
        path = pathlib.Path(path)
        data = self.to_bytes()
        temporary = path.with_name(path.name + ".tmp")
        temporary.write_bytes(data)
        if backup and path.exists():
            saved = path.with_name(path.name + ".bak")
            if not saved.exists():
                saved.write_bytes(path.read_bytes())
        temporary.replace(path)

    def check(self) -> None:
        """``with`` の付け忘れと、呼び出し先とラベルを確認する。

        読み込んだイベントの呼び出し先とラベルは確認しない。保存時に自動で呼ばれる。
        """
        names = collections.Counter(e.name for e in self.events)
        for event in self.events:
            if event._unopened:
                raise EventError(
                    f"「{event.name}」で with が付いていません: {event._unopened[0].place}")
            if event._loaded:
                continue
            labels = {c.texts[0] for c in event.commands if c.code == 212}
            for command in event.commands:
                if command.code == 300:
                    target = command.texts[0]
                    if names[target] == 0:
                        raise EventError(f"「{event.name}」が呼び出す「{target}」がありません")
                    if names[target] > 1:
                        raise EventError(
                            f"「{event.name}」が呼び出す「{target}」と同じ名前のイベントが複数あります")
                elif command.code == 213 and command.texts[0] not in labels:
                    raise EventError(f"「{event.name}」にラベル「{command.texts[0]}」がありません")
