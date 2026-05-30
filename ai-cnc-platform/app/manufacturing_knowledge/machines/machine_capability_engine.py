"""
Machine Capability Engine
==========================
Given a parsed geometry + feature set + material, determines which of
the shop's machines can produce the part, and why.

This is pure rule-based logic — no AI needed.  Rules come from the
company's capability profile (configs/company_profiles/).
"""

import json
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional

from app.cad_engine.parsers.step_parser import GeometryData
from app.cad_engine.feature_recognition.recognizer import FeatureSet
from app.core.config import settings


@dataclass
class MachineMatch:
    machine_id: str
    machine_name: str
    machine_type: str
    is_capable: bool
    reasons_pass: list[str] = field(default_factory=list)
    reasons_fail: list[str] = field(default_factory=list)
    is_recommended: bool = False


@dataclass
class FeasibilityResult:
    verdict: str                        # "feasible" | "conditional" | "not_feasible"
    reasons: list[str] = field(default_factory=list)
    recommended_machine: Optional[str] = None
    machine_matches: list[MachineMatch] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "verdict": self.verdict,
            "reasons": self.reasons,
            "recommended_machine": self.recommended_machine,
            "machine_matches": [
                {
                    "machine_id": m.machine_id,
                    "machine_name": m.machine_name,
                    "is_capable": m.is_capable,
                    "is_recommended": m.is_recommended,
                    "reasons_pass": m.reasons_pass,
                    "reasons_fail": m.reasons_fail,
                }
                for m in self.machine_matches
            ],
        }


