# hardware-design

ハードウェアの部品表を管理するリポジトリ。部品の寸法と出典を YAML で持ち、
カテゴリ別・三面図つきの HTML にまとめる。

**プロジェクトごとの情報や、筐体の CAD 設計は扱わない。** 以前の設計コードと
プロジェクト別の部品表は、git 履歴のコミット `a474a28` にある。

## 構成

```
parts/          部品データ。1 部品 1 YAML（＋図に使う形状モデルの .py）
docs/           生成した HTML の部品表（bom_catalog.html）と、登録・設計の注意点
datasheets/     寸法の根拠にした公式図面・データシートの現物
hwlib/          部品データの検証と HTML の生成
tests/          hwlib と部品データのテスト
pen_robo/       ホイール脚ロボットのハードウェア仕様書
.claude/skills/hardware-design/   部品表管理のスキル
```

## 先に読む文書

| 作業 | 文書 |
|---|---|
| ロボットを設計する | [docs/robot_design_notes.md](docs/robot_design_notes.md)（3D プリンタ、クリアランス、設計の手順）と、部品表の「設計上の注意」 |
| 部品を登録・修正する | [docs/part_registration_notes.md](docs/part_registration_notes.md) |

## 使い方

```bash
uv sync
uv run pytest                       # 部品データの検証
uv run python -m hwlib.bom_catalog  # docs/bom_catalog.html を生成
```

部品を追加するときは `parts/<部品 id>.yaml` を置く。書式は
[references/parts.md](.claude/skills/hardware-design/references/parts.md)。
**部品を変えたら、HTML を作り直して一緒にコミットする。**

`--fragment` を付けると `<style>` と `<main>` だけを出力する（Artifact などに貼る用）。
