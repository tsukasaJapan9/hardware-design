"""B-SKY Lab DYNAMIXEL XL330 インターフェース基板 v2.0 の形状モデル。

出所: 公開 KiCad データ（MIT ライセンス）の m5stack_board_dynamixel_ttl_rs3485.kicad_pcb。
基板外形、取付穴、部品の位置と平面寸法は設計データの値。部品の高さは設計データに
無く、コネクタの一般的な高さに合わせた概算。

座標系: 原点 = 基板の左下の角、基板の底面が Z=0。KiCad の (130, 130) が原点にあたる。
"""

from __future__ import annotations

from build123d import Part

from parts._solid import box, cylinder

PCB_T = 1.6
SOLDER = 3.0      # 裏面のはんだの出っ張り（2026-12-29 実測）
MOUNT_HOLES = [(5.0, 5.0), (45.0, 5.0), (5.0, 15.0), (45.0, 15.0)]


def _box(x0, x1, y0, y1, height, base=PCB_T) -> Part:
    """KiCad 座標（Y は下向き）の範囲に部品を置く。"""
    return box(x0 - 130, x1 - 130, 130 - y1, 130 - y0, base, base + height)


def _connector(x0, x1, y0, y1, height, pins, pin_y, key) -> Part:
    """上向きの箱形コネクタ。key は切り欠きのある側（KiCad の Y で 'min' か 'max'）。"""
    shell = _box(x0, x1, y0, y1, height)
    shell -= _box(x0 + 0.8, x1 - 0.8, y0 + 0.8, y1 - 0.8, height, PCB_T + 1.5)
    wall = (y0, y0 + 0.8) if key == "min" else (y1 - 0.8, y1)
    for a, b in ((x0 + 1.4, x0 + 2.6), (x1 - 2.6, x1 - 1.4)):
        shell -= _box(a, b, *wall, height, PCB_T + height - 3.0)
    return shell + [_box(x - 0.32, x + 0.32, pin_y - 0.32, pin_y + 0.32, height - 1.5)
                    for x in pins]


def _chip(cx, cy, w, d, height, pads) -> Part:
    chip = _box(cx - w / 2, cx + w / 2, cy - d / 2, cy + d / 2, height)
    return chip + [_box(cx + x - pw / 2, cx + x + pw / 2, cy + y - pd / 2, cy + y + pd / 2, 0.25)
                   for x, y, pw, pd in pads]


def body() -> Part:
    board = box(0, 50, 0, 20, 0, PCB_T)
    board -= [cylinder("z", x, y, 1.6, 0, PCB_T) for x, y in MOUNT_HOLES]

    parts = [
        _connector(138.94, 149.25, 111.19, 116.39, 7.0,
                   [141.30, 143.30, 145.30, 147.30], 113.30, "max"),       # J2 Grove
        _connector(151.56, 158.96, 111.61, 117.36, 7.0,
                   [154.01, 156.51], 115.01, "max"),                       # J1 サーボ電源
        _connector(160.55, 170.96, 110.78, 114.99, 6.0,
                   [163.05, 165.55, 168.05], 113.39, "min"),               # J3 サーボ
        _connector(160.56, 170.97, 116.87, 121.08, 6.0,
                   [163.06, 165.56, 168.06], 119.48, "min"),               # J4 サーボ
        _chip(148.888, 125.857, 3.9, 4.9, 1.5,                             # U1 MAX3485
              [(sx * 2.5, y, 1.2, 0.42) for sx in (-1, 1) for y in (-1.905, -0.635, 0.635, 1.905)]),
        _chip(152.146, 120.889, 1.3, 2.9, 1.0,                             # U2 AP7333
              [(-0.9, -0.95, 0.6, 0.42), (-0.9, 0.95, 0.6, 0.42), (0.9, 0, 0.6, 0.42)]),
        _chip(146.025, 120.167, 3.1, 1.7, 1.1,                             # Q1
              [(-0.95, 1.2, 0.42, 0.8), (0.95, 1.2, 0.42, 0.8), (0, -1.2, 0.42, 0.8)]),
    ]
    # 1608 サイズの抵抗とコンデンサ
    for cx, cy in ((139.888, 119.964), (140.788, 121.82), (157.631, 125.73), (158.14, 119.939)):
        parts.append(_box(cx - 0.8, cx + 0.8, cy - 0.4, cy + 0.4, 0.5))
    for cx, cy in ((156.718, 123.09), (154.94, 123.09), (160.401, 124.865), (153.4, 124.8)):
        parts.append(_box(cx - 0.4, cx + 0.4, cy - 0.8, cy + 0.8, 0.5))
    # 裏面に出るコネクタの足とはんだ（長さ 3 mm は実測、太さは仮の値）
    pins = [(x, 113.30) for x in (141.30, 143.30, 145.30, 147.30)]
    pins += [(x, 115.01) for x in (154.01, 156.51)]
    pins += [(x, y) for y in (113.39, 119.48) for x in (163.05, 165.55, 168.05)]
    parts += [cylinder("z", x - 130, 130 - y, 0.6, -SOLDER, 0) for x, y in pins]
    return board + parts
