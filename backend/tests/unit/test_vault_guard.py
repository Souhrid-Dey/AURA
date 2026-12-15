from pathlib import Path
from unittest.mock import patch

import pytest

from aura_core.security.vault_guard import (
    VaultSecurityError,
    is_ignored_vault_path,
    resolve_vault_file,
    sanitize_note_slug,
)


def test_vault_guard_allows_valid_note_and_blocks_traversal_and_conflicts(tmp_path: Path) -> None:
    vault = tmp_path / "vault"
    vault.mkdir()
    note = vault / "projects" / "aura.md"
    note.parent.mkdir()
    note.write_text("# AURA\nNotes", encoding="utf-8")

    resolved = resolve_vault_file(vault, note)
    assert resolved == note.resolve()

    outside = tmp_path / "secret.md"
    outside.write_text("SECRET", encoding="utf-8")
    with pytest.raises(VaultSecurityError):
        resolve_vault_file(vault, vault / ".." / "secret.md")

    assert is_ignored_vault_path(vault / "note.sync-conflict-20261215-120000.md")
    assert is_ignored_vault_path(vault / ".obsidian" / "workspace.json")
    assert is_ignored_vault_path(vault / ".stversions" / "old.md")
    assert not is_ignored_vault_path(note)
    assert sanitize_note_slug("My Note! / Test?") == "my-note-test"


def test_vault_guard_blocks_symlinks_and_oversized_files(tmp_path: Path) -> None:
    vault = tmp_path / "vault"
    vault.mkdir()
    outside = tmp_path / "secret.md"
    outside.write_text("SECRET", encoding="utf-8")
    link = vault / "leak.md"

    try:
        link.symlink_to(outside)
    except OSError:
        # Windows without Developer Mode blocks unprivileged symlinks; verify guard via mock
        fake_link = vault / "fake_link.md"
        fake_link.write_text("x", encoding="utf-8")
        with (
            patch.object(Path, "is_symlink", return_value=True),
            pytest.raises(VaultSecurityError),
        ):
            resolve_vault_file(vault, fake_link)
    else:
        with pytest.raises(VaultSecurityError):
            resolve_vault_file(vault, link)

    big = vault / "huge.md"
    big.write_bytes(b"a" * (2_097_152 + 1))
    with pytest.raises(VaultSecurityError):
        resolve_vault_file(vault, big)

    # PDF permits up to 20 MiB while strictly blocking >20 MiB
    pdf_ok = vault / "manual.pdf"
    pdf_ok.write_bytes(b"%PDF-1.4\n" + (b"0" * 2_500_000))
    assert resolve_vault_file(vault, pdf_ok) == pdf_ok.resolve()

    pdf_huge = vault / "too_big.pdf"
    pdf_huge.write_bytes(b"%PDF-1.4\n" + (b"0" * 20_971_520))
    with pytest.raises(VaultSecurityError):
        resolve_vault_file(vault, pdf_huge)
