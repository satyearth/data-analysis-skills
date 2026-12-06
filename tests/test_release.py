"""Tests for reproducible distribution ZIP packaging, checksums, and clean install from archive."""
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG_PATH = ROOT / 'package_release.py'


def _load_pkg():
    spec = importlib.util.spec_from_file_location('package_release_mod', PKG_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pkg_mod = _load_pkg()


class ReleasePackagingTests(unittest.TestCase):
    def test_release_archive_is_reproducible_clean_and_installable(self):
        with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2, tempfile.TemporaryDirectory() as extract_dir, tempfile.TemporaryDirectory() as target_ws:
            out1 = pkg_mod.build_release(Path(d1))
            out2 = pkg_mod.build_release(Path(d2))

            self.assertEqual(out1['archive_sha256'], out2['archive_sha256'])
            zip_path = Path(out1['archive'])
            self.assertTrue(zip_path.is_file())

            manifest = json.loads(Path(out1['manifest']).read_text(encoding='utf-8'))
            self.assertEqual(manifest['version'], '1.0.0-rc.1')
            self.assertEqual(manifest['archive_sha256'], out1['archive_sha256'])

            sums_txt = Path(out1['checksums']).read_text(encoding='utf-8')
            actual_zip_hash = hashlib.sha256(zip_path.read_bytes()).hexdigest()
            self.assertIn(actual_zip_hash, sums_txt)

            with zipfile.ZipFile(zip_path, 'r') as zf:
                names = zf.namelist()
                self.assertTrue(any(n.endswith('LICENSE') for n in names))
                self.assertTrue(any(n.endswith('.agents/skills/data-analysis/SKILL.md') for n in names))
                for forbidden in ('.git/', '.venv/', '__pycache__/', '.pyc', '.ruff_cache/', '.pytest_cache/'):
                    self.assertFalse(any(forbidden in n for n in names), f'Forbidden entry matching {forbidden}')
                zf.extractall(extract_dir)

            pkg_root = Path(extract_dir) / 'data-analysis-agent-skills-v1.0.0-rc.1'
            proc = subprocess.run(
                [sys.executable, str(pkg_root / 'install.py'), target_ws, '--with-agents-md'],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            verify_proc = subprocess.run(
                [sys.executable, str(pkg_root / 'install.py'), target_ws, '--verify'],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(verify_proc.returncode, 0, verify_proc.stderr)


if __name__ == '__main__':
    unittest.main()
