from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import subprocess
import tarfile
import tomllib
from datetime import date
from pathlib import Path
import sys
from urllib.parse import urlparse
import zipfile


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
SKILL_PUBLIC_LIMIT_BYTES = 250 * 1024
PUBLIC_RELEASE_LIMIT_BYTES = 5 * 1024 * 1024
DISTRIBUTION_FILE_LIMIT_BYTES = 1 * 1024 * 1024
REPORT_FONT_LIMIT_BYTES = 17_775_268
REPORT_FONT_PATH = Path("src/open_tax_check/report_assets/fonts/NotoSansSC-VF.ttf")
_WHEEL_REPORT_FONT_PATH = "open_tax_check/report_assets/fonts/NotoSansSC-VF.ttf"
REQUIRED_WHEEL_MEMBERS = {
    "open_tax_check/evidence_bundle.py",
    "open_tax_check/external_providers.py",
    "open_tax_check/host_replays.py",
    "open_tax_check/structured_documents.py",
    "open_tax_check/structured_document_providers.py",
    "open_tax_check/source_paths.py",
    "open_tax_check/tax_packs/vat-cn-2023-2026.prototype.json",
    "open_tax_check/report_assets/report.css",
    _WHEEL_REPORT_FONT_PATH,
    "open_tax_check/report_assets/fonts/OFL.txt",
}
REQUIRED_SDIST_MEMBER_SUFFIXES = {
    "src/open_tax_check/evidence_bundle.py",
    "src/open_tax_check/external_providers.py",
    "src/open_tax_check/host_replays.py",
    "src/open_tax_check/structured_documents.py",
    "src/open_tax_check/structured_document_providers.py",
    "src/open_tax_check/source_paths.py",
    "src/open_tax_check/tax_packs/vat-cn-2023-2026.prototype.json",
    "src/open_tax_check/report_assets/report.css",
    REPORT_FONT_PATH.as_posix(),
    "src/open_tax_check/report_assets/fonts/OFL.txt",
    "skills/open-tax-check/references/cn/host-integrations.md",
    "scripts/replay_external_providers.py",
    "scripts/replay_host_integrations.py",
    "scripts/validate_installed_wheel.py",
    "tests/fixtures/host-replays/common-contract.json",
    "tests/fixtures/provider-replays/cloud-ocr-page-2.json",
    "tests/fixtures/provider-replays/fengniao-basic-info.json",
    "tests/fixtures/structured_documents/financial-statement.json",
    "tests/fixtures/structured_documents/tax-return.json",
}
REQUIRED = (
    "README.md",
    "LICENSE",
    "DISCLAIMER.md",
    "CONTRIBUTING.md",
    "CODE_OF_CONDUCT.md",
    "SECURITY.md",
    "pyproject.toml",
    "skills/open-tax-check/SKILL.md",
    "skills/open-tax-check/agents/openai.yaml",
)
API_KEY_NAME = r"(?:[a-z0-9]+[_-])*[a-z0-9]*api[_-]?key"
API_KEY_TOKEN = (
    rf"(?:\"{API_KEY_NAME}\"|'{API_KEY_NAME}'|"
    rf"(?<![a-z0-9_'\"-]){API_KEY_NAME}(?![a-z0-9_'\"-]))"
)
API_KEY_ASSIGNMENT = re.compile(
    API_KEY_TOKEN
    + r"[ \t]*[:=][ \t]*(?:\"[^\"\r\n]+\"|'[^'\r\n]+'|"
    + r"(?:(?:\"\"|'')+)?[^\s'\"#;,|=\r\n]+)",
    re.IGNORECASE,
)
API_KEY_BLOCK_HEADER = re.compile(
    r"^(?P<prefix>[ \t]*(?:-[ \t]+)?)"
    + rf"(?P<key>{API_KEY_TOKEN})"
    + r"[ \t]*:[ \t]*\|[+-]?[ \t]*(?:#[^\r\n]*)?$",
    re.IGNORECASE,
)
CREDENTIAL_PREFIX = re.compile(("f" + "n_sk_"), re.IGNORECASE)
PRIVATE_KEY = re.compile(
    r"BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY",
    re.IGNORECASE,
)
FORBIDDEN_BINARY_SUFFIXES = {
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
    ".pdmodel",
    ".pdparams",
    ".params",
    ".weights",
    ".cache",
}
ALLOWED_BINARY_FIXTURES = {
    "tests/fixtures/fictional-journal.xls": (
        "5a9bfece99db9cbae5442add9e206973a20d3226534664d747a205433f546195",
        5632,
    ),
    "tests/fixtures/ocr/fictional-tax-note.png": (
        "03d6e93972ea9e00e05feb596c5fd3f7b024b60f624b301148da6bb2269ff417",
        22783,
    ),
    "tests/fixtures/ocr/fictional-digital.pdf": (
        "554f5147984d75fe7e43c6f15d08e3d52097907a122299c06613e84b3b4c8749",
        142,
    ),
}
OFFICIAL_SOURCE_SUFFIXES = (
    "gov.cn",
    "npc.gov.cn",
    "mof.gov.cn",
    "chinatax.gov.cn",
    "customs.gov.cn",
)
FORMAL_PERIOD_START = date(2023, 1, 1)
FORMAL_PERIOD_END = date(2026, 12, 31)


