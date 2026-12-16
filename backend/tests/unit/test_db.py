import sqlite3
from pathlib import Path

import pytest

from aura_core.storage.db import DatabaseStore


def test_sqlcipher_encrypts_file_and_crud_works(tmp_path: Path) -> None:
    db_file = tmp_path / "aura.db"
    store = DatabaseStore(db_file, db_key="strong-test-key-32bytes-minimum!!")
    store.init()
    sess = store.create_session("WireGuard Notes")
    assert len(store.list_sessions()) == 1

    msg = store.append_message(
        sess.id,
        "user",
        "Check key rotation",
        sentiment="neutral",
        token_count=4,
    )
    assert msg.session_id == sess.id
    messages = store.get_messages(sess.id)
    assert len(messages) == 1
    assert messages[0].content == "Check key rotation"

    backup_file = tmp_path / "aura-backup.db"
    store.backup_to(backup_file)
    assert backup_file.exists()

    assert store.delete_session(sess.id) is True
    assert store.list_sessions() == []
    assert store.get_messages(sess.id) == []
    store.close()

    # Plain sqlite3 without SQLCipher key must fail to read encrypted header
    with pytest.raises(sqlite3.DatabaseError):
        conn = sqlite3.connect(str(db_file))
        conn.execute("SELECT count(*) FROM sessions").fetchall()
        conn.close()

    # Re-opening the backup with the same SQLCipher key restores the session
    restored = DatabaseStore(backup_file, db_key="strong-test-key-32bytes-minimum!!")
    restored.init()
    assert len(restored.list_sessions()) == 1
    assert restored.get_messages(sess.id)[0].content == "Check key rotation"
    restored.close()


