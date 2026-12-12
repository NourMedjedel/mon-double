"""Local integration plumbing on synthetic source/reference files, never real data."""

import asyncio
import csv
import json
import shutil
from pathlib import Path

import httpx
import pytest
import yaml
from test_real_statistics import prepare

from mon_double.api import create_app
from mon_double.local_release import LocalRelease, verified_manifest
from mon_double.profiling import sha256_file
from mon_double.real_statistics import NationalCube, build_national_cube, verify_and_measure
from mon_double.reference_tables import BANDS, TABLE_TITLE, compare_men7, read_men7
from mon_double.regional_statistics import build_regional_cube, verify_regions


@pytest.fixture(scope="module")
def reviewed_root(tmp_path_factory):
    root = tmp_path_factory.mktemp("synthetic-local-release")

    def repeat(rows):
        extra = rows[0].copy()
        extra[0], extra[3], extra[7], extra[8], extra[9], extra[-1] = (
            "045",
            "21",
            "105",
            "10",
            "5",
            2.0,
        )
        rows.append(extra)
        base = [row.copy() for row in rows]
        rows.extend(row.copy() for _ in range(399) for row in base)

    prepare(root, repeat)
    manifest = build_national_cube(root)
    raw_check = verify_and_measure(root, manifest, repetitions=1)
    (root / "data/reports/rp2023-national-verification.json").write_text(json.dumps(raw_check))
    # Independently hand-calculated totals from this tiny synthetic source fixture.
    reference = root / "data/raw/td_rp_men7_france2023.csv"
    cells = {"30 à 34 ans": (17000, 17000), "40 à 44 ans": (0, 800), "65 à 69 ans": (0, 800)}
    with reference.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream, delimiter=";")
        writer.writerows(
            [
                ["MEN7 - Population des ménages par sexe, âge et mode de cohabitation en 2023"],
                ["France entière"],
                [TABLE_TITLE],
                ["Mode de cohabitation", "Personnes vivant seules", "Ensemble"],
            ]
        )
        for ages in BANDS.values():
            for age in ages:
                writer.writerow([age, *cells.get(age, (0, 0))])
        writer.writerow(["Ensemble", 17000, 18600])
    registry_path = root / "data/sources.yml"
    registry = yaml.safe_load(registry_path.read_text())
    registry["validation_references"]["men7_rp2023"]["sha256"] = sha256_file(reference)
    registry_path.write_text(yaml.safe_dump(registry))
    with NationalCube(Path(manifest["artifact_path"])) as cube:
        official = compare_men7(cube, read_men7(reference))
    official.update(
        {
            "release_id": manifest["release_id"],
            "artifact_sha256": manifest["artifact_sha256"],
            "reference_sha256": sha256_file(reference),
            "real_data_release_allowed": False,
        }
    )
    (root / "data/reports/rp2023-official-verification.json").write_text(json.dumps(official))
    return root, Path(manifest["artifact_path"]).with_suffix(".json")


@pytest.fixture
def local_app(reviewed_root):
    root, manifest = reviewed_root
    app = create_app(local_release=manifest, repository_root=root)
    yield app
    app.state.local_release.close()


def request(app, method, path, *, client="127.0.0.1", base="http://127.0.0.1", **kwargs):
    async def perform():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app, client=(client, 1234)),
            base_url=base,
        ) as session:
            return await session.request(method, path, **kwargs)

    return asyncio.run(perform())


def test_real_local_metadata_and_weighted_card_are_distinct_from_synthetic(local_app):
    metadata = request(local_app, "GET", "/v1/dataset").json()
    assert metadata["data_kind"] == "insee"
    assert metadata["reference_year"] == 2023
    assert metadata["local_only"] is True
    assert metadata["public_release_allowed"] is False
    response = request(local_app, "POST", "/v1/portrait", json={"age_band": "30_39"})
    assert response.status_code == 200
    result = response.json()
    assert result["reference_year"] == 2023
    assert [card["id"] for card in result["cards"]] == [
        "profile_frequency",
        "age_comparison",
        "regional_mirror",
    ]
    assert result["cards"][1]["status"] == "not_applicable"
    assert result["cards"][2]["status"] == "not_applicable"
    assert result["cards"][0]["metric"]["value"] == 91.4
    assert result["cards"][0]["metric"]["operator"] == "eq"
    assert result["source_url"].startswith("https://www.insee.fr/")
    assert response.headers["cache-control"] == "no-store"
    assert request(local_app, "GET", "/data/raw/RP2023_indreg.parquet").status_code == 404
    assert not any(
        term in response.text for term in ("raw_n", "sum_w", "effective_n", "PRIVATE_CANARY")
    )


