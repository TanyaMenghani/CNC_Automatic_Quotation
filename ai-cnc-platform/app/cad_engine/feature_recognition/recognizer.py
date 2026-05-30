"""
Feature Recognition — Phase 1
==============================
Identifies manufacturing features (holes, pockets, slots, threads, bosses)
from STEP file text content.

Phase 1 uses keyword and pattern matching against the STEP entity names.
Phase 3 will use full geometric algorithms on the B-rep (walk the face
adjacency graph, classify feature types from surface normals and curvature).

The output format is intentionally stable: a dict of feature lists.
"""

import re
from dataclasses import dataclass, field, asdict
from typing import Optional
from pathlib import Path


@dataclass
class Feature:
    feature_type: str           # "hole", "pocket", "slot", "thread", "boss"
    subtype: Optional[str]      # "through", "blind", "counterbore", "countersink"
    count: int = 1
    confidence: str = "low"     # "high" / "medium" / "low" (Phase 1 = always low)
    notes: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class FeatureSet:
    holes: list[Feature] = field(default_factory=list)
    pockets: list[Feature] = field(default_factory=list)
    slots: list[Feature] = field(default_factory=list)
    threads: list[Feature] = field(default_factory=list)
    bosses: list[Feature] = field(default_factory=list)
    undercuts: list[Feature] = field(default_factory=list)
    thin_walls: list[Feature] = field(default_factory=list)
    freeform_surfaces: list[Feature] = field(default_factory=list)
    total_feature_count: int = 0
    complexity_score: int = 0   # 1-10; used by feasibility engine

    def to_dict(self) -> dict:
        d = {
            "holes": [f.to_dict() for f in self.holes],
            "pockets": [f.to_dict() for f in self.pockets],
            "slots": [f.to_dict() for f in self.slots],
            "threads": [f.to_dict() for f in self.threads],
            "bosses": [f.to_dict() for f in self.bosses],
            "undercuts": [f.to_dict() for f in self.undercuts],
            "thin_walls": [f.to_dict() for f in self.thin_walls],
            "freeform_surfaces": [f.to_dict() for f in self.freeform_surfaces],
            "total_feature_count": self.total_feature_count,
            "complexity_score": self.complexity_score,
        }
        return d


class FeatureRecognizer:
    """
    Scans STEP file content and returns a FeatureSet.

    Usage:
        recognizer = FeatureRecognizer()
        features = recognizer.recognize("/path/to/part.step")
    """

    # Entity name keywords that hint at feature types
    _HOLE_KEYWORDS = re.compile(
        r"\b(HOLE|DRILL|BORE|CYLINDRICAL_SURFACE|CIRCLE)\b", re.IGNORECASE
    )
    _POCKET_KEYWORDS = re.compile(
        r"\b(POCKET|PLANE_SURFACE|PLANAR_BOX|RECTANGULAR_CLOSED)\b", re.IGNORECASE
    )
    _SLOT_KEYWORDS = re.compile(
        r"\b(SLOT|GROOVE|CHANNEL|OPEN_SHELL)\b", re.IGNORECASE
    )
    _THREAD_KEYWORDS = re.compile(
        r"\b(THREAD|HELIX|SCREW|SPIRAL)\b", re.IGNORECASE
    )
    _BOSS_KEYWORDS = re.compile(
        r"\b(BOSS|PROTRUSION|EXTRUSION|RAISED)\b", re.IGNORECASE
    )
    _UNDERCUT_KEYWORDS = re.compile(
        r"\b(UNDERCUT|REENTRANT|DOVETAIL)\b", re.IGNORECASE
    )
    _FREEFORM_KEYWORDS = re.compile(
        r"\b(B_SPLINE|NURBS|BEZIER|SURFACE_OF_REVOLUTION|TOROIDAL)\b", re.IGNORECASE
    )

    def recognize(self, file_path: str) -> FeatureSet:
        content = Path(file_path).read_text(encoding="utf-8", errors="replace")
        return self._analyze(content)

    def _analyze(self, content: str) -> FeatureSet:
        fs = FeatureSet()

        # Count keyword matches per feature type
        hole_hits = len(self._HOLE_KEYWORDS.findall(content))
        pocket_hits = len(self._POCKET_KEYWORDS.findall(content))
        slot_hits = len(self._SLOT_KEYWORDS.findall(content))
        thread_hits = len(self._THREAD_KEYWORDS.findall(content))
        boss_hits = len(self._BOSS_KEYWORDS.findall(content))
        undercut_hits = len(self._UNDERCUT_KEYWORDS.findall(content))
        freeform_hits = len(self._FREEFORM_KEYWORDS.findall(content))

        # Convert hits → Feature objects (conservative: divide by 3 to avoid over-counting)
        if hole_hits > 0:
            count = max(1, hole_hits // 3)
            fs.holes.append(Feature(
                feature_type="hole",
                subtype="unknown",
                count=count,
                confidence="low",
                notes=f"Detected {hole_hits} cylindrical-surface-related entities"
            ))

        if pocket_hits > 0:
            count = max(1, pocket_hits // 4)
            fs.pockets.append(Feature(
                feature_type="pocket",
                subtype="unknown",
                count=count,
                confidence="low",
                notes=f"Detected {pocket_hits} planar/pocket-related entities"
            ))

        if slot_hits > 0:
            fs.slots.append(Feature(
                feature_type="slot",
                subtype="unknown",
                count=max(1, slot_hits // 2),
                confidence="low",
                notes=f"Detected {slot_hits} slot/groove-related entities"
            ))

        if thread_hits > 0:
            fs.threads.append(Feature(
                feature_type="thread",
                subtype="unknown",
                count=max(1, thread_hits // 2),
                confidence="low",
                notes=f"Detected {thread_hits} helix/thread-related entities"
            ))

        if boss_hits > 0:
            fs.bosses.append(Feature(
                feature_type="boss",
                subtype=None,
                count=max(1, boss_hits // 2),
                confidence="low",
                notes=f"Detected {boss_hits} protrusion-related entities"
            ))

        if undercut_hits > 0:
            fs.undercuts.append(Feature(
                feature_type="undercut",
                subtype=None,
                count=max(1, undercut_hits),
                confidence="low",
                notes="Undercut geometry detected — may require 5-axis or EDM"
            ))

        if freeform_hits > 0:
            fs.freeform_surfaces.append(Feature(
                feature_type="freeform_surface",
                subtype="b_spline",
                count=max(1, freeform_hits // 3),
                confidence="low",
                notes="B-spline/NURBS surfaces detected — complex geometry"
            ))

        # Totals
        fs.total_feature_count = (
            sum(f.count for f in fs.holes)
            + sum(f.count for f in fs.pockets)
            + sum(f.count for f in fs.slots)
            + sum(f.count for f in fs.threads)
            + sum(f.count for f in fs.bosses)
            + len(fs.undercuts)
            + len(fs.freeform_surfaces)
        )

        fs.complexity_score = self._score_complexity(fs)
        return fs

    def _score_complexity(self, fs: FeatureSet) -> int:
        """
        Returns 1–10.
        1 = simple block / prismatic part
        10 = highly complex (undercuts, freeform, many features)
        """
        score = 1
        score += min(3, fs.total_feature_count // 5)   # more features → more complex
        if fs.undercuts:
            score += 3
        if fs.freeform_surfaces:
            score += 2
        if fs.threads:
            score += 1
        return min(10, score)
