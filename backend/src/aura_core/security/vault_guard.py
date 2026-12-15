"""Markdown vault path jail, symlink rejection, and Syncthing conflict filtering."""

from __future__ import annotations

import re
from pathlib import Path

MAX_VAULT_FILE_BYTES = 2_097_152  # 2 MiB
_IGNORED_DIR_NAMES = frozenset({".stfolder", ".stversions", ".obsidian", ".git", ".trash"})
_SLUG_RE = re.compile(r"[^a-z0-9]+")


class VaultSecurityError(PermissionError):
    """Raised when a vault path escapes the jail, is a symlink, or exceeds bounds."""


def is_ignored_vault_path(path: Path) -> bool:
    """Return True if the path belongs to Syncthing/Obsidian metadata or conflict artifacts."""
    for part in path.parts:
        if part in _IGNORED_DIR_NAMES or ".sync-conflict-" in part:
            return True
    return ".sync-conflict-" in path.name


def resolve_vault_file(vault_root: Path, candidate: Path) -> Path:
    """Resolve and validate a Markdown vault file strictly inside `vault_root`."""
    if is_ignored_vault_path(candidate):
        raise VaultSecurityError(f"Ignored or conflict vault path: {candidate}")

    root_resolved = vault_root.resolve()

    if candidate.is_symlink():
        raise VaultSecurityError(f"Symlink file rejected: {candidate}")

    # Check intermediate directories inside candidate before strict resolution
    for parent in candidate.parents:
        if parent == root_resolved or parent == vault_root:
            break
        if parent.is_symlink():
            raise VaultSecurityError(f"Symlink directory rejected: {parent}")

    try:
        resolved = candidate.resolve(strict=True)
    except OSError as exc:
        raise VaultSecurityError(f"Unresolvable vault path: {candidate}") from exc

    if not resolved.is_relative_to(root_resolved):
        raise VaultSecurityError(f"Path traversal outside vault rejected: {candidate}")
    if not resolved.is_file():
        raise VaultSecurityError(f"Vault target is not a regular file: {candidate}")
    if resolved.stat().st_size > MAX_VAULT_FILE_BYTES:
        raise VaultSecurityError(f"Vault file exceeds 2 MiB limit: {candidate}")

    return resolved


def sanitize_note_slug(title: str) -> str:
    """Convert an arbitrary note title into a safe lowercase filename slug."""
    slug = _SLUG_RE.sub("-", title.lower()).strip("-")
    if not slug:
        return "note"
    return slug[:80].rstrip("-") or "note"
