"""Independent-check helpers (harborledger/validate.py)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from harborledger import validate  # noqa: E402


def test_ais_type_categories():
    assert validate.ais_type(70) == "cargo" and validate.ais_type(84) == "tanker"
    assert validate.ais_type(31) == "tug" and validate.ais_type(30) == "fishing"
    assert validate.ais_type(0) is None and validate.ais_type(None) is None


def test_flag_from_radio_id_and_country_names():
    assert validate.MID[303] == validate.MID[366] == "UNITED STATES"     # 303 = Alaska
    assert validate._country("KOREA, REPUBLIC OF") == "KOREA"
    assert validate._country("United States") == "UNITED STATES"
    assert validate._country("Liberia") == "LIBERIA"


def test_psix_types_cover_ais_categories():
    assert "tanker" in validate.PSIX_TYPE["Tank Ship"]
    assert "cargo" in validate.PSIX_TYPE["Freight Ship"]
