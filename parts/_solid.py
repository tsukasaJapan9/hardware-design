"""形状モデル用の作図部品。座標は絶対値（mm）で指定する。"""

from __future__ import annotations

import math

from build123d import (
    Align, Box, Cylinder, Part, Plane, Pos, RectangleRounded, Rot, extrude,
)

_MIN = (Align.MIN, Align.MIN, Align.MIN)
_BASE = (Align.CENTER, Align.CENTER, Align.MIN)


def box(x0, x1, y0, y1, z0, z1) -> Part:
    return Pos(x0, y0, z0) * Box(x1 - x0, y1 - y0, z1 - z0, align=_MIN)


def _plane(axis: str, start: float) -> tuple[Plane, int]:
    """axis に垂直な面と、+axis へ押し出すときの符号。

    面内の (u, v) は z → (X, Y)、y → (X, Z)、x → (Y, Z)。
    """
    if axis == "z":
        return Plane((0, 0, start), x_dir=(1, 0, 0), z_dir=(0, 0, 1)), 1
    if axis == "y":
        return Plane((0, start, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0)), -1
    return Plane((start, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0)), 1


def prism(axis: str, sketch, a0: float, a1: float) -> Part:
    """面内のスケッチを a0 から a1 まで押し出す。"""
    plane, sign = _plane(axis, a0)
    # 多角形の頂点の並び順で面の向きが変わるため、方向を明示する
    return extrude(plane * sketch, amount=a1 - a0, dir=plane.z_dir * sign)


def rounded(axis: str, u0, u1, v0, v1, r, a0, a1) -> Part:
    """角丸の角柱。"""
    r = min(r, (u1 - u0) / 2 - 1e-3, (v1 - v0) / 2 - 1e-3)
    sketch = Pos((u0 + u1) / 2, (v0 + v1) / 2) * RectangleRounded(u1 - u0, v1 - v0, r)
    return prism(axis, sketch, a0, a1)


def cylinder(axis: str, u, v, r, a0, a1) -> Part:
    body = Cylinder(r, a1 - a0, align=_BASE)
    if axis == "z":
        return Pos(u, v, a0) * body
    if axis == "y":
        return Pos(u, a0, v) * Rot(-90, 0, 0) * body
    return Pos(a0, u, v) * Rot(0, 90, 0) * body


def ring(axis: str, u, v, r_out, r_in, a0, a1) -> Part:
    return cylinder(axis, u, v, r_out, a0, a1) - cylinder(axis, u, v, r_in, a0, a1)


def cross(axis: str, u, v, length, width, a0, a1) -> Part:
    """十字穴。"""
    h, w = length / 2, width / 2
    return (rounded(axis, u - h, u + h, v - w, v + w, 0.02, a0, a1)
            + rounded(axis, u - w, u + w, v - h, v + h, 0.02, a0, a1))


def polar(r: float, count: int, start_deg: float = 0.0) -> list[tuple[float, float]]:
    angles = [math.radians(start_deg + 360 * i / count) for i in range(count)]
    return [(r * math.cos(a), r * math.sin(a)) for a in angles]


def m5_speaker(axis_u, axis_v, a0, a1) -> list[Part]:
    """M5Stack 筐体右側面（+X）のスピーカー穴。2 列 9 個と中央 1 列 8 個、ピッチ 3 mm。

    axis_u, axis_v は、列番号（-1, 0, 1）と列方向の距離から Y, Z を返す関数。
    """
    cuts = []
    for column, count, shift in ((-1, 9, 0.0), (0, 8, 1.5), (1, 9, 0.0)):
        for i in range(count):
            y, z = axis_u(column, shift + 3.0 * i), axis_v(column, shift + 3.0 * i)
            cuts.append(cylinder("x", y, z, 0.5, a0, a1))
    return cuts
