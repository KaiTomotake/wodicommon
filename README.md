# wodicommon

WOLF RPGエディター(ウディタ)のコモンイベントを、Pythonから生成するライブラリです。`CommonEvent.dat` を直接読み書きするため、エディタを起動せずに、コモンイベントの追加や置き換えができます。

個人が作成した非公式のライブラリです。WOLF RPGエディターの作者・公式サイトとは関係ありません。

```python
from wodicommon import CommonEvent, CommonEventFile

add = CommonEvent("足し算")
a = add.num_arg("数値A")
b = add.num_arg("数値B")
total = add.var("合計")
add.set(total, a + b)
add.returns(total)

show = CommonEvent("合計を表示")
total = show.var("合計")
show.call(add, 3, 8, into=total)
with show.if_(total >= 10):
    show.message(f"合計は{total}です。\n10以上です。")
with show.else_():
    show.message(f"合計は{total}です。\n10未満です。")

path = "Data/BasicData/CommonEvent.dat"
events = CommonEventFile.load(path)
events.put(add)
events.put(show)
events.save(path)
```

## 対応環境

- Python 3.13以降(ほかのライブラリは不要)
- WOLF RPGエディター Ver3.739(無料版)で作った、暗号化されていない `CommonEvent.dat`

ほかのバージョンとプロ版では確認していません。

## インストール

```
pip install git+https://github.com/kaitomotake/wodicommon.git
```

## 使う前に

- **エディタを閉じてから保存してください。** 開いたままだと、エディタ側の保存で上書きされます。
- **プロジェクトのバックアップを取ってください。** `save` は最初の上書きのときだけ、元のファイルを `CommonEvent.dat.bak` に残します。`.bak` がすでにあれば、新しくは作りません。

## ファイルの読み書き

| 書き方 | 内容 |
|---|---|
| `CommonEventFile.load(path)` | 読み込む |
| `CommonEventFile([ev, ...])` | 新しく作る |
| `events.put(ev)` | 同じ名前のイベントを置き換える。なければ末尾に追加する |
| `events.add(ev)` | 末尾に追加する。同じ名前があればエラー |
| `events["名前"]`、`events[番号]` | 取り出す。取り出したイベントには続きを書き足せる |
| `events.save(path)` | 保存する |

保存時に、`with` の付け忘れがないかと、このライブラリで作ったイベントの呼び出し先とラベルが存在するかを確認し、問題があれば `EventError` になります。

## 変数

| 書き方 | 変数 |
|---|---|
| `ev.num_arg("名前")`、`ev.text_arg("名前")` | 数値の引数、文字列の引数(各5個まで) |
| `ev.var("名前")`、`ev.text("名前")` | 数値、文字列のコモンセルフ変数。空いている番号が割り当てられる |
| `cself(10)` | コモンセルフ変数を番号で指定 |
| `var(3)`、`var(3, 1)`、`text_var(3)` | 通常変数、予備変数1、文字列変数 |
| `system_var(5)`、`system_text(5)`、`map_self(0)` | システム変数、システム文字列、呼び出し元のセルフ変数 |
| `udb(1, 2, 3)`、`cdb(1, 2, 3)`、`sdb(1, 2, 3)` | ユーザーDB、可変DB、システムDBの値(タイプ、データ、項目の番号)。文字列の項目なら `text=True` を付ける |
| `reference(9180000)` | 変数呼び出し値を直接指定 |

- 変数をf文字列に入れると、`\cself[10]` などの特殊文字になります。
- 文字列のコモンセルフ変数は、文字列の引数と合わせて5個までです。

## 計算

| 書き方 | 内容 |
|---|---|
| `ev.set(n, a * 2 + 1)` | 計算して代入する。`+ - * / % & \| ^ <<` が使える。割り算は小数点以下を切り捨て |
| `ev.add(n, 5)` | 足す。`sub` `mul` `div` `mod` もある |
| `ev.set(n, random(1, 6))` | 1~6の乱数を代入する |
| `ev.set(n, 300, how="sin")` | 30.0度のsinを1000倍した値を代入する |
| `ev.set(name, "勇者")` | 文字列変数に代入する |

3項以上の式は、代入先に途中結果を置く複数のコマンドになります。その方法で計算できない式は `EventError` になります。

## 条件分岐、選択肢、ループ

