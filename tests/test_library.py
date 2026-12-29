"""部品データ（parts/*.yaml）の検証。"""

import pytest

from hwlib.library import LibraryError, component_from_dict, load_parts, load_shape

VALID = {
    "id": "dummy", "name": "ダミー", "category": "board", "size": [1, 2, 3],
    "confidence": "datasheet", "source": "https://example.com/datasheet.pdf",
}


def test_all_parts_load():
    parts = load_parts()
    assert parts, "parts/ に部品が 1 つも無い"


def test_mock_matches_size():
    size = component_from_dict(VALID).mock().bounding_box().size
    assert (round(size.X), round(size.Y), round(size.Z)) == (1, 2, 3)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"size": []}, "size が未確定"),
        ({"size": [1, 0, 3]}, "size が未確定"),
        ({"category": "robot"}, "category"),
        ({"confidence": "guess"}, "confidence"),
        ({"source": ""}, "source"),
        ({"name": ""}, "name"),
        ({"shape": "parts.xl330:body"}, "shape_basis"),
        ({"connectors": [{"name": "USB", "face": "-y"}]}, "basis"),
        ({"connectors": [{"name": "USB", "face": "-y", "basis": "read"}]}, "check"),
        ({"retention": "ネジ"}, "知らない項目"),
        ({"weight": 10}, "weight_basis"),
        ({"weight": 0, "weight_basis": "measured"}, "weight"),
        ({"weight_basis": "measured"}, "weight が無い"),
        ({"stock": -1}, "stock"),
        ({"stock": 1.5}, "stock"),
        ({"stock": "たくさん"}, "stock"),

    ],
)
def test_invalid_part_is_rejected(change, message):
    with pytest.raises(LibraryError, match=message):
        component_from_dict(VALID | change)


def test_id_must_match_filename(tmp_path):
    (tmp_path / "dummy.yaml").write_text(
        "id: other\nname: ダミー\ncategory: board\nsize: [1, 1, 1]\nconfidence: user_provided\n",
        encoding="utf-8",
    )
    with pytest.raises(LibraryError, match="ファイル名"):
        load_parts(tmp_path)


@pytest.mark.parametrize("part_id", sorted(load_parts()))
def test_shape_matches_size(part_id):
    """形状モデルの外形と、部品表に載せる寸法が一致すること。"""
    component = load_parts()[part_id]
    shape = load_shape(component.shape)()
    assert shape.is_valid and len(shape.solids()) == 1
    box = shape.bounding_box()
    if component.category == "fastener":
        assert -box.min.X == pytest.approx(component.size[2], abs=0.01)
        return
    # origin があるのは、端子などが寸法の外形より外へ出ている部品
    expected = tuple(s + o for s, o in zip(component.size, component.origin))
    assert (box.size.X, box.size.Y, box.size.Z) == pytest.approx(expected, abs=0.02)


@pytest.mark.parametrize("part_id", sorted(k for k, c in load_parts().items() if c.screw_holes))
def test_screw_holes_match_shape(part_id):
    """部品表のネジ穴の座標・径と、形状モデルの穴が一致すること。

    穴のある面の外側から内側へ進み、穴のすぐ外で材料に当たる深さを探す。
    そこから 0.3 mm 奥で、穴の中は空、穴の外は材料であることを確かめる。
    """
    from build123d import Vector

    component = load_parts()[part_id]
    shape = load_shape(component.shape)()
    low, high = shape.bounding_box().min, shape.bounding_box().max
    origin = low + Vector(*component.origin)
    for group in component.screw_holes:
        axis = group.face[1].upper()
        sign = 1 if group.face[0] == "+" else -1
        u_axis, v_axis = {"Z": "XY", "X": "YZ", "Y": "XZ"}[axis]
        start = getattr(high if sign > 0 else low, axis)
        for u, v in group.positions:
            def point(offset, depth):
                values = {u_axis: getattr(origin, u_axis) + u + offset,
                          v_axis: getattr(origin, v_axis) + v, axis: start - sign * depth}
                return Vector(values["X"], values["Y"], values["Z"])

            rims = (group.dia / 2 + 0.12, -group.dia / 2 - 0.12)
            surface = next((d / 10 for d in range(1, 200)
                            if all(shape.is_inside(point(rim, d / 10)) for rim in rims)), None)
            where = f"{group.label} ({u}, {v})"
            assert surface is not None, f"{where}: 穴のまわりに材料が無い"
            for offset in (0.0, group.dia / 2 - 0.12, -group.dia / 2 + 0.12):
                assert not shape.is_inside(point(offset, surface + 0.3)), f"{where}: 穴が無い"
