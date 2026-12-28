# hardware-design

ハードウェアの部品リストを管理するリポジトリ。部品の寸法と出典、プロジェクトごとの
部品表を YAML で持ち、三面図つきの HTML カタログにまとめる。

**筐体やブラケットの CAD 設計は扱わない。** 以前の設計コード（変換ハブ、カメラケース、
スタックチャン外形）は git 履歴のコミット `a474a28` にある。

## 構成

```
parts/          部品ライブラリ。1 部品 1 YAML（＋図に使う実形状モデルの .py）
                寸法・出典はここだけが持ち、プロジェクトは use: で参照する
projects/       プロジェクト別の部品表（projects/<name>/bom.yaml）
docs/           生成した HTML カタログ
datasheets/     寸法の根拠にした公式図面・データシートの現物
pen_robo/       ホイール脚ロボットのハードウェア仕様書（部品リスト概算を含む）
hwlib/
  library.py      部品ライブラリの読み込み
  bom.py          部品表の読み込みと検証
  drawing.py      三面図（第三角法）の SVG 生成
  bom_catalog.py  HTML カタログの生成
tests/          hwlib と部品データのテスト
.claude/skills/hardware-design/   部品リスト管理のスキル
```

## 部品表の書き方

```yaml
# projects/my_case/bom.yaml
project: my_case
title: カメラケース              # カタログの見出し（任意）
summary: 据置カメラの部品。       # カタログの概要（任意）

components:
  - use: raspberry_pi_zero_2w    # parts/raspberry_pi_zero_2w.yaml の寸法・出典を使う
    id: pi_zero                  # このプロジェクトでの呼び名
    clearance: 2.0
    retention: M2.6 タッピングネジ x4

excluded:                        # 不要なカテゴリとその理由
  actuator: 可動部を持たない
```

`bom.yaml` に書けるのは「どう使うか」だけ。寸法・取付穴・コネクタ・出典を
プロジェクト側に書くとエラーになる。これで同じ部品の寸法が散らばらない。

書式の詳細は [references/bom.md](.claude/skills/hardware-design/references/bom.md)。

## 使い方

```bash
uv sync
uv run pytest                       # 部品データと部品表の検証
uv run python -m hwlib.bom_catalog  # docs/bom_catalog.html を生成
```

**部品や部品表を変えたら、カタログを作り直して一緒にコミットする。**
`parts/` と全プロジェクトが生成対象なので、新しいファイルは置くだけで載る。

`--fragment` を付けると `<style>` と `<main>` だけを出力する（Artifact などに貼る用）。

## カタログの図

図は build123d で部品の形状を投影して作る。出所は 3 種類あり、カードに明示する。

- **実形状** — 部品ファイルの `shape:` が指す実形状モデル（図面・実測に基づく）
- **外形近似** — `size` から作った直方体。取付穴が分かっていれば穴も開ける
- **略図** — 締結部品。呼び径と首下長さのみ