class MachineCapabilityEngine:
    """
    Loads the company capability profile and checks each machine against
    the part's requirements.

    Usage:
        engine = MachineCapabilityEngine(company_id="default_company")
        result = engine.check(geometry, features, material="aluminum", tolerance_mm=0.05)
    """

    def __init__(self, company_id: str = "default_company"):
        self.company_id = company_id
        self._profile = self._load_profile()

    def _load_profile(self) -> dict:
        profile_path = (
            Path("configs/company_profiles") / self.company_id / "machines.json"
        )
        if not profile_path.exists():
            raise FileNotFoundError(
                f"Company profile not found: {profile_path}. "
                "Make sure configs/company_profiles/default_company/machines.json exists."
            )
        with open(profile_path) as f:
            return json.load(f)

    def check(
        self,
        geometry: GeometryData,
        features: FeatureSet,
        material: str,
        tightest_tolerance_mm: Optional[float] = None,
        surface_finish_ra: Optional[float] = None,
    ) -> FeasibilityResult:
        """
        Run all capability rules and return a FeasibilityResult.
        """
        material_key = material.lower().replace(" ", "_")
        machines = self._profile.get("machines", [])
        matches: list[MachineMatch] = []

        for machine in machines:
            match = self._check_machine(
                machine, geometry, features,
                material_key, tightest_tolerance_mm, surface_finish_ra
            )
            matches.append(match)

        # Determine overall verdict
        capable_machines = [m for m in matches if m.is_capable]
        conditional_machines = [m for m in matches if not m.is_capable and len(m.reasons_pass) > 0]

        if capable_machines:
            verdict = "feasible"
            best = capable_machines[0]
            best.is_recommended = True
            reasons = [f"Part can be produced on: {', '.join(m.machine_name for m in capable_machines)}"]
            recommended_machine = best.machine_name
        elif conditional_machines:
            verdict = "conditional"
            reasons = ["No machine fully satisfies all requirements."]
            for m in matches:
                reasons.extend(m.reasons_fail)
            recommended_machine = None
        else:
            verdict = "not_feasible"
            reasons = ["No machine in the shop can produce this part as specified."]
            for m in matches:
                reasons.extend(m.reasons_fail)
            recommended_machine = None

        # Add feature-level warnings regardless of verdict
        feature_warnings = self._feature_warnings(features)
        reasons.extend(feature_warnings)

        return FeasibilityResult(
            verdict=verdict,
            reasons=reasons,
            recommended_machine=recommended_machine,
            machine_matches=matches,
        )

    def _check_machine(
        self,
        machine: dict,
        geometry: GeometryData,
        features: FeatureSet,
        material_key: str,
        tightest_tolerance_mm: Optional[float],
        surface_finish_ra: Optional[float],
    ) -> MachineMatch:
        match = MachineMatch(
            machine_id=machine["id"],
            machine_name=machine["name"],
            machine_type=machine["type"],
            is_capable=True,
        )

        bb = geometry.bounding_box

        # ── Rule 1: Envelope check ─────────────────────────────────────────
        if machine["type"] in ("cnc_3axis", "cnc_5axis"):
            env_x = machine.get("envelope_x_mm", 0)
            env_y = machine.get("envelope_y_mm", 0)
            env_z = machine.get("envelope_z_mm", 0)
            dims = sorted([bb.length, bb.width, bb.height])  # smallest to largest
            env_dims = sorted([env_x, env_y, env_z])
            fits = all(d <= e for d, e in zip(dims, env_dims))
            if fits:
                match.reasons_pass.append(
                    f"Part fits in work envelope ({bb.length:.1f}×{bb.width:.1f}×{bb.height:.1f} mm)"
                )
            else:
                match.reasons_fail.append(
                    f"Part ({bb.length:.1f}×{bb.width:.1f}×{bb.height:.1f} mm) "
                    f"exceeds machine envelope ({env_x}×{env_y}×{env_z} mm)"
                )
                match.is_capable = False

        elif machine["type"] == "lathe":
            max_dia = machine.get("max_diameter_mm", 0)
            max_len = machine.get("max_length_mm", 0)
            part_dia = max(bb.length, bb.width)
            part_len = bb.height
            if part_dia <= max_dia and part_len <= max_len:
                match.reasons_pass.append(
                    f"Part fits in lathe (dia {part_dia:.1f} mm, len {part_len:.1f} mm)"
                )
            else:
                match.reasons_fail.append(
                    f"Part (dia {part_dia:.1f} mm, len {part_len:.1f} mm) "
                    f"exceeds lathe capacity (dia {max_dia} mm, len {max_len} mm)"
                )
                match.is_capable = False

        # ── Rule 2: Material support ───────────────────────────────────────
        supported = machine.get("materials_supported", [])
        if material_key in supported:
            match.reasons_pass.append(f"Material '{material_key}' is supported")
        else:
            match.reasons_fail.append(
                f"Material '{material_key}' is not in this machine's supported list: {supported}"
            )
            match.is_capable = False

        # ── Rule 3: Tolerance ──────────────────────────────────────────────
        if tightest_tolerance_mm is not None:
            machine_tol = machine.get("tightest_tolerance_mm", 0.05)
            if tightest_tolerance_mm >= machine_tol:
                match.reasons_pass.append(
                    f"Tolerance ±{tightest_tolerance_mm} mm achievable (machine can hold ±{machine_tol} mm)"
                )
            else:
                match.reasons_fail.append(
                    f"Required tolerance ±{tightest_tolerance_mm} mm is tighter than machine can hold (±{machine_tol} mm)"
                )
                match.is_capable = False

        # ── Rule 4: Undercuts ──────────────────────────────────────────────
        if features.undercuts and not machine.get("can_do_undercuts", False):
            match.reasons_fail.append(
                f"Part has undercut features — machine '{machine['name']}' cannot access them"
            )
            match.is_capable = False

        # ── Rule 5: Surface finish ─────────────────────────────────────────
        if surface_finish_ra is not None:
            machine_ra = machine.get("surface_finish_ra_min", 1.6)
            if surface_finish_ra >= machine_ra:
                match.reasons_pass.append(
                    f"Surface finish Ra {surface_finish_ra} µm achievable"
                )
            else:
                match.reasons_fail.append(
                    f"Required Ra {surface_finish_ra} µm is finer than machine minimum Ra {machine_ra} µm"
                )
                match.is_capable = False

        return match

    def _feature_warnings(self, features: FeatureSet) -> list[str]:
        """Generate advisory warnings that don't block feasibility."""
        warnings = []
        if features.threads:
            warnings.append("⚠️  Threaded features detected — confirm tap/die availability.")
        if features.freeform_surfaces:
            warnings.append("⚠️  B-spline/freeform surfaces detected — verify 5-axis capability or manual finishing.")
        if features.complexity_score >= 7:
            warnings.append(f"⚠️  High complexity score ({features.complexity_score}/10) — expect longer setup time.")
        return warnings
