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
    "board": "マイコン・基板",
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
    "variants",    # サイズ違いのセット品の内訳。size はその中の代表（図に描くもの）
    "origin",       # 座標の原点が外形の最小コーナーと違う場合、そこからのずれ
    "screw_holes",  # ネジ穴・取付穴。座標表と位置図を出す
    "connectors",
    "weight",      # 1 個の重量 g（セット品は書かない）
    "weight_basis",  # weight の根拠。WEIGHT_BASIS のキー
    "stock",       # 手持ちの数。セット品はセットの数。数えていなければ STOCK_MANY
    "confidence",  # CONFIDENCE のキー
    "source",      # 出典 URL
    "datasheet",   # datasheets/ 配下に保存した図面の実体（任意）
    "shape",       # 形状モデル "<module>:<関数>"（任意）
    "shape_basis",  # shape の形が何に基づくか（カタログに表示）
    "design_notes",  # 設計上の注意。この部品を組み込む設計で守ること
    "check",       # 要確認の項目。設計前に何を測る・確かめるか
    "note",
}


# 穴やコネクタの位置が何に基づくか
BASIS = {
    "drawing": "図面値",
    "design": "設計データ",
    "measured": "実測",
    "read": "図から読み取り",   # 設計にそのまま使えない。要確認として表示する
}

# 手持ちの数を数えていないが十分にあるとき、stock に書く値
STOCK_MANY = "多数"

# 重量の根拠
WEIGHT_BASIS = {
    "datasheet": "公称値",
    "measured": "実測",
    "design": "設計値",
}

FACES = ("+x", "-x", "+y", "-y", "+z", "-z")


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
    face: str  # FACES のいずれか
    basis: str  # BASIS のキー
    depth: float = 10.0


@dataclass
class ScrewHoles:
    """同じ種類のネジ穴のまとまり。

    positions は部品の最小コーナーを原点とする座標。穴のある面が ±z なら (X, Y)、
    ±x なら (Y, Z)、±y なら (X, Z)。裏側の面でも向きを変えず、同じ軸の座標で書く。
    """

    label: str      # 図での記号（A なら A1, A2, ...）
    name: str
    face: str       # 穴の開いている面
    screw: str      # 使うネジ
    spec: str       # 穴径と深さ
    dia: float      # ネジが通る部分の穴径
    basis: str      # BASIS のキー
    positions: list[tuple[float, float]]


@dataclass
class Variant:
    """セット品に入っている、同じ呼び径のまとまり。"""

    name: str              # 呼び径と種類
    lengths: list[float]   # 長さ mm。ナットなど長さの無いものは空
    count: str             # 本数


@dataclass
class Component:
    """1 部品。size は (幅 X, 奥行き Y, 高さ Z) mm。"""

    id: str
    name: str
    category: str
    size: tuple[float, float, float]
    confidence: str
    source: str = ""
    origin: tuple[float, float, float] = (0.0, 0.0, 0.0)
    variants: list[Variant] = field(default_factory=list)
    screw_holes: list[ScrewHoles] = field(default_factory=list)
    connectors: list[Connector] = field(default_factory=list)
    design_notes: list[str] = field(default_factory=list)
    check: list[str] = field(default_factory=list)
    note: str = ""
    shape: str = ""
    shape_basis: str = ""
    datasheet: str = ""
    weight: float | None = None   # 1 個の重量 g
    weight_basis: str = ""        # WEIGHT_BASIS のキー
    stock: int | str | None = None  # 手持ちの数か STOCK_MANY。None は未記入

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
    if raw.get("shape") and not raw.get("shape_basis"):
        raise LibraryError(f"{where}: shape があるなら shape_basis（形の根拠）が必要")

    weight = raw.get("weight")
    if weight is not None:
        if not isinstance(weight, (int, float)) or weight <= 0:
            raise LibraryError(f"{where}: weight は正の数（g）で書く")
        if raw.get("weight_basis") not in WEIGHT_BASIS:
            raise LibraryError(
                f"{where}: weight があるなら weight_basis が必要 — {sorted(WEIGHT_BASIS)}"
            )
    elif raw.get("weight_basis"):
        raise LibraryError(f"{where}: weight_basis があるのに weight が無い")
    stock = raw.get("stock")
    if stock is not None and stock != STOCK_MANY and (
        not isinstance(stock, int) or isinstance(stock, bool) or stock < 0
    ):
        raise LibraryError(f"{where}: stock は 0 以上の整数か「{STOCK_MANY}」で書く")

    for item in [*raw.get("screw_holes", []), *raw.get("connectors", [])]:
        if item.get("face") not in FACES or item.get("basis") not in BASIS:
            raise LibraryError(
                f"{where}: {item.get('name')} の face か basis が不正。"
                f"face は {list(FACES)}、basis は {sorted(BASIS)}"
            )
        if item["basis"] == "read" and not raw.get("check"):
            raise LibraryError(
                f"{where}: 図から読み取った位置（basis: read）があるなら、"
                "何を測るかを check に書くこと"
            )

    return Component(
        id=raw["id"],
        name=raw["name"],
        category=raw["category"],
        size=tuple(float(v) for v in size),
        confidence=raw["confidence"],
        source=raw.get("source", ""),
        origin=tuple(float(v) for v in raw.get("origin", (0, 0, 0))),
        variants=[
            Variant(v["name"], [float(n) for n in v.get("lengths", [])], v["count"])
            for v in raw.get("variants", [])
        ],
        screw_holes=[
            ScrewHoles(h["label"], h["name"], h["face"], h["screw"], h["spec"],
                       float(h["dia"]), h["basis"], [tuple(float(v) for v in p) for p in h["positions"]])
            for h in raw.get("screw_holes", [])
        ],
        connectors=[
            Connector(c["name"], tuple(c["pos"]), tuple(c["size"]), c["face"], c["basis"],
                      c.get("depth", 10.0))
            for c in raw.get("connectors", [])
        ],
        design_notes=raw.get("design_notes", []),
        check=raw.get("check", []),
        note=(raw.get("note") or "").strip(),
        shape=raw.get("shape", ""),
        shape_basis=raw.get("shape_basis", ""),
        datasheet=raw.get("datasheet", ""),
        weight=float(weight) if weight is not None else None,
        weight_basis=raw.get("weight_basis", ""),
        stock=stock,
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
    """`shape:` の指す形状モデルの関数を取り出す。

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
