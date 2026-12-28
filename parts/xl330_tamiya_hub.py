"""XL330 → タミヤホイール 変換ハブの実形状モデル（カタログの図に使う）。

出所: 自作部品の設計値。元の設計コードはコミット a474a28 の
projects/pen_robo_wheel_hub/model.py にある。

座標系: 原点 = 回転軸上の、ホーンに当たる底面。+Z = ホイール側。
"""

from __future__ import annotations

import math

from build123d import Align, Cone, Cylinder, Part, Pos

# 設計値 [mm]
HUB_OD = 37.8            # ホイールのポケット（φ38.0）に嵌る外径
BODY_H = 7.5             # 本体の高さ
SKIRT_ID = 16.2          # ホーン円板（φ16.0）に被る芯出しスカート
SKIRT_OD = 19.2
SKIRT_H = 2.5
HORN_PCD = 12.0          # M2 ネジ 4 本
HORN_HOLE_DIA = 2.4
HORN_CB_DIA = 4.2        # ネジ頭の座ぐり
HORN_CB_DEPTH = 4.5
WHEEL_PCD = 20.0         # 3x8 タッピングビス 3 本
WHEEL_PILOT_DIA = 2.7
WHEEL_PILOT_DEPTH = 6.0
LEAD_IN = 1.0            # 下穴の入口の面取り
RELIEF_DIA = 11.8        # ホイール中央の突起を避ける座ぐり
RELIEF_DEPTH = 2.4

_BOTTOM = (Align.CENTER, Align.CENTER, Align.MIN)


def _polar(pcd: float, count: int, start_deg: float) -> list[tuple[float, float]]:
    angles = [math.radians(start_deg + 360 * i / count) for i in range(count)]
    return [(pcd / 2 * math.cos(a), pcd / 2 * math.sin(a)) for a in angles]


def body() -> Part:
    """変換ハブの形状。"""
    hub = Cylinder(HUB_OD / 2, BODY_H, align=_BOTTOM)
    skirt = Cylinder(SKIRT_OD / 2, SKIRT_H, align=_BOTTOM)
    skirt -= Cylinder(SKIRT_ID / 2, SKIRT_H, align=_BOTTOM)
    hub += Pos(0, 0, -SKIRT_H) * skirt

    for x, y in _polar(HORN_PCD, 4, 45):
        hub -= Pos(x, y, 0) * Cylinder(HORN_HOLE_DIA / 2, BODY_H, align=_BOTTOM)
        hub -= Pos(x, y, BODY_H - HORN_CB_DEPTH) * Cylinder(
            HORN_CB_DIA / 2, HORN_CB_DEPTH, align=_BOTTOM
        )
    for x, y in _polar(WHEEL_PCD, 3, 90):
        hub -= Pos(x, y, BODY_H - WHEEL_PILOT_DEPTH) * Cylinder(
            WHEEL_PILOT_DIA / 2, WHEEL_PILOT_DEPTH, align=_BOTTOM
        )
        hub -= Pos(x, y, BODY_H - LEAD_IN) * Cone(
            WHEEL_PILOT_DIA / 2, WHEEL_PILOT_DIA / 2 + LEAD_IN, LEAD_IN, align=_BOTTOM
        )
    hub -= Pos(0, 0, BODY_H - RELIEF_DEPTH) * Cylinder(
        RELIEF_DIA / 2, RELIEF_DEPTH, align=_BOTTOM
    )
    return hub
