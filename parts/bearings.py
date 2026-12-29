"""深溝玉軸受の形状モデル。

出所: JTEKT（Koyo）6701 ZZX の製品ページと、NTN カタログ 8701E の 6701ZZ。
内径・外径・幅・面取りは公式値。内輪と外輪の肩の径は図面に数値が無いため、
取付寸法（da、Da）を境目とした模式。シールドの凹みは仮の値。

座標系: 原点 = 回転軸上の、下側の端面。軸は Z 方向。
"""

from __future__ import annotations

from build123d import Axis, GeomType, Part, chamfer

from parts._solid import ring

SHIELD_RECESS = 0.2   # 端面からシールドまでの凹み（仮の値）


def _bearing(bore: float, outer: float, width: float, r: float,
             inner_land: float, outer_land: float) -> Part:
    """inner_land は内輪の外径、outer_land は外輪の内径。間がシールド。"""
    body = ring("z", 0, 0, outer / 2, bore / 2, 0, width)
    ends = body.faces().filter_by(GeomType.PLANE).filter_by(Axis.Z)
    body = chamfer(ends.edges(), r)
    return body - [ring("z", 0, 0, outer_land / 2, inner_land / 2, z0, z1)
                   for z0, z1 in ((0, SHIELD_RECESS), (width - SHIELD_RECESS, width))]


def b6701zz() -> Part:
    return _bearing(12.0, 18.0, 4.0, 0.2, inner_land=13.8, outer_land=16.4)
