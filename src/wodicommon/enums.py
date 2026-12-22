"""コマンドの引数で使う番号。名前のない番号は整数のまま渡せる。"""
import enum


class Trigger(enum.IntEnum):
    """コモンイベントの起動条件。

    CALL: 呼び出しのみ
    AUTO: 自動実行
    PARALLEL: 並列実行
    PARALLEL_ALWAYS: 並列実行(常時)
    """
    CALL = 0
    AUTO = 1
    PARALLEL = 2
    PARALLEL_ALWAYS = 3


class Color(enum.IntEnum):
    """エディタの一覧での文字色。

    BLACK: 黒
    RED: 赤
    BLUE: 青
    GREEN: 緑
    PURPLE: 紫
    YELLOW: 黄
    GRAY: 灰
    """
    BLACK = 0
    RED = 1
    BLUE = 2
    GREEN = 3
    PURPLE = 4
    YELLOW = 5
    GRAY = 6


class Db(enum.IntEnum):
    """DB操作の対象。

    VARIABLE: 可変DB
    SYSTEM: システムDB
    USER: ユーザーDB
    XY: XY配列
    """
    VARIABLE = 0
    SYSTEM = 1
    USER = 2
    XY = 3


class Anchor(enum.IntEnum):
    """ピクチャの基準位置。

    TOP_LEFT: 左上
    CENTER: 中心
    BOTTOM_LEFT: 左下
    TOP_RIGHT: 右上
    BOTTOM_RIGHT: 右下
    TOP: 中央上
    BOTTOM: 中央下
    """
    TOP_LEFT = 0
    CENTER = 1
    BOTTOM_LEFT = 2
    TOP_RIGHT = 3
    BOTTOM_RIGHT = 4
    TOP = 5
    BOTTOM = 6


class Blend(enum.IntEnum):
    """ピクチャの合成方法。

    NORMAL: 通常
    ADD: 加算
    SUBTRACT: 減算
    MULTIPLY: 乗算
    """
    NORMAL = 0
    ADD = 1
    SUBTRACT = 2
    MULTIPLY = 3


class Direction(enum.IntEnum):
    """動作指定の向き。

    DOWN: 下
    LEFT: 左
    RIGHT: 右
    UP: 上
    DOWN_LEFT: 左下
    DOWN_RIGHT: 右下
    UP_LEFT: 左上
    UP_RIGHT: 右上
    """
    DOWN = 0
    LEFT = 1
    RIGHT = 2
    UP = 3
    DOWN_LEFT = 4
    DOWN_RIGHT = 5
    UP_LEFT = 6
    UP_RIGHT = 7


class CharacterInfo(enum.IntEnum):
    """get_character で取得する項目。

    X、Y: 座標(標準)
    PRECISE_X、PRECISE_Y: 座標(精密)
    HEIGHT: 高さ(ピクセル)
    DIRECTION: 向き(1~9)
    SCREEN_X、SCREEN_Y: 画面上の座標
    SHADOW: 影グラフィック番号
    TILE_TAG: 現在地点のタイルのタグ番号
    EVENT_ID: イベントID
    ON_SCREEN: 画面内にいるか(1=いる)
    PAGE: 現在の起動ページ(0=なし)
    TRIGGER: 起動条件
    EXTEND_X、EXTEND_Y: 接触範囲の拡張
    PATTERN: アニメパターン
    MOVING: 移動中か(1=移動中)
    OPACITY: 不透明度
    THROUGH: すり抜け(1=ON)
    """
    X = 0x00
    Y = 0x01
    PRECISE_X = 0x02
    PRECISE_Y = 0x03
    HEIGHT = 0x04
    DIRECTION = 0x05
    SCREEN_X = 0x06
    SCREEN_Y = 0x07
    SHADOW = 0x08
    TILE_TAG = 0x09
    EVENT_ID = 0x0A
    ON_SCREEN = 0x0B
    PAGE = 0x0C
    TRIGGER = 0x0D
    EXTEND_X = 0x0E
    EXTEND_Y = 0x0F
    PATTERN = 0x10
    MOVING = 0x11
    OPACITY = 0x1A
    THROUGH = 0x1B


