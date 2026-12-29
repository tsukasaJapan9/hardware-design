"""部品表（HTML）の生成。

`parts/*.yaml` を読み、カテゴリごとの一覧と三面図つきのカードを 1 枚の HTML にまとめる。

図は部品の形状を build123d で投影したもの（hwlib.drawing）。形状の出所は
2 通りあり、カードに明示する。

  形状モデル shape: が指すソリッド。何に基づくかは shape_basis: に書く
  外形近似   size から作った直方体

使い方:
    uv run python -m hwlib.bom_catalog              # docs/bom_catalog.html に出力
    uv run python -m hwlib.bom_catalog --fragment   # body 断片のみ（Artifact 用）

生成物だが、部品を変えたときの差分を追うためリポジトリに残す。
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

from hwlib.drawing import Mark, hole_svg, screw_svg, three_view_svg
from hwlib.library import BASIS, CATEGORIES, CONFIDENCE, WEIGHT_BASIS, Component, Connector, load_parts, load_shape

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "docs" / "bom_catalog.html"

CONFIDENCE_LABEL = {
    "datasheet": "データシート", "measured": "実測", "user_provided": "ユーザ指定",
    "design": "設計値", "provisional": "暫定",
}

FACE_LABEL = {
    "+x": "右面 (+X)", "-x": "左面 (-X)", "+y": "背面 (+Y)",
    "-y": "前面 (-Y)", "+z": "上面 (+Z)", "-z": "底面 (-Z)",
}


def esc(text: str) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def fmt(value: float) -> str:
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return text or "0"


# --- 形状 ---------------------------------------------------------------


@dataclass(frozen=True)
class Drawing:
    """1 部品ぶんの図と、その図が何に基づくか。

    outline は図に描かれた外形 (W, D, H)。部品の size と一致しないことがある
    （形状モデルが size の直方体に入らない突起を持つ場合など）ため、
    食い違うときはカードに両方を出して読み手が誤解しないようにする。
    """

    svg: str
    kind: str  # "形状モデル" / "外形近似"
    basis: str
    outline: tuple[float, float, float] | None = None


def face_extent(component: Component, face: str) -> tuple[float, float]:
    """コネクタが載る面の寸法 (幅, 高さ)。面内の 2 軸を size から取る。"""
    w, d, h = component.size
    return {"x": (d, h), "y": (w, h), "z": (w, d)}[face[-1]]


def connector_fits(component: Component, connector: Connector) -> bool:
    """コネクタ開口がその面に収まるか。

    収まらない場合は部品データの食い違い（面の取り違えなど）を疑う。
    図では枠を描かず、仕様表に警告を出す。
    """
    fw, fh = face_extent(component, connector.face)
    cw, ch = connector.size
    return cw <= fw + 1e-6 and ch <= fh + 1e-6


def connector_marks(component: Component, part) -> list[Mark]:
    """コネクタの印。部品データの座標を、形状モデルの座標に直す。"""
    low = part.bounding_box().min
    base = [getattr(low, axis) + o for axis, o in zip("XYZ", component.origin)]
    return [
        Mark(label=c.name, face=c.face, pos=tuple(p + b for p, b in zip(c.pos, base)),
             size=c.size, outline=connector_fits(component, c))
        for c in component.connectors
    ]


def draw(component: Component) -> Drawing:
    """部品 1 点の図を作る。形状モデルがあればそれを、無ければ size の直方体を描く。"""
    if component.shape:
        part = load_shape(component.shape)()
        if component.category == "fastener":
            nominal, _, length = component.size
            return Drawing(screw_svg(part, nominal, length), "形状モデル", component.shape_basis)
        size = part.bounding_box().size
        return Drawing(
            three_view_svg(part, marks=connector_marks(component, part)), "形状モデル", component.shape_basis,
            (size.X, size.Y, size.Z),
        )

    part = component.mock()
    return Drawing(three_view_svg(part, marks=connector_marks(component, part)),
                   "外形近似", "size から作った直方体")


# --- HTML ---------------------------------------------------------------


def confidence_badge(component: Component) -> str:
    tone = "warn" if component.confidence == "provisional" else "ok"
    return f'<span class="badge {tone}">{CONFIDENCE_LABEL[component.confidence]}</span>'


def weight_text(component: Component) -> str:
    """1 個の重量。未記入は「—」。"""
    if component.weight is None:
        return "—"
    return f"{fmt(component.weight)} g"


def stock_text(component: Component) -> str:
    """手持ちの数。セット品はセット数。未記入は「—」。"""
    if component.stock is None:
        return "—"
    if isinstance(component.stock, str):
        return component.stock
    return f"{component.stock} {'セット' if component.variants else '個'}"


def basis_badge(basis: str) -> str:
    if basis == "read":
        return '<span class="badge warn">要確認・読み取り値</span>'
    return f'<span class="badge ok">{BASIS[basis]}</span>'


def design_notes_html(component: Component) -> str:
    """設計上の注意。この部品を組み込む設計で守ること。"""
    if not component.design_notes:
        return ""
    items = "".join(f"<li>{esc(item)}</li>" for item in component.design_notes)
    return f"""
  <div class="design-notes"><strong>設計上の注意</strong><ul>{items}</ul></div>"""


def check_html(component: Component) -> str:
    """要確認の項目。設計に使う前に何を測る・確かめるか。"""
    if not component.check:
        return ""
    items = "".join(f"<li>{esc(item)}</li>" for item in component.check)
    return f"""
  <div class="check"><strong>要確認</strong><ul>{items}</ul></div>"""


def spec_rows(component: Component, drawing: Drawing) -> str:
    """部品の仕様。"""
    w, d, h = component.size

    rows: list[tuple[str, str]] = [
        ("外形寸法", f"W {fmt(w)} × D {fmt(d)} × H {fmt(h)} mm"),
        (
            "寸法の信頼度",
            f'{confidence_badge(component)}'
            f'<span class="muted"> {esc(CONFIDENCE[component.confidence])}</span>',
        ),
        (
            "重量",
            f"{weight_text(component)}"
            + (f'<span class="muted">（{WEIGHT_BASIS[component.weight_basis]}、1 個あたり）</span>'
               if component.weight is not None else ""),
        ),
        ("手持ち", stock_text(component)),
        ("図の種別", f'<span class="badge kind">{drawing.kind}</span>'
                     f'<span class="muted"> {esc(drawing.basis)}</span>'),
    ]

    if component.variants:
        items = "".join(
            f"<li>{esc(v.name)}"
            f"{': 長さ ' + ' / '.join(fmt(n) for n in v.lengths) + ' mm' if v.lengths else ''}"
            f'<span class="muted">（{esc(v.count)}）</span></li>'
            for v in component.variants
        )
        rows[0] = ("セットの内訳", f'<ul class="conn">{items}</ul>')

    # 図の外形が size の直方体と食い違う場合は、その差を明示する
    if drawing.outline and any(
        abs(a - b) > 0.05 for a, b in zip(drawing.outline, component.size)
    ):
        ow, od, oh = drawing.outline
        rows.append(
            ("図上の外形", f"W {fmt(ow)} × D {fmt(od)} × H {fmt(oh)} mm"
                           f'<span class="muted"> 端子などの突起を含む</span>')
        )

    if component.connectors:
        items = []
        for i, c in enumerate(component.connectors, start=1):
            warn = ""
            if not connector_fits(component, c):
                fw, fh = face_extent(component, c.face)
                warn = (
                    f'<div class="inline-warn">開口 {fmt(c.size[0])} × {fmt(c.size[1])} mm が'
                    f"{FACE_LABEL.get(c.face, c.face)}（{fmt(fw)} × {fmt(fh)} mm）に収まらない。"
                    "部品データの face か開口寸法を要確認（図では枠を描かず位置だけ示す）</div>"
                )
            items.append(
                f'<li><span class="num">{i}</span> {esc(c.name)} {basis_badge(c.basis)}'
                f'<div>中心 ({", ".join(fmt(v) for v in c.pos)}) mm</div>'
                f'<span class="muted">{FACE_LABEL.get(c.face, c.face)} / '
                f"開口 {fmt(c.size[0])} × {fmt(c.size[1])} mm"
                f"{f' / 挿抜空間の目安 {fmt(c.depth)} mm' if c.depth else ''}</span>{warn}</li>"
            )
        rows.append(("コネクタ開口", f'<ul class="conn">{"".join(items)}</ul>'))
    if component.source:
        rows.append(("出典", f'<a href="{esc(component.source)}">{esc(component.source)}</a>'))
    if component.datasheet:
        rows.append(("図面", f"<code>{esc(component.datasheet)}</code>"
                             '<span class="muted"> リポジトリに保存した現物</span>'))

    return "".join(
        f'<tr><th>{key}</th><td>{value}</td></tr>' for key, value in rows
    )


def card_html(component: Component) -> str:
    """部品 1 点のカード（三面図＋仕様）。"""
    drawing = draw(component)
    note = f'<p class="note">{esc(component.note)}</p>' if component.note else ""
    return f"""
