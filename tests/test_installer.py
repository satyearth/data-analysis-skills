"""Tests for cross-platform installer: dry-run, update, rollback, independent skills, verify, uninstall, and user scope."""
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
INSTALLER_PATH = ROOT / 'install.py'


def _load_installer():
    spec = importlib.util.spec_from_file_location('install_mod', INSTALLER_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


installer = _load_installer()


class InstallerTests(unittest.TestCase):
    def test_dry_run_install_verify_update_and_uninstall(self):
        with tempfile.TemporaryDirectory() as d:
            ws = Path(d) / 'My Analytics Workspace'
            ws.mkdir()
            planned = installer.install(ws, dry_run=True)
            self.assertEqual(len(planned), 5)
            self.assertFalse((ws / '.agents').exists())

            installed = installer.install(ws, with_agents_md=True)
            self.assertEqual(len(installed), 5)
            self.assertTrue((ws / 'AGENTS.md').is_file())
            self.assertEqual(len(installer.verify(ws)), 5)

            unrelated = ws / '.agents' / 'skills' / 'custom-user-skill'
            unrelated.mkdir(parents=True)
            (unrelated / 'SKILL.md').write_text('custom', encoding='utf-8')

            with self.assertRaises(FileExistsError):
                installer.install(ws)

            updated = installer.install(ws, update=True, with_agents_md=True)
            self.assertEqual(len(updated), 5)
            self.assertTrue((unrelated / 'SKILL.md').is_file())

            preview_rm = installer.uninstall(ws, dry_run=True)
            self.assertEqual(len(preview_rm), 5)
            self.assertTrue((ws / '.agents' / 'skills' / 'data-analysis' / 'SKILL.md').is_file())

            removed = installer.uninstall(ws)
            self.assertEqual(len(removed), 5)
            self.assertFalse((ws / '.agents' / 'skills' / 'data-analysis').exists())
            self.assertTrue((unrelated / 'SKILL.md').is_file())

    def test_independent_skill_install_and_rollback_on_failure(self):
        with tempfile.TemporaryDirectory() as d:
            ws = Path(d)
            installed = installer.install(ws, skills=['sql-analysis'])
            self.assertEqual(installed, ['sql-analysis'])
            self.assertTrue((ws / '.agents' / 'skills' / 'sql-analysis' / 'SKILL.md').is_file())
            self.assertFalse((ws / '.agents' / 'skills' / 'excel-analysis').exists())
            self.assertEqual(installer.verify(ws, skills=['sql-analysis']), ['sql-analysis'])

            with self.assertRaises(ValueError):
                installer.install(ws, skills=['nonexistent-skill'])

            marker = ws / '.agents' / 'skills' / 'sql-analysis' / 'keep_marker.txt'
            marker.write_text('original-state', encoding='utf-8')

            real_replace = Path.replace

            def fail_staged_replace(self_path, target):
                if self_path.name == 'sql-analysis' and '.stage.' in str(self_path):
                    raise OSError('Simulated mid-update disk error')
                return real_replace(self_path, target)

            with mock.patch.object(Path, 'replace', autospec=True, side_effect=fail_staged_replace), self.assertRaises(OSError):
                installer.install(ws, skills=['sql-analysis'], update=True)

            # Original installed files must be restored cleanly after rollback
            self.assertTrue(marker.is_file())
            self.assertEqual(marker.read_text(encoding='utf-8'), 'original-state')

    def test_user_scope_host_paths_and_codex_home(self):
        with tempfile.TemporaryDirectory() as fake_home:
            home_path = Path(fake_home)
            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop('CODEX_HOME', None)
                with mock.patch.object(Path, 'home', return_value=home_path):
                    for host, expected_rel in (
                        ('agents', Path('.agents') / 'skills'),
                        ('codex', Path('.codex') / 'skills'),
                        ('antigravity', Path('.gemini') / 'config' / 'skills'),
                    ):
                        installed = installer.install(scope='user', host=host)
                        self.assertEqual(len(installed), 5)
                        target = home_path / expected_rel
                        self.assertTrue((target / 'sql-analysis' / 'SKILL.md').is_file())
                        self.assertEqual(len(installer.verify(scope='user', host=host)), 5)
                        self.assertEqual(len(installer.uninstall(scope='user', host=host)), 5)

            custom_codex = home_path / 'custom_codex_home'
            custom_codex.mkdir()
            with mock.patch.dict(os.environ, {'CODEX_HOME': str(custom_codex)}):
                installer.install(scope='user', host='codex', skills=['python-analysis'])
                self.assertTrue((custom_codex / 'skills' / 'python-analysis' / 'SKILL.md').is_file())

    def test_verify_detects_broken_manifest_and_cli_flags(self):
        with tempfile.TemporaryDirectory() as d:
            ws = Path(d)
            installer.install(ws)
            bad_skill = ws / '.agents' / 'skills' / 'data-analysis' / 'SKILL.md'
            bad_skill.write_text('---\nname: wrong\n---\n[broken](references/nope.md)\n', encoding='utf-8')
            with self.assertRaises(ValueError):
                installer.verify(ws)

        proc = subprocess.run(
            [sys.executable, str(INSTALLER_PATH), '--help'],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0)
        for flag in ('--dry-run', '--verify', '--skills', '--uninstall', '--update'):
            self.assertIn(flag, proc.stdout)


if __name__ == '__main__':
    unittest.main()
