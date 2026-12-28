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
    for component in parts.values():
        if component.shape:
            assert load_shape(component.shape)().volume > 0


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
        ({"retention": "ネジ"}, "知らない項目"),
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


def test_hub_shape_matches_size():
    """変換ハブの形状と、部品表に載せる外形寸法が一致すること。"""
    hub = load_parts()["xl330_tamiya_hub"]
    size = load_shape(hub.shape)().bounding_box().size
    assert (size.X, size.Y, size.Z) == pytest.approx(hub.size, abs=0.01)