def _configure_utf8_output() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8")


def allowed_binary_fixture(relative_path: Path, path: Path) -> bool:
    expected = ALLOWED_BINARY_FIXTURES.get(relative_path.as_posix())
    if expected is None:
        return False
    expected_hash, expected_size = expected
    try:
        if path.stat().st_size != expected_size:
            return False
        with path.open("rb") as source:
            content = source.read(expected_size + 1)
    except OSError:
        return False
    return (
        len(content) == expected_size
        and hashlib.sha256(content).hexdigest() == expected_hash
    )


def _is_link_or_reparse(metadata: os.stat_result) -> bool:
    if stat.S_ISLNK(metadata.st_mode):
        return True
    attributes = getattr(metadata, "st_file_attributes", 0)
    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    return bool(attributes & reparse_flag)


def safe_public_candidate(
    root: Path,
    relative_path: Path,
) -> bool:
    if relative_path.is_absolute() or ".." in relative_path.parts:
        return False
    try:
        root_metadata = os.lstat(root)
    except OSError:
        return False
    if _is_link_or_reparse(root_metadata) or not stat.S_ISDIR(
        root_metadata.st_mode
    ):
        return False
    parent = root
    for part in relative_path.parts[:-1]:
        parent /= part
        try:
            metadata = os.lstat(parent)
        except OSError:
            return False
        if _is_link_or_reparse(metadata) or not stat.S_ISDIR(
            metadata.st_mode
        ):
            return False
    path = root / relative_path
    try:
        metadata = os.lstat(path)
    except OSError:
        return False
    return stat.S_ISREG(metadata.st_mode) and not _is_link_or_reparse(
        metadata
    )


def public_paths(root: Path) -> tuple[Path, ...] | None:
    try:
        proc = subprocess.run(
            [
                "git",
                "-C",
                str(root),
                "ls-files",
                "--cached",
                "--others",
                "--exclude-standard",
                "-z",
            ],
            capture_output=True,
            check=False,
        )
    except OSError:
        return None
    if proc.returncode != 0:
        return None
    names = sorted(name for name in proc.stdout.split(b"\0") if name)
    return tuple(Path(name.decode("utf-8", errors="surrogateescape")) for name in names)


def public_content_size(root: Path, paths: tuple[Path, ...]) -> int | None:
    total = 0
    for relative_path in paths:
        if not safe_public_candidate(root, relative_path):
            return None
        try:
            metadata = os.lstat(root / relative_path)
        except OSError:
            return None
        total += metadata.st_size
    return total


def skill_public_content_size(
    root: Path,
    paths: tuple[Path, ...],
) -> int | None:
    skill_root = Path("skills/open-tax-check")
    skill_paths = tuple(
        relative_path
        for relative_path in paths
        if relative_path == skill_root or skill_root in relative_path.parents
    )
    return public_content_size(root, skill_paths)