<article class="card" id="part--{esc(component.id)}">
  <header class="card-head">
    <h3>{esc(component.name)}</h3>
    <code>{esc(component.id)}</code>
  </header>
  <div class="card-body">
    <figure class="drawing">{drawing.svg}</figure>
    <div class="spec">
      <table>{spec_rows(component, drawing)}</table>
      {note}
    </div>
  </div>{design_notes_html(component)}{screw_holes_html(component)}{check_html(component)}
</article>"""


def screw_holes_html(component: Component) -> str:
    """ネジ穴の座標表と位置図。穴のある面の向き（図）ごとに分ける。

    同じ座標の穴（表と裏など）は、図では記号をまとめて示す。
    """
    blocks = []
    for axis, view, (u, v) in (("z", "top", "XY"), ("x", "right", "YZ"), ("y", "front", "XZ")):
        groups = [g for g in component.screw_holes if g.face[-1] == axis]
        if not groups:
            continue
        rows, labels, dias = [], {}, {}
        for group in groups:
            for i, (x, y) in enumerate(group.positions, start=1):
                label = f"{group.label}{i}"
                labels.setdefault((x, y), []).append(label)
                dias[(x, y)] = max(group.dia, dias.get((x, y), 0.0))
                head = (
                    f'<td rowspan="{len(group.positions)}">{esc(group.name)} '
                    f"{basis_badge(group.basis)}"
                    f'<div class="muted">{FACE_LABEL[group.face]}<br>{esc(group.screw)}<br>'
                    f"{esc(group.spec)}</div></td>"
                    if i == 1 else ""
                )
                rows.append(f"<tr>{head}<td>{label}</td>"
                            f'<td class="num-cell">{x:.2f}</td>'
                            f'<td class="num-cell">{y:.2f}</td></tr>')
        holes = [(" / ".join(names), x, y, dias[(x, y)]) for (x, y), names in labels.items()]
        iu, iv = "XYZ".index(u), "XYZ".index(v)
        svg = hole_svg(
            load_shape(component.shape)(), view, holes,
            offset=(component.origin[iu], component.origin[iv]),
            size=(component.size[iu], component.size[iv]),
            from_below=axis == "z" and all(g.face == "-z" for g in groups),
        )
        blocks.append(f"""
  <div class="card-body holes">
    <figure class="drawing">{svg}</figure>
    <table class="hole-table">
      <thead><tr><th>ネジ穴</th><th>記号</th><th>{u} [mm]</th><th>{v} [mm]</th></tr></thead>
      <tbody>{"".join(rows)}</tbody>
    </table>
  </div>""")
    return "".join(blocks)


def category_html(category: str, components: list[Component]) -> str:
    """1 カテゴリぶんの一覧表とカード。"""
    rows = []
    for c in components:
        w, d, h = c.size
        rows.append(
            f'<tr><td><a href="#part--{esc(c.id)}">{esc(c.name)}</a></td>'
            f"<td><code>{esc(c.id)}</code></td>"
            f'<td class="num-cell">{fmt(w)} × {fmt(d)} × {fmt(h)}</td>'
            f'<td class="num-cell">{weight_text(c)}</td>'
            f'<td class="num-cell">{stock_text(c)}</td>'
            f"<td>{confidence_badge(c)}</td>"
            f'<td>{f'<span class="badge warn">{len(c.check)} 件</span>' if c.check else "—"}</td></tr>'
        )
    return f"""
