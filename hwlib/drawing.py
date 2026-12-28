"""三面図（第三角法）の SVG 生成。

部品を図面として並べるための作図モジュール。形状は build123d の
`project_to_viewport()` で投影する。手描きの近似ではなく実際のソリッドの
稜線を落とすため、図と部品の形状はずれない。

配置（第三角法）:

    平面図
    正面図  右側面図

視線と軸の対応（実測で確認済み。VIEWS の u_axis / v_axis がその対応）:
  平面図   = +Z から見下ろす。図の右 = +X、図の上 = +Y
  正面図   = -Y から見る。    図の右 = +X、図の上 = +Z
  右側面図 = +X から見る。    図の右 = +Y、図の上 = +Z

投影は「見える稜線（実線）」と「隠れた稜線（破線）」を分けて返すため、
穴や内部形状も図面として読める。

寸法は W（幅 X）・D（奥行き Y）・H（高さ Z）を 1 回ずつだけ入れる。
同じ寸法を複数の図に重複して書かないのは製図の慣習に合わせたもの。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

from build123d import Edge, GeomType, Part

# --- 投影 ---------------------------------------------------------------


@dataclass(frozen=True)
class View:
    """1 つの投影図の定義。

    direction は部品から視点へ向かう向き。u_axis / v_axis は投影後の
    図の「右方向」「上方向」に対応する部品座標系の軸。
    """

    key: str
    label: str
    direction: tuple[float, float, float]
    up: tuple[float, float, float]
    u_axis: str
    v_axis: str


VIEWS: tuple[View, ...] = (
    View("top", "平面図", (0, 0, 1), (0, 1, 0), "X", "Y"),
    View("front", "正面図", (0, -1, 0), (0, 0, 1), "X", "Z"),
    View("right", "右側面図", (1, 0, 0), (0, 0, 1), "Y", "Z"),
)

Polyline = list[tuple[float, float]]


def _sample(edge: Edge, segments: int = 48) -> Polyline:
    """稜線を折れ線にする。直線は両端だけ、曲線は細かく刻む。

    投影すると長さがほぼ 0 になる線があり、弧長で刻むと計算できない。
    曲線のパラメータを等分して点を取る。
    """
    curve = edge.geom_adaptor()
    first, last = curve.FirstParameter(), curve.LastParameter()
    count = 1 if edge.geom_type == GeomType.LINE else segments
    points = [curve.Value(first + (last - first) * i / count) for i in range(count + 1)]
    return [(p.X(), p.Y()) for p in points]


def _to_polylines(edges: Iterable[Edge], du: float, dv: float) -> list[Polyline]:
    """投影された稜線を部品座標に戻した折れ線に変換する。

    project_to_viewport() は look_at を原点とした座標を返すため、
    注記（コネクタ位置など）と重ねられるよう部品座標へ平行移動する。
    """
    return [[(u + du, v + dv) for u, v in _sample(e)] for e in edges]


def project_view(part: Part, view: View) -> tuple[list[Polyline], list[Polyline]]:
    """1 方向から投影し、(見える稜線, 隠れた稜線) を部品座標の折れ線で返す。"""
    bbox = part.bounding_box()
    center = bbox.center()
    # 遠方から見て平行投影に近づける（focus 未指定なので正射影）
    distance = max(bbox.size.X, bbox.size.Y, bbox.size.Z) * 10 + 100
    origin = tuple(
        getattr(center, axis) + d * distance
        for axis, d in zip("XYZ", view.direction)
    )
    visible, hidden = part.project_to_viewport(
        origin, view.up, (center.X, center.Y, center.Z)
    )
    du = getattr(center, view.u_axis)
    dv = getattr(center, view.v_axis)
    return _to_polylines(visible, du, dv), _to_polylines(hidden, du, dv)


# --- SVG の部品 ---------------------------------------------------------

ARROW_LEN = 6.0
ARROW_HALF = 2.2


def _fmt(value: float) -> str:
    """寸法値の表記。小数第 2 位まで、末尾の 0 は落とす。

    桁数は 部品表の仕様欄と揃える。図と表で違う丸め方をすると、
    同じ寸法が別の値に見える。
    """
    text = f"{value:.2f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def _esc(text: str) -> str:
    return (
        text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    )


def _path(points: Polyline) -> str:
    head = f"M {points[0][0]:.2f} {points[0][1]:.2f}"
    rest = " ".join(f"L {x:.2f} {y:.2f}" for x, y in points[1:])
    return f"{head} {rest}".strip()


def _arrow(tip_x: float, tip_y: float, dx: float, dy: float) -> str:
    """矢羽。(dx, dy) は矢の向く単位ベクトル。"""
    bx, by = tip_x - dx * ARROW_LEN, tip_y - dy * ARROW_LEN
    px, py = -dy * ARROW_HALF, dx * ARROW_HALF
    pts = f"{tip_x:.2f},{tip_y:.2f} {bx + px:.2f},{by + py:.2f} {bx - px:.2f},{by - py:.2f}"
    return f'<polygon class="dim" points="{pts}"/>'


def _dim_horizontal(x1: float, x2: float, y: float, ext_y: float, text: str) -> str:
    """水平寸法。ext_y は寸法補助線を引き出す図形側の Y。"""
    return "".join(
        [
            f'<line class="ext" x1="{x1:.2f}" y1="{ext_y:.2f}" x2="{x1:.2f}" y2="{y + 4:.2f}"/>',
            f'<line class="ext" x1="{x2:.2f}" y1="{ext_y:.2f}" x2="{x2:.2f}" y2="{y + 4:.2f}"/>',
            f'<line class="dim" x1="{x1:.2f}" y1="{y:.2f}" x2="{x2:.2f}" y2="{y:.2f}"/>',
            _arrow(x1, y, -1, 0),
            _arrow(x2, y, 1, 0),
            f'<text class="dimtext" x="{(x1 + x2) / 2:.2f}" y="{y - 5:.2f}" '
            f'text-anchor="middle">{_esc(text)}</text>',
        ]
    )


def _dim_vertical(y1: float, y2: float, x: float, ext_x: float, text: str) -> str:
    """垂直寸法。ext_x は寸法補助線を引き出す図形側の X。"""
    mid = (y1 + y2) / 2
    return "".join(
        [
            f'<line class="ext" x1="{ext_x:.2f}" y1="{y1:.2f}" x2="{x - 4:.2f}" y2="{y1:.2f}"/>',
            f'<line class="ext" x1="{ext_x:.2f}" y1="{y2:.2f}" x2="{x - 4:.2f}" y2="{y2:.2f}"/>',
            f'<line class="dim" x1="{x:.2f}" y1="{y1:.2f}" x2="{x:.2f}" y2="{y2:.2f}"/>',
            _arrow(x, y1, 0, -1),
            _arrow(x, y2, 0, 1),
            f'<text class="dimtext" x="{x - 5:.2f}" y="{mid:.2f}" text-anchor="middle" '
            f'transform="rotate(-90 {x - 5:.2f} {mid:.2f})">{_esc(text)}</text>',
        ]
    )


def _scale_bar(x: float, y: float, scale: float) -> str:
    """縮尺の目安。画面上の 1 mm は環境で変わるため、長さを明示した棒で示す。"""
    for length in (100, 50, 20, 10, 5, 2, 1):
        if length * scale <= 90:
            break
    px = length * scale
    return "".join(
        [
            f'<line class="scalebar" x1="{x:.2f}" y1="{y:.2f}" x2="{x + px:.2f}" y2="{y:.2f}"/>',
            f'<line class="scalebar" x1="{x:.2f}" y1="{y - 3:.2f}" x2="{x:.2f}" y2="{y + 3:.2f}"/>',
            f'<line class="scalebar" x1="{x + px:.2f}" y1="{y - 3:.2f}" '
            f'x2="{x + px:.2f}" y2="{y + 3:.2f}"/>',
            f'<text class="note" x="{x + px + 6:.2f}" y="{y + 4:.2f}">{length} mm</text>',
        ]
    )


# --- 三面図 -------------------------------------------------------------

PAD_LEFT = 54.0
PAD_RIGHT = 14.0
PAD_TOP = 22.0
PAD_BOTTOM = 46.0
GAP = 26.0  # 図と図のすきま


@dataclass(frozen=True)
class Mark:
    """図に重ねる注記（コネクタ開口など）。

    face の向きから、実寸で現れる図（正面図・平面図・右側面図）を選んで描く。
    pos は部品座標の中心、size は面内の (幅, 高さ)。
    """

    label: str
    face: str
    pos: tuple[float, float, float]
    size: tuple[float, float]
    # 開口が面からはみ出す場合は枠を描かない。図をまたいで線が伸び、
    # 別の図の形状と誤読されるため。位置だけを番号で示す。
    outline: bool = True


_FACE_VIEW = {"+x": "right", "-x": "right", "+y": "front", "-y": "front",
              "+z": "top", "-z": "top"}


def three_view_svg(
    part: Part,
    *,
    width: float = 640.0,
    max_height: float = 460.0,
    max_scale: float = 14.0,
    marks: Sequence[Mark] = (),
) -> str:
    """部品の三面図（第三角法）を SVG 文字列で返す。

    尺度は図が枠に収まるよう自動で決め、実寸が読めるよう寸法とスケールバーを添える。
    """
    bbox = part.bounding_box()
    w, d, h = bbox.size.X, bbox.size.Y, bbox.size.Z
    x0, y0, z0 = bbox.min.X, bbox.min.Y, bbox.min.Z
    x1, y1, z1 = bbox.max.X, bbox.max.Y, bbox.max.Z

    avail_w = width - PAD_LEFT - PAD_RIGHT - GAP
    avail_h = max_height - PAD_TOP - PAD_BOTTOM - GAP
    scale = min(avail_w / (w + d), avail_h / (d + h), max_scale)

    left = PAD_LEFT
    right = PAD_LEFT + w * scale + GAP
    top = PAD_TOP
    front_top = PAD_TOP + d * scale + GAP
    height = front_top + h * scale + PAD_BOTTOM
    # 図が縦で決まったときに右が大きく余らないよう、枠を中身に合わせて詰める
    # （スケールバーとその文字が入る幅は残す）
    width = min(width, max(right + d * scale + PAD_RIGHT, PAD_LEFT + 170))

    # 図面座標 (u, v)[mm] → SVG 座標[px]
    def place(view_key: str, u: float, v: float) -> tuple[float, float]:
        if view_key == "top":
            return left + (u - x0) * scale, top + (y1 - v) * scale
        if view_key == "front":
            return left + (u - x0) * scale, front_top + (z1 - v) * scale
        return right + (u - y0) * scale, front_top + (z1 - v) * scale

    out: list[str] = [
        f'<svg class="tv" viewBox="0 0 {width:.0f} {height:.0f}" '
        f'width="{width:.0f}" height="{height:.0f}" '
        f'xmlns="http://www.w3.org/2000/svg" role="img">'
    ]

    for view in VIEWS:
        visible, hidden = project_view(part, view)
        out.append(f'<g data-view="{view.key}">')
        for polyline in hidden:
            out.append(
                f'<path class="hidden" d="{_path([place(view.key, u, v) for u, v in polyline])}"/>'
            )
        for polyline in visible:
            out.append(
                f'<path class="edge" d="{_path([place(view.key, u, v) for u, v in polyline])}"/>'
            )
        out.append("</g>")

    # コネクタなどの注記。実寸で現れる図にだけ重ねる
    for i, mark in enumerate(marks, start=1):
        view_key = _FACE_VIEW.get(mark.face)
        if view_key is None:
            continue
        px, py, pz = mark.pos
        mu, mv = {
            "front": (px, pz),
            "top": (px, py),
            "right": (py, pz),
        }[view_key]
        mw, mh = mark.size
        cx, cy = place(view_key, mu, mv)
        if mark.outline:
            out.append(
                f'<rect class="mark" x="{cx - mw * scale / 2:.2f}" y="{cy - mh * scale / 2:.2f}" '
                f'width="{mw * scale:.2f}" height="{mh * scale:.2f}"/>'
            )
        out.append(f'<circle class="marknum" cx="{cx:.2f}" cy="{cy:.2f}" r="7"/>')
        out.append(
            f'<text class="marknumtext" x="{cx:.2f}" y="{cy + 3.5:.2f}" '
            f'text-anchor="middle">{i}</text>'
        )

    # 寸法（W・D・H を 1 回ずつ）
    out.append(
        _dim_horizontal(left, left + w * scale, front_top + h * scale + 22,
                        front_top + h * scale, f"W {_fmt(w)}")
    )
    out.append(
        _dim_vertical(front_top, front_top + h * scale, PAD_LEFT - 20, left, f"H {_fmt(h)}")
    )
    out.append(
        _dim_vertical(top, top + d * scale, PAD_LEFT - 20, left, f"D {_fmt(d)}")
    )

    # 図の名前
    for view, (lx, ly) in (
        (VIEWS[0], (left, top - 7)),
        (VIEWS[1], (left, front_top - 7)),
        (VIEWS[2], (right, front_top - 7)),
    ):
        out.append(f'<text class="viewlabel" x="{lx:.2f}" y="{ly:.2f}">{view.label}</text>')

    out.append(_scale_bar(left, height - 12, scale))
    out.append("</svg>")
    return "".join(out)


# --- ネジ穴の位置図 -------------------------------------------------------


def hole_svg(
    part: Part,
    view_key: str,
    holes: Sequence[tuple[str, float, float, float]],
    *,
    offset: tuple[float, float] = (0.0, 0.0),
    size: tuple[float, float] | None = None,
    from_below: bool = False,
) -> str:
    """1 つの図にネジ穴の座標を入れる。holes は (記号, 横, 縦, 穴径)。

    座標は累進寸法で示す。原点は、その図で見た外形の左下の角から offset だけ
    内側の点（端子が原点より外へ出ている部品で使う）。size は寸法を入れる外形。
    from_below は底面だけに穴がある部品用で、底面の形を上から透視した向きで描く。
    """
    view = next(v for v in VIEWS if v.key == view_key)
    if from_below:
        view = View("bottom", "底面を上から透視", (0, 0, -1), (0, 1, 0), "X", "Y")
    u_name, v_name = {"top": "XY", "front": "XZ", "right": "YZ"}[view_key]
    bbox = part.bounding_box()
    u0, v0 = getattr(bbox.min, u_name), getattr(bbox.min, v_name)
    full_w, full_d = getattr(bbox.size, u_name), getattr(bbox.size, v_name)
    w, d = size or (full_w, full_d)
    u0, v0 = u0 + offset[0], v0 + offset[1]
    scale = min(420.0 / full_w, 480.0 / full_d)
    left, top = 100.0 + offset[0] * scale, 30.0 + (full_d - offset[1] - d) * scale
    base = top + d * scale
    width = 100.0 + full_w * scale + 40
    height = base + offset[1] * scale + 84

    def at(x: float, y: float) -> tuple[float, float]:
        return left + x * scale, base - y * scale

    out = [
        f'<svg class="tv" viewBox="0 0 {width:.0f} {height:.0f}" width="{width:.0f}" '
        f'height="{height:.0f}" xmlns="http://www.w3.org/2000/svg" role="img">',
        f'<text class="viewlabel" x="{left:.2f}" y="{top - 12:.2f}">ネジ穴の位置（{view.label}、mm）</text>',
    ]
    visible, _ = project_view(part, view)
    middle = getattr(bbox.center(), u_name)
    for polyline in visible:
        if from_below:     # 下から見た図は左右が逆なので、上から見た向きに戻す
            polyline = [(2 * middle - u, v) for u, v in polyline]
        points = [at(u - u0, v - v0) for u, v in polyline]
        out.append(f'<path class="edge" d="{_path(points)}"/>')

    # 累進寸法: 横は下側、縦は左側。原点の 0 と外形も入れる。
    # 数字が重なる間隔のときは、1 段外側へずらす
    previous, row = -1e9, 0
    for x in sorted({0.0, round(w, 2), *(h[1] for h in holes)}):
        px = at(x, 0)[0]
        row = 1 - row if px - previous < 34 else 0
        previous = px
        low = min([h[2] for h in holes if h[1] == x], default=0.0)
        y_text = base + offset[1] * scale + 29 + 14 * row
        out.append(f'<line class="ext" x1="{px:.2f}" y1="{at(0, low)[1]:.2f}" '
                   f'x2="{px:.2f}" y2="{y_text - 12:.2f}"/>')
        out.append(f'<text class="dimtext" x="{px:.2f}" y="{y_text:.2f}" '
                   f'text-anchor="middle">{_fmt(x)}</text>')
    previous, row = 1e9, 0
    for y in sorted({0.0, round(d, 2), *(h[2] for h in holes)}):
        py = at(0, y)[1]
        row = 1 - row if previous - py < 12 else 0
        previous = py
        near = min([h[1] for h in holes if h[2] == y], default=0.0)
        x_text = 80 - 34 * row
        out.append(f'<line class="ext" x1="{at(near, 0)[0]:.2f}" y1="{py:.2f}" '
                   f'x2="{x_text + 4:.2f}" y2="{py:.2f}"/>')
        out.append(f'<text class="dimtext" x="{x_text:.2f}" y="{py + 4:.2f}" '
                   f'text-anchor="end">{_fmt(y)}</text>')
    out.append(f'<text class="dimtext" x="{left + w * scale / 2:.2f}" y="{base + offset[1] * scale + 60:.2f}" '
               f'text-anchor="middle">{u_name} →</text>')
    out.append(f'<text class="dimtext" x="14" y="{top + d * scale / 2:.2f}">{v_name} ↑</text>')

    # 記号は穴の左右（部品の中央寄りを優先）か上下のうち、他と重ならない所に置く
    taken = [(at(x, y)[0] - dia / 2 * scale, at(x, y)[1] - dia / 2 * scale,
              at(x, y)[0] + dia / 2 * scale, at(x, y)[1] + dia / 2 * scale)
             for _, x, y, dia in holes]
    for label, x, y, dia in holes:
        px, py = at(x, y)
        r = dia / 2 * scale
        out.append(f'<circle class="holemark" cx="{px:.2f}" cy="{py:.2f}" r="{r + 2:.2f}"/>')
        tw, side = 7.5 * len(label), 1 if x < w / 2 else -1
        spots = [(px + s * (r + 6 + tw / 2), py - 5) for s in (side, -side)]
        spots += [(px, py - r - 7), (px, py + r + 16)]

        def free(spot: tuple[float, float]) -> bool:
            sx, sy = spot
            return all(sx + tw / 2 <= a or sx - tw / 2 >= c or sy + 2 <= b or sy - 11 >= e
                       for a, b, c, e in taken)

        tx, ty = next(filter(free, spots), spots[0])
        taken.append((tx - tw / 2, ty - 11, tx + tw / 2, ty + 2))
        out.append(f'<text class="holelabel" x="{tx:.2f}" y="{ty:.2f}" '
                   f'text-anchor="middle">{_esc(label)}</text>')
    out.append(f'<circle class="marknum" cx="{left:.2f}" cy="{base:.2f}" r="3.5"/>')
    out.append(f'<text class="note" x="{left:.2f}" y="{height - 6:.2f}">'
               f'青い点が原点 (0, 0)</text>')
    out.append("</svg>")
    return "".join(out)


# --- ネジ ---------------------------------------------------------------


def screw_svg(part: Part, nominal: float, length: float) -> str:
    """ネジの側面図と、頭側から見た右側面図。

    part は軸 = X、首下の面（皿頭は頭の上面）が X=0 のソリッド（parts/screws.py）。
    """
    bbox = part.bounding_box()
    head_h, head_r = bbox.max.X, bbox.max.Z
    scale = min(300.0 / (length + head_h), 150.0 / (2 * head_r))
    left, top = PAD_LEFT, PAD_TOP
    axis_y = top + head_r * scale
    neck = left + length * scale
    right = neck + head_h * scale + GAP + 30
    end_x = right + head_r * scale
    width, height = end_x + head_r * scale + 70, top + 2 * head_r * scale + 62

    out = [
        f'<svg class="tv" viewBox="0 0 {width:.0f} {height:.0f}" width="{width:.0f}" '
        f'height="{height:.0f}" xmlns="http://www.w3.org/2000/svg" role="img">'
    ]
    for view, origin in ((VIEWS[1], neck), (VIEWS[2], end_x)):
        visible, hidden = project_view(part, view)
        for css, polylines in (("hidden", hidden), ("edge", visible)):
            for polyline in polylines:
                points = [(origin + u * scale, axis_y - v * scale) for u, v in polyline]
                out.append(f'<path class="{css}" d="{_path(points)}"/>')
    shaft, base = nominal / 2 * scale, axis_y + head_r * scale
    out += [
        f'<line class="center" x1="{left - 12:.2f}" y1="{axis_y:.2f}" '
        f'x2="{neck + head_h * scale + 12:.2f}" y2="{axis_y:.2f}"/>',
        f'<line class="center" x1="{end_x:.2f}" y1="{top - 4:.2f}" x2="{end_x:.2f}" '
        f'y2="{base + 4:.2f}"/>',
        _dim_horizontal(left, neck, base + 22, axis_y + shaft, f"L {_fmt(length)}（{'首下' if head_h > 0.01 else '全長'}）"),
        _dim_vertical(axis_y - shaft, axis_y + shaft, left - 20, left, f"φ{_fmt(nominal)}"),
        _dim_vertical(top, base, end_x + head_r * scale + 30, end_x, f"φ{_fmt(2 * head_r)}"),
        f'<text class="viewlabel" x="{left:.2f}" y="{top - 7:.2f}">正面図</text>',
        f'<text class="viewlabel" x="{right:.2f}" y="{top - 7:.2f}">右側面図</text>',
        _scale_bar(left, height - 12, scale),
        "</svg>",
    ]
    return "".join(out)