class TileInfo(enum.IntEnum):
    """get_tile で取得する項目。

    TOP_TAG: 最も上にあるタイルのタグ番号
    EVENT_ID: イベントID
    PASSABLE_TILE: タイルの通行判定(0=通れる、1=通れない)
    PASSABLE: タイルとイベントの通行判定(0=通れる、1=通れない)
    TOP_CHIP: 最も上にあるチップ番号
    LAYER1_CHIP、LAYER2_CHIP、LAYER3_CHIP: 各レイヤーのチップ番号
    LAYER1_TAG、LAYER2_TAG、LAYER3_TAG: 各レイヤーのタグ番号
    """
    TOP_TAG = 0x0
    EVENT_ID = 0x1
    PASSABLE_TILE = 0x2
    PASSABLE = 0x3
    TOP_CHIP = 0x4
    LAYER1_CHIP = 0x5
    LAYER2_CHIP = 0x6
    LAYER3_CHIP = 0x7
    LAYER1_TAG = 0x8
    LAYER2_TAG = 0x9
    LAYER3_TAG = 0xA


class SystemInfo(enum.IntEnum):
    """get_system で取得する項目。

    MAP_ID: 現在のマップID
    BGM、BGS: 再生中のBGM番号、BGS番号
    BGM_POSITION、BGS_POSITION: BGM、BGSの再生位置(ミリ秒。MIDIはTick値)
    MOUSE_LEFT、MOUSE_RIGHT、MOUSE_MIDDLE: マウスの左、右、中クリックの状態
    MOUSE_WHEEL: マウスホイールの変化
    MOUSE_DX、MOUSE_DY: マウス座標の変化
    MOUSE_EVENT: マウス座標にあるイベントID
    MAP_EVENT_ID: 呼び出し元のマップイベントID
    MAP_WIDTH、MAP_HEIGHT: マップの横幅、縦幅
    COMMON_EVENT_ID: このコモンイベントのID
    MOUSE_X、MOUSE_Y: マウス座標
    LANGUAGE: 言語(1=日本語、2=英語、3=西欧、4=中国語(簡体)、5=中国語(繁体)、6=ハングル)
    TILESET: 現在のマップのタイルセット番号
    MAP_EVENT_COUNT: 現在のマップのイベント数
    """
    MAP_ID = 0x00
    BGM = 0x01
    BGS = 0x02
    BGM_POSITION = 0x03
    BGS_POSITION = 0x04
    MOUSE_LEFT = 0x07
    MOUSE_RIGHT = 0x08
    MOUSE_MIDDLE = 0x09
    MOUSE_WHEEL = 0x0A
    MOUSE_DX = 0x0B
    MOUSE_DY = 0x0C
    MOUSE_EVENT = 0x0D
    MAP_EVENT_ID = 0x0E
    MAP_WIDTH = 0x0F
    MAP_HEIGHT = 0x10
    COMMON_EVENT_ID = 0x11
    MOUSE_X = 0x14
    MOUSE_Y = 0x15
    LANGUAGE = 0x18
    TILESET = 0x19
    MAP_EVENT_COUNT = 0x1A


class PictureInfo(enum.IntEnum):
    """get_picture で取得する項目。

    X、Y: 座標
    WIDTH、HEIGHT: 画像の横サイズ、縦サイズ
    PATTERN: パターン番号
    OPACITY: 不透明度
    ANGLE: 角度
    MOUSE_OVER: マウスが重なっているか(1=重なっている)
    IN_USE: 使用中か(1=使用中)
    TEXT_FINISHED: 文字列の表示が完了したか(1=完了)
    ZOOM_X、ZOOM_Y: 横と縦の拡大率
    """
    X = 0x00
    Y = 0x01
    WIDTH = 0x02
    HEIGHT = 0x03
    PATTERN = 0x04
    OPACITY = 0x05
    ANGLE = 0x06
    MOUSE_OVER = 0x08
    IN_USE = 0x09
    TEXT_FINISHED = 0x0A
    ZOOM_X = 0x0B
    ZOOM_Y = 0x0C


class EffectTarget(enum.IntEnum):
    """effect の対象の種類。

    PICTURE: ピクチャ
    CHARACTER: キャラクター
    MAP: マップ
    """
    PICTURE = 0
    CHARACTER = 1
    MAP = 2