def distribution_artifacts(root: Path) -> tuple[Path, ...]:
    distribution = root / "dist"
    if not distribution.is_dir():
        return ()
    return tuple(
        sorted(
            (
                path
                for path in distribution.iterdir()
                if path.is_file()
                and (
                    path.name.casefold().endswith(".whl")
                    or path.name.casefold().endswith(".tar.gz")
                )
            ),
            key=lambda path: path.name.casefold(),
        )
    )


def distribution_member_names(artifact: Path) -> set[str] | None:
    try:
        if artifact.name.casefold().endswith(".whl"):
            with zipfile.ZipFile(artifact) as archive:
                return set(archive.namelist())
        with tarfile.open(artifact, mode="r:gz") as archive:
            return set(archive.getnames())
    except (OSError, tarfile.TarError, zipfile.BadZipFile):
        return None


def validate_distribution_member_sizes(artifact: Path) -> str | None:
    """Apply the 1 MiB member cap with one exact licensed-font exception."""

    try:
        if artifact.name.casefold().endswith(".whl"):
            with zipfile.ZipFile(artifact) as archive:
                members = ((item.filename, item.file_size) for item in archive.infolist())
                for name, size in members:
                    limit = REPORT_FONT_LIMIT_BYTES if name == _WHEEL_REPORT_FONT_PATH else DISTRIBUTION_FILE_LIMIT_BYTES
                    if size > limit:
                        return f"distribution_member_too_large:{name}"
        else:
            with tarfile.open(artifact, mode="r:gz") as archive:
                for item in archive.getmembers():
                    is_font = item.name.endswith("/" + REPORT_FONT_PATH.as_posix())
                    limit = REPORT_FONT_LIMIT_BYTES if is_font else DISTRIBUTION_FILE_LIMIT_BYTES
                    if item.isfile() and item.size > limit:
                        return f"distribution_member_too_large:{item.name}"
    except (OSError, tarfile.TarError, zipfile.BadZipFile):
        return "distribution_member_size_unavailable"
    return None


def _indent_width(prefix: str) -> int:
    return len(prefix.expandtabs(8))


def api_key_block_scalar_position(content: str) -> int | None:
    lines = content.splitlines(keepends=True)
    offset = 0
    for index, line in enumerate(lines):
        text = line.rstrip("\r\n")
        header = API_KEY_BLOCK_HEADER.fullmatch(text)
        if header:
            key_column = _indent_width(text[: header.start("key")])
            for following_line in lines[index + 1 :]:
                following_text = following_line.rstrip("\r\n")
                if not following_text.strip():
                    continue
                leading_length = len(following_text) - len(
                    following_text.lstrip(" \t")
                )
                leading = following_text[:leading_length]
                if _indent_width(leading) > key_column:
                    return offset + header.start("key")
                break
        offset += len(line)
    return None


def package_version(root: Path) -> str | None:
    """Read the release version from the package's single source of truth."""

    try:
        content = (root / "src/open_tax_check/__init__.py").read_text(encoding="utf-8")
    except OSError:
        return None
    match = re.search(
        r'^__version__\s*=\s*["\'](?P<version>\d+\.\d+\.\d+)["\']\s*$',
        content,
        re.MULTILINE,
    )
    return match.group("version") if match else None


def validate_distribution_versions(
    root: Path,
    artifacts: tuple[Path, ...],
    environment: dict[str, str] | os._Environ[str],
) -> str | None:
    """Bind wheel, sdist, and an optional GitHub release tag to one version."""

    version = package_version(root)
    if version is None:
        return "release_version_invalid:package_version_missing"
    expected_wheel_prefix = f"open_tax_check-{version}-"
    expected_sdist = f"open_tax_check-{version}.tar.gz"
    for artifact in artifacts:
        name = artifact.name
        if name.casefold().endswith(".whl"):
            matches = name.startswith(expected_wheel_prefix)
        elif name.casefold().endswith(".tar.gz"):
            matches = name == expected_sdist
        else:
            continue
        if not matches:
            return "release_version_invalid:artifact_version_mismatch"
    if environment.get("GITHUB_REF_TYPE") == "tag":
        if environment.get("GITHUB_REF_NAME") != f"v{version}":
            return "release_version_invalid:tag_version_mismatch"
    return None


