"""
STEP File Parser
================
Reads a STEP (.step / .stp) file and extracts geometric measurements.

Phase 1 uses a pure-Python text parser to extract:
  - Bounding box (X, Y, Z extents)
  - Approximate volume
  - Surface area
  - Entity counts (faces, edges, vertices)

In Phase 2+, this module will be upgraded to use pythonOCC / OpenCascade
for full B-rep topology access.  The interface (what this module returns)
stays the same so the rest of the code doesn't need to change.
"""

import re
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field, asdict

from app.core.exceptions import CADParsingError


@dataclass
class BoundingBox:
    x_min: float = 0.0
    x_max: float = 0.0
    y_min: float = 0.0
    y_max: float = 0.0
    z_min: float = 0.0
    z_max: float = 0.0

    @property
    def length(self) -> float:
        return abs(self.x_max - self.x_min)

    @property
    def width(self) -> float:
        return abs(self.y_max - self.y_min)

    @property
    def height(self) -> float:
        return abs(self.z_max - self.z_min)

    @property
    def volume_bounding_box(self) -> float:
        """Volume of the bounding box (not the part itself)."""
        return self.length * self.width * self.height


@dataclass
class GeometryData:
    """Everything extracted from the STEP file."""
    bounding_box: BoundingBox = field(default_factory=BoundingBox)
    estimated_volume_mm3: float = 0.0
    estimated_surface_area_mm2: float = 0.0
    face_count: int = 0
    edge_count: int = 0
    vertex_count: int = 0
    entity_count: int = 0
    units: str = "MM"          # MM or INCH
    parse_method: str = "text" # "text" for Phase 1, "opencascade" for Phase 2+

    def to_dict(self) -> dict:
        d = asdict(self)
        # Flatten bounding_box for easier JSON storage
        bb = d.pop("bounding_box")
        d["bounding_box"] = bb
        d["bounding_box_length_mm"] = self.bounding_box.length
        d["bounding_box_width_mm"] = self.bounding_box.width
        d["bounding_box_height_mm"] = self.bounding_box.height
        return d


class STEPParser:
    """
    Parses a STEP file and returns a GeometryData object.

    Usage:
        parser = STEPParser()
        geometry = parser.parse("/path/to/part.step")
    """

    # STEP coordinate patterns
    _CARTESIAN_POINT_PATTERN = re.compile(
        r"CARTESIAN_POINT\s*\([^,]+,\s*\(([^)]+)\)\s*\)", re.IGNORECASE
    )
    _ADVANCED_FACE_PATTERN = re.compile(r"ADVANCED_FACE\s*\(", re.IGNORECASE)
    _EDGE_CURVE_PATTERN = re.compile(r"EDGE_CURVE\s*\(", re.IGNORECASE)
    _VERTEX_POINT_PATTERN = re.compile(r"VERTEX_POINT\s*\(", re.IGNORECASE)
    _UNIT_PATTERN = re.compile(r"LENGTH_UNIT.*?MILLI", re.IGNORECASE)

    def parse(self, file_path: str) -> GeometryData:
        path = Path(file_path)
        if not path.exists():
            raise CADParsingError(f"STEP file not found: {file_path}")
        if path.suffix.lower() not in (".step", ".stp"):
            raise CADParsingError(f"Not a STEP file: {file_path}")

        try:
            content = path.read_text(encoding="utf-8", errors="replace")
        except Exception as e:
            raise CADParsingError(f"Could not read STEP file: {e}")

        return self._extract_geometry(content)

    def _extract_geometry(self, content: str) -> GeometryData:
        geometry = GeometryData()

        # ── Units ──────────────────────────────────────────────────────────
        if self._UNIT_PATTERN.search(content):
            geometry.units = "MM"
        else:
            geometry.units = "UNKNOWN"

        # ── Entity counts ──────────────────────────────────────────────────
        geometry.face_count = len(self._ADVANCED_FACE_PATTERN.findall(content))
        geometry.edge_count = len(self._EDGE_CURVE_PATTERN.findall(content))
        geometry.vertex_count = len(self._VERTEX_POINT_PATTERN.findall(content))
        # Total DATA section entities
        geometry.entity_count = content.count("#") // 2  # rough approximation

        # ── Bounding box from CARTESIAN_POINT coordinates ──────────────────
        points = self._extract_cartesian_points(content)
        if points:
            geometry.bounding_box = self._compute_bounding_box(points)
            geometry.estimated_volume_mm3 = self._estimate_volume(
                geometry.bounding_box, geometry.face_count
            )
            geometry.estimated_surface_area_mm2 = self._estimate_surface_area(
                geometry.bounding_box
            )

        geometry.parse_method = "text"
        return geometry

    def _extract_cartesian_points(self, content: str) -> list[tuple[float, float, float]]:
        """Pull all (x, y, z) tuples from CARTESIAN_POINT entities."""
        points = []
        for match in self._CARTESIAN_POINT_PATTERN.finditer(content):
            coords_str = match.group(1)
            parts = [p.strip() for p in coords_str.split(",")]
            if len(parts) == 3:
                try:
                    x, y, z = float(parts[0]), float(parts[1]), float(parts[2])
                    points.append((x, y, z))
                except ValueError:
                    pass  # skip malformed entries
        return points

    def _compute_bounding_box(self, points: list[tuple[float, float, float]]) -> BoundingBox:
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        zs = [p[2] for p in points]
        return BoundingBox(
            x_min=min(xs), x_max=max(xs),
            y_min=min(ys), y_max=max(ys),
            z_min=min(zs), z_max=max(zs),
        )

    def _estimate_volume(self, bb: BoundingBox, face_count: int) -> float:
        """
        Very rough volume estimate.
        Solid parts are typically 40–70% of their bounding box volume.
        More faces = more complex = closer to 50% fill.
        Phase 2 will use real B-rep integration via OpenCascade.
        """
        fill_factor = 0.6 if face_count < 20 else 0.5
        return bb.volume_bounding_box * fill_factor

    def _estimate_surface_area(self, bb: BoundingBox) -> float:
        """Estimate surface area as 2× the sum of the three face areas."""
        l, w, h = bb.length, bb.width, bb.height
        return 2 * (l * w + l * h + w * h)
