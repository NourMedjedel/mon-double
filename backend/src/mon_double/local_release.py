"""Explicit local-only access to a verified private national aggregate."""

import hashlib
import json
import re
from pathlib import Path

import yaml

from mon_double import normalization, real_statistics
from mon_double.comparisons import POLICY_VERSION, age_card, regional_card
from mon_double.contracts import PortraitResponse, Profile
from mon_double.portrait import build_card
from mon_double.profiling import ELIGIBILITY_POLICY_VERSION, private_destination, sha256_file
from mon_double.real_statistics import NationalCube
from mon_double.reference_tables import BANDS
from mon_double.regional_statistics import open_verified_regional


def verified_manifest(root: Path) -> Path:
    report = json.loads((root / "data/reports/rp2023-national-verification.json").read_text())
    release_id = report.get("release_id", "")
    if not re.fullmatch(r"rp2023-national-[0-9a-f]{12}", release_id):
        raise ValueError("Invalid verified release identifier.")
    return root / "data/staging" / f"{release_id}.json"


class LocalRelease:
    def __init__(self, path: Path, root: Path):
        contract = root / "data/mappings/rp2023.yml"
        path = private_destination(path, contract, "staging")
        manifest = json.loads(path.read_text())
        artifact = private_destination(path.with_suffix(".parquet"), contract, "staging")
        registry = yaml.safe_load((root / "data/sources.yml").read_text())
        source = registry["sources"]["rp2023_indreg"]
        provenance = manifest["provenance"]
        raw_check = json.loads(
            (root / "data/reports/rp2023-national-verification.json").read_text()
        )
        official_check = json.loads(
            (root / "data/reports/rp2023-official-verification.json").read_text()
        )
        expected_checks = {f"{age}_{kind}" for age in BANDS for kind in ("total", "alone")}
        checks = [
            manifest.get("status") == "offline_candidate",
            manifest.get("real_data_release_allowed") is False,
            manifest.get("reference_year") == source["reference_year"] == 2023,
            manifest.get("data_kind") == "insee",
            manifest.get("source_url") == source["source_url"],
            artifact.name == f"{manifest['release_id']}.parquet",
            sha256_file(artifact) == manifest["artifact_sha256"],
            provenance.get("source_sha256") == source["national_data"]["sha256"],
            provenance.get("source_metadata_sha256")
            == hashlib.sha256(json.dumps(source, sort_keys=True).encode()).hexdigest(),
            provenance.get("eligibility_policy_version") == ELIGIBILITY_POLICY_VERSION,
            provenance.get("metadata_contract_sha256") == sha256_file(contract),
            provenance.get("normalization_code_sha256")
            == sha256_file(Path(normalization.__file__)),
            provenance.get("builder_code_sha256") == sha256_file(Path(real_statistics.__file__)),
            provenance.get("questionnaire_sha256")
            == sha256_file(real_statistics.QUESTIONNAIRE_PATH),
            raw_check.get("raw_source_checksum_verified") is True,
            set(raw_check.get("measurements", {})) == set(real_statistics.REFERENCE_CASES),
            all(
                item.get("equivalence_passed") is True
                for item in raw_check.get("measurements", {}).values()
            ),
            official_check.get("reference_sha256")
            == registry["validation_references"]["men7_rp2023"]["sha256"],
            set(official_check.get("checks", {})) == expected_checks,
            all(item.get("passed") is True for item in official_check.get("checks", {}).values()),
        ]
        for report in (raw_check, official_check):
            checks.extend(
                [
                    report.get("release_id") == manifest["release_id"],
                    report.get("artifact_sha256") == manifest["artifact_sha256"],
                    report.get("real_data_release_allowed") is False,
                ]
            )
        if not all(checks):
            raise ValueError(
                "Local release checks failed. Rebuild and verify the source and official marginals."
            )
        self.manifest = manifest
        self.cube = NationalCube(artifact)
        self.region_labels = yaml.safe_load(contract.read_text())["fields"]["REGION"]["codes"]
        try:
            self.regions = open_verified_regional(root, manifest)
        except Exception:
            self.cube.close()
            raise

    def metadata(self) -> dict:
        return {
            "release_id": self.manifest["release_id"],
            "data_kind": "insee",
            "reference_year": 2023,
            "methodology_version": POLICY_VERSION,
            "features": {"age_comparison": True, "regional_mirror": self.regions is not None},
            "regional_release_id": self.regions.release_id if self.regions else None,
            "source_url": self.manifest["source_url"],
            "attribution": self.manifest["attribution"],
            "description": (
                "Aperçu local de statistiques pondérées du recensement 2023, France hors Mayotte."
            ),
            "real_data_enabled": True,
            "public_release_allowed": False,
            "local_only": True,
        }

    def portrait(self, profile: Profile) -> PortraitResponse:
        comparison = self.cube.compare(profile)
        return PortraitResponse(
            release_id=self.manifest["release_id"],
            data_kind="insee",
            reference_year=2023,
            methodology_version=POLICY_VERSION,
            source_url=self.manifest["source_url"],
            attribution=self.manifest["attribution"],
            scope="Adultes en logement ordinaire, France hors Mayotte, exclusion MOCO approuvée.",
            cards=[
                build_card(
                    profile,
                    comparison.matching,
                    comparison.complement,
                    comparison.eligible,
                    self.manifest["release_id"],
                    real=True,
                ),
                age_card(profile, self.cube, self.manifest["release_id"]),
                regional_card(
                    profile,
                    comparison,
                    self.regions.compare(profile) if self.regions else None,
                    self.region_labels,
                    self.regions.release_id if self.regions else self.manifest["release_id"],
                ),
            ],
            warnings=[
                "Aperçu local. Estimation du RP2023, pas de la population actuelle. "
                "Aucun individu n’est recherché."
            ],
        )

    def close(self):
        self.cube.close()
        if self.regions:
            self.regions.close()