<section class="category" id="category--{category}">
  <h2>{CATEGORIES[category]}</h2>
  <div class="scroll">
  <table class="list">
    <thead><tr><th>部品名</th><th>部品 id</th>
    <th>W × D × H [mm]</th><th>重量</th><th>手持ち</th><th>寸法の信頼度</th><th>要確認</th></tr></thead>
    <tbody>{"".join(rows)}</tbody>
  </table>
  </div>
  {"".join(card_html(c) for c in components)}
</section>"""


LEGEND = """
<section class="legend">
  <h2>図の読み方</h2>
  <div class="legend-grid">
    <div>
      <h3>投影法</h3>
      <p>第三角法。左下が正面図（-Y から見る）、その上が平面図（+Z から見下ろす）、
      右が右側面図（+X から見る）。</p>
    </div>
    <div>
      <h3>線種</h3>
      <ul class="linekey">
        <li><svg width="42" height="10"><line class="edge" x1="2" y1="5" x2="40" y2="5"/></svg> 見える稜線</li>
        <li><svg width="42" height="10"><line class="hidden" x1="2" y1="5" x2="40" y2="5"/></svg> 隠れた稜線</li>
        <li><svg width="42" height="10"><line class="dim" x1="2" y1="5" x2="40" y2="5"/></svg> 寸法（mm）</li>
        <li><svg width="42" height="10"><rect class="mark" x="2" y="1" width="38" height="8"/></svg> コネクタ開口</li>
      </ul>
    </div>
    <div>
      <h3>寸法</h3>
      <p>W（幅 X）・D（奥行き Y）・H（高さ Z）を 1 回ずつ記入。単位は mm。</p>
    </div>
    <div>
      <h3>図の種別</h3>
      <ul>
        <li><span class="badge kind">形状モデル</span> 図面などを基に細部まで作った形。根拠は部品ごとに記載</li>
        <li><span class="badge kind">外形近似</span> 外形寸法から作った直方体</li>
      </ul>
    </div>
    <div>
      <h3>座標と要確認</h3>
      <p>座標の原点は、その図で見た部品の左下の角（図の青い点）。<span class="badge warn">要確認</span> は
      図から読み取った値などで、設計に使う前に現物で測る。</p>
    </div>
  </div>
