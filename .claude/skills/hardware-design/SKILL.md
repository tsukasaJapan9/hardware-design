---
name: hardware-design
description: ハードウェアの部品表の管理。部品を追加・削除・修正したい、部品の寸法や出典を調べて登録したい、部品表の HTML を更新したい、といった依頼で使う。プロジェクト別の管理、筐体の CAD 設計、STL 出力は扱わない。
---

# 部品表の管理

このリポジトリは部品表だけを管理する。**プロジェクト固有の情報、筐体の CAD 設計、STL 出力は扱わない。**

| 置き場 | 内容 |
|---|---|
| `parts/<id>.yaml` | 部品の寸法・取付穴・出典 |
| `docs/bom_catalog.html` | 上から生成する、カテゴリ別・図つきの部品表 |

書式とカテゴリは `references/parts.md`。

## 1. 部品の追加

まず `parts/` に同じ部品が無いか確認する。型番が曖昧なら `AskUserQuestion` で確認する。

## 2. 寸法調査

1. 型番をもとに `WebSearch` / `WebFetch` でメーカーの機械図面・データシートを調べる
2. 得た値を `source`（出典 URL）とともに `parts/<部品 id>.yaml` に書く
3. 図面 PDF は `datasheets/` に保存し、`datasheets/README.md` に読み取れる寸法を追記する
4. **ネットで確定できない場合は、推測せずユーザにノギスでの実測を依頼する**

確認できなかった項目は書かない（例: 取付穴の位置が不明なら `mount_holes` を空にし、
その旨を `note` に残す）。

**実測を依頼するときは、測る箇所を HTML の図（Artifact）で示す。** 文章だけでは、
どこからどこまでを測るのかが伝わらない。

- 測る寸法を強調色の寸法線で描き、測らなくてよい基準寸法は淡い色で区別する
- 各寸法に、`parts/` の該当キーと現在の仮値を添える
- 小さすぎて測りにくい箇所は拡大図にする
- 複数箇所なら 1 枚にまとめ、末尾に「値の戻し方」を書く

## 3. ネジの選定

- **実在する規格品を、呼び径と長さまで指定する**
- 相手のネジ穴にねじ込み深さの上限がある場合は、超えない長さを選ぶ
- 部品に付属するネジは、呼びだけで規格を決めつけず、実物の径と長さを確認する

## 4. 検証と HTML の更新

`parts/*.yaml` を変えたら必ず行う。

```bash
uv run pytest
uv run python -m hwlib.bom_catalog     # docs/bom_catalog.html
```

生成した図は自分の目で確認する。HTML は Read では絵にならないので、
スクリーンショットを撮ってから Read する。

```bash
google-chrome --headless --disable-gpu --hide-scrollbars \
  --window-size=1150,3000 --screenshot=<スクラッチ>/catalog.png docs/bom_catalog.html
```

警告（面に収まらないコネクタ開口、暫定寸法の部品）が残っていれば、
ユーザに報告する。