def test_rejects_short_key_unless_dev_plaintext_allowed(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        DatabaseStore(tmp_path / "bad.db", db_key="short", allow_plaintext_dev=False)


def test_backup_to_checks_integrity_and_cli_backup_works(tmp_path: Path) -> None:
    from aura_core.__main__ import run_backup
    from aura_core.config.settings import AuraSettings

    data_dir = tmp_path / "data_root"
    (data_dir / "vault").mkdir(parents=True)
    cfg = AuraSettings(
        aura_data_dir=data_dir,
        aura_bind_host="127.0.0.1",
        aura_allow_insecure_localhost=True,
        aura_db_key="unit-test-backup-key-000000000000",
        aura_device_tokens_sha256="win:abcd",
    )
    store = DatabaseStore(cfg.db_path, db_key=cfg.aura_db_key)
    store.init()
    sess = store.create_session("Backup Integrity")
    store.append_message(sess.id, "user", "Important encrypted turn")
    assert store.verify_integrity() == "ok"
    store.close()

    dest_db = tmp_path / "staging" / "aura.db"
    run_backup(cfg, dest_db)
    assert dest_db.is_file()

    check = DatabaseStore(dest_db, db_key=cfg.aura_db_key)
    check.init()
    assert check.verify_integrity() == "ok"
    assert check.get_messages(sess.id)[0].content == "Important encrypted turn"
    check.close()


def test_get_recent_messages_returns_newest_window_chronologically(tmp_path: Path) -> None:
    store = DatabaseStore(
        tmp_path / "recent.db",
        db_key="",
        allow_plaintext_dev=True,
    )
    store.init()
    sess = store.create_session("Bounded History")
    for idx in range(50):
        role = "user" if idx % 2 == 0 else "assistant"
        store.append_message(sess.id, role, f"msg-{idx:02d}", token_count=2)

    recent = store.get_recent_messages(sess.id, limit=10)
    assert len(recent) == 10
    assert [m.content for m in recent] == [f"msg-{i:02d}" for i in range(40, 50)]
    store.close()


def test_turn1_auto_title_and_summary_persistence_and_migration(tmp_path: Path) -> None:
    db_file = tmp_path / "titles.db"
    # Pre-create an older schema database without sessions.summary column
    legacy_conn = sqlite3.connect(str(db_file))
    legacy_conn.executescript(
        """
        CREATE TABLE sessions (id TEXT PRIMARY KEY, title TEXT, created_at TEXT NOT NULL);
        CREATE TABLE messages (
            id TEXT PRIMARY KEY, session_id TEXT NOT NULL, role TEXT NOT NULL,
            content TEXT NOT NULL, thinking TEXT, sentiment TEXT,
            model_used TEXT, token_count INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL
        );
        INSERT INTO sessions (id, title, created_at) VALUES ('s-legacy', 'Old Title', '2026-01-01T00:00:00Z');
        """
    )
    legacy_conn.commit()
    legacy_conn.close()

    store = DatabaseStore(db_file, db_key="", allow_plaintext_dev=True)
    store.init()
    legacy = store.get_session("s-legacy")
    assert legacy is not None and legacy.title == "Old Title" and legacy.summary is None

    sess = store.create_session()
    assert sess.title is None
    store.append_message(
        sess.id,
        "user",
        "How do I rotate my WireGuard PreSharedKey safely across peer nodes tomorrow?",
        token_count=14,
    )
    loaded = store.get_session(sess.id)
    assert loaded is not None and loaded.title is not None
    assert loaded.title.startswith("How do I rotate my WireGuard")
    assert len(loaded.title) <= 50

    store.append_message(sess.id, "user", "Second follow-up turn", token_count=4)
    assert store.get_session(sess.id).title == loaded.title  # type: ignore[union-attr]

    store.update_session_summary(sess.id, "User wants safe WireGuard PSK rotation steps.")
    assert store.get_session(sess.id).summary == "User wants safe WireGuard PSK rotation steps."  # type: ignore[union-attr]
    store.close()


def test_memories_crud_supersede_episodic_and_session_delete_behavior(tmp_path: Path) -> None:
    store = DatabaseStore(
        tmp_path / "memories.db",
        db_key="",
        allow_plaintext_dev=True,
    )
    store.init()
    sess = store.create_session("Architecture Choices")

    mem1 = store.add_memory(
        kind="decision",
        content="Use WireGuard port 51820.",
        source_session_id=sess.id,
        confidence=0.9,
    )
    assert mem1.active is True
    assert mem1.kind == "decision"

    mem2 = store.add_memory(
        kind="decision",
        content="Use Pure WireGuard on UDP 51820 with MTU 1280.",
        source_session_id=sess.id,
        supersedes_id=mem1.id,
    )
    assert mem2.supersedes_id == mem1.id
    assert store.deactivate_memory(mem1.id) is True

    ep = store.upsert_episodic_memory(sess.id, "Decided on WireGuard wg0 MTU 1280.")
    assert ep.id == f"ep:{sess.id}"
    assert ep.kind == "episodic"

    store.touch_memory(mem2.id)
    loaded = store.get_memory(mem2.id)
    assert loaded is not None and loaded.last_accessed_at is not None

    active_decisions = store.list_memories(kind="decision")
    assert [m.id for m in active_decisions] == [mem2.id]

    # Deleting session removes episodic gist ep:{id} while retaining durable memory (source_session_id -> None)
    assert store.delete_session(sess.id) is True
    assert store.get_memory(f"ep:{sess.id}") is None
    retained = store.get_memory(mem2.id)
    assert retained is not None
    assert retained.active is True
    assert retained.source_session_id is None
    store.close()


def test_memory_topic_key_roundtrip_and_migration(tmp_path: Path) -> None:
    import sqlite3

    db_file = tmp_path / "legacy.db"
    conn = sqlite3.connect(str(db_file))
    conn.execute(
        """
        CREATE TABLE memories (
            id TEXT PRIMARY KEY,
            kind TEXT NOT NULL,
            content TEXT NOT NULL,
            source_session_id TEXT,
            confidence REAL NOT NULL DEFAULT 0.85,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            last_accessed_at TEXT,
            supersedes_id TEXT,
            active INTEGER NOT NULL DEFAULT 1
        )
        """
    )
    conn.commit()
    conn.close()

    store = DatabaseStore(db_file, db_key="", allow_plaintext_dev=True)
    store.init()
    mem = store.add_memory(
        kind="fact",
        content="WireGuard listen port is 51820.",
        topic_key="network/wireguard",
    )
    assert mem.topic_key == "network/wireguard"
    fetched = store.get_memory(mem.id)
    assert fetched is not None and fetched.topic_key == "network/wireguard"
    store.close()
