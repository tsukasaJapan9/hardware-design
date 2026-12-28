"""Feetech SCS0009 の形状モデル。

出所: 製品ページの外形図。取付耳 32.5（16.25 + 16.25）、取付穴 2-φ2、出力軸の位置、
各部の高さ（16.8 / 18.4 / 21.45 / 25.25 / 28.45）は図の数値。ケース幅は図では 23.3、
仕様表では 23.2 で、図の値を使う。継ぎ目やシールの位置は縮尺から読み取った。

座標系: 原点 = 取付耳を含む最小コーナー。+Z = 出力軸の向き。
"""

from __future__ import annotations

from build123d import Part, Polygon

from parts._solid import box, cylinder, polar, prism, ring, rounded

X0, X1 = 4.7, 28.0          # ケースの左右
CY = 6.05                   # 軸と取付穴の Y
AXIS_X = 16.25 - 5.7        # 出力軸


def body() -> Part:
    case = prism("y", Polygon((X0, 0), (X1, 0), (X1, 20.7), (20.8, 21.45), (X0, 21.45),
                              align=None), 0, 12.1)
    ears = rounded("z", 0, 32.5, 0.55, 11.55, 1.5, 16.8, 18.4)
    # ギアボックス上部: 出力軸側の大きな円と、中間ギア側の小さな円をつないだ形
    gear = cylinder("z", AXIS_X, CY, 5.85, 21.45, 25.25)
    gear += cylinder("z", 16.9, CY, 2.9, 21.45, 25.25)
    gear += prism("z", Polygon((12.6, 0.6), (18.3, 3.5), (18.3, 8.6), (12.6, 11.5),
                               align=None), 21.45, 25.25)
    # 出力軸: 20 歯のスプライン（外径 3.95）
    teeth = []
    for i in range(20):
        teeth.append(polar(1.975, 20)[i])
        teeth.append(polar(1.65, 20, 9)[i])
    spline = prism("z", Polygon(*[(AXIS_X + x, CY + y) for x, y in teeth], align=None),
                   25.25, 28.45)

    servo = case + ears + gear + spline
    cuts = [
        cylinder("z", 2.0, CY, 1.0, 16.8, 18.4),
        cylinder("z", 30.5, CY, 1.0, 16.8, 18.4),
        cylinder("z", AXIS_X, CY, 0.8, 24.0, 28.45),                    # M2 ネジ穴
        ring("z", AXIS_X, CY, 2.9, 2.6, 25.1, 25.25),
        cylinder("z", 16.9, CY, 1.1, 24.6, 25.25),
        rounded("z", 21.3, 27.6, 0.8, 11.3, 0.2, 20.5, 21.5)
        - rounded("z", 21.5, 27.4, 1.0, 11.1, 0.2, 20.5, 21.5),         # シールの縁
    ]
    outer = box(X0, X1, 0, 12.1, 0, 21.45)
    inner = box(X0 + 0.1, X1 - 0.1, 0.1, 12.0, 0, 21.45)
    for z in (5.7, 15.5):                                               # ケースの継ぎ目
        cuts.append((outer - inner) & box(X0, X1, 0, 12.1, z, z + 0.12))
    return servo - cuts