```python
with ev.if_(n >= 10):
    ev.message("10以上です。")
with ev.elif_(n == 5):
    ev.message("5です。")
with ev.else_():
    ev.message("それ以外です。")

with ev.if_(name.contains("勇")):
    ev.message("「勇」を含みます。")

with ev.choice(["はい", "いいえ"], cancel=1) as c:
    with c.option(0):
        ev.message("「はい」が選ばれました。")
    with c.option(1):
        ev.message("「いいえ」が選ばれたか、キャンセルされました。")

with ev.loop(3):
    ev.wait(60)
```

- `if_`、`elif_`、`else_`、`choice`、`option`、`loop` には、必ず `with` を付けてください。付け忘れると、保存時に `EventError` になります。
- Pythonの `if`、`and`、`or` は、ゲーム中の値を使う条件には使えません。「かつ」は `if_` の入れ子で書きます。
- `elif_` は、`if_` と合わせて4個までです。
- 文字列の条件には、`==`、`!=`、`contains`、`not_contains`、`startswith` が使えます。

## DB、起動条件、動作指定

`Db`、`Trigger`、`Route`、`Direction`、`HERO` も `wodicommon` から読み込みます。

```python
ev.db_read(name, Db.USER, "武器", n, "武器の名前")
ev.db_write(Db.VARIABLE, "パーティー情報", 0, "所持金", 100, how="+=")
ev.run_when(Trigger.PARALLEL, var(0) == 1)
ev.move_route(HERO, Route().move(Direction.DOWN, 3).wait(30), wait=True)
```

DBのタイプ、データ、項目は、番号でも名前でも指定できます。

## メソッドの一覧

| 分類 | メソッド |
|---|---|
| 文章 | `message` `comment` `debug` `clear_debug` |
| 分岐 | `if_` `elif_` `else_` `choice` |
| ループと制御 | `loop` `break_` `continue_` `label` `goto` `exit` `wait` `go_to_title` `end_game` |
| 数値 | `set` `add` `sub` `mul` `div` `mod` `fill` `angle` |
| 文字列 | `set` `append_text` `copy_line` `cut_line` `cut_char` `replace_text` `remove_text` `keep_until` `keep_after` `read_file` `write_file` `list_files` |
| DB | `db_read` `db_write` `db_data_count` `db_field_count` `db_type_name` `db_data_name` `db_field_name` |
| 呼び出し | `call` `call_id` `returns` |
| 入力と情報 | `key_input` `keyboard` `get_character` `get_tile` `get_system` `get_picture` |
| ピクチャ | `show_picture` `show_text` `show_window` `move_picture` `erase_picture` |
| 音 | `play_bgm` `play_bgs` `play_se` `stop_bgm` `stop_bgs` |
| 画面とマップ | `tone` `effect` `teleport` `move_route` `wait_move` |
| セーブ | `save_game` `load_game` |
| 起動条件 | `run_when` |

引数の説明はdocstringにあります。`help(CommonEvent.show_picture)` のようにして読めます。

## メソッドのないコマンド

`raw` で、コマンドのコード番号と引数を直接書きます。引数の正しさは確認されません。

```python
ev.raw(241, [3])
```

これはチップセットを3番に切り替えるコマンドです。番号と引数は、同じコマンドをエディタで作って保存し、読み込んで表示すると分かります。

```python
print(CommonEventFile.load(path)["イベント名"].to_text())
```

## 注意

- コモンイベントの番号は並び順で決まります。途中のイベントを消すと後ろの番号がずれ、番号で呼び出している箇所が別のイベントを指します。
- `call("名前", ...)` のように文字列で呼び出すときは、引数を省かないでください。省いた引数には前回の値が残ります。`call(ev, ...)` なら、呼び出しを書いた時点で `ev` にある引数の初期値が補われます。
- `fill` で書き込む変数は、`fill` の後に呼んだ `var` では避けて割り当てられますが、先に `var` で割り当てた変数は避けられません。`fill` を先に書くか、`ev.fill(ev.var("配列", 90), 10, 0)` のように先頭の番号を離して指定してください。
- 数値の引数に書ける定数は999999までです。それ以上は変数の指定と解釈されるため、エラーになります。`set` の右辺だけは、もっと大きい定数も使えます。
- 音、場所移動、動作指定、エフェクト、色調変更、キー入力、セーブとロードのコマンドは、エディタで正しく表示されることだけを確認しています。ゲーム中の動作は確認していません。

## ライセンス

[MIT License](LICENSE)