</section>"""


CSS = """
:root {
  --bg: #f6f7f9; --panel: #ffffff; --ink: #1a1d21; --muted: #6b7280;
  --line: #d8dce2; --edge: #1f2933; --hidden: #9aa3ad; --dim: #c0392b;
  --mark: #2563eb; --accent: #1f6feb; --warn-bg: #fff4e5; --warn-ink: #92400e;
  --ok-bg: #eaf3ff; --ok-ink: #1e4d91; --kind-bg: #eef0f3; --kind-ink: #454b54;
  --fill: #e9ecef;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --bg: #14171a; --panel: #1c2024; --ink: #e6e8ea; --muted: #98a1ac;
    --line: #2f353c; --edge: #d7dde3; --hidden: #6d7681; --dim: #ff8a75;
    --mark: #6ea8ff; --accent: #79b8ff; --warn-bg: #3a2c14; --warn-ink: #f0c274;
    --ok-bg: #16283f; --ok-ink: #9dc4f5; --kind-bg: #262b31; --kind-ink: #b6bec7;
    --fill: #2a3037;
  }
}
:root[data-theme="dark"] {
  --bg: #14171a; --panel: #1c2024; --ink: #e6e8ea; --muted: #98a1ac;
  --line: #2f353c; --edge: #d7dde3; --hidden: #6d7681; --dim: #ff8a75;
  --mark: #6ea8ff; --accent: #79b8ff; --warn-bg: #3a2c14; --warn-ink: #f0c274;
  --ok-bg: #16283f; --ok-ink: #9dc4f5; --kind-bg: #262b31; --kind-ink: #b6bec7;
  --fill: #2a3037;
}

