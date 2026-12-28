# 部品データの書式

`parts/<部品 id>.yaml` に 1 部品 1 ファイルで書く。ファイル名と `id` を一致させる。
id は「メーカー_型番」（`dynamixel_xl330`）、ネジは仕様（`screw_m3x10_tapping`）を基本にする。

```yaml
id: raspberry_pi_zero_2w
name: Raspberry Pi Zero 2 W
category: board
size: [65.0, 30.0, 5.0]          # 幅 X, 奥行き Y, 高さ Z (mm)。ネジは [呼び径, 呼び径, 首下長さ]
mount_holes:                     # 部品の最小コーナーからの穴中心
  [[3.5, 3.5], [61.5, 3.5], [3.5, 26.5], [61.5, 26.5]]
hole_dia: 2.75
connectors:
  - name: micro_usb_power
    pos: [54.0, 0.0, 2.5]        # コネクタ中心
    size: [8.0, 3.0]             # 開口の幅・高さ
    face: "-y"                   # 外向き方向
    depth: 15.0                  # ケーブル挿抜に必要な空間
confidence: datasheet
source: https://...              # datasheet なら必須
datasheet: datasheets/rpi/zero2w.pdf   # 保存した図面（任意）
shape: parts.xl330:body          # 実形状モデル（任意）"<module>:<関数>"
note: 高さ 5.0 は実装部品込みの概算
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
| `board` | マイコン |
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

## 図の種別

| 種別 | 何を描くか | いつ |
|---|---|---|
| 実形状 | `shape:` が指すソリッドの投影 | `shape:` がある |
| 略図 | 呼び径と首下長さのみ | `category: fastener` |
| 外形近似 | `size` の直方体。`mount_holes` があれば穴も開ける | 上記以外 |

コネクタの開口が面に収まらない場合は、仕様表に警告が出る。`face` か開口寸法を見直す。
