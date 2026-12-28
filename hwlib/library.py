"""部品（`parts/*.yaml`）の読み込みと検証。

1 部品 1 ファイル。寸法・出典・信頼度を持つ。

登録のルール:
  - 値は一次情報源（メーカーの機械図面・データシート）で裏を取り、source に URL を書く
  - 裏が取れない項目は書かない。推測値を入れると、それが正しい値として使われてしまう
  - 実測した値は confidence: measured とし、いつ何を測ったか note に残す
"""

from __future__ import annotations

import importlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import yaml
from build123d import Align, Box, Part

PARTS_DIR = Path(__file__).resolve().parent.parent / "parts"

# カテゴリ。カタログはこの順に並べる。
CATEGORIES = {
    "product": "完成品",
    "actuator": "アクチュエータ",
    "fastener": "ネジ",
    "board": "マイコン",
    "mechanical": "機構部品",
    "power": "電源",
    "sensor": "センサ",
    "wiring": "配線",
    "display_ui": "表示・操作",
}

# 寸法の信頼度
CONFIDENCE = {
    "datasheet": "メーカーの機械図面・データシートに基づく",
    "measured": "ノギスで実測した値",
    "user_provided": "ユーザが直接指定した値",
    "design": "自作部品の設計寸法",
    "provisional": "仮値。発注の前に実測して確定する",
}

# 部品ファイルに書ける項目。ここに無いキーは書き間違いとして弾く。
PART_FIELDS = {
    "id",          # 部品 id。ファイル名と一致させる
    "name",        # 製品名・型番
    "category",    # CATEGORIES のキー
    "size",        # [幅 X, 奥行き Y, 高さ Z] mm
    "mount_holes",
    "hole_dia",
    "connectors",
    "confidence",  # CONFIDENCE のキー
    "source",      # 出典 URL
    "datasheet",   # datasheets/ 配下に保存した図面の実体（任意）
    "shape",       # 実形状モデル "<module>:<関数>"（任意）
    "note",
}


class LibraryError(Exception):
    """部品データの不備。"""


@dataclass
class Connector:
    """部品のコネクタ。

    pos は部品ローカル座標系（部品の最小コーナーが原点）でのコネクタ中心。
    depth はケーブルを挿し抜きするために外側に必要な空間の奥行き。
    """

    name: str
    pos: tuple[float, float, float]
    size: tuple[float, float]
    face: str  # "+x", "-x", "+y", "-y", "+z", "-z"
    depth: float = 10.0


@dataclass
class Component:
    """1 部品。size は (幅 X, 奥行き Y, 高さ Z) mm、mount_holes は取付穴中心 (x, y)。"""

    id: str
    name: str
    category: str
    size: tuple[float, float, float]
    confidence: str
    source: str = ""
    mount_holes: list[tuple[float, float]] = field(default_factory=list)
    hole_dia: float = 0.0
    connectors: list[Connector] = field(default_factory=list)
    note: str = ""
    shape: str = ""
    datasheet: str = ""

    def mock(self) -> Part:
        """外形の直方体。原点は最小コーナー。"""
        return Box(*self.size, align=(Align.MIN, Align.MIN, Align.MIN))


def component_from_dict(raw: dict[str, Any], where: str = "部品") -> Component:
    """辞書を検証して Component にする。不備があれば LibraryError。"""
    unknown = set(raw) - PART_FIELDS
    if unknown:
        raise LibraryError(
            f"{where}: 知らない項目 {sorted(unknown)}。書けるのは {sorted(PART_FIELDS)}"
        )
    for key in ("id", "name"):
        if not raw.get(key):
            raise LibraryError(f"{where}: {key} が未記入")
    size = raw.get("size")
    if not size or len(size) != 3 or any(v is None or v <= 0 for v in size):
        raise LibraryError(f"{where}: size が未確定（[幅, 奥行き, 高さ] mm を調査すること）")
    if raw.get("category") not in CATEGORIES:
        raise LibraryError(
            f"{where}: category が不正 '{raw.get('category')}' — {sorted(CATEGORIES)}"
        )
    if raw.get("confidence") not in CONFIDENCE:
        raise LibraryError(
            f"{where}: confidence が不正 '{raw.get('confidence')}' — {sorted(CONFIDENCE)}。"
            "ネットで確定できないならユーザに実測を依頼する"
        )
    if raw["confidence"] == "datasheet" and not raw.get("source"):
        raise LibraryError(f"{where}: confidence=datasheet なら source（出典 URL）が必要")

    return Component(
        id=raw["id"],
        name=raw["name"],
        category=raw["category"],
        size=tuple(float(v) for v in size),
        confidence=raw["confidence"],
        source=raw.get("source", ""),
        mount_holes=[tuple(h) for h in raw.get("mount_holes", [])],
        hole_dia=raw.get("hole_dia", 0.0),
        connectors=[
            Connector(c["name"], tuple(c["pos"]), tuple(c["size"]), c["face"], c.get("depth", 10.0))
            for c in raw.get("connectors", [])
        ],
        note=(raw.get("note") or "").strip(),
        shape=raw.get("shape", ""),
        datasheet=raw.get("datasheet", ""),
    )


def load_parts(parts_dir: Path = PARTS_DIR) -> dict[str, Component]:
    """`parts/*.yaml` を全部読む。id をキーにした辞書。"""
    parts: dict[str, Component] = {}
    for path in sorted(parts_dir.glob("*.yaml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise LibraryError(f"{path}: 中身が辞書ではありません")
        component = component_from_dict(data, str(path))
        if component.id != path.stem:
            raise LibraryError(
                f"{path}: id が '{component.id}' でファイル名 '{path.stem}' と違います"
            )
        parts[component.id] = component
    return parts


def load_shape(spec: str) -> Callable[[], Any]:
    """`shape:` の指す実形状モデルの関数を取り出す。

    書式は "<module>:<関数>"（例: "parts.xl330:body"）。
    形状は build123d の Part を返す引数なしの関数であること。
    """
    module_name, _, func_name = spec.partition(":")
    if not module_name or not func_name:
        raise LibraryError(f"shape: '{spec}' の書式が不正です（'<module>:<関数>' で書く）")
    try:
        return getattr(importlib.import_module(module_name), func_name)
    except (ImportError, AttributeError) as e:
        raise LibraryError(f"shape: '{spec}' を解決できません（{type(e).__name__}: {e}）") from e
