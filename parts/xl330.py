"""DYNAMIXEL XL330-M077-T / M288-T の実形状モデル。

出所: ROBOTIS 公式図面 X330（28-May-20, [FOR REFERENCE ONLY]）と e-manual。
図面の現物: datasheets/xl330/XL_XC-330.pdf（読み取れる寸法は datasheets/README.md）
M077 と M288 はケース・ホーン・取付穴が共通。

座標系（このモデルの約束）:
  - 原点 = 出力軸の中心（軸は Z 方向）
  - +Z = 出力ホーンが出る向き（相手部品を取り付ける側）
  - +X = ケース幅（W=20）方向、+Y = ケース高さ（H=34）方向

図面から確定した datum:
  - 外形 W20 x H34 x D26 mm（ケース 23 + ホーン 3）
  - 出力軸は W 方向は中央、H 方向は「ホーン側から見た上端」から 9.5 mm
  - ホーン穴 = 4 x φ1.6、P.C.D φ12、90度等配、M2 タッピング（深さ最大 3.0）
  - ケース背面(IDLER)側の取付穴も 4 x φ1.6、P.C.D φ12

実測で確定（2026-08-09）:
  - ホーン円板の外径 φ16、ケース前面からの突出高さ 3.0 mm

"""

from __future__ import annotations

import math
from dataclasses import dataclass

from build123d import Part

from parts._solid import box, cross, cylinder, rounded

# 図面確定値 [mm]
CASE_W = 20.0
CASE_H = 34.0
CASE_D = 23.0            # ホーンを含む全体では 26.0
AXIS_FROM_TOP = 9.5      # 出力軸中心の、ケース上端（ホーン側頂）からの距離
HORN_PCD = 12.0          # ホーン穴のピッチ円直径
HORN_HOLE_DIA = 1.6      # ホーン穴の径（M2 タッピング下穴）
HORN_SCREW = "M2"

@dataclass(frozen=True)
class XL330:
    """XL330 の基準寸法と特徴点。原点は出力軸中心。"""

    # ケース最小コーナーの、軸原点からのオフセット。
    # X: 軸は W 中央 → -W/2。Y: 軸は上端から 9.5 → 上端が +9.5、最小コーナーは +9.5-H。
    @property
    def case_min_corner(self) -> tuple[float, float, float]:
        return (-CASE_W / 2, AXIS_FROM_TOP - CASE_H, -HORN_BOSS_H - CASE_D)

    def horn_hole_positions(self, count: int = 4, start_deg: float = 45.0) -> list[tuple[float, float]]:
        """ホーン穴の中心 (x, y)。原点＝軸中心を中心に P.C.D φ12 の円周上。"""
        r = HORN_PCD / 2
        return [
            (r * math.cos(math.radians(start_deg + 360 * i / count)),
             r * math.sin(math.radians(start_deg + 360 * i / count)))
            for i in range(count)
        ]


# 実測で確定（2026-08-09、ユーザーがノギスで実測）[mm]
# 変換ハブは、このホーン円板の外周に被せるスカートで芯出しする。嵌合の要。
HORN_BOSS_DIA = 16.0   # ホーン円板の外径（図面 IDLER 側 φ16 と一致）
HORN_BOSS_H = 3.0      # ホーン円板がケース前面から出る高さ


def body() -> Part:
    """XL330 の形状。原点＝出力軸中心、ホーンの頂面が Z=0。

    ネジ・シール・継ぎ目・コネクタの位置は図面に数値が無く、線の位置を縮尺から
    読み取った（±0.2 mm 程度）。
    """
    top, bottom = AXIS_FROM_TOP, AXIS_FROM_TOP - CASE_H
    front = -HORN_BOSS_H
    back = front - CASE_D
    half = CASE_W / 2

    case = rounded("z", -half, half, bottom, top, 0.8, back, front)
    cuts = []
    for x in (-8.0, 8.0):                    # M2 取付穴（表裏とも 16 x 30 の 4 点）
        for y in (7.5, -22.5):
            # φ1.6 の部分の長さは図面に数値が無い。貫通はさせず 3 mm ずつ描く
            cuts += [cylinder("z", x, y, 1.0, front - 3.5, front),
                     cylinder("z", x, y, 0.8, front - 6.5, front - 3.5),
                     cylinder("z", x, y, 1.0, back, back + 4.5),
                     cylinder("z", x, y, 0.8, back + 4.5, back + 7.5)]
    for x, y in ((-8.2, 4.5), (8.4, 4.5), (-8.4, -19.4), (4.9, -22.9)):   # ケースのネジ
        cuts.append(cylinder("z", x, y, 1.6, front - 1.5, front)
                    - cylinder("z", x, y, 1.35, front - 1.5, front - 0.3))
        cuts.append(cross("z", x, y, 1.6, 0.45, front - 0.9, front - 0.3))
    cuts.append(rounded("z", -6.7, 6.7, -18.4, -12.5, 0.5, front - 0.1, front))   # シール
    shell = (rounded("z", -half, half, bottom, top, 0.8, back, front)
             - rounded("z", -half + 0.1, half - 0.1, bottom + 0.1, top - 0.1, 0.7, back, front))
    for z in (back + 5.0, back + 18.8):                              # ケースの継ぎ目
        cuts.append(shell & box(-half, half, bottom, top, z, z + 0.12))
    case -= cuts

    # 両側面のコネクタ（3 ピン）。背面側の角を切り欠いた中に入る
    for side in (-1, 1):
        x0, x1 = sorted((side * half, side * (half - 3.9)))
        case -= box(x0, x1, -14.1, -3.9, back, back + 9.2)
        a, b = sorted((side * (half - 0.4), side * (half - 3.9)))
        socket = box(a, b, -13.4, -4.6, back + 0.6, back + 8.0)
        c, d = sorted((side * (half - 0.4), side * (half - 2.9)))
        socket -= box(c, d, -12.7, -5.3, back + 0.6, back + 7.2)
        socket += [box(c, d, y - 0.3, y + 0.3, back + 2.5, back + 7.2)
                   for y in (-6.5, -9.0, -11.5)]
        case += socket

    horn = cylinder("z", 0, 0, HORN_BOSS_DIA / 2, front, 0)
    horn -= [cylinder("z", x, y, HORN_HOLE_DIA / 2, -3.0, 0)
             for x, y in XL330().horn_hole_positions(start_deg=0.0)]
    horn -= cylinder("z", 0, 0, 2.9, -1.0, 0) - cylinder("z", 0, 0, 2.5, -1.0, -0.4)
    horn -= cross("z", 0, 0, 3.0, 0.7, -1.2, -0.4)
    return case + horn


def output_axis() -> tuple[float, float, float]:
    """出力軸の位置（このモデルでは原点）。"""
    return (0.0, 0.0, 0.0)
