"""
Tests for the machine capability / feasibility engine.
Run with: pytest tests/test_feasibility.py -v
"""

import pytest
from app.cad_engine.parsers.step_parser import GeometryData, BoundingBox
from app.cad_engine.feature_recognition.recognizer import FeatureSet, Feature
from app.manufacturing_knowledge.machines.machine_capability_engine import (
    MachineCapabilityEngine, FeasibilityResult
)


def _make_geometry(length=100, width=80, height=40) -> GeometryData:
    g = GeometryData()
    g.bounding_box = BoundingBox(
        x_min=0, x_max=length,
        y_min=0, y_max=width,
        z_min=0, z_max=height,
    )
    return g


def _make_features(has_undercut=False, has_freeform=False) -> FeatureSet:
    fs = FeatureSet()
    if has_undercut:
        fs.undercuts.append(Feature(feature_type="undercut", subtype=None))
    if has_freeform:
        fs.freeform_surfaces.append(Feature(feature_type="freeform_surface", subtype="b_spline"))
    fs.complexity_score = 3
    return fs


@pytest.fixture
def engine():
    return MachineCapabilityEngine(company_id="default_company")


def test_small_aluminum_part_is_feasible(engine):
    g = _make_geometry(100, 80, 40)
    fs = _make_features()
    result = engine.check(g, fs, material="aluminum")
    assert result.verdict == "feasible"
    assert result.recommended_machine is not None


def test_oversized_part_fails_all_mills(engine):
    # 900×900×900 mm — too big for any machine in the profile
    g = _make_geometry(900, 900, 900)
    fs = _make_features()
    result = engine.check(g, fs, material="aluminum")
    assert result.verdict in ("conditional", "not_feasible")


def test_unsupported_material_fails(engine):
    g = _make_geometry(50, 50, 20)
    fs = _make_features()
    # "unobtainium" is not in any machine's materials list
    result = engine.check(g, fs, material="unobtainium")
    assert result.verdict in ("conditional", "not_feasible")


def test_undercut_blocked_on_3axis(engine):
    g = _make_geometry(100, 80, 40)
    fs = _make_features(has_undercut=True)
    result = engine.check(g, fs, material="aluminum")
    # 5-axis mill supports undercuts, so overall should still be feasible
    assert result.verdict == "feasible"
    # But the 3-axis mill should have failed
    mill_3ax = next((m for m in result.machine_matches if "3-Axis" in m.machine_name), None)
    assert mill_3ax is not None
    assert mill_3ax.is_capable is False


def test_tight_tolerance_blocks_3axis(engine):
    g = _make_geometry(50, 50, 20)
    fs = _make_features()
    # 0.005 mm — only the 5-axis can hold this
    result = engine.check(g, fs, material="aluminum", tightest_tolerance_mm=0.005)
    mill_3ax = next((m for m in result.machine_matches if "3-Axis" in m.machine_name), None)
    assert mill_3ax.is_capable is False


def test_titanium_not_on_lathe(engine):
    g = _make_geometry(50, 50, 20)
    fs = _make_features()
    result = engine.check(g, fs, material="titanium")
    lathe = next((m for m in result.machine_matches if "Lathe" in m.machine_name), None)
    assert lathe is not None
    assert lathe.is_capable is False


def test_result_to_dict_serialisable(engine):
    import json
    g = _make_geometry(100, 80, 40)
    fs = _make_features()
    result = engine.check(g, fs, material="aluminum")
    d = result.to_dict()
    json_str = json.dumps(d)
    assert "verdict" in d
    assert "machine_matches" in d
