import json
from pathlib import Path

import pytest
from test_real_statistics import prepare

from mon_double.regional_statistics import (
    build_regional_cube,
    open_verified_regional,
    verify_regions,
)


def test_regional_build_rolls_up_to_national_and_verifies_raw_source(tmp_path):
    prepare(tmp_path)
    regional = build_regional_cube(tmp_path)
    assert len(regional["region_codes"]) == 17
    assert regional["national_rollup_passed"] is True
    assert regional["real_data_release_allowed"] is False
    assert build_regional_cube(tmp_path)["cache_hit"] is True
    report = verify_regions(tmp_path, regional)
    assert report["region_checks"] == {"01": True, "11": True, "52": True}
    (tmp_path / "data/reports/rp2023-regional-verification.json").write_text(json.dumps(report))
    parent = json.loads(
        next((tmp_path / "data/staging").glob("rp2023-national-*.json")).read_text()
    )
    reader = open_verified_regional(tmp_path, parent)
    assert reader.release_id == regional["release_id"]
    reader.close()
    parent["release_id"] = "obsolete"
    with pytest.raises(ValueError, match="verification"):
        open_verified_regional(tmp_path, parent)
    Path(regional["artifact_path"]).write_bytes(b"corrupt")
    with pytest.raises(ValueError):
        verify_regions(tmp_path, regional)
