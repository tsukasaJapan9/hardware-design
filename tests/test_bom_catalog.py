"""部品表（HTML）の検証。

図は目で見て確かめるものだが、次の 2 つは機械的に確認できるので自動化する。

  - 図が実際の形状の投影になっていること（寸法値が形状の外形と一致する）
  - 全部品がカタログに載り、抜けが出ないこと
"""

import pytest
from build123d import Align, Box, Pos

from hwlib.bom_catalog import build_body, build_catalog, connector_fits, draw
from hwlib.drawing import VIEWS, project_view, three_view_svg
from hwlib.library import CATEGORIES, Component, Connector, load_parts


def test_projection_matches_shape():
    """投影した稜線の広がりが、その視点から見た外形と一致すること。

    軸の取り違え（正面図に奥行きが出るなど）はこれで落ちる。
    """
    part = Pos(3, -4, 5) * Box(40, 20, 10, align=(Align.MIN,) * 3)
    expected = {"top": (40, 20), "front": (40, 10), "right": (20, 10)}

    for view in VIEWS:
        visible, _ = project_view(part, view)
        points = [p for polyline in visible for p in polyline]
        span_u = max(u for u, _ in points) - min(u for u, _ in points)
        span_v = max(v for _, v in points) - min(v for _, v in points)
        assert span_u == pytest.approx(expected[view.key][0], abs=0.01)
        assert span_v == pytest.approx(expected[view.key][1], abs=0.01)


def test_projection_keeps_part_coordinates():
    """投影の座標が部品座標のままであること（注記を重ねられる前提）。"""
    part = Pos(100, 0, 0) * Box(10, 10, 10, align=(Align.MIN,) * 3)
    visible, _ = project_view(part, VIEWS[1])  # 正面図: u = X
    us = [u for polyline in visible for u, _ in polyline]
    assert min(us) == pytest.approx(100, abs=0.01)


def test_hidden_edges_are_separated():
    """隠れた穴が破線側に出ること。実線と破線を描き分けている根拠。"""
    from build123d import Cylinder

    part = Box(30, 30, 10, align=(Align.MIN,) * 3)
    part -= Pos(15, 15, 0) * Cylinder(3, 10, align=(Align.CENTER, Align.CENTER, Align.MIN))
    _, hidden = project_view(part, VIEWS[1])  # 正面図から見れば穴は隠れる
    assert hidden, "貫通穴が隠れ線として出ていない"


def test_svg_is_well_formed():
    """SVG が閉じており、寸法が入っていること。"""
    svg = three_view_svg(Box(20, 10, 5, align=(Align.MIN,) * 3))
    assert svg.startswith("<svg") and svg.endswith("</svg>")
    for label in ("W 20", "D 10", "H 5", "平面図", "正面図", "右側面図"):
        assert label in svg


def test_connector_fit_check():
    """面に収まらない開口を検出すること。"""
    component = Component(
        id="c", name="c", category="board", size=(50.0, 40.0, 10.0),
        confidence="user_provided",
    )
    assert connector_fits(component, Connector("ok", (0, 0, 0), (8.0, 3.0), "-y", "drawing"))
    assert not connector_fits(component, Connector("ng", (0, 0, 0), (48.0, 48.0), "-y", "drawing"))


def test_every_part_has_a_drawing():
    """全部品に図が付くこと。"""
    for part_id, component in load_parts().items():
        drawing = draw(component)
        assert drawing.svg.startswith("<svg"), f"{part_id}: 図が生成されていない"
        assert drawing.kind == "形状モデル", f"{part_id}: 直方体の近似のままになっている"


def test_every_part_is_listed_under_its_category():
    """全部品が、自分のカテゴリの section に 1 回だけ載ること。"""
    parts = load_parts()
    html = build_body(parts)
    sections = {s.split('"')[0]: s for s in html.split('id="category--')[1:]}
    assert list(sections) == [c for c in CATEGORIES if any(p.category == c for p in parts.values())]
    for part_id, component in parts.items():
        assert html.count(f'id="part--{part_id}"') == 1
        assert f'id="part--{part_id}"' in sections[component.category]
        for item in component.check:
            assert item in html, f"{part_id}: 要確認が載っていない"
        for variant in component.variants:
            assert variant.name in html, f"{part_id}: セットの内訳が載っていない"
        for item in component.design_notes:
            assert item in html, f"{part_id}: 設計上の注意が載っていない"


def test_catalog_writes_file(tmp_path):
    text = build_catalog(tmp_path / "catalog.html").read_text(encoding="utf-8")
    assert text.startswith("<!doctype html>")
    assert "<title>部品表</title>" in text


def test_connector_marks_follow_shape_origin():
    """形状モデルの原点が角でない部品でも、コネクタの印が部品の面に乗ること。"""
    from hwlib.bom_catalog import connector_marks
    from hwlib.library import load_shape

    for component in load_parts().values():
        if not component.connectors:
            continue
        part = load_shape(component.shape)()
        box = part.bounding_box()
        for mark in connector_marks(component, part):
            for value, axis in zip(mark.pos, "XYZ"):
                low, high = getattr(box.min, axis), getattr(box.max, axis)
                assert low - 0.01 <= value <= high + 0.01, f"{component.id}: {mark.label}"