def sensitive_category(content: str) -> str | None:
    candidates = []
    for pattern, category in (
        (API_KEY_ASSIGNMENT, "api_key"),
        (CREDENTIAL_PREFIX, "credential_prefix"),
        (PRIVATE_KEY, "private_key"),
    ):
        match = pattern.search(content)
        if match:
            candidates.append((match.start(), category))
    block_position = api_key_block_scalar_position(content)
    if block_position is not None:
        candidates.append((block_position, "api_key"))
    if not candidates:
        return None
    return min(candidates, key=lambda candidate: candidate[0])[1]


def _official_url(url: object) -> bool:
    if not isinstance(url, str) or not url.startswith("https://"):
        return False
    host = (urlparse(url).hostname or "").casefold().rstrip(".")
    return any(host == suffix or host.endswith("." + suffix) for suffix in OFFICIAL_SOURCE_SUFFIXES)


def validate_pack_release_surface(root: Path) -> str | None:
    """Validate packaged tax manifests and catalog without leaking file details."""
    pack_root = root / "src" / "open_tax_check" / "tax_packs"
    if not pack_root.is_dir():
        return None
    try:
        from open_tax_check.tax_prompts import validate_fact_catalog_payload
        from open_tax_check.tax_registry import TAX_DEFINITIONS, select_pack_segments, validate_pack_payload
        from open_tax_check.tax_models import DateRange, PackMaturity
    except Exception:
        return "tax_pack_release_invalid:runtime_contract_unavailable"

    manifests = sorted(path for path in pack_root.glob("*.json") if not path.name.startswith("fact-catalog"))
    catalogs = sorted(pack_root.glob("fact-catalog*.json"))
    if len(catalogs) != 1:
        return "tax_pack_release_invalid:fact_catalog_count"
    try:
        catalog_payload = json.loads(catalogs[0].read_text(encoding="utf-8"))
        catalog = validate_fact_catalog_payload(catalog_payload)
    except Exception:
        return "tax_pack_release_invalid:invalid_fact_catalog"
    screening_packs = []
    calculation_packs = []
    for manifest in manifests:
        try:
            payload = json.loads(manifest.read_text(encoding="utf-8"))
            pack = validate_pack_payload(payload)
        except Exception:
            return "tax_pack_release_invalid:invalid_pack_manifest"
        if pack.maturity in {PackMaturity.SCREENING, PackMaturity.CALCULATION}:
            for requirement in pack.requirements:
                prompt = catalog.get(requirement.fact_key)
                if prompt is None:
                    return "tax_pack_release_invalid:missing_fact_prompt"
                if prompt.answer_type != requirement.answer_type:
                    return "tax_pack_release_invalid:prompt_type_conflict"
            if any(not _official_url(source.url) for source in pack.sources):
                return "tax_pack_release_invalid:non_official_source"
            if any(
                not source.issuer
                or not source.document_number
                or not source.article_refs
                or source.verified_on is None
                for source in pack.sources
            ):
                return "tax_pack_release_invalid:incomplete_source_metadata"
            if pack.maturity is PackMaturity.SCREENING:
                screening_packs.append(pack)
            else:
                calculation_packs.append(pack)
    expected_tax_ids = {item.tax_id for item in TAX_DEFINITIONS}
    actual_tax_ids = {pack.tax_id for pack in screening_packs}
    if actual_tax_ids != expected_tax_ids:
        return "tax_pack_release_invalid:formal_tax_id_coverage"
    period = DateRange(FORMAL_PERIOD_START, FORMAL_PERIOD_END)
    for tax_id in expected_tax_ids:
        try:
            selection = select_pack_segments(
                tuple(screening_packs),
                tax_id=tax_id,
                jurisdiction="CN",
                period=period,
                maturity=PackMaturity.SCREENING,
            )
        except Exception:
            return "tax_pack_release_invalid:period_overlap"
        if selection.uncovered_periods:
            return "tax_pack_release_invalid:period_gap"
    calculation_tax_ids = {pack.tax_id for pack in calculation_packs}
    if calculation_tax_ids != expected_tax_ids:
        missing_tax_ids = expected_tax_ids - calculation_tax_ids
        if missing_tax_ids:
            missing_tax_id = sorted(missing_tax_ids)[0]
            error_prefix = {
                "deed_tax": "deed",
                "stamp_tax": "stamp",
            }.get(missing_tax_id, missing_tax_id)
            return (
                "tax_pack_release_invalid:"
                f"{error_prefix}_calculation_period_gap"
            )
        return "tax_pack_release_invalid:calculation_tax_id_coverage"
    for tax_id in sorted(expected_tax_ids):
        error_prefix = {
            "deed_tax": "deed",
            "stamp_tax": "stamp",
        }.get(tax_id, tax_id)
        try:
            calculation_selection = select_pack_segments(
                tuple(calculation_packs),
                tax_id=tax_id,
                jurisdiction="CN",
                period=period,
                maturity=PackMaturity.CALCULATION,
            )
        except Exception:
            return f"tax_pack_release_invalid:{error_prefix}_calculation_period_overlap"
        if calculation_selection.uncovered_periods:
            return f"tax_pack_release_invalid:{error_prefix}_calculation_period_gap"
    try:
        pyproject = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
        package_data = pyproject.get("tool", {}).get("setuptools", {}).get("package-data", {})
    except Exception:
        return "tax_pack_release_invalid:package_data_contract"
    patterns = package_data.get("open_tax_check.tax_packs", ())
    if "*.json" not in patterns:
        return "tax_pack_release_invalid:package_data_contract"
    return None


