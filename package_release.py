"""Build a reproducible v1.0.0 distribution ZIP, manifest, release notes, and SHA-256 checksums."""
import argparse
import hashlib
import json
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VERSION = '1.0.0-rc.1'
ARCHIVE_NAME = f'data-analysis-agent-skills-v{VERSION}.zip'
FIXED_ZIP_TIME = (2026, 12, 7, 0, 0, 0)
EXCLUDED_TOP = {'.git', '.venv', 'venv', 'env', 'dist', 'build', '.pytest_cache', '.ruff_cache', '__pycache__', '.vscode', '.idea', 'htmlcov'}
EXCLUDED_PARTS = {'__pycache__', '.pytest_cache', '.ruff_cache', '.venv'}
EXCLUDED_NAMES = {'.DS_Store', 'Thumbs.db', 'desktop.ini', '.coverage'}
EXCLUDED_SUFFIXES = {'.pyc', '.pyo', '.pyd', '.xlsx', '.xlsm', '.db', '.sqlite', '.sqlite3'}


def _should_include(rel: Path) -> bool:
    if not rel.parts:
        return False
    if rel.parts[0] in EXCLUDED_TOP or rel.parts[0].endswith('.egg-info'):
        return False
    if any(part in EXCLUDED_PARTS or part.endswith('.egg-info') for part in rel.parts):
        return False
    if rel.name in EXCLUDED_NAMES:
        return False
    return rel.suffix.lower() not in EXCLUDED_SUFFIXES


def collect_release_files(root: Path = ROOT) -> list[Path]:
    """Return sorted relative file paths to include in the clean distribution archive."""
    files = []
    for p in root.rglob('*'):
        if not p.is_file():
            continue
        rel = p.relative_to(root)
        if _should_include(rel):
            files.append(rel)
    return sorted(files, key=lambda p: p.as_posix())


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(65_536), b''):
            h.update(chunk)
    return h.hexdigest()


def build_release(output_dir: Path | None = None) -> dict:
    """Create deterministic ZIP, MANIFEST.json, RELEASE_NOTES.md, and SHA256SUMS.txt in output_dir."""
    out_dir = (output_dir or (ROOT / 'dist')).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    zip_path = out_dir / ARCHIVE_NAME
    manifest_path = out_dir / 'MANIFEST.json'
    notes_path = out_dir / 'RELEASE_NOTES.md'
    sums_path = out_dir / 'SHA256SUMS.txt'

    files = collect_release_files(ROOT)
    file_entries = []
    with zipfile.ZipFile(zip_path, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for rel in files:
            src = ROOT / rel
            data = src.read_bytes().replace(b'\r\n', b'\n') if src.suffix.lower() not in {'.png', '.jpg', '.bin'} else src.read_bytes()
            arcname = f'data-analysis-agent-skills-v{VERSION}/{rel.as_posix()}'
            zi = zipfile.ZipInfo(filename=arcname, date_time=FIXED_ZIP_TIME)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            zf.writestr(zi, data)
            file_entries.append({
                'path': rel.as_posix(),
                'bytes': len(data),
                'sha256': hashlib.sha256(data).hexdigest(),
            })

    src_notes = ROOT / 'docs' / 'RELEASE_NOTES.md'
    if src_notes.is_file():
        shutil.copyfile(src_notes, notes_path)

    manifest = {
        'name': 'data-analysis-agent-skills',
        'version': VERSION,
        'status': 'release-candidate',
        'license': 'MIT',
        'archive': ARCHIVE_NAME,
        'archive_sha256': _sha256(zip_path),
        'file_count': len(file_entries),
        'files': file_entries,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')

    checksum_lines = [
        f'{_sha256(zip_path)}  {ARCHIVE_NAME}',
        f'{_sha256(manifest_path)}  MANIFEST.json',
    ]
    if notes_path.is_file():
        checksum_lines.append(f'{_sha256(notes_path)}  RELEASE_NOTES.md')
    sums_path.write_text('\n'.join(checksum_lines) + '\n', encoding='utf-8')

    return {
        'archive': str(zip_path),
        'archive_sha256': manifest['archive_sha256'],
        'manifest': str(manifest_path),
        'checksums': str(sums_path),
        'file_count': len(file_entries),
    }


def main():
    p = argparse.ArgumentParser(description='Create reproducible v1.0.0 release ZIP and checksums in dist/.')
    p.add_argument('--output-dir', type=Path, default=ROOT / 'dist')
    a = p.parse_args()
    print(json.dumps(build_release(a.output_dir), indent=2))


if __name__ == '__main__':
    main()
