"""単 3 形ニッケル水素電池 4 本のパックの形状モデル。

外形 56.5 x 51 x 16.2 だけが登録値。電池の並び、熱収縮フィルムのくぼみと縁は
一般的なパックの形で、特定の製品を測ったものではない。ケーブルとコネクタは含まない。

座標系: 原点 = 最小コーナー。電池の軸 = Y。
"""

from __future__ import annotations

from build123d import Part

from parts._solid import box, cylinder, ring

W, D, H = 56.5, 51.0, 16.2
CELLS = 4


def body() -> Part:
    r = H / 2
    pitch = (W - H) / (CELLS - 1)
    centers = [r + pitch * i for i in range(CELLS)]
    # フィルムは隣り合う電池のあいだで少しくぼむ
    pack = box(r, W - r, 0, D, H * 0.12, H * 0.88)
    pack += [cylinder("y", x, r, r, 0, D) for x in centers]
    return pack - [ring("y", x, r, r * 0.8, r * 0.72, y0, y1)      # フィルムの縁
                   for x in centers for y0, y1 in ((0, 0.3), (D - 0.3, D))]
