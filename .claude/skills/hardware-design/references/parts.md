# 部品データの書式

`parts/<部品 id>.yaml` に 1 部品 1 ファイルで書く。ファイル名と `id` を一致させる。
id は「メーカー_型番」（`dynamixel_xl330`）、ネジは仕様（`screw_m2x4_6_tapping_xl330`）を基本にする。

```yaml
id: maker_board_x1               # 以下は書式の例で、実在の部品ではない
name: 基板 X1
category: board
size: [65.0, 30.0, 5.0]          # 幅 X, 奥行き Y, 高さ Z (mm)。ネジは [呼び径, 呼び径, 長さ]。皿頭は全長、ほかは首下長さ
variants:                        # サイズ違いのセット品だけに書く。size は図に描く代表のサイズ
  - {name: M3 小ネジ, lengths: [6, 8, 10], count: 各 20 本}
screw_holes:                     # ネジ穴・取付穴。座標表と位置図が出る
  - label: A                     # 図での記号（A1, A2, ...）
    name: 基板の取付穴
    face: "+z"                   # 穴のある面
    screw: M2.5 のネジを通す       # 使うネジ
    spec: φ2.75 の貫通穴           # 径、深さ、座ぐり
    dia: 2.75
    basis: drawing               # 位置の根拠（下の表）
    positions: [[3.5, 3.5], [61.5, 3.5]]
connectors:
  - name: micro USB（電源）
    pos: [54.0, 0.0, 2.3]        # 中心
    size: [8.4, 2.8]             # 開口
    face: "-y"
    basis: read
    depth: 15.0                  # ケーブル挿抜に必要な空間
weight: 12.5                     # 1 個の重量 g。セット品とネジは書かなくてよい
weight_basis: measured           # 重量の根拠（下の表）。weight があれば必須
stock: 2                         # 手持ちの数。セット品はセットの数。数えていなければ「多数」。未記入は「—」と表示
confidence: datasheet
source: https://...              # datasheet なら必須
datasheet: datasheets/maker/board_x1.pdf   # 保存した図面（任意）
shape: parts.board_x1:body         # 形状モデル "<module>:<関数>"
shape_basis: 公式図面と実測        # 形が何に基づくか（shape があれば必須）
design_notes:                    # 設計上の注意。固定方法、必要な空間、ねじ込みの上限、極性など
  - 裏面のはんだが 3 mm 出るため、スペーサで浮かせる
check:                           # 要確認。設計に使う前に何を測るか
  - 端子の高さと開口の大きさ
note: 基板 65 x 30 mm
```

`id` / `name` / `category` / `size` / `confidence` は必須。上に無い項目を書くとエラーになる。
特定のプロジェクトでの使い方は `note` に書かない。

## カテゴリ

HTML はこの順に並ぶ。部品の無いカテゴリは表示しない。追加・変更は `hwlib.library.CATEGORIES`。

| キー | 表示名 |
|---|---|
| `product` | 完成品 |
| `actuator` | アクチュエータ |
| `fastener` | ネジ |
| `board` | マイコン・基板 |
| `mechanical` | 機構部品（ホイール、ハブなど） |
| `power` | 電源 |
| `sensor` | センサ |
| `wiring` | 配線 |
| `display_ui` | 表示・操作 |

## 寸法の信頼度（`confidence`）

| 値 | 意味 |
|---|---|
| `datasheet` | メーカーの図面・データシートに基づく。`source` が必須 |
| `measured` | ノギスで実測した。いつ何を測ったか `note` に残す |
| `user_provided` | ユーザが直接指定した |
| `design` | 自作部品の設計寸法 |
| `provisional` | 仮値。発注の前に実測して確定する |

## 重量と手持ちの数

`weight` は 1 個の重量（g）。根拠を `weight_basis` に書く。

| `weight_basis` | 意味 |
|---|---|
| `datasheet` | メーカーの公称値 |
| `measured` | はかりで実測 |
| `design` | 自作部品の設計値（体積と材料の密度から計算） |

重量は `note` や `design_notes` に重ねて書かない。
`stock` は手持ちの数。セット品はセットの数で、中身の本数は `variants` に書く。
数えていないが十分にあるもの（ネジなど）は `stock: 多数` と書く。

## 穴・コネクタの座標と「要確認」

**この部品表だけで、組み立てられるハードウェアを設計できることを目標にする。**
ネジ穴は、径・深さ・使うネジ・mm の座標まで載せる。

座標の原点は部品の最小コーナー（図の左下の角）。端子が基板の外へ出ている部品は、
出ている量を `origin: [0.0, 1.3, 0.0]` のように書き、基板の角を原点にする。穴の面が ±z なら (X, Y)、±x なら (Y, Z)、
±y なら (X, Z) で書く。裏側の面でも軸の向きは変えない。

| `basis` | 意味 |
|---|---|
| `drawing` | 図面に数値がある |
| `design` | 設計データ（CAD、KiCad など）の値 |
| `measured` | 実測 |
| `read` | 図の縮尺から読み取った値。HTML で「要確認」と表示される |

図面に数値が無い値、仮の値、資料どうしの食い違いは、**何を測ればよいかを `check` に書く。**
`basis: read` があるのに `check` が無いとエラーになる。実測したら値と `basis` を直し、`check` から消す。

## 図と形状モデル

**すべての部品に形状モデル（`parts/<module>.py`）を作る。** 細かさはタミヤのナロータイヤの図を
基準にし、穴・端子・ボタン・段差・継ぎ目まで描く。作図には `parts/_solid.py` を使う。

- 寸法は公式図面・設計データ・実測から取り、出所を docstring に書く
- 図面に数値が無い位置は、線の位置を縮尺から読み取ってよい。その場合は `shape_basis` に明記する
- ネジは `parts/screws.py` に関数を足す

`shape:` が無い部品は `size` の直方体で描かれ、テストが失敗する。

コネクタの開口が面に収まらない場合は、仕様表に警告が出る。`face` か開口寸法を見直す。