def expected_package_data_members(root: Path, *, sdist: bool) -> tuple[str, ...]:
    package_root = root / "src" / "open_tax_check" / "tax_packs"
    if not package_root.is_dir():
        return ()
    version = package_version(root)
    if version is None:
        return ()
    prefix = (
        f"open_tax_check-{version}/src/open_tax_check/tax_packs/"
        if sdist
        else "open_tax_check/tax_packs/"
    )
    return tuple(
        prefix + path.name
        for path in sorted(package_root.glob("*.json"), key=lambda item: item.name)
    )


def main() -> int:
    _configure_utf8_output()
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--require-distributions",
        action="store_true",
        help="require exactly one wheel and one source distribution",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="run release validation with distribution artifacts required",
    )
    args = parser.parse_args()

    candidates = public_paths(ROOT)
    if candidates is None:
        print("unable to enumerate public release content")
        return 1
    for relative_path in candidates:
        if safe_public_candidate(ROOT, relative_path):
            continue
        if relative_path.suffix.lower() in FORBIDDEN_BINARY_SUFFIXES:
            print(
                "forbidden public binary content in "
                f"{relative_path}: binary_public_content"
            )
        else:
            print(
                "unsafe public release path: "
                f"{relative_path} (unsafe_public_path)"
            )
        return 1
    candidate_set = set(candidates)
    missing = [name for name in REQUIRED if Path(name) not in candidate_set]
    if missing:
        print("missing required files:", ", ".join(missing))
        return 1
    pack_error = validate_pack_release_surface(ROOT)
    if pack_error is not None:
        print(pack_error)
        return 1
    skill_size = skill_public_content_size(ROOT, candidates)
    public_size = public_content_size(ROOT, candidates)
    if skill_size is None or public_size is None:
        print("unable to measure public release content")
        return 1
    if REPORT_FONT_PATH in candidates:
        try:
            font = ROOT / REPORT_FONT_PATH
            font_size = font.stat().st_size
            signature = font.read_bytes()[:4]
        except OSError:
            print("report_font_invalid")
            return 1
        if font_size > REPORT_FONT_LIMIT_BYTES or signature not in {
            b"\x00\x01\x00\x00", b"OTTO", b"ttcf", b"true",
        }:
            print("report_font_invalid")
            return 1
        public_size -= font_size
    if skill_size >= SKILL_PUBLIC_LIMIT_BYTES:
        print(
            f"Skill 公开文件超过 {SKILL_PUBLIC_LIMIT_BYTES} 字节："
            f"实际 {skill_size} 字节"
        )
        return 1
    if public_size >= PUBLIC_RELEASE_LIMIT_BYTES:
        print(
            f"Git 公开发布内容超过 {PUBLIC_RELEASE_LIMIT_BYTES} 字节："
            f"实际 {public_size} 字节"
        )
        return 1
    artifacts = distribution_artifacts(ROOT)
    if args.require_distributions or args.strict:
        wheels = tuple(
            artifact
            for artifact in artifacts
            if artifact.name.casefold().endswith(".whl")
        )
        sdists = tuple(
            artifact
            for artifact in artifacts
            if artifact.name.casefold().endswith(".tar.gz")
        )
        if len(wheels) != 1 or len(sdists) != 1:
            print(
                "invalid distribution artifacts: expected exactly one wheel "
                f"and one sdist (found wheels={len(wheels)}, "
                f"sdists={len(sdists)})"
            )
            return 1
        version_error = validate_distribution_versions(ROOT, artifacts, os.environ)
        if version_error is not None:
            print(version_error)
            return 1
        for artifact, required_members, sdist in (
            (wheels[0], REQUIRED_WHEEL_MEMBERS, False),
            (sdists[0], REQUIRED_SDIST_MEMBER_SUFFIXES, True),
        ):
            member_names = distribution_member_names(artifact)
            if member_names is None:
                print(f"unable to inspect distribution artifact: {artifact.name}")
                return 1
            for required_member in sorted(required_members):
                if sdist:
                    matches = tuple(
                        member
                        for member in member_names
                        if member.endswith("/" + required_member)
                    )
                else:
                    matches = (
                        (required_member,)
                        if required_member in member_names
                        else ()
                    )
                if not matches:
                    print(f"missing required package data: {required_member}")
                    return 1
            expected_members = expected_package_data_members(ROOT, sdist=sdist)
            if expected_members and not set(expected_members).issubset(member_names):
                print("missing required package data: tax_pack_bundle")
                return 1
            size_error = validate_distribution_member_sizes(artifact)
            if size_error is not None:
                print(size_error)
                return 1
    measured_artifacts = []
    for artifact in artifacts:
        try:
            size = artifact.stat().st_size
        except OSError:
            print(f"unable to measure distribution artifact: {artifact.name}")
            return 1
        if size > DISTRIBUTION_FILE_LIMIT_BYTES and distribution_member_names(artifact) is None:
            print(f"invalid distribution artifact: {artifact.name}")
            return 1
        measured_artifacts.append((artifact.name, size))
    for relative_path in candidates:
        path = ROOT / relative_path
        if relative_path == REPORT_FONT_PATH:
            continue
        try:
            if path.is_file() and path.stat().st_size > DISTRIBUTION_FILE_LIMIT_BYTES:
                print(f"public_file_too_large:{relative_path.as_posix()}")
                return 1
        except OSError:
            print(f"unable to read public release content: {relative_path}")
            return 1
        if path.suffix.lower() in FORBIDDEN_BINARY_SUFFIXES:
            if allowed_binary_fixture(relative_path, path):
                continue
            print(
                "forbidden public binary content in "
                f"{relative_path}: binary_public_content"
            )
            return 1
        if not path.is_file():
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            print(
                "unable to decode public release content: "
                f"{relative_path} (undecodable_public_content)"
            )
            return 1
        except OSError:
            print(f"unable to read public release content: {relative_path}")
            return 1
        category = sensitive_category(content)
        if category:
            print(f"forbidden public content in {relative_path}: {category}")
            return 1
    print(
        f"Skill 公开文件：{skill_size} 字节"
        f"（上限 {SKILL_PUBLIC_LIMIT_BYTES} 字节）"
    )
    print(
        f"Git 公开发布内容：{public_size} 字节"
        f"（上限 {PUBLIC_RELEASE_LIMIT_BYTES} 字节）"
    )
    for name, size in measured_artifacts:
        print(f"构建产物 {name}：{size} 字节（按归档成员执行大小上限）")
    print("release validation passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
