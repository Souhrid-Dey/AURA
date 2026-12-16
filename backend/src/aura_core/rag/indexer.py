"""Incremental Markdown vault indexer and debounced filesystem watcher."""

from __future__ import annotations

import hashlib
import os
import threading
from dataclasses import dataclass
from pathlib import Path

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer

from aura_core.rag.chunker import chunk_markdown, chunk_text, extract_pdf_chunks
from aura_core.rag.store import LanceVaultStore

SUPPORTED_VAULT_EXTENSIONS = frozenset({".md", ".txt", ".csv", ".pdf"})
from aura_core.security.vault_guard import (
    VaultSecurityError,
    is_ignored_vault_path,
    resolve_vault_file,
)


@dataclass(slots=True)
class IndexStats:
    """Summary metrics from a single vault synchronization pass."""

    scanned: int
    updated: int
    unchanged: int
    deleted: int
    skipped_unsafe: int


class _DebouncedVaultHandler(FileSystemEventHandler):
    """Triggers debounced vault re-indexing on Markdown filesystem events."""

    def __init__(self, indexer: VaultIndexer, debounce_sec: float) -> None:
        self._indexer = indexer
        self._debounce_sec = debounce_sec
        self._lock = threading.Lock()
        self._timer: threading.Timer | None = None

    def on_any_event(self, event: FileSystemEvent) -> None:
        if event.is_directory:
            return
        src = Path(os.fsdecode(event.src_path))
        if src.suffix.lower() not in SUPPORTED_VAULT_EXTENSIONS or is_ignored_vault_path(src):
            return
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
            self._timer = threading.Timer(self._debounce_sec, self._indexer.sync_once)
            self._timer.daemon = True
            self._timer.start()

    def cancel(self) -> None:
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None


class VaultIndexer:
    """Synchronizes Markdown files inside a jailed vault directory into LanceDB."""

    def __init__(
        self,
        vault_root: Path,
        store: LanceVaultStore,
        debounce_sec: float = 1.5,
    ) -> None:
        self._vault_root = vault_root
        self._store = store
        self._debounce_sec = debounce_sec
        self._sync_lock = threading.Lock()
        self._observer: Observer | None = None
        self._handler: _DebouncedVaultHandler | None = None

    def sync_once(self) -> IndexStats:
        """Scan the vault once, incrementally upserting changed files and pruning deleted ones."""
        with self._sync_lock:
            self._vault_root.mkdir(parents=True, exist_ok=True)
            root_resolved = self._vault_root.resolve()
            existing_hashes = self._store.get_file_hashes()

            scanned = 0
            updated = 0
            unchanged = 0
            skipped_unsafe = 0
            active_paths: set[str] = set()

            for dirpath, dirnames, filenames in os.walk(self._vault_root, followlinks=False):
                current_dir = Path(dirpath)
                kept_dirs: list[str] = []
                for dirname in dirnames:
                    sub = current_dir / dirname
                    if is_ignored_vault_path(sub) or sub.is_symlink():
                        skipped_unsafe += 1
                    else:
                        kept_dirs.append(dirname)
                dirnames[:] = kept_dirs

                for filename in filenames:
                    ext = Path(filename).suffix.lower()
                    if ext not in SUPPORTED_VAULT_EXTENSIONS:
                        continue
                    scanned += 1
                    candidate = current_dir / filename
                    try:
                        resolved = resolve_vault_file(self._vault_root, candidate)
                    except VaultSecurityError:
                        skipped_unsafe += 1
                        continue

                    rel_path = resolved.relative_to(root_resolved).as_posix()
                    raw_bytes = resolved.read_bytes()
                    file_sha = hashlib.sha256(raw_bytes).hexdigest()

                    if existing_hashes.get(rel_path) == file_sha:
                        active_paths.add(rel_path)
                        unchanged += 1
                        continue

                    mtime = resolved.stat().st_mtime
                    if ext == ".pdf":
                        try:
                            chunks = extract_pdf_chunks(
                                source_path=rel_path,
                                raw_bytes=raw_bytes,
                                file_sha256=file_sha,
                                mtime=mtime,
                            )
                        except (ValueError, RuntimeError, OSError):
                            skipped_unsafe += 1
                            continue
                    elif ext == ".md":
                        chunks = chunk_markdown(
                            source_path=rel_path,
                            content=raw_bytes.decode("utf-8", errors="replace"),
                            file_sha256=file_sha,
                            mtime=mtime,
                        )
                    else:
                        chunks = chunk_text(
                            source_path=rel_path,
                            content=raw_bytes.decode("utf-8", errors="replace"),
                            file_sha256=file_sha,
                            mtime=mtime,
                        )
                    active_paths.add(rel_path)
                    try:
                        self._store.upsert_file(rel_path, chunks, rebuild_fts=False)
                    except TypeError:
                        self._store.upsert_file(rel_path, chunks)
                    updated += 1

            try:
                deleted = self._store.delete_missing_files(active_paths, rebuild_fts=False)
            except TypeError:
                deleted = self._store.delete_missing_files(active_paths)
            if (updated > 0 or deleted > 0) and hasattr(self._store, "rebuild_fts_index"):
                self._store.rebuild_fts_index()
            if (updated > 0 or deleted > 0) and hasattr(self._store, "optimize"):
                self._store.optimize()
            return IndexStats(
                scanned=scanned,
                updated=updated,
                unchanged=unchanged,
                deleted=deleted,
                skipped_unsafe=skipped_unsafe,
            )

    def start_watcher(self) -> None:
        """Start background filesystem watching for incremental vault updates."""
        if self._observer is not None:
            return
        self._vault_root.mkdir(parents=True, exist_ok=True)
        self._handler = _DebouncedVaultHandler(self, self._debounce_sec)
        self._observer = Observer()
        self._observer.schedule(self._handler, str(self._vault_root), recursive=True)
        self._observer.start()

    def stop_watcher(self) -> None:
        """Stop background filesystem watching."""
        if self._handler is not None:
            self._handler.cancel()
            self._handler = None
        if self._observer is not None:
            self._observer.stop()
            self._observer.join(timeout=5)
            self._observer = None
