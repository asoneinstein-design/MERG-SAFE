from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
import json


@dataclass
class Obstruction:
    id: str
    label: str
    polygon_xy: list[list[float]]
    start_s: float = 0.0
    end_s: float = 1e12
    category: str = "other"
    confirmed: bool = True
    source: str = "manual"
    notes: str = ""

    @classmethod
    def from_dict(cls, obj: dict[str, Any]) -> "Obstruction":
        return cls(
            id=str(obj.get("id", "O1")),
            label=str(obj.get("label", "Unclassified obstruction")),
            polygon_xy=[[float(p[0]), float(p[1])] for p in obj["polygon_xy"]],
            start_s=float(obj.get("start_s", 0.0)),
            end_s=float(obj.get("end_s", 1e12)),
            category=str(obj.get("category", "other")),
            confirmed=bool(obj.get("confirmed", True)),
            source=str(obj.get("source", "manual")),
            notes=str(obj.get("notes", "")),
        )


@dataclass
class SiteConfig:
    site_id: str
    site_name: str
    video_fps_hint: float
    annotation_image_size: list[int]
    grid_resolution_m: float
    required_clear_width_m: float
    required_width_reference: str
    image_points: list[list[float]]
    world_points: list[list[float]]
    walking_zone_xy: list[list[float]]
    carriageway_xy: list[list[float]]
    crossing_zones_xy: list[list[list[float]]] = field(default_factory=list)
    muz_xy: list[list[float]] = field(default_factory=list)
    start_portal_xy: list[float] = field(default_factory=list)
    end_portal_xy: list[float] = field(default_factory=list)
    obstructions: list[Obstruction] = field(default_factory=list)
    notes: str = ""

    @classmethod
    def from_dict(cls, obj: dict[str, Any]) -> "SiteConfig":
        zones = obj.get("zones", {})
        calibration = obj.get("calibration", {})
        audit = obj.get("audit", {})
        portals = obj.get("portals", {})
        return cls(
            site_id=str(obj.get("site_id", "site-001")),
            site_name=str(obj.get("site_name", "Unnamed site")),
            video_fps_hint=float(obj.get("video_fps_hint", 0.0)),
            annotation_image_size=[int(v) for v in obj.get("annotation_image_size", [])],
            grid_resolution_m=float(audit.get("grid_resolution_m", 0.10)),
            required_clear_width_m=float(audit.get("required_clear_width_m", 0.0)),
            required_width_reference=str(audit.get("required_width_reference", "")),
            image_points=[[float(p[0]), float(p[1])] for p in calibration.get("image_points", [])],
            world_points=[[float(p[0]), float(p[1])] for p in calibration.get("world_points", [])],
            walking_zone_xy=[[float(p[0]), float(p[1])] for p in zones.get("walking_zone_xy", [])],
            carriageway_xy=[[float(p[0]), float(p[1])] for p in zones.get("carriageway_xy", [])],
            crossing_zones_xy=[[[float(p[0]), float(p[1])] for p in poly] for poly in zones.get("crossing_zones_xy", [])],
            muz_xy=[[float(p[0]), float(p[1])] for p in zones.get("muz_xy", [])],
            start_portal_xy=[float(v) for v in portals.get("start_xy", [])],
            end_portal_xy=[float(v) for v in portals.get("end_xy", [])],
            obstructions=[Obstruction.from_dict(x) for x in obj.get("obstructions", [])],
            notes=str(obj.get("notes", "")),
        )

    def validate(self) -> list[str]:
        errors: list[str] = []
        if len(self.image_points) != 4 or len(self.world_points) != 4:
            errors.append("Calibration requires exactly four image_points and four matching world_points.")
        if len(self.walking_zone_xy) < 3:
            errors.append("walking_zone_xy must contain at least three ground-plane points.")
        if len(self.carriageway_xy) < 3:
            errors.append("carriageway_xy must contain at least three ground-plane points.")
        if len(self.start_portal_xy) != 2 or len(self.end_portal_xy) != 2:
            errors.append("Both start_xy and end_xy portal points are required.")
        if self.grid_resolution_m <= 0 or self.grid_resolution_m > 0.5:
            errors.append("grid_resolution_m must be > 0 and <= 0.5 metres.")
        if self.required_clear_width_m <= 0:
            errors.append("required_clear_width_m must be positive and must be set from the applicable site-specific criterion.")
        if not self.required_width_reference.strip():
            errors.append("required_width_reference must record the guidance/site classification used to select the width.")
        for obs in self.obstructions:
            if len(obs.polygon_xy) < 3:
                errors.append(f"Obstruction {obs.id} needs at least three polygon vertices.")
            if obs.end_s <= obs.start_s:
                errors.append(f"Obstruction {obs.id} has end_s <= start_s.")
        return errors


def load_site(path: str | Path) -> SiteConfig:
    with open(path, "r", encoding="utf-8") as f:
        return SiteConfig.from_dict(json.load(f))


def save_site(site_dict: dict[str, Any], path: str | Path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(site_dict, f, indent=2)
