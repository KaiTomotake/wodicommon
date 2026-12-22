"""動作指定。"""
import typing

from .command import Step
from .enums import Direction
from .values import Number, number


class Route:
    """キャラクターの動作の並び。メソッドをつなげて書く。

    ``Route().move(Direction.DOWN, 3).face(Direction.LEFT).wait(30)``
    """

    def __init__(self) -> None:
        self.steps: list[Step] = []

    def step(self, kind: int, *args: Number) -> typing.Self:
        """種別を番号で直接指定する。専用メソッドのない動作に使う。"""
        self.steps.append((int(kind), tuple(number(a, "動作の引数") for a in args)))
        return self

    def move(self, direction: Direction, count: int = 1) -> typing.Self:
        """指定した向きへ count 歩移動する。"""
        for _ in range(count):
            self.step(0x00 + direction)
        return self

    def face(self, direction: Direction) -> typing.Self:
        """向きを変える。"""
        return self.step(0x08 + direction)

    def move_random(self) -> typing.Self:
        """ランダムに移動する。"""
        return self.step(0x10)

    def approach_hero(self) -> typing.Self:
        """主人公に近づく。"""
        return self.step(0x11)

    def leave_hero(self) -> typing.Self:
        """主人公から離れる。"""
        return self.step(0x12)

    def forward(self) -> typing.Self:
        """一歩前進する。"""
        return self.step(0x13)

    def backward(self) -> typing.Self:
        """一歩後退する。"""
        return self.step(0x14)

    def jump(self, right: Number, down: Number) -> typing.Self:
        """右と下の移動量を指定してジャンプする。"""
        return self.step(0x15, right, down)

    def turn_right(self) -> typing.Self:
        """右に回転する。"""
        return self.step(0x16)

    def turn_left(self) -> typing.Self:
        """左に回転する。"""
        return self.step(0x17)

    def face_hero(self) -> typing.Self:
        """主人公の方を向く。"""
        return self.step(0x1A)

    def face_away_from_hero(self) -> typing.Self:
        """主人公の逆を向く。"""
        return self.step(0x1B)

    def speed(self, value: Number) -> typing.Self:
        """移動速度を設定する。"""
        return self.step(0x1D, value)

    def frequency(self, value: Number) -> typing.Self:
        """移動頻度を設定する。"""
        return self.step(0x1E, value)

    def animation_frequency(self, value: Number) -> typing.Self:
        """アニメ頻度を設定する。"""
        return self.step(0x1F, value)

    def idle_animation(self, on: bool) -> typing.Self:
        """待機時アニメのON / OFFを切り替える。"""
        return self.step(0x20 if on else 0x21)

    def move_animation(self, on: bool) -> typing.Self:
        """移動アニメのON / OFFを切り替える。"""
        return self.step(0x22 if on else 0x23)

    def fix_direction(self, on: bool) -> typing.Self:
        """向き固定のON / OFFを切り替える。"""
        return self.step(0x24 if on else 0x25)

    def through(self, on: bool) -> typing.Self:
        """すり抜けのON / OFFを切り替える。"""
        return self.step(0x26 if on else 0x27)

    def above_hero(self, on: bool) -> typing.Self:
        """主人公より上に表示するかを切り替える。"""
        return self.step(0x28 if on else 0x29)

    def graphic(self, index: Number) -> typing.Self:
        """グラフィックを変更する。"""
        return self.step(0x2C, index)

    def opacity(self, value: Number) -> typing.Self:
        """不透明度を設定する。"""
        return self.step(0x2D, value)

    def se(self, index: Number) -> typing.Self:
        """効果音を再生する。index はシステムDBの番号。"""
        return self.step(0x2E, index)

    def wait(self, frames: Number) -> typing.Self:
        """指定したフレーム数だけ待つ。"""
        return self.step(0x2F, frames)

    def half_step(self) -> typing.Self:
        """半歩移動に切り替える。"""
        return self.step(0x30)

    def full_step(self) -> typing.Self:
        """全歩移動に切り替える。"""
        return self.step(0x31)

    def approach_event(self, event_id: Number) -> typing.Self:
        """イベントに近づく。"""
        return self.step(0x35, event_id)

    def approach(self, x: Number, y: Number) -> typing.Self:
        """座標に近づく。"""
        return self.step(0x36, x, y)

    def height(self, value: Number) -> typing.Self:
        """高さを変更する。"""
        return self.step(0x3A, value)

    def jump_to(self, x: Number, y: Number) -> typing.Self:
        """座標にジャンプする。"""
        return self.step(0x3E, x, y)
