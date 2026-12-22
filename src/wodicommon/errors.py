"""ライブラリが送出する例外。"""


class WodiError(Exception):
    """このライブラリの例外の基底クラス。"""


class FormatError(WodiError):
    """CommonEvent.dat を解釈できない。"""


class EventError(WodiError, ValueError):
    """イベントの内容が正しくない(引数の範囲外、存在しない呼び出し先など)。"""