body {
  margin: 0; padding: 0 20px 80px;
  background: var(--bg); color: var(--ink);
  font-family: "Hiragino Sans", "Noto Sans JP", "Yu Gothic", Meiryo, system-ui, sans-serif;
  line-height: 1.7; font-size: 15px;
}
main { max-width: 1080px; margin: 0 auto; }
h1 { font-size: 1.7rem; margin: 40px 0 6px; letter-spacing: .02em; text-wrap: balance; }
h2 { font-size: 1.2rem; margin: 0 0 10px; text-wrap: balance; }
h3 { font-size: 1rem; margin: 0 0 6px; text-wrap: balance; }
nav { display: flex; flex-wrap: wrap; gap: 6px 18px; margin: 0 0 24px; }
a { color: var(--accent); }
a:focus-visible, summary:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px;
  border-radius: 2px; }
code { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: .88em; }
.muted { color: var(--muted); font-weight: normal; }
.scroll { overflow-x: auto; }

section { background: var(--panel); border: 1px solid var(--line); border-radius: 10px;
  padding: 20px 22px; margin: 0 0 22px; }

table { border-collapse: collapse; width: 100%; }
.list { font-size: .9rem; min-width: 720px; }
.list th, .list td { text-align: left; padding: 7px 8px; border-bottom: 1px solid var(--line); }
.list th:first-child, .list td:first-child { padding-left: 0; }
.list thead th { color: var(--muted); font-weight: 600; white-space: nowrap; }
.num-cell { white-space: nowrap; font-variant-numeric: tabular-nums; }

.category .list { margin-bottom: 20px; }
.card { border: 1px solid var(--line); border-radius: 8px; margin: 0 0 18px;
  background: var(--panel); overflow: hidden; }
.card-head { padding: 12px 16px; border-bottom: 1px solid var(--line); }
.card-head h3 { margin: 0; font-size: 1.02rem; }
.card-body { display: grid; grid-template-columns: minmax(0, max-content) minmax(300px, 1fr);
  gap: 4px 18px; padding: 14px 16px 18px; align-items: start; }
.drawing { margin: 0; overflow-x: auto; }
.spec table th { text-align: left; vertical-align: top; white-space: nowrap;
  color: var(--muted); font-weight: 600; font-size: .84rem; padding: 5px 12px 5px 0; }
.spec table td { vertical-align: top; font-size: .88rem; padding: 5px 0;
  border-bottom: 1px solid var(--line); word-break: break-word;
  font-variant-numeric: tabular-nums; }
.spec table tr:last-child td { border-bottom: none; }
.note { font-size: .85rem; color: var(--muted); margin: 12px 0 0;
  border-left: 2px solid var(--line); padding-left: 10px; white-space: pre-line; }
ul.conn { margin: 0; padding-left: 0; list-style: none; }
ul.conn li { margin-bottom: 3px; }
.inline-warn { background: var(--warn-bg); color: var(--warn-ink); border-radius: 4px;
  padding: 5px 8px; margin: 4px 0 8px; font-size: .82rem; line-height: 1.5; }
.list td:last-child, .list th:last-child { padding-right: 0; }
.num { display: inline-block; width: 16px; height: 16px; line-height: 16px; text-align: center;
  border-radius: 50%; background: var(--mark); color: #fff; font-size: .7rem; margin-right: 5px; }

.badge { display: inline-block; font-size: .74rem; padding: 1px 8px; border-radius: 4px;
  background: var(--ok-bg); color: var(--ok-ink); white-space: nowrap; }
.badge.warn { background: var(--warn-bg); color: var(--warn-ink); }
.badge.kind { background: var(--kind-bg); color: var(--kind-ink); }

.legend-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
  gap: 18px; font-size: .88rem; }
