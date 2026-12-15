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
