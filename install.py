"""Cross-platform installer for the Data Analysis Agent Skills suite."""
import argparse
import os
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


def discover_skills(source=SOURCE_SKILLS, selected=None):
    """Return sorted skill directories matching optional `selected` skill names."""
    if not source.is_dir():
        raise ValueError(f'Missing source skills directory: {source}')
    available = sorted(p for p in source.iterdir() if p.is_dir() and (p / 'SKILL.md').is_file())
    if not selected:
        return available
    by_name = {p.name: p for p in available}
    requested = [s.strip() for s in selected if s and s.strip()]
    unknown = [s for s in requested if s not in by_name]
    if unknown:
        raise ValueError('Unknown skill name(s): ' + ', '.join(unknown))
    return [by_name[s] for s in dict.fromkeys(requested)]


def _check_no_symlink_chain(base: Path, rel: Path) -> Path:
    cur = base
    for part in rel.parts:
        cur = cur / part
        if cur.is_symlink():
            raise ValueError(f'Refusing symlink: {cur}')
    return cur


def resolve_target(workspace=None, scope='project', host='agents'):
    """Resolve installation target directory without traversing symlinks."""
    if scope == 'project':
        if workspace is None:
            raise ValueError('workspace is required when scope is "project"')
        base = Path(workspace).resolve(strict=True)
        if not base.is_dir():
            raise ValueError('Workspace must be a directory')
        return _check_no_symlink_chain(base, Path('.agents') / 'skills')
    if scope == 'user':
        if host not in HOST_USER_PATHS:
            raise ValueError(f'Unsupported host "{host}" for user scope')
        if host == 'codex' and os.environ.get('CODEX_HOME'):
            codex_home = Path(os.environ['CODEX_HOME'])
            if codex_home.is_symlink():
                raise ValueError(f'Refusing symlink CODEX_HOME: {codex_home}')
            return _check_no_symlink_chain(codex_home.resolve(), Path('skills'))
        home = Path.home().resolve(strict=True)
        return _check_no_symlink_chain(home, HOST_USER_PATHS[host])
    raise ValueError(f'Unsupported scope: {scope}')


def _copy_skill_atomic(skill: Path, dest: Path) -> None:
    """Copy a skill folder safely, rolling back to backup if replacement fails."""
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
    skills=None,
    dry_run=False,
    update=False,
    with_agents_md=False,
):
    """Install packaged skills (all or selected subset) into a project or user directory safely."""
    target = resolve_target(workspace, scope=scope, host=host)
    chosen = discover_skills(selected=skills)
    for skill in chosen:
        for item in skill.rglob('*'):
            if item.is_symlink():
                raise ValueError(f'Refusing symlink in packaged skill source: {item}')
        dest = target / skill.name
        if dest.is_symlink():
            raise ValueError(f'Refusing symlinked skill destination: {dest}')
    collisions = [s.name for s in chosen if (target / s.name).exists()]
    if collisions and not update:
        raise FileExistsError('Existing skills: ' + ', '.join(collisions) + '; nothing copied')

    if dry_run:
        return [s.name for s in chosen]

    target.mkdir(parents=True, exist_ok=True)
    for skill in chosen:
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

    return [s.name for s in chosen]


def uninstall(workspace=None, *, scope='project', host='agents', skills=None, dry_run=False):
    """Remove only selected packaged skills from the target directory."""
    target = resolve_target(workspace, scope=scope, host=host)
    chosen = discover_skills(selected=skills)
    removed = []
    for skill in chosen:
        dest = target / skill.name
        if dest.is_symlink():
            raise ValueError(f'Refusing symlinked skill destination: {dest}')
        if dest.exists():
            if not dry_run:
                shutil.rmtree(dest)
            removed.append(skill.name)
    return removed


def verify(workspace=None, *, scope='project', host='agents', skills=None):
    """Verify selected installed skills exist, match manifests, and have valid local links."""
    target = resolve_target(workspace, scope=scope, host=host)
    chosen = discover_skills(selected=skills)
    issues = []
    for skill in chosen:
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
    return [s.name for s in chosen]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('workspace', nargs='?', help='Target workspace directory (required for --scope project)')
    p.add_argument('--scope', choices=('project', 'user'), default='project', help='Install into project or user profile')
    p.add_argument('--host', choices=tuple(HOST_USER_PATHS), default='agents', help='User-scope host directory')
    p.add_argument('--skills', default='', help='Comma-separated subset of skills to manage (default: all)')
    p.add_argument('--dry-run', action='store_true', help='Preview planned action without modifying files')
    p.add_argument('--update', action='store_true', help='Safely replace existing packaged skills')
    p.add_argument('--verify', action='store_true', help='Verify installed skills and manifest links')
    p.add_argument('--uninstall', action='store_true', help='Remove packaged skills from target')
    p.add_argument('--with-agents-md', action='store_true', help='Copy AGENTS.md into target project root')
    a = p.parse_args()

    selected = [s.strip() for s in a.skills.split(',') if s.strip()] if a.skills else None
    try:
        if a.verify:
            names = verify(a.workspace, scope=a.scope, host=a.host, skills=selected)
            print('Verified: ' + ', '.join(names))
        elif a.uninstall:
            names = uninstall(a.workspace, scope=a.scope, host=a.host, skills=selected, dry_run=a.dry_run)
            prefix = 'Would remove: ' if a.dry_run else 'Removed: '
            print(prefix + (', '.join(names) if names else 'none'))
        else:
            names = install(
                a.workspace,
                scope=a.scope,
                host=a.host,
                skills=selected,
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
