"""
Tests for the STEP file parser.
Run with: pytest tests/test_step_parser.py -v
"""

import tempfile
import os
import pytest
from app.cad_engine.parsers.step_parser import STEPParser, GeometryData
from app.core.exceptions import CADParsingError

# A minimal valid STEP file fragment with some CARTESIAN_POINTs
SAMPLE_STEP_CONTENT = """ISO-10303-21;
HEADER;
FILE_DESCRIPTION(('Open CASCADE Shape Model'),'2;1');
FILE_NAME('part.step','2024-01-01T00:00:00',('Author'),('Org'),'','','');
FILE_SCHEMA(('AUTOMOTIVE_DESIGN'));
ENDSEC;
DATA;
#1 = CARTESIAN_POINT('Origin',(0.0,0.0,0.0));
#2 = CARTESIAN_POINT('Pt1',(100.0,50.0,25.0));
#3 = CARTESIAN_POINT('Pt2',(0.0,50.0,25.0));
#4 = CARTESIAN_POINT('Pt3',(100.0,0.0,25.0));
#5 = ADVANCED_FACE('Face1',(#10),#11,.T.);
#6 = ADVANCED_FACE('Face2',(#12),#13,.T.);
#7 = EDGE_CURVE('Edge1',#1,#2,#3,.T.);
#8 = VERTEX_POINT('V1',#1);
#9 = LENGTH_UNIT(.,MILLI_M_LENGTH_UNIT,.);
ENDSEC;
END-ISO-10303-21;
"""


@pytest.fixture
def sample_step_file():
    """Create a temporary STEP file for testing."""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.step', delete=False) as f:
        f.write(SAMPLE_STEP_CONTENT)
        path = f.name
    yield path
    os.unlink(path)


def test_parser_returns_geometry_data(sample_step_file):
    parser = STEPParser()
    result = parser.parse(sample_step_file)
    assert isinstance(result, GeometryData)


def test_bounding_box_correct(sample_step_file):
    parser = STEPParser()
    result = parser.parse(sample_step_file)
    bb = result.bounding_box
    # Points go from 0→100, 0→50, 0→25
    assert bb.x_min == pytest.approx(0.0)
    assert bb.x_max == pytest.approx(100.0)
    assert bb.length == pytest.approx(100.0)
    assert bb.width == pytest.approx(50.0)
    assert bb.height == pytest.approx(25.0)


def test_entity_counts(sample_step_file):
    parser = STEPParser()
    result = parser.parse(sample_step_file)
    assert result.face_count == 2    # Two ADVANCED_FACE entities
    assert result.edge_count == 1    # One EDGE_CURVE entity
    assert result.vertex_count == 1  # One VERTEX_POINT entity


def test_file_not_found_raises():
    parser = STEPParser()
    with pytest.raises(CADParsingError):
        parser.parse("/nonexistent/path/part.step")


def test_wrong_extension_raises():
    parser = STEPParser()
    with pytest.raises(CADParsingError):
        parser.parse("/some/file.stl")


def test_to_dict_is_serialisable(sample_step_file):
    import json
    parser = STEPParser()
    result = parser.parse(sample_step_file)
    d = result.to_dict()
    # Should not raise
    json_str = json.dumps(d)
    assert "bounding_box" in d
    assert "face_count" in d
