"""Cross-platform installer for the Data Analysis Agent Skills suite."""
import argparse
import re
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE_SKILLS = ROOT / '.agents' / 'skills'
HOST_USER_PATHS = {
    'agents': Path('.agents') / 'skills',
    'codex': Path('.codex') / 'skills',
    'antigravity': Path('.gemini') / 'config' / 'skills',
}
LINK_RE = re.compile(r'\]\(((?:references|scripts|assets)/[^)#\s]+)\)')


def discover_skills(source=SOURCE_SKILLS):
    """Return sorted skill directories containing a SKILL.md file."""
    if not source.is_dir():
        raise ValueError(f'Missing source skills directory: {source}')
    return sorted(p for p in source.iterdir() if p.is_dir() and (p / 'SKILL.md').is_file())


def resolve_target(workspace=None, scope='project', host='agents'):
    """Resolve installation target directory without traversing symlinks."""
    if scope == 'project':
        if workspace is None:
            raise ValueError('workspace is required when scope is "project"')
        base = Path(workspace).resolve(strict=True)
        if not base.is_dir():
            raise ValueError('Workspace must be a directory')
        agents_dir = base / '.agents'
        target = agents_dir / 'skills'
        for p in (agents_dir, target):
            if p.is_symlink():
                raise ValueError(f'Refusing symlink: {p}')
        return target
    if scope == 'user':
        if host not in HOST_USER_PATHS:
            raise ValueError(f'Unsupported host "{host}" for user scope')
        home = Path.home().resolve(strict=True)
        rel = HOST_USER_PATHS[host]
        cur = home
        for part in rel.parts:
            cur = cur / part
            if cur.is_symlink():
                raise ValueError(f'Refusing symlink: {cur}')
        return cur
    raise ValueError(f'Unsupported scope: {scope}')


def _copy_skill_atomic(skill: Path, dest: Path) -> None:
    """Copy a skill folder safely, rolling back if replacement fails."""
    ignore = shutil.ignore_patterns('__pycache__', '*.py[cod]')
    parent = dest.parent
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent, prefix=f'.{skill.name}.stage.') as stage_dir:
        staged = Path(stage_dir) / skill.name
        shutil.copytree(skill, staged, ignore=ignore)
        backup = None
        if dest.exists():
            backup = Path(stage_dir) / f'{skill.name}.bak'
            dest.replace(backup)
        try:
            staged.replace(dest)
        except Exception:
            if backup is not None and backup.exists() and not dest.exists():
                backup.replace(dest)
            raise


def install(
    workspace=None,
    *,
    scope='project',
    host='agents',
    dry_run=False,
    update=False,
    with_agents_md=False,
):
    """Install packaged skills into a project or user skills directory safely."""
    target = resolve_target(workspace, scope=scope, host=host)
    skills = discover_skills()
    for skill in skills:
        dest = target / skill.name
        if dest.is_symlink():
            raise ValueError(f'Refusing symlinked skill destination: {dest}')
    collisions = [s.name for s in skills if (target / s.name).exists()]
    if collisions and not update:
        raise FileExistsError('Existing skills: ' + ', '.join(collisions) + '; nothing copied')

    if dry_run:
        return [s.name for s in skills]

    target.mkdir(parents=True, exist_ok=True)
    for skill in skills:
        _copy_skill_atomic(skill, target / skill.name)

    if with_agents_md:
        if scope != 'project':
            raise ValueError('--with-agents-md is only supported for project scope')
        src_agents = ROOT / 'AGENTS.md'
        dst_agents = Path(workspace).resolve(strict=True) / 'AGENTS.md'
        if dst_agents.is_symlink():
            raise ValueError(f'Refusing symlink: {dst_agents}')
        if src_agents.is_file() and (not dst_agents.exists() or update):
            shutil.copy2(src_agents, dst_agents)

    return [s.name for s in skills]


def uninstall(workspace=None, *, scope='project', host='agents', dry_run=False):
    """Remove only the packaged skills from the target directory."""
    target = resolve_target(workspace, scope=scope, host=host)
    skills = discover_skills()
    removed = []
    for skill in skills:
        dest = target / skill.name
        if dest.is_symlink():
            raise ValueError(f'Refusing symlinked skill destination: {dest}')
        if dest.exists():
            if not dry_run:
                shutil.rmtree(dest)
            removed.append(skill.name)
    return removed


def verify(workspace=None, *, scope='project', host='agents'):
    """Verify installed skills exist, match manifests, and have valid local links."""
    target = resolve_target(workspace, scope=scope, host=host)
    skills = discover_skills()
    issues = []
    for skill in skills:
        dest = target / skill.name
        manifest = dest / 'SKILL.md'
        if dest.is_symlink():
            issues.append(f'Symlink destination not allowed: {dest}')
            continue
        if not manifest.is_file():
            issues.append(f'Missing SKILL.md for {skill.name}')
            continue
        text = manifest.read_text(encoding='utf-8')
        if f'name: {skill.name}' not in text:
            issues.append(f'Manifest name mismatch in {manifest}')
        for rel in LINK_RE.findall(text):
            if not (dest / rel).is_file():
                issues.append(f'Broken link "{rel}" in {manifest}')
    if issues:
        raise ValueError('; '.join(issues))
    return [s.name for s in skills]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('workspace', nargs='?', help='Target workspace directory (required for --scope project)')
    p.add_argument('--scope', choices=('project', 'user'), default='project', help='Install into project or user profile')
    p.add_argument('--host', choices=tuple(HOST_USER_PATHS), default='agents', help='User-scope host directory')
    p.add_argument('--dry-run', action='store_true', help='Preview planned action without modifying files')
    p.add_argument('--update', action='store_true', help='Safely replace existing packaged skills')
    p.add_argument('--verify', action='store_true', help='Verify installed skills and manifest links')
    p.add_argument('--uninstall', action='store_true', help='Remove packaged skills from target')
    p.add_argument('--with-agents-md', action='store_true', help='Copy AGENTS.md into target project root')
    a = p.parse_args()

    try:
        if a.verify:
            names = verify(a.workspace, scope=a.scope, host=a.host)
            print('Verified: ' + ', '.join(names))
        elif a.uninstall:
            names = uninstall(a.workspace, scope=a.scope, host=a.host, dry_run=a.dry_run)
            prefix = 'Would remove: ' if a.dry_run else 'Removed: '
            print(prefix + (', '.join(names) if names else 'none'))
        else:
            names = install(
                a.workspace,
                scope=a.scope,
                host=a.host,
                dry_run=a.dry_run,
                update=a.update,
                with_agents_md=a.with_agents_md,
            )
            prefix = 'Would install: ' if a.dry_run else 'Installed: '
            print(prefix + ', '.join(names))
    except (ValueError, OSError) as e:
        p.exit(1, f'Error: {e}\n')


if __name__ == '__main__':
    main()