def test_commute_has_employed_denominator_and_unknown_profile_is_suppressed(local_app):
    working = request(
        local_app, "POST", "/v1/portrait", json={"age_band": "30_39", "commute": "public_transit"}
    ).json()
    assert working["cards"][0]["metric"]["value"] == 95.5
    assert "en emploi" in working["cards"][0]["denominator_label"]
    absent = request(
        local_app, "POST", "/v1/portrait", json={"age_band": "18_24", "housing": "rent_free"}
    ).json()
    assert absent["cards"][0]["status"] == "suppressed"
    assert "metric" not in absent["cards"][0]
    assert len(absent["cards"][0]["criteria_used"]) == 2


@pytest.mark.parametrize(
    "options",
    [
        {"client": "203.0.113.1"},
        {"base": "https://example.com"},
        {"headers": {"Origin": "https://example.com"}},
        {"headers": {"Origin": "null"}},
        {"headers": {"Origin": "http://["}},
    ],
)
def test_nonlocal_clients_hosts_and_origins_cannot_access_real_mode(local_app, options):
    response = request(
        local_app,
        "POST",
        "/v1/portrait",
        json={"age_band": "30_39", "secret": "PRIVATE_CANARY"},
        **options,
    )
    assert response.status_code == 403
    assert "PRIVATE_CANARY" not in response.text


def test_local_frontend_origin_is_accepted_and_validation_never_echoes_profile(local_app):
    response = request(
        local_app,
        "POST",
        "/v1/portrait",
        headers={"Origin": "http://127.0.0.1:5174"},
        json={"age_band": "30_39", "name": "PRIVATE_CANARY"},
    )
    assert response.status_code == 422
    assert "PRIVATE_CANARY" not in response.text


@pytest.mark.parametrize(
    "change", ["stale_report", "changed_artifact", "public_path", "publish_flag"]
)
def test_invalid_or_unreviewed_local_release_never_falls_back_to_real_mode(
    reviewed_root, tmp_path, change
):
    root, source_manifest = reviewed_root
    copy = tmp_path / "private-root"
    shutil.copytree(root, copy)
    manifest_path = copy / "data/staging" / source_manifest.name
    if change == "stale_report":
        path = copy / "data/reports/rp2023-national-verification.json"
        report = json.loads(path.read_text())
        report["release_id"] = "obsolete"
        path.write_text(json.dumps(report))
    elif change == "changed_artifact":
        manifest_path.with_suffix(".parquet").write_bytes(b"corrupt")
    elif change == "public_path":
        public = copy / "public.json"
        public.write_bytes(manifest_path.read_bytes())
        manifest_path = public
    else:
        manifest = json.loads(manifest_path.read_text())
        manifest["real_data_release_allowed"] = True
        manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError):
        create_app(local_release=manifest_path, repository_root=copy)


def test_serving_does_not_need_raw_data_or_intermediate_cube(reviewed_root, tmp_path):
    root, source_manifest = reviewed_root
    copy = tmp_path / "serving-only"
    shutil.copytree(root, copy)
    shutil.rmtree(copy / "data/raw")
    (copy / "data/staging/rp2023-candidate.parquet").unlink()
    assert verified_manifest(copy).name == source_manifest.name
    release = LocalRelease(verified_manifest(copy), copy)
    try:
        from mon_double.contracts import Profile

        assert release.portrait(Profile(age_band="30_39")).cards[0].metric.value == 91.4
    finally:
        release.close()


def test_three_card_release_loads_without_source_and_binds_regional_version(
    reviewed_root, tmp_path
):
    from mon_double.contracts import Profile

    original, _manifest = reviewed_root
    root = tmp_path / "complete-local-release"
    shutil.copytree(original, root)
    regional = build_regional_cube(root)
    report = verify_regions(root, regional)
    (root / "data/reports/rp2023-regional-verification.json").write_text(json.dumps(report))
    shutil.rmtree(root / "data/raw")
    (root / "data/staging/rp2023-candidate.parquet").unlink()
    release = LocalRelease(verified_manifest(root), root)
    try:
        result = release.portrait(Profile(age_band="30_39", education="higher"))
        assert len(result.cards) == 3
        assert result.cards[2].release_id == regional["release_id"]
        assert release.metadata()["features"]["regional_mirror"] is True
        assert release.metadata()["public_release_allowed"] is False
    finally:
        release.close()
