"""M5StackChan（K151）の形状モデル。

出所: M5Stack 公式寸法図 Model_Size。全体 54 x 61.5 x 70.5、側面の穴のピッチ 8、
上端から穴まで 10、台座の高さ 8 は図の数値。側面と底面の丸穴は公式 STL の計測値。それ以外の位置は線の位置を縮尺から
読み取った（±0.3 mm 程度）。首の内部など、外から見えない部分は省いた。

座標系: 原点 = 最小コーナー。-Y = 画面側、+Z = 上。
"""

from __future__ import annotations

from build123d import Axis, Part, Polygon, chamfer

from parts._solid import box, cylinder, m5_speaker, prism, ring, rounded

W, D, H = 54.0, 61.5, 70.5
FACE_D = 15.7        # CoreS3 部分の奥行き


def _head() -> Part:
    face = rounded("y", 0, W, 16.4, H, 5.0, 0, FACE_D)
    face = chamfer(face.faces().sort_by(Axis.Y)[0].edges(), 0.8)
    shell = prism("x", Polygon(
        (FACE_D, H), (59.5, H), (59.5, 28.9), (49.5, 18.9), (32.5, 18.4),
        (30.9, 16.8), (FACE_D, 16.8), align=None), 0, W)
    claw = prism("z", Polygon((6.0, 58.5), (48.0, 58.5), (45.0, D), (9.0, D), align=None),
                 H - 1.1, H)
    head = face + shell + claw

    cuts = [
        # 前面: ガラスの縁、表示部、カメラ、マイク、センサ
        rounded("y", 1.6, W - 1.6, 18.0, H - 1.6, 3.5, 0, 0.2)
        - rounded("y", 1.85, W - 1.85, 18.25, H - 1.85, 3.25, 0, 0.2),
        box(6.1, 47.8, 0, 0.2, 27.7, 59.2),
        ring("y", 27.0, 22.4, 2.1, 1.0, 0, 0.3),
        *(cylinder("y", x, z, 0.7, 0, 0.3)
          for x, z in ((13.0, 23.2), (41.0, 23.2), (33.6, 22.4), (36.0, 22.4))),
        # 上面: Grove 2 個、中央の固定ネジ、CoreS3 の背面ネジ
        box(10.9, 21.2, FACE_D, 20.8, H - 1.5, H),
        box(32.8, 43.1, FACE_D, 20.8, H - 1.5, H),
        rounded("z", 24.4, 29.5, FACE_D - 0.1, 23.1, 2.5, H - 0.6, H)
        - cylinder("z", 27.0, 20.5, 1.8, H - 0.6, H),
        box(10.9, 27.0, 1.8, 14.2, H - 0.2, H) - cylinder("z", 21.0, 10.6, 3.3, H - 0.2, H),
        cylinder("z", 21.0, 10.6, 1.0, H - 0.6, H),
        # 左側面（CoreS3）: 電源ボタン、USB Type-C、Grove
        rounded("x", 3.5, 13.2, 52.8, 60.0, 2.5, 0, 0.8)
        - rounded("x", 4.3, 12.4, 53.6, 59.2, 1.8, 0.2, 0.8),
        rounded("x", 6.4, 9.9, 38.9, 48.0, 1.7, 0, 1.5),
        box(0, 1.5, 6.5, 11.8, 24.3, 34.6),
    ]
    for x0, x1 in ((0, 0.6), (W - 0.6, W)):          # 両側面で共通
        cuts.append(rounded("x", 19.8, 49.4, 68.1, 69.7, 0.75, x0, x1))
        cuts.append(rounded("x", 16.8, 22.4, 23.2, 63.7, 0.8, x0, x1))
        for y in (42.6, 34.6, 26.6):
            cuts.append(cylinder("x", y, 60.5, 3.05, *((0, 1) if x0 == 0 else (W - 1, W))))
            cuts.append(cylinder("x", y, 60.5, 2.425, *((0, 6.9) if x0 == 0 else (W - 6.9, W))))
    for x0, x1 in ((0.7, 2.3), (W - 2.3, W - 0.7)):  # 上面のライトガイド
        cuts.append(rounded("z", x0, x1, 19.8, 49.4, 0.75, H - 0.3, H))
    cuts += m5_speaker(lambda c, d: 8.4 + 2.0 * c, lambda c, d: 60.2 - d, W - 0.6, W)
    return head - cuts


def _stand() -> Part:
    neck = rounded("z", 4.0, 50.0, 20.3, 55.4, 2.0, 12.7, 24.0)
    plate = rounded("z", 4.0, 50.0, 10.4, 56.3, 6.0, 11.8, 12.7)
    turntable = rounded("z", 5.0, 49.0, 11.3, 54.7, 6.0, 8.2, 11.8)
    base = rounded("z", 3.0, 51.0, 1.4, 57.4, 6.5, 0.2, 8.2)
    base = chamfer(base.faces().sort_by(Axis.Z)[-1].edges(), 0.4)
    feet = [rounded("z", x, x + 4.2, 11.0, 44.1, 1.0, 0, 0.2) for x in (5.7, 44.1)]
    stand = neck + plate + turntable + base + feet
    return stand - [
        # 底面の丸穴（公式 STL の計測値）
        *(cylinder("z", x, y, 2.425, 0.2, 7.2) for x in (11.0, 43.0) for y in (5.4, 53.4)),
        *(cylinder("z", x, y, 3.1, 0.2, 1.2) for x in (11.0, 43.0) for y in (5.4, 53.4)),
        rounded("z", 5.0, 49.0, 11.3, 54.7, 6.0, 11.0, 11.8)     # 台座と首のすきま
        - rounded("z", 5.8, 48.2, 12.1, 53.9, 5.2, 11.0, 11.8),
        box(24.8, 29.4, 1.4, 2.0, 0.2, 8.2),                      # 台座前面の溝
    ]


def body() -> Part:
    return _head() + _stand()


