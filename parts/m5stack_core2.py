"""M5Stack Core2 v1.3 の形状モデル。

出所: 公式寸法図 K010-V13_Core2_v1.3_model-size。外形 54 x 54 x 16.5 と角 R5 は図の数値。
穴・ボタン・端子の位置は図に数値が無く、線の位置を縮尺から読み取った（±0.3 mm 程度）。
端子とボタンの位置と大きさは実測値（1 mm 単位）。
凹みの深さは図に無いため、線を出すための仮の値。

座標系: 原点 = 最小コーナー。+Z = 画面側、-Y = microSD のある辺。
"""

from __future__ import annotations

from build123d import Axis, Part, chamfer

from parts._solid import box, cylinder, m5_speaker, ring, rounded

W, H = 54.0, 16.5


def body() -> Part:
    case = rounded("z", 0, W, 0, W, 5.0, 1.0, H)
    case = chamfer(case.faces().sort_by(Axis.Z)[-1].edges(), 0.9)
    case += rounded("z", 0.4, W - 0.4, 0.4, W - 0.4, 4.6, 0, 1.0)   # 背面の段

    cuts = [
        # 画面ガラスの縁
        rounded("z", 1.6, W - 1.6, 1.6, W - 1.6, 3.5, H - 0.2, H)
        - rounded("z", 1.85, W - 1.85, 1.85, W - 1.85, 3.25, H - 0.2, H),
        # 手前の辺: microSD、LED 穴、リセットボタン
        rounded("y", 14.0, 27.0, 7.0, 10.0, 0.4, 0, 1.5),
        cylinder("y", 20.5, 8.5, 3.2, 0, 0.6),
        cylinder("y", 33.7, 9.1, 0.55, 0, 0.6),
        rounded("y", 31.9, 33.1, 2.9, 5.9, 0.55, 0, 0.6),
        rounded("y", 33.9, 35.0, 2.9, 5.9, 0.55, 0, 0.6),
        rounded("y", 36.0, 48.0, 5.0, 14.0, 4.4, 0, 0.8)
        - rounded("y", 36.8, 47.2, 5.8, 13.2, 3.6, 0.2, 0.8),
        # 左側面: 電源ボタン、LED、USB Type-C、Grove
        rounded("x", 35.0, 45.0, 2.0, 14.0, 2.5, 0, 0.8)
        - rounded("x", 35.8, 44.2, 2.8, 13.2, 1.8, 0.2, 0.8),
        cylinder("x", 46.1, 8.6, 0.8, 0, 0.6),
        rounded("x", 22.0, 32.0, 6.0, 12.0, 1.75, 0, 1.5),
        box(0, 1.5, 7.0, 19.0, 4.0, 11.0),
        # 右側面の背面側の切り欠き
        box(W - 0.6, W, 8.0, 16.0, 0.9, 2.0),
    ]
    # 背面の四隅の穴（径と座ぐりは読み取り、深さは仮）
    for x in (5.0, 49.0):
        for y in (5.0, 49.0):
            cuts += [cylinder("z", x, y, 3.0, 0, 1.5), cylinder("z", x, y, 1.6, 0, 5.0)]
    # 背面: パネルの縁、電池の「CORE2」ラベル、壁掛け穴、中央の円、磁石などの丸
    panel = box(16.1, 36.3, 1.4, 52.6, 0, 0.2) + box(1.3, 36.3, 8.9, 45.1, 0, 0.2)
    inner = box(16.3, 36.1, 1.6, 52.4, 0, 0.2) + box(1.5, 36.1, 9.1, 44.9, 0, 0.2)
    cuts += [
        panel - inner,
        rounded("z", 36.9, 49.6, 7.0, 46.9, 1.0, 0, 0.4)
        - rounded("z", 37.3, 49.2, 7.4, 46.5, 0.8, 0, 0.4),
        cylinder("z", 27.0, 45.0, 3.0, 0, 1.5),
        rounded("z", 25.4, 28.6, 45.0, 50.6, 1.55, 0, 1.5),
        ring("z", 27.0, 27.0, 6.05, 5.2, 0, 0.4),
        cylinder("z", 27.0, 27.0, 1.0, 0, 1.0),
        ring("z", 27.0, 4.5, 3.0, 2.2, 0, 0.4),
        cylinder("z", 27.0, 4.5, 1.0, 0, 1.0),
        *(cylinder("z", x, y, 2.6, 0, 0.2) for x in (12.0, 42.0) for y in (4.0, 50.0)),
    ]
    cuts += m5_speaker(lambda c, d: 43.8 - d, lambda c, d: 8.45 + 2.0 * c, W - 0.6, W)
    return case - cuts
