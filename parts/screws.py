"""ネジの形状モデル。

呼び径と首下長さは部品データの値。頭は十字穴つきなべ頭として JIS の標準寸法で描く。
ねじ山はらせんではなく等間隔の溝で表し、ピッチはタッピングネジで概略の値。

座標系: 軸 = X。なべ頭は首下の面が X=0 で、頭は +X。皿頭は頭の上面が X=0。どちらもネジ先は -X。
"""

from __future__ import annotations

from build123d import Align, Axis, Cone, Cylinder, Part, Pos, Rot, fillet

from parts._solid import cross

# 呼び径: (頭の径, 頭の高さ, 十字穴の幅)
PAN_HEAD = {2.0: (3.5, 1.3, 2.0), 2.6: (4.5, 1.7, 2.6), 3.0: (5.5, 2.0, 3.0)}
_MIN = (Align.CENTER, Align.CENTER, Align.MIN)


def _pan(nominal: float, length: float, pitch: float,
         head_size: tuple[float, float, float] | None = None) -> Part:
    head_d, head_h, slot = head_size or PAN_HEAD[nominal]
    head = Cylinder(head_d / 2, head_h, align=_MIN)
    head = fillet(head.faces().sort_by(Axis.Z)[-1].edges(), head_h * 0.6)

    # ねじ部: 山と谷の円すい台を交互に積む。+Z が頭側
    r, root = nominal / 2, nominal / 2 - 0.3 * min(pitch, 0.8)
    tip = nominal * 0.6
    turns = max(1, int((length - tip) / pitch))
    step = (length - tip) / turns
    screw = head
    for i in range(turns):
        z = -step * (i + 1)
        screw += Pos(0, 0, z) * Cone(root, r, step / 2, align=_MIN)
        screw += Pos(0, 0, z + step / 2) * Cone(r, root, step / 2, align=_MIN)
    end = root * 0.45
    screw += Pos(0, 0, -length) * Cone(end, root, tip, align=_MIN)
    screw -= cross("z", 0, 0, slot, slot * 0.28, head_h * 0.35, head_h)
    return Rot(0, 90, 0) * screw


def _countersunk(nominal: float, length: float, pitch: float,
                 head_d: float, head_h: float) -> Part:
    """十字穴つき皿頭の小ねじ。長さは頭を含む全長なので、頭の上面を X=0 に置く。"""
    r, root = nominal / 2, nominal / 2 - 0.54 * pitch
    screw = Pos(0, 0, -head_h) * Cone(r, head_d / 2, head_h, align=_MIN)
    tip = 0.5
    turns = max(1, int((length - head_h - tip) / pitch))
    step = (length - head_h - tip) / turns
    for i in range(turns):
        z = -head_h - step * (i + 1)
        screw += Pos(0, 0, z) * Cone(root, r, step / 2, align=_MIN)
        screw += Pos(0, 0, z + step / 2) * Cone(r, root, step / 2, align=_MIN)
    screw += Pos(0, 0, -length) * Cone(root - 0.3, root, tip, align=_MIN)
    slot = nominal
    screw -= cross("z", 0, 0, slot, slot * 0.28, -head_h * 0.6, 1)
    return Rot(0, 90, 0) * screw


def m2x4_6_tapping() -> Part:
    """実測したネジ。太さ 1.8、頭の径 3.2、頭の高さ 1.2。"""
    return _pan(1.8, 4.6, 0.8, head_size=(3.2, 1.2, 1.8))


def m2x6_tapping() -> Part:
    return _pan(2.0, 6.0, 0.8)


def m2x8_tapping() -> Part:
    return _pan(2.0, 8.0, 0.8)


def m3x8_tapping() -> Part:
    return _pan(3.0, 8.0, 1.1)


def m3x6_tapping() -> Part:
    return _pan(3.0, 6.0, 1.1)


def m3x10_countersunk() -> Part:
    """頭は ISO 7046 の M3（径 5.5、高さ 1.65）。"""
    return _countersunk(3.0, 10.0, 0.5, 5.5, 1.65)


def m4x12_countersunk() -> Part:
    """頭は ISO 7046 の M4（径 8.4、高さ 2.7）。"""
    return _countersunk(4.0, 12.0, 0.7, 8.4, 2.7)
