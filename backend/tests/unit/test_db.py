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