.legend-grid p, .legend-grid ul { margin: 0; }
.legend-grid ul { padding-left: 18px; }
ul.linekey { list-style: none; padding: 0; }
ul.linekey li { display: flex; align-items: center; gap: 8px; }

/* 図 */
svg.tv { max-width: 100%; height: auto; display: block; }
.edge { fill: none; stroke: var(--edge); stroke-width: 1.4; stroke-linejoin: round; }
.edge.fill { fill: var(--fill); }
.hidden { fill: none; stroke: var(--hidden); stroke-width: 1; stroke-dasharray: 5 3; }
.dim { stroke: var(--dim); fill: var(--dim); stroke-width: .8; }
.ext { stroke: var(--dim); stroke-width: .5; opacity: .65; }
.dimtext { fill: var(--dim); font-size: 11px; font-family: ui-monospace, Menlo, monospace; }
.viewlabel { fill: var(--muted); font-size: 11px; }
.note-svg, svg .note { fill: var(--muted); font-size: 10px; }
.scalebar { stroke: var(--muted); stroke-width: 1; }
.center { stroke: var(--hidden); stroke-width: .7; stroke-dasharray: 9 2 2 2; }
.mark { fill: none; stroke: var(--mark); stroke-width: 1.2; stroke-dasharray: 4 2; }
.marknum { fill: var(--mark); }
.holemark { fill: none; stroke: var(--mark); stroke-width: 1.4; }
.holelabel { fill: var(--mark); font-size: 13px; font-weight: 600;
  paint-order: stroke; stroke: var(--panel); stroke-width: 3px; }
.design-notes { margin: 0 16px 16px; padding: 10px 14px; border-radius: 6px; font-size: .92rem;
  border: 1px solid var(--mark); }
.design-notes ul { margin: 4px 0 0; padding-left: 20px; }
.check { margin: 0 16px 16px; padding: 10px 14px; border-radius: 6px; font-size: .88rem;
  background: var(--warn-bg); color: var(--warn-ink); }
.check ul { margin: 4px 0 0; padding-left: 20px; }
.holes { border-top: 1px solid var(--line); }
.hole-table { font-size: .88rem; }
.hole-table th, .hole-table td { text-align: left; vertical-align: top; padding: 5px 8px;
  border-bottom: 1px solid var(--line); }
.hole-table thead th { color: var(--muted); white-space: nowrap; }
.marknumtext { fill: #fff; font-size: 10px; }

@media (max-width: 780px) {
  .card-body { grid-template-columns: 1fr; }
}
"""


def build_body(parts: dict[str, Component]) -> str:
    """部品のあるカテゴリだけを CATEGORIES の順に並べる。"""
    grouped = {
        category: [c for c in parts.values() if c.category == category]
        for category in CATEGORIES
    }
    grouped = {category: components for category, components in grouped.items() if components}
    nav = "".join(
        f'<a href="#category--{category}">{CATEGORIES[category]}</a>' for category in grouped
    )
    sections = "".join(category_html(cat, components) for cat, components in grouped.items())
    return f"""<main>
<h1>部品表</h1>
<nav>{nav}</nav>
{sections}
{LEGEND}
</main>"""


def build_catalog(out_path: Path = DEFAULT_OUT, *, fragment: bool = False) -> Path:
    """部品表を生成して書き出す。fragment=True なら body 断片のみ。"""
    body = build_body(load_parts())
    if fragment:
        html = f"<style>{CSS}</style>\n{body}\n"
    else:
        html = (
            "<!doctype html>\n<html lang=\"ja\">\n<head>\n"
            '<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            "<title>部品表</title>\n"
            f"<style>{CSS}</style>\n</head>\n<body>\n{body}\n</body>\n</html>\n"
        )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")
    return out_path


def main() -> None:
    fragment = "--fragment" in sys.argv
    out = DEFAULT_OUT
    if "--out" in sys.argv:
        out = Path(sys.argv[sys.argv.index("--out") + 1])
    path = build_catalog(out, fragment=fragment)
    print(f"出力しました: {path}")


if __name__ == "__main__":
    main()
