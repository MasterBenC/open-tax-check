import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from scripts import validate_release


ROOT = Path(__file__).resolve().parents[1]
_GITHUB_RELEASE_ENV_VARS = frozenset(
    {
        "GITHUB_BASE_REF",
        "GITHUB_EVENT_NAME",
        "GITHUB_EVENT_PATH",
        "GITHUB_HEAD_REF",
        "GITHUB_REF",
        "GITHUB_REF_NAME",
        "GITHUB_REF_PROTECTED",
        "GITHUB_REF_TYPE",
        "GITHUB_SHA",
    }
)


def without_github_release_env(source=None):
    environment = os.environ if source is None else source
    return {
        key: value
        for key, value in environment.items()
        if key not in _GITHUB_RELEASE_ENV_VARS and not key.startswith("GITHUB_REF")
    }


class ReleaseValidationTests(unittest.TestCase):
    def test_distribution_versions_must_match_package_and_release_tag(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            package = root / "src/open_tax_check"
            package.mkdir(parents=True)
            (package / "__init__.py").write_text(
                '__version__ = "1.0.0"\n', encoding="utf-8"
            )
            matching = (
                root / "dist/open_tax_check-1.0.0-py3-none-any.whl",
                root / "dist/open_tax_check-1.0.0.tar.gz",
            )

            self.assertIsNone(
                validate_release.validate_distribution_versions(
                    root,
                    matching,
                    {"GITHUB_REF_TYPE": "tag", "GITHUB_REF_NAME": "v1.0.0"},
                )
            )
            self.assertEqual(
                validate_release.validate_distribution_versions(
                    root,
                    matching,
                    {"GITHUB_REF_TYPE": "tag", "GITHUB_REF_NAME": "v1.0.1"},
                ),
                "release_version_invalid:tag_version_mismatch",
            )
            self.assertEqual(
                validate_release.validate_distribution_versions(
                    root,
                    (matching[0].with_name("open_tax_check-0.1.0-py3-none-any.whl"), matching[1]),
                    {},
                ),
                "release_version_invalid:artifact_version_mismatch",
            )

    def create_repository(self, directory, missing=()):
        root = Path(directory)
        for name in validate_release.REQUIRED:
            if name in missing:
                continue
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("safe public content\n", encoding="utf-8")
        package = root / "src/open_tax_check"
        package.mkdir(parents=True, exist_ok=True)
        (package / "__init__.py").write_text(
            '__version__ = "1.0.0"\n', encoding="utf-8"
        )
        subprocess.run(
            ["git", "init", "--quiet"], cwd=root, check=True, capture_output=True
        )
        return root

    def run_validator(self, root, *arguments):
        output = io.StringIO()
        with mock.patch.object(validate_release, "ROOT", root):
            with mock.patch.object(
                sys,
                "argv",
                ["validate_release.py", *arguments],
            ):
                with mock.patch.dict(
                    os.environ, without_github_release_env(), clear=True
                ):
                    with contextlib.redirect_stdout(output):
                        result = validate_release.main()
        return result, output.getvalue()

    def write_distribution_archives(
        self,
        root,
        *,
        wheel_members=(),
        sdist_members=(),
        include_self_service_contracts=True,
    ):
        wheel_members = tuple(wheel_members) + (
            "open_tax_check/report_assets/report.css",
            "open_tax_check/report_assets/fonts/NotoSansSC-VF.ttf",
            "open_tax_check/report_assets/fonts/OFL.txt",
        )
        sdist_members = tuple(sdist_members) + (
            "open_tax_check-1.0.0/src/open_tax_check/report_assets/report.css",
            "open_tax_check-1.0.0/src/open_tax_check/report_assets/fonts/NotoSansSC-VF.ttf",
            "open_tax_check-1.0.0/src/open_tax_check/report_assets/fonts/OFL.txt",
        )
        if include_self_service_contracts:
            wheel_members = tuple(wheel_members) + (
                "open_tax_check/external_providers.py",
                "open_tax_check/host_replays.py",
            )
            sdist_members = tuple(sdist_members) + (
                "open_tax_check-1.0.0/src/open_tax_check/external_providers.py",
                "open_tax_check-1.0.0/src/open_tax_check/host_replays.py",
                "open_tax_check-1.0.0/scripts/replay_external_providers.py",
                "open_tax_check-1.0.0/scripts/replay_host_integrations.py",
                "open_tax_check-1.0.0/scripts/validate_installed_wheel.py",
                "open_tax_check-1.0.0/tests/fixtures/host-replays/common-contract.json",
                "open_tax_check-1.0.0/tests/fixtures/provider-replays/cloud-ocr-page-2.json",
                "open_tax_check-1.0.0/tests/fixtures/provider-replays/fengniao-basic-info.json",
            )
        distribution = root / "dist"
        distribution.mkdir()
        wheel = distribution / "open_tax_check-1.0.0-py3-none-any.whl"
        with zipfile.ZipFile(wheel, "w") as archive:
            for member in wheel_members:
                archive.writestr(member, b"{}\n")
        sdist = distribution / "open_tax_check-1.0.0.tar.gz"
        with tarfile.open(sdist, "w:gz") as archive:
            for member in sdist_members:
                payload = b"{}\n"
                metadata = tarfile.TarInfo(member)
                metadata.size = len(payload)
                archive.addfile(metadata, io.BytesIO(payload))

    def write_api_key_assignment(
        self, path, variable_name, value, separator="=", quote="", spacing=""
    ):
        assignment = (
            variable_name
            + spacing
            + separator
            + spacing
            + quote
            + value
            + quote
            + "\n"
        )
        path.write_text(assignment, encoding="utf-8")
        return assignment

    def test_release_validator_passes(self):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts/validate_release.py")],
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=without_github_release_env(),
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("release validation passed", proc.stdout.lower())

    def test_pdf_fixture_is_marked_binary_by_git_attributes(self):
        fixture = "tests/fixtures/ocr/fictional-digital.pdf"
        proc = subprocess.run(
            ["git", "check-attr", "binary", "--", fixture],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )

        self.assertEqual(proc.stdout.strip(), f"{fixture}: binary: set")

    def test_tax_pack_release_surface_accepts_formal_stamp_calculation_bundle(self):
        self.assertIsNone(validate_release.validate_pack_release_surface(ROOT))

    def test_tax_pack_release_surface_rejects_stamp_calculation_period_gap(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copytree(
                ROOT / "src/open_tax_check/tax_packs",
                root / "src/open_tax_check/tax_packs",
            )
            shutil.copy2(ROOT / "pyproject.toml", root / "pyproject.toml")
            (
                root
                / "src/open_tax_check/tax_packs/"
                "stamp-tax-cn-2023-08-27.calculation.json"
            ).unlink()

            result = validate_release.validate_pack_release_surface(root)

        self.assertEqual(
            result,
            "tax_pack_release_invalid:stamp_calculation_period_gap",
        )

    def test_tax_pack_release_surface_rejects_deed_calculation_period_gap(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copytree(
                ROOT / "src/open_tax_check/tax_packs",
                root / "src/open_tax_check/tax_packs",
            )
            shutil.copy2(ROOT / "pyproject.toml", root / "pyproject.toml")
            (
                root
                / "src/open_tax_check/tax_packs/"
                "deed-tax-cn-2023-2026.calculation.json"
            ).unlink()

            result = validate_release.validate_pack_release_surface(root)

        self.assertEqual(
            result,
            "tax_pack_release_invalid:deed_calculation_period_gap",
        )

    def test_tax_pack_release_surface_rejects_vat_calculation_period_gap(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copytree(
                ROOT / "src/open_tax_check/tax_packs",
                root / "src/open_tax_check/tax_packs",
            )
            shutil.copy2(ROOT / "pyproject.toml", root / "pyproject.toml")
            (
                root
                / "src/open_tax_check/tax_packs/"
                "vat-cn-2023-2025.calculation.json"
            ).unlink()

            result = validate_release.validate_pack_release_surface(root)

        self.assertEqual(
            result,
            "tax_pack_release_invalid:vat_calculation_period_gap",
        )

    def test_tax_pack_release_surface_rejects_new_fixed_rate_pack_gap(self):
        cases = (
            (
                "vehicle-purchase-tax-cn-2023-2026.calculation.json",
                "vehicle_purchase_tax",
            ),
            (
                "tobacco-tax-cn-2023-2026.calculation.json",
                "tobacco_tax",
            ),
        )
        for filename, error_prefix in cases:
            with self.subTest(filename=filename):
                with tempfile.TemporaryDirectory() as directory:
                    root = Path(directory)
                    shutil.copytree(
                        ROOT / "src/open_tax_check/tax_packs",
                        root / "src/open_tax_check/tax_packs",
                    )
                    shutil.copy2(ROOT / "pyproject.toml", root / "pyproject.toml")
                    (root / "src/open_tax_check/tax_packs" / filename).unlink(
                        missing_ok=True
                    )

                    result = validate_release.validate_pack_release_surface(root)

                self.assertEqual(
                    result,
                    f"tax_pack_release_invalid:{error_prefix}_calculation_period_gap",
                )

    def test_tax_pack_release_surface_rejects_house_property_calculation_gap(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copytree(
                ROOT / "src/open_tax_check/tax_packs",
                root / "src/open_tax_check/tax_packs",
            )
            shutil.copy2(ROOT / "pyproject.toml", root / "pyproject.toml")
            (
                root
                / "src/open_tax_check/tax_packs/"
                "house-property-tax-cn-2023-2026.calculation.json"
            ).unlink(missing_ok=True)

            result = validate_release.validate_pack_release_surface(root)

        self.assertEqual(
            result,
            "tax_pack_release_invalid:house_property_tax_calculation_period_gap",
        )

    def test_tax_pack_release_surface_rejects_individual_income_tax_calculation_gap(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copytree(
                ROOT / "src/open_tax_check/tax_packs",
                root / "src/open_tax_check/tax_packs",
            )
            shutil.copy2(ROOT / "pyproject.toml", root / "pyproject.toml")
            (
                root
                / "src/open_tax_check/tax_packs/"
                "individual-income-tax-cn-2023-2026.calculation.json"
            ).unlink(missing_ok=True)

            result = validate_release.validate_pack_release_surface(root)

        self.assertEqual(
            result,
            "tax_pack_release_invalid:individual_income_tax_calculation_period_gap",
        )

    def test_tax_pack_release_surface_rejects_any_claimed_calculation_coverage_gap(self):
        cases = (
            (
                "consumption-tax-cn-2023-2026.calculation.json",
                "consumption_tax",
            ),
            (
                "land-appreciation-tax-cn-2023-2026.calculation.json",
                "land_appreciation_tax",
            ),
            (
                "resource-tax-cn-2023-2026.calculation.json",
                "resource_tax",
            ),
            (
                "customs-duty-cn-2024-12-2026.calculation.json",
                "customs_duty",
            ),
        )
        for filename, error_prefix in cases:
            with self.subTest(filename=filename):
                with tempfile.TemporaryDirectory() as directory:
                    root = Path(directory)
                    shutil.copytree(
                        ROOT / "src/open_tax_check/tax_packs",
                        root / "src/open_tax_check/tax_packs",
                    )
                    shutil.copy2(ROOT / "pyproject.toml", root / "pyproject.toml")
                    (root / "src/open_tax_check/tax_packs" / filename).unlink()

                    result = validate_release.validate_pack_release_surface(root)

                self.assertEqual(
                    result,
                    f"tax_pack_release_invalid:{error_prefix}_calculation_period_gap",
                )

    def test_tax_pack_release_surface_rejects_non_official_calculation_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copytree(
                ROOT / "src/open_tax_check/tax_packs",
                root / "src/open_tax_check/tax_packs",
            )
            shutil.copy2(ROOT / "pyproject.toml", root / "pyproject.toml")
            manifest = (
                root
                / "src/open_tax_check/tax_packs/"
                "stamp-tax-cn-2023-08-27.calculation.json"
            )
            payload = json.loads(manifest.read_text(encoding="utf-8"))
            payload["sources"][0]["url"] = "https://example.test/not-official"
            manifest.write_text(json.dumps(payload), encoding="utf-8")

            result = validate_release.validate_pack_release_surface(root)

        self.assertEqual(result, "tax_pack_release_invalid:non_official_source")

    def test_script_emits_utf8_when_inherited_encoding_cannot_encode_chinese(self):
        env = without_github_release_env()
        env["PYTHONIOENCODING"] = "cp1252"
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts/validate_release.py")],
            capture_output=True,
            env=env,
        )

        self.assertEqual(
            proc.returncode,
            0,
            proc.stderr.decode("utf-8", errors="replace"),
        )
        message = proc.stdout.decode("utf-8")
        self.assertIn("Skill 公开文件：", message)
        self.assertIn("release validation passed", message.lower())

    def test_volume_limits_are_explicit_binary_byte_limits(self):
        self.assertEqual(validate_release.SKILL_PUBLIC_LIMIT_BYTES, 250 * 1024)
        self.assertEqual(
            validate_release.PUBLIC_RELEASE_LIMIT_BYTES,
            5 * 1024 * 1024,
        )
        self.assertEqual(
            validate_release.DISTRIBUTION_FILE_LIMIT_BYTES,
            1 * 1024 * 1024,
        )
        self.assertEqual(validate_release.REPORT_FONT_LIMIT_BYTES, 17_775_268)
        self.assertEqual(
            validate_release.REPORT_FONT_PATH.as_posix(),
            "src/open_tax_check/report_assets/fonts/NotoSansSC-VF.ttf",
        )

    def test_report_assets_are_required_in_wheel_and_sdist(self):
        self.assertTrue({
            "open_tax_check/report_assets/report.css",
            "open_tax_check/report_assets/fonts/NotoSansSC-VF.ttf",
            "open_tax_check/report_assets/fonts/OFL.txt",
        }.issubset(validate_release.REQUIRED_WHEEL_MEMBERS))
        self.assertTrue({
            "src/open_tax_check/report_assets/report.css",
            "src/open_tax_check/report_assets/fonts/NotoSansSC-VF.ttf",
            "src/open_tax_check/report_assets/fonts/OFL.txt",
        }.issubset(validate_release.REQUIRED_SDIST_MEMBER_SUFFIXES))

    def test_ci_builds_before_strict_release_validation(self):
        workflow = (ROOT / ".github/workflows/ci.yml").read_text(
            encoding="utf-8"
        )
        build_step = "      - run: python -m build"
        strict_validation_step = (
            "      - run: python scripts/validate_release.py "
            "--require-distributions"
        )
        installed_wheel_step = (
            "      - run: python scripts/validate_installed_wheel.py --dist dist"
        )

        self.assertIn(strict_validation_step, workflow)
        self.assertIn(installed_wheel_step, workflow)
        self.assertLess(
            workflow.index(build_step),
            workflow.index(installed_wheel_step),
        )
        self.assertLess(
            workflow.index(installed_wheel_step),
            workflow.index(strict_validation_step),
        )
        self.assertNotIn(
            "      - run: python scripts/validate_release.py\n",
            workflow,
        )

    def test_require_distributions_rejects_missing_artifacts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.create_repository(directory)

            result, message = self.run_validator(
                root,
                "--require-distributions",
            )

        self.assertEqual(result, 1, message)
        self.assertIn(
            "expected exactly one wheel and one sdist",
            message,
        )

    def test_run_validator_ignores_inherited_github_release_env(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.create_repository(directory)
            with mock.patch.dict(
                os.environ,
                {
                    "GITHUB_REF": "refs/tags/v1.2.0",
                    "GITHUB_REF_NAME": "v1.2.0",
                    "GITHUB_REF_TYPE": "tag",
                    "GITHUB_SHA": "deadbeef",
                },
            ):
                result, message = self.run_validator(
                    root,
                    "--require-distributions",
                )

        self.assertEqual(result, 1, message)
        self.assertIn(
            "expected exactly one wheel and one sdist",
            message,
        )
        self.assertNotIn("tag_version_mismatch", message)

    def test_require_distributions_rejects_incomplete_or_ambiguous_sets(self):
        cases = (
            ("wheel_only", ("open_tax_check-1.0.0-py3-none-any.whl",)),
            ("sdist_only", ("open_tax_check-1.0.0.tar.gz",)),
            (
                "duplicate_wheel",
                (
                    "open_tax_check-1.0.0-py3-none-any.whl",
                    "open_tax_check-1.0.0-2-py3-none-any.whl",
                    "open_tax_check-1.0.0.tar.gz",
                ),
            ),
        )
        for case, names in cases:
            with self.subTest(case=case):
                with tempfile.TemporaryDirectory() as directory:
                    root = self.create_repository(directory)
                    (root / ".gitignore").write_text(
                        "dist/\n",
                        encoding="utf-8",
                    )
                    distribution = root / "dist"
                    distribution.mkdir()
                    for name in names:
                        (distribution / name).write_bytes(b"safe")

                    result, message = self.run_validator(
                        root,
                        "--require-distributions",
                    )

                self.assertEqual(result, 1, message)
                self.assertIn(
                    "expected exactly one wheel and one sdist",
                    message,
                )

    def test_require_distributions_accepts_exact_wheel_and_sdist(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.create_repository(directory)
            (root / ".gitignore").write_text("dist/\n", encoding="utf-8")
            self.write_distribution_archives(
                root,
                wheel_members=(
                    "open_tax_check/evidence_bundle.py",
                    "open_tax_check/structured_documents.py",
                    "open_tax_check/structured_document_providers.py",
                    "open_tax_check/source_paths.py",
                    "open_tax_check/tax_packs/"
                    "vat-cn-2023-2026.prototype.json",
                ),
                sdist_members=(
                    "open_tax_check-1.0.0/src/open_tax_check/evidence_bundle.py",
                    "open_tax_check-1.0.0/src/open_tax_check/structured_documents.py",
                    "open_tax_check-1.0.0/src/open_tax_check/structured_document_providers.py",
                    "open_tax_check-1.0.0/src/open_tax_check/source_paths.py",
                    "open_tax_check-1.0.0/src/open_tax_check/tax_packs/"
                    "vat-cn-2023-2026.prototype.json",
                    "open_tax_check-1.0.0/skills/open-tax-check/references/cn/"
                    "host-integrations.md",
                    "open_tax_check-1.0.0/tests/fixtures/structured_documents/financial-statement.json",
                    "open_tax_check-1.0.0/tests/fixtures/structured_documents/tax-return.json",
                ),
            )

            result, message = self.run_validator(
                root,
                "--require-distributions",
            )

        self.assertEqual(result, 0, message)
        self.assertIn("release validation passed", message.lower())

    def test_require_distributions_rejects_missing_self_service_replay_contracts(self):
        wheel_members = (
            "open_tax_check/evidence_bundle.py",
            "open_tax_check/external_providers.py",
            "open_tax_check/host_replays.py",
            "open_tax_check/structured_documents.py",
            "open_tax_check/structured_document_providers.py",
            "open_tax_check/source_paths.py",
            "open_tax_check/tax_packs/vat-cn-2023-2026.prototype.json",
        )
        sdist_suffixes = (
            "src/open_tax_check/evidence_bundle.py",
            "src/open_tax_check/external_providers.py",
            "src/open_tax_check/host_replays.py",
            "src/open_tax_check/structured_documents.py",
            "src/open_tax_check/structured_document_providers.py",
            "src/open_tax_check/source_paths.py",
            "src/open_tax_check/tax_packs/vat-cn-2023-2026.prototype.json",
            "skills/open-tax-check/references/cn/host-integrations.md",
            "scripts/replay_external_providers.py",
            "scripts/replay_host_integrations.py",
            "scripts/validate_installed_wheel.py",
            "tests/fixtures/host-replays/common-contract.json",
            "tests/fixtures/provider-replays/cloud-ocr-page-2.json",
            "tests/fixtures/provider-replays/fengniao-basic-info.json",
            "tests/fixtures/structured_documents/financial-statement.json",
            "tests/fixtures/structured_documents/tax-return.json",
        )
        cases = tuple(("wheel", member) for member in wheel_members[1:3]) + tuple(
            ("sdist", member) for member in sdist_suffixes[8:13]
        )

        for archive_kind, missing_member in cases:
            with self.subTest(archive_kind=archive_kind, missing_member=missing_member):
                with tempfile.TemporaryDirectory() as directory:
                    root = self.create_repository(directory)
                    (root / ".gitignore").write_text("dist/\n", encoding="utf-8")
                    self.write_distribution_archives(
                        root,
                        wheel_members=tuple(
                            member
                            for member in wheel_members
                            if archive_kind != "wheel" or member != missing_member
                        ),
                        sdist_members=tuple(
                            "open_tax_check-1.0.0/" + member
                            for member in sdist_suffixes
                            if archive_kind != "sdist" or member != missing_member
                        ),
                        include_self_service_contracts=False,
                    )

                    result, message = self.run_validator(
                        root,
                        "--require-distributions",
                    )

                self.assertEqual(result, 1, message)
                self.assertEqual(
                    message,
                    f"missing required package data: {missing_member}\n",
                )

    def test_require_distributions_rejects_missing_evidence_delivery_contracts(self):
        required_wheel_member = "open_tax_check/evidence_bundle.py"
        required_sdist_document = (
            "skills/open-tax-check/references/cn/host-integrations.md"
        )
        archived_sdist_document = (
            "open_tax_check-1.0.0/" + required_sdist_document
        )
        cases = (
            (
                "wheel_module",
                (
                    "open_tax_check/structured_documents.py",
                    "open_tax_check/structured_document_providers.py",
                    "open_tax_check/source_paths.py",
                    "open_tax_check/tax_packs/"
                    "vat-cn-2023-2026.prototype.json",
                ),
                (
                    "open_tax_check-1.0.0/src/open_tax_check/evidence_bundle.py",
                    "open_tax_check-1.0.0/src/open_tax_check/structured_documents.py",
                    "open_tax_check-1.0.0/src/open_tax_check/structured_document_providers.py",
                    "open_tax_check-1.0.0/src/open_tax_check/source_paths.py",
                    "open_tax_check-1.0.0/src/open_tax_check/tax_packs/"
                    "vat-cn-2023-2026.prototype.json",
                    archived_sdist_document,
                    "open_tax_check-1.0.0/tests/fixtures/structured_documents/financial-statement.json",
                    "open_tax_check-1.0.0/tests/fixtures/structured_documents/tax-return.json",
                ),
                required_wheel_member,
            ),
            (
                "sdist_document",
                (
                    required_wheel_member,
                    "open_tax_check/structured_documents.py",
                    "open_tax_check/structured_document_providers.py",
                    "open_tax_check/source_paths.py",
                    "open_tax_check/tax_packs/"
                    "vat-cn-2023-2026.prototype.json",
                ),
                (
                    "open_tax_check-1.0.0/src/open_tax_check/evidence_bundle.py",
                    "open_tax_check-1.0.0/src/open_tax_check/structured_documents.py",
                    "open_tax_check-1.0.0/src/open_tax_check/structured_document_providers.py",
                    "open_tax_check-1.0.0/src/open_tax_check/source_paths.py",
                    "open_tax_check-1.0.0/src/open_tax_check/tax_packs/"
                    "vat-cn-2023-2026.prototype.json",
                    "open_tax_check-1.0.0/tests/fixtures/structured_documents/financial-statement.json",
                    "open_tax_check-1.0.0/tests/fixtures/structured_documents/tax-return.json",
                ),
                required_sdist_document,
            ),
        )

        for case, wheel_members, sdist_members, missing_member in cases:
            with self.subTest(case=case):
                with tempfile.TemporaryDirectory() as directory:
                    root = self.create_repository(directory)
                    (root / ".gitignore").write_text("dist/\n", encoding="utf-8")
                    self.write_distribution_archives(
                        root,
                        wheel_members=wheel_members,
                        sdist_members=sdist_members,
                    )

                    result, message = self.run_validator(
                        root,
                        "--require-distributions",
                    )

                self.assertEqual(result, 1, message)
                self.assertEqual(
                    message,
                    f"missing required package data: {missing_member}\n",
                )

    def test_require_distributions_rejects_wheel_missing_tax_pack_manifest(self):
        required_wheel_member = (
            "open_tax_check/tax_packs/vat-cn-2023-2026.prototype.json"
        )
        required_sdist_member = (
            "open_tax_check-1.0.0/src/open_tax_check/tax_packs/"
            "vat-cn-2023-2026.prototype.json"
        )
        with tempfile.TemporaryDirectory() as directory:
            root = self.create_repository(directory)
            (root / ".gitignore").write_text("dist/\n", encoding="utf-8")
            self.write_distribution_archives(
                root,
                wheel_members=(
                    "open_tax_check/evidence_bundle.py",
                    "open_tax_check/structured_documents.py",
                    "open_tax_check/structured_document_providers.py",
                    "open_tax_check/source_paths.py",
                ),
                sdist_members=(
                    "open_tax_check-1.0.0/src/open_tax_check/evidence_bundle.py",
                    "open_tax_check-1.0.0/src/open_tax_check/structured_documents.py",
                    "open_tax_check-1.0.0/src/open_tax_check/structured_document_providers.py",
                    "open_tax_check-1.0.0/src/open_tax_check/source_paths.py",
                    required_sdist_member,
                    "open_tax_check-1.0.0/skills/open-tax-check/references/cn/"
                    "host-integrations.md",
                    "open_tax_check-1.0.0/tests/fixtures/structured_documents/financial-statement.json",
                    "open_tax_check-1.0.0/tests/fixtures/structured_documents/tax-return.json",
                ),
            )

            result, message = self.run_validator(
                root,
                "--require-distributions",
            )

        self.assertEqual(result, 1, message)
        self.assertEqual(
            message,
            f"missing required package data: {required_wheel_member}\n",
        )

    def test_require_distributions_rejects_sdist_missing_tax_pack_manifest(self):
        required_wheel_member = (
            "open_tax_check/tax_packs/vat-cn-2023-2026.prototype.json"
        )
        required_sdist_member = (
            "src/open_tax_check/tax_packs/vat-cn-2023-2026.prototype.json"
        )
        with tempfile.TemporaryDirectory() as directory:
            root = self.create_repository(directory)
            (root / ".gitignore").write_text("dist/\n", encoding="utf-8")
            self.write_distribution_archives(
                root,
                wheel_members=(
                    "open_tax_check/evidence_bundle.py",
                    "open_tax_check/structured_documents.py",
                    "open_tax_check/structured_document_providers.py",
                    "open_tax_check/source_paths.py",
                    required_wheel_member,
                ),
                sdist_members=(
                    "open_tax_check-1.0.0/src/open_tax_check/evidence_bundle.py",
                    "open_tax_check-1.0.0/src/open_tax_check/structured_documents.py",
                    "open_tax_check-1.0.0/src/open_tax_check/structured_document_providers.py",
                    "open_tax_check-1.0.0/src/open_tax_check/source_paths.py",
                    "open_tax_check-1.0.0/skills/open-tax-check/references/cn/"
                    "host-integrations.md",
                    "open_tax_check-1.0.0/tests/fixtures/structured_documents/financial-statement.json",
                    "open_tax_check-1.0.0/tests/fixtures/structured_documents/tax-return.json",
                ),
            )

            result, message = self.run_validator(
                root,
                "--require-distributions",
            )

        self.assertEqual(result, 1, message)
        self.assertEqual(
            message,
            f"missing required package data: {required_sdist_member}\n",
        )

    def test_release_validator_reports_actual_byte_sizes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.create_repository(directory)

            result, message = self.run_validator(root)

        self.assertEqual(result, 0, message)
        self.assertRegex(
            message,
            r"Skill 公开文件：\d+ 字节（上限 256000 字节）",
        )
        self.assertRegex(
            message,
            r"Git 公开发布内容：\d+ 字节（上限 5242880 字节）",
        )

    def test_oversized_skill_public_content_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.create_repository(directory)
            (root / "skills/open-tax-check/SKILL.md").write_bytes(
                b"x" * (250 * 1024 + 1)
            )

            result, message = self.run_validator(root)

        self.assertEqual(result, 1, message)
        self.assertIn("Skill 公开文件超过 256000 字节", message)

    def test_oversized_git_public_release_content_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.create_repository(directory)
            (root / "large-public.txt").write_bytes(b"x" * (5 * 1024 * 1024))

            result, message = self.run_validator(root)

        self.assertEqual(result, 1, message)
        self.assertIn("Git 公开发布内容超过 5242880 字节", message)

    def test_direct_text_symlink_to_oversized_external_file_is_rejected(self):
        relative_path = Path("large-public.txt")
        with tempfile.TemporaryDirectory() as directory:
            temp_path = Path(directory)
            root = self.create_repository(temp_path / "repository")
            external = temp_path / "external.txt"
            external.write_bytes(
                b"x" * (validate_release.PUBLIC_RELEASE_LIMIT_BYTES + 1)
            )
            link = root / relative_path
            try:
                link.symlink_to(external)
            except OSError as error:
                self.skipTest(f"file symlinks are unavailable: {error}")
            subprocess.run(
                ["git", "add", str(relative_path)],
                cwd=root,
                check=True,
                capture_output=True,
            )

            result, message = self.run_validator(root)

        self.assertEqual(result, 1, message)
        self.assertEqual(
            message,
            "unsafe public release path: "
            f"{relative_path} (unsafe_public_path)\n",
        )

    @unittest.skipIf(os.name == "nt", "POSIX parent symlink test")
    def test_text_file_under_parent_symlink_is_rejected(self):
        relative_path = Path("public/large-public.txt")
        with tempfile.TemporaryDirectory() as directory:
            temp_path = Path(directory)
            root = self.create_repository(temp_path / "repository")
            external = temp_path / "external"
            external.mkdir()
            (external / "large-public.txt").write_bytes(
                b"x" * (validate_release.PUBLIC_RELEASE_LIMIT_BYTES + 1)
            )
            link = root / "public"
            link.symlink_to(external, target_is_directory=True)
            candidates = tuple(
                Path(name) for name in validate_release.REQUIRED
            ) + (relative_path,)
            with mock.patch.object(
                validate_release,
                "public_paths",
                return_value=candidates,
            ):
                result, message = self.run_validator(root)

        self.assertEqual(result, 1, message)
        self.assertEqual(
            message,
            "unsafe public release path: "
            f"{relative_path} (unsafe_public_path)\n",
        )

    @unittest.skipUnless(
        os.name == "nt",
        "Windows junctions are only available on Windows",
    )
    def test_text_file_under_parent_junction_is_rejected(self):
        relative_path = Path("public/large-public.txt")
        with tempfile.TemporaryDirectory() as directory:
            temp_path = Path(directory)
            root = self.create_repository(temp_path / "repository")
            external = temp_path / "external"
            external.mkdir()
            (external / "large-public.txt").write_bytes(
                b"x" * (validate_release.PUBLIC_RELEASE_LIMIT_BYTES + 1)
            )
            link = root / "public"
            result = subprocess.run(
                ["cmd", "/c", "mklink", "/J", str(link), str(external)],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            if result.returncode != 0:
                self.skipTest(
                    f"junctions are unavailable: {result.stderr.strip()}"
                )
            try:
                subprocess.run(
                    ["git", "add", str(relative_path)],
                    cwd=root,
                    check=True,
                    capture_output=True,
                )
                validation_result, message = self.run_validator(root)
            finally:
                subprocess.run(
                    ["cmd", "/c", "rmdir", str(link)],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                )

        self.assertEqual(validation_result, 1, message)
        self.assertEqual(
            message,
            "unsafe public release path: "
            f"{relative_path} (unsafe_public_path)\n",
        )

    def test_oversized_distribution_artifacts_are_rejected(self):
        for name in ("open_tax_check-1.0.0-py3-none-any.whl", "open-tax-check.tar.gz"):
            with self.subTest(name=name):
                with tempfile.TemporaryDirectory() as directory:
                    root = self.create_repository(directory)
                    (root / ".gitignore").write_text(
                        "dist/\n", encoding="utf-8"
                    )
                    artifact = root / "dist" / name
                    artifact.parent.mkdir()
                    artifact.write_bytes(b"x" * (1024 * 1024 + 1))

                    result, message = self.run_validator(root)

                self.assertEqual(result, 1, message)
                self.assertIn("invalid distribution artifact", message)

    def test_only_exact_fictional_xls_fixture_is_allowed(self):
        fixture = ROOT / "tests/fixtures/fictional-journal.xls"
        relative_path = Path("tests/fixtures/fictional-journal.xls")
        with tempfile.TemporaryDirectory() as directory:
            root = self.create_repository(directory)
            target = root / relative_path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(fixture.read_bytes())

            result, message = self.run_validator(root)

        self.assertEqual(result, 0, message)
        self.assertIn("release validation passed", message.lower())

    def test_ocr_fixture_allowlist_is_explicit(self):
        self.assertIn("tests/fixtures/ocr/fictional-tax-note.png", validate_release.ALLOWED_BINARY_FIXTURES)
        self.assertIn("tests/fixtures/ocr/fictional-digital.pdf", validate_release.ALLOWED_BINARY_FIXTURES)
        self.assertIn(".model", validate_release.FORBIDDEN_BINARY_SUFFIXES)

    def test_tampered_fictional_xls_fixture_is_rejected(self):
        fixture = ROOT / "tests/fixtures/fictional-journal.xls"
        relative_path = Path("tests/fixtures/fictional-journal.xls")
        with tempfile.TemporaryDirectory() as directory:
            root = self.create_repository(directory)
            target = root / relative_path
            target.parent.mkdir(parents=True, exist_ok=True)
            tampered = bytearray(fixture.read_bytes())
            tampered[-1] ^= 1
            target.write_bytes(tampered)

            result, message = self.run_validator(root)

        self.assertEqual(result, 1, message)
        self.assertEqual(
            message,
            "forbidden public binary content in "
            f"{relative_path}: binary_public_content\n",
        )

    def test_wrong_sized_fictional_xls_fixture_is_rejected(self):
        fixture = ROOT / "tests/fixtures/fictional-journal.xls"
        relative_path = Path("tests/fixtures/fictional-journal.xls")
        with tempfile.TemporaryDirectory() as directory:
            root = self.create_repository(directory)
            target = root / relative_path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(fixture.read_bytes() + b"x")

            result, message = self.run_validator(root)

        self.assertEqual(result, 1, message)
        self.assertEqual(
            message,
            "forbidden public binary content in "
            f"{relative_path}: binary_public_content\n",
        )

    def test_exact_fictional_xls_bytes_at_other_path_are_rejected(self):
        fixture = ROOT / "tests/fixtures/fictional-journal.xls"
        relative_path = Path("tests/fixtures/copy.xls")
        with tempfile.TemporaryDirectory() as directory:
            root = self.create_repository(directory)
            target = root / relative_path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(fixture.read_bytes())

            result, message = self.run_validator(root)

        self.assertEqual(result, 1, message)
        self.assertEqual(
            message,
            "forbidden public binary content in "
            f"{relative_path}: binary_public_content\n",
        )

    @unittest.skipUnless(
        os.name == "nt",
        "Windows junctions are only available on Windows",
    )
    def test_allowed_fixture_under_parent_junction_is_rejected(self):
        fixture = ROOT / "tests/fixtures/fictional-journal.xls"
        relative_path = Path("tests/fixtures/fictional-journal.xls")
        with tempfile.TemporaryDirectory() as directory:
            temp_path = Path(directory)
            root = self.create_repository(temp_path / "repository")
            target = temp_path / "fixture-target"
            target.mkdir()
            (target / "fictional-journal.xls").write_bytes(
                fixture.read_bytes()
            )
            link = root / "tests/fixtures"
            link.parent.mkdir(parents=True, exist_ok=True)
            result = subprocess.run(
                ["cmd", "/c", "mklink", "/J", str(link), str(target)],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            if result.returncode != 0:
                self.skipTest(
                    f"junctions are unavailable: {result.stderr.strip()}"
                )
            try:
                subprocess.run(
                    ["git", "add", str(relative_path)],
                    cwd=root,
                    check=True,
                    capture_output=True,
                )
                validation_result, message = self.run_validator(root)
            finally:
                subprocess.run(
                    ["cmd", "/c", "rmdir", str(link)],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                )

        self.assertEqual(validation_result, 1, message)
        self.assertEqual(
            message,
            "forbidden public binary content in "
            f"{relative_path}: binary_public_content\n",
        )

    def test_allowed_fixture_symlink_to_exact_bytes_is_rejected(self):
        fixture = ROOT / "tests/fixtures/fictional-journal.xls"
        relative_path = Path("tests/fixtures/fictional-journal.xls")
        with tempfile.TemporaryDirectory() as directory:
            root = self.create_repository(Path(directory) / "repository")
            link = root / relative_path
            link.parent.mkdir(parents=True, exist_ok=True)
            try:
                link.symlink_to(fixture)
            except OSError as error:
                self.skipTest(f"file symlinks are unavailable: {error}")
            subprocess.run(
                ["git", "add", str(relative_path)],
                cwd=root,
                check=True,
                capture_output=True,
            )

            result, message = self.run_validator(root)

        self.assertEqual(result, 1, message)
        self.assertEqual(
            message,
            "forbidden public binary content in "
            f"{relative_path}: binary_public_content\n",
        )

    def test_dangling_excel_symlink_is_rejected(self):
        relative_path = Path("tests/fixtures/dangling.xls")
        with tempfile.TemporaryDirectory() as directory:
            temp_path = Path(directory)
            root = self.create_repository(temp_path / "repository")
            link = root / relative_path
            link.parent.mkdir(parents=True, exist_ok=True)
            try:
                link.symlink_to(temp_path / "missing.xls")
            except OSError as error:
                self.skipTest(f"file symlinks are unavailable: {error}")
            subprocess.run(
                ["git", "add", str(relative_path)],
                cwd=root,
                check=True,
                capture_output=True,
            )

            result, message = self.run_validator(root)

        self.assertEqual(result, 1, message)
        self.assertEqual(
            message,
            "forbidden public binary content in "
            f"{relative_path}: binary_public_content\n",
        )

    @unittest.skipIf(
        os.name == "nt",
        "POSIX parent symlink test",
    )
    def test_allowed_fixture_under_parent_symlink_is_rejected(self):
        fixture = ROOT / "tests/fixtures/fictional-journal.xls"
        relative_path = Path("tests/fixtures/fictional-journal.xls")
        with tempfile.TemporaryDirectory() as directory:
            temp_path = Path(directory)
            root = self.create_repository(temp_path / "repository")
            target = temp_path / "fixture-target"
            target.mkdir()
            (target / "fictional-journal.xls").write_bytes(
                fixture.read_bytes()
            )
            link = root / "tests/fixtures"
            link.parent.mkdir(parents=True, exist_ok=True)
            link.symlink_to(target, target_is_directory=True)
            candidates = tuple(
                Path(name) for name in validate_release.REQUIRED
            ) + (relative_path,)
            with mock.patch.object(
                validate_release,
                "public_paths",
                return_value=candidates,
            ):
                result, message = self.run_validator(root)

        self.assertEqual(result, 1, message)
        self.assertEqual(
            message,
            "forbidden public binary content in "
            f"{relative_path}: binary_public_content\n",
        )

    def test_missing_required_files_are_listed(self):
        missing = {"SECURITY.md", "skills/open-tax-check/agents/openai.yaml"}
        with tempfile.TemporaryDirectory() as directory:
            root = self.create_repository(directory, missing=missing)
            result, message = self.run_validator(root)

        self.assertEqual(result, 1, message)
        for name in missing:
            self.assertIn(name, message)

    def test_ignored_local_artifact_secrets_are_not_scanned(self):
        secret = ("f" + "n_sk_") + "synthetic-release-test"
        with tempfile.TemporaryDirectory() as directory:
            root = self.create_repository(directory)
            (root / ".gitignore").write_text(
                ".venv/\nwork/\ndist/\n.superpowers/\n", encoding="utf-8"
            )
            for name in (".venv", "work", "dist", ".superpowers"):
                path = root / name / "local.txt"
                path.parent.mkdir(parents=True)
                path.write_text(secret, encoding="utf-8")
            result, message = self.run_validator(root)

        self.assertEqual(result, 0, message)
        self.assertIn("release validation passed", message.lower())
        self.assertNotIn(secret, message)

    def test_tracked_content_remains_scanned_after_it_is_ignored(self):
        secret = ("f" + "n_sk_") + "synthetic-tracked-test"
        with tempfile.TemporaryDirectory() as directory:
            root = self.create_repository(directory)
            public_file = root / "public.txt"
            public_file.write_text(secret, encoding="utf-8")
            subprocess.run(
                ["git", "add", "public.txt"], cwd=root, check=True, capture_output=True
            )
            (root / ".gitignore").write_text("public.txt\n", encoding="utf-8")
            result, message = self.run_validator(root)

        self.assertEqual(result, 1, message)
        self.assertIn("public.txt", message)
        self.assertNotIn(secret, message)

    def test_untracked_public_content_is_scanned_without_echoing_secret(self):
        secret = ("f" + "n_sk_") + "synthetic-untracked-test"
        with tempfile.TemporaryDirectory() as directory:
            root = self.create_repository(directory)
            (root / "public.txt").write_text(secret, encoding="utf-8")
            result, message = self.run_validator(root)

        self.assertEqual(result, 1, message)
        self.assertIn("public.txt", message)
        self.assertNotIn(secret, message)

    def test_api_key_assignments_fail_closed_without_echoing_values(self):
        cases = (
            ("FN_API_KEY", "=", "", "", "untracked"),
            ("API_KEY", "=", '"', " ", "tracked"),
            ("api_key", ":", "'", " ", "tracked_after_ignore"),
            ("BAIDU_OCR_API_KEY", ":", "", " ", "untracked"),
            ("vendor-api-key", "=", '"', "", "tracked"),
        )

        for variable_name, separator, quote, spacing, repository_state in cases:
            with self.subTest(
                variable_name=variable_name,
                separator=separator,
                quote=quote,
                repository_state=repository_state,
            ):
                with tempfile.TemporaryDirectory() as directory:
                    root = self.create_repository(directory)
                    relative_path = Path("public.txt")
                    secret = "synthetic" + "_secret"
                    assignment = self.write_api_key_assignment(
                        root / relative_path,
                        variable_name,
                        secret,
                        separator=separator,
                        quote=quote,
                        spacing=spacing,
                    )
                    if repository_state in {"tracked", "tracked_after_ignore"}:
                        subprocess.run(
                            ["git", "add", str(relative_path)],
                            cwd=root,
                            check=True,
                            capture_output=True,
                        )
                    if repository_state == "tracked_after_ignore":
                        (root / ".gitignore").write_text(
                            f"{relative_path}\n", encoding="utf-8"
                        )

                    result, message = self.run_validator(root)

                self.assertEqual(result, 1, message)
                self.assertEqual(
                    message,
                    "forbidden public content in public.txt: api_key\n",
                )
                self.assertNotIn(secret, message)
                self.assertNotIn(assignment.strip(), message)

    def test_empty_api_key_assignments_do_not_fail_validation(self):
        cases = (
            ("FN_API_KEY", "=", "", ""),
            ("API_KEY", "=", '"', ""),
            ("api_key", ":", "'", ""),
            ("BAIDU_OCR_API_KEY", ":", "", ""),
            ("FN_API_KEY", "=", "", "|"),
        )

        for variable_name, separator, quote, value in cases:
            with self.subTest(
                variable_name=variable_name,
                separator=separator,
                quote=quote,
                value=value,
            ):
                with tempfile.TemporaryDirectory() as directory:
                    root = self.create_repository(directory)
                    self.write_api_key_assignment(
                        root / "public.txt",
                        variable_name,
                        value,
                        separator=separator,
                        quote=quote,
                        spacing=" ",
                    )
                    result, message = self.run_validator(root)

                self.assertEqual(result, 0, message)
                self.assertTrue(
                    message.endswith("release validation passed\n"),
                    message,
                )

    def test_extended_api_key_config_syntaxes_fail_without_echoing_values(self):
        secret = "synthetic" + "_config_value"
        snake_name = "FN" + "_API" + "_KEY"
        lower_name = "api" + "_key"
        camel_name = "baidu" + "Ocr" + "Api" + "Key"
        cases = (
            ("camel_case", "".join((camel_name, " = ", secret))),
            (
                "double_quoted_json_key",
                "".join(('"', snake_name, '"', ': "', secret, '"')),
            ),
            (
                "double_quoted_camel_case_key",
                "".join(('"', camel_name, '"', ': "', secret, '"')),
            ),
            (
                "single_quoted_yaml_key",
                "".join(("'", lower_name, "'", ": '", secret, "'")),
            ),
            ("shell_adjacent_single_quotes", "".join((snake_name, "=", "''", secret))),
            ("shell_adjacent_double_quotes", "".join((snake_name, "=", '""', secret))),
            ("leading_colon_value", "".join((snake_name, "=", ":", secret))),
        )

        for syntax, payload in cases:
            with self.subTest(syntax=syntax):
                with tempfile.TemporaryDirectory() as directory:
                    root = self.create_repository(directory)
                    (root / "public.txt").write_text(payload, encoding="utf-8")
                    result, message = self.run_validator(root)

                self.assertEqual(result, 1, message)
                self.assertEqual(
                    message,
                    "forbidden public content in public.txt: api_key\n",
                )
                self.assertNotIn(secret, message)
                self.assertNotIn(payload, message)

    def test_yaml_block_scalar_api_keys_require_indented_nonempty_content(self):
        secret = "synthetic" + "_block_value"
        variable_name = "API" + "_KEY"

        for indicator in ("|", "|-", "|+"):
            with self.subTest(indicator=indicator):
                payload = "".join(
                    (variable_name, ": ", indicator, "\n", "  ", secret, "\n")
                )
                with tempfile.TemporaryDirectory() as directory:
                    root = self.create_repository(directory)
                    (root / "public.yaml").write_text(payload, encoding="utf-8")
                    result, message = self.run_validator(root)

                self.assertEqual(result, 1, message)
                self.assertEqual(
                    message,
                    "forbidden public content in public.yaml: api_key\n",
                )
                self.assertNotIn(secret, message)
                self.assertNotIn(payload, message)

    def test_yaml_block_scalar_skips_only_blank_lines_before_content(self):
        secret = "synthetic" + "_delayed_block_value"
        variable_name = "API" + "_KEY"

        for indicator in ("|", "|-", "|+"):
            for line_ending in ("\n", "\r\n"):
                blank_prefixes = (
                    line_ending,
                    "".join(("  ", line_ending, "\t", line_ending)),
                )
                for blank_prefix in blank_prefixes:
                    with self.subTest(
                        indicator=indicator,
                        line_ending=repr(line_ending),
                        blank_line_count=blank_prefix.count(line_ending),
                    ):
                        payload = "".join(
                            (
                                variable_name,
                                ": ",
                                indicator,
                                line_ending,
                                blank_prefix,
                                "  ",
                                secret,
                                line_ending,
                            )
                        )
                        with tempfile.TemporaryDirectory() as directory:
                            root = self.create_repository(directory)
                            (root / "public.yaml").write_text(
                                payload, encoding="utf-8", newline=""
                            )
                            result, message = self.run_validator(root)

                        self.assertEqual(result, 1, message)
                        self.assertEqual(
                            message,
                            "forbidden public content in public.yaml: api_key\n",
                        )
                        self.assertNotIn(secret, message)
                        self.assertNotIn(payload, message)

    def test_nested_yaml_block_scalar_requires_content_deeper_than_key(self):
        secret = "synthetic" + "_nested_block_value"
        variable_name = "API" + "_KEY"

        for indicator in ("|", "|-", "|+"):
            for line_ending in ("\n", "\r\n"):
                with self.subTest(
                    indicator=indicator, line_ending=repr(line_ending)
                ):
                    payload = "".join(
                        (
                            "outer:",
                            line_ending,
                            "  ",
                            variable_name,
                            ": ",
                            indicator,
                            line_ending,
                            "  ",
                            line_ending,
                            "    ",
                            secret,
                            line_ending,
                        )
                    )
                    with tempfile.TemporaryDirectory() as directory:
                        root = self.create_repository(directory)
                        (root / "public.yaml").write_text(
                            payload, encoding="utf-8", newline=""
                        )
                        result, message = self.run_validator(root)

                    self.assertEqual(result, 1, message)
                    self.assertEqual(
                        message,
                        "forbidden public content in public.yaml: api_key\n",
                    )
                    self.assertNotIn(secret, message)
                    self.assertNotIn(payload, message)

    def test_nested_yaml_block_scalar_stops_at_same_or_lower_indentation(self):
        secret = "synthetic" + "_later_nested_value"
        variable_name = "API" + "_KEY"

        for line_ending in ("\n", "\r\n"):
            cases = (
                "".join(
                    (
                        "outer:",
                        line_ending,
                        "  ",
                        variable_name,
                        ": |",
                        line_ending,
                        "  sibling: safe",
                        line_ending,
                    )
                ),
                "".join(
                    (
                        "outer:",
                        line_ending,
                        "  ",
                        variable_name,
                        ": |+",
                        line_ending,
                        "  ",
                        line_ending,
                        "  sibling: safe",
                        line_ending,
                        "    ",
                        secret,
                        line_ending,
                    )
                ),
                "".join(
                    (
                        "outer:",
                        line_ending,
                        "  ",
                        variable_name,
                        ": |-",
                        line_ending,
                        "    ",
                        line_ending,
                        "next: safe",
                        line_ending,
                        "    ",
                        secret,
                        line_ending,
                    )
                ),
                "".join(
                    (
                        "items:",
                        line_ending,
                        "  - ",
                        variable_name,
                        ": |",
                        line_ending,
                        "    sibling: safe",
                        line_ending,
                    )
                ),
            )
            for case_index, payload in enumerate(cases):
                with self.subTest(
                    line_ending=repr(line_ending), case_index=case_index
                ):
                    with tempfile.TemporaryDirectory() as directory:
                        root = self.create_repository(directory)
                        (root / "public.yaml").write_text(
                            payload, encoding="utf-8", newline=""
                        )
                        result, message = self.run_validator(root)

                    self.assertEqual(result, 0, message)
                    self.assertTrue(
                        message.endswith("release validation passed\n"),
                        message,
                    )
                    self.assertNotIn(secret, message)

    def test_empty_and_regex_like_api_key_forms_remain_allowed(self):
        variable_name = "FN" + "_API" + "_KEY"
        non_key_value = "synthetic" + "_non_key_value"
        cases = (
            "".join((variable_name, "=")),
            "".join((variable_name, "=", "''")),
            "".join((variable_name, "=", '""')),
            "".join((variable_name, "=", "|", "api[_-]?key")),
            "".join((variable_name, ": ", "|", "\n")),
            "".join((variable_name, ": ", "|-", "\n", "  ", "\n")),
            "".join((variable_name, ": ", "|+", "\n", "not_indented", "\n")),
            "".join(
                (
                    variable_name,
                    ": ",
                    "|",
                    "\n",
                    "not_indented",
                    "\n",
                    "  ",
                    non_key_value,
                    "\n",
                )
            ),
            "".join(
                (variable_name, ": ", "|+", "\r\n", " \r\n", "\t\r\n")
            ),
            "".join(('"', variable_name, "'", ": ", non_key_value)),
            "".join(("'", variable_name, '"', ": ", non_key_value)),
        )

        for payload in cases:
            with self.subTest(payload_length=len(payload)):
                with tempfile.TemporaryDirectory() as directory:
                    root = self.create_repository(directory)
                    (root / "public.txt").write_text(payload, encoding="utf-8")
                    result, message = self.run_validator(root)

                self.assertEqual(result, 0, message)
                self.assertTrue(
                    message.endswith("release validation passed\n"),
                    message,
                )

    def test_existing_sensitive_patterns_keep_safe_fixed_categories(self):
        cases = (
            (("f" + "n_sk_") + "synthetic-existing-test", "credential_prefix"),
            ("BEGIN " + "RSA " + "PRIVATE KEY", "private_key"),
        )

        for payload, category in cases:
            with self.subTest(category=category):
                with tempfile.TemporaryDirectory() as directory:
                    root = self.create_repository(directory)
                    (root / "public.txt").write_text(payload, encoding="utf-8")
                    result, message = self.run_validator(root)

                self.assertEqual(result, 1, message)
                self.assertEqual(
                    message,
                    f"forbidden public content in public.txt: {category}\n",
                )
                self.assertNotIn(payload, message)

    def test_tracked_non_utf8_unknown_content_fails_with_safe_diagnostic(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.create_repository(directory)
            public_file = root / "tracked.payload"
            public_file.write_bytes(b"\xff\xfe\x00\x80")
            subprocess.run(
                ["git", "add", "tracked.payload"],
                cwd=root,
                check=True,
                capture_output=True,
            )
            result, message = self.run_validator(root)

        self.assertEqual(result, 1, message)
        self.assertEqual(
            message,
            "unable to decode public release content: "
            "tracked.payload (undecodable_public_content)\n",
        )

    def test_untracked_non_utf8_unknown_content_fails_with_safe_diagnostic(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.create_repository(directory)
            (root / "untracked.payload").write_bytes(b"\xff\xfe\x00\x80")
            result, message = self.run_validator(root)

        self.assertEqual(result, 1, message)
        self.assertEqual(
            message,
            "unable to decode public release content: "
            "untracked.payload (undecodable_public_content)\n",
        )

    def test_untracked_forbidden_binary_suffixes_fail_closed(self):
        suffixes = (
            ".bmp",
            ".gif",
            ".heic",
            ".heif",
            ".ico",
            ".jpeg",
            ".jpg",
            ".png",
            ".svg",
            ".tif",
            ".tiff",
            ".webp",
            ".doc",
            ".docm",
            ".docx",
            ".odt",
            ".ods",
            ".odp",
            ".pdf",
            ".ppt",
            ".pptm",
            ".pptx",
            ".xls",
            ".xlsb",
            ".xlsm",
            ".xlsx",
            ".7z",
            ".bz2",
            ".gz",
            ".rar",
            ".tar",
            ".tgz",
            ".xz",
            ".zip",
            ".bin",
            ".ckpt",
            ".gguf",
            ".h5",
            ".hdf5",
            ".keras",
            ".model",
            ".onnx",
            ".ot",
            ".pt",
            ".pth",
            ".safetensors",
            ".tflite",
        )
        private_bytes = b"safe-looking-utf8-private-client-binary-contents"

        for suffix in suffixes:
            with self.subTest(suffix=suffix):
                with tempfile.TemporaryDirectory() as directory:
                    root = self.create_repository(directory)
                    relative_path = Path(f"public{suffix}")
                    (root / relative_path).write_bytes(private_bytes)
                    result, message = self.run_validator(root)

                self.assertEqual(result, 1, message)
                self.assertEqual(
                    message,
                    "forbidden public binary content in "
                    f"{relative_path}: binary_public_content\n",
                )
                self.assertNotIn("private-client-binary-contents", message)

    def test_tracked_forbidden_binary_suffix_fails_closed_case_insensitively(self):
        private_bytes = b"tracked-private-client-binary-contents"
        with tempfile.TemporaryDirectory() as directory:
            root = self.create_repository(directory)
            relative_path = Path("evidence.PnG")
            (root / relative_path).write_bytes(private_bytes)
            subprocess.run(
                ["git", "add", str(relative_path)],
                cwd=root,
                check=True,
                capture_output=True,
            )
            result, message = self.run_validator(root)

        self.assertEqual(result, 1, message)
        self.assertEqual(
            message,
            "forbidden public binary content in "
            "evidence.PnG: binary_public_content\n",
        )
        self.assertNotIn("tracked-private-client-binary-contents", message)

    def test_tracked_forbidden_binary_remains_rejected_after_it_is_ignored(self):
        private_bytes = b"ignored-private-client-binary-contents"
        with tempfile.TemporaryDirectory() as directory:
            root = self.create_repository(directory)
            relative_path = Path("client-document.pdf")
            (root / relative_path).write_bytes(private_bytes)
            subprocess.run(
                ["git", "add", str(relative_path)],
                cwd=root,
                check=True,
                capture_output=True,
            )
            (root / ".gitignore").write_text(
                f"{relative_path}\n", encoding="utf-8"
            )
            result, message = self.run_validator(root)

        self.assertEqual(result, 1, message)
        self.assertEqual(
            message,
            "forbidden public binary content in "
            "client-document.pdf: binary_public_content\n",
        )
        self.assertNotIn("ignored-private-client-binary-contents", message)

    def test_tracked_read_error_fails_without_exception_details(self):
        exception_detail = "sensitive operating-system detail"
        with tempfile.TemporaryDirectory() as directory:
            root = self.create_repository(directory)
            unreadable = root / "unreadable.txt"
            unreadable.write_text("safe public content\n", encoding="utf-8")
            subprocess.run(
                ["git", "add", "unreadable.txt"],
                cwd=root,
                check=True,
                capture_output=True,
            )
            original_read_text = Path.read_text

            def read_text(path, *args, **kwargs):
                if path == unreadable:
                    raise PermissionError(exception_detail)
                return original_read_text(path, *args, **kwargs)

            with mock.patch.object(Path, "read_text", read_text):
                result, message = self.run_validator(root)

        self.assertEqual(result, 1, message)
        self.assertEqual(
            message, "unable to read public release content: unreadable.txt\n"
        )
        self.assertNotIn(exception_detail, message)


if __name__ == "__main__":
    unittest.main()
