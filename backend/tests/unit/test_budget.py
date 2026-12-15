from aura_core.storage.budget import allocate_context_budget
from aura_core.storage.db import MessageRecord


def test_deep_mode_reserves_2048_for_thinking_and_output() -> None:
    long_hist = [
        MessageRecord(id=str(i), session_id="s1", role="user", content="word " * 400)
        for i in range(10)
    ]
    alloc = allocate_context_budget(
        system_prompt="System rules",
        context_blocks=["chunk " * 500],
        history=long_hist,
        user_prompt="Analyze architecture",
        mode="deep",
        io_mode="text_text",
    )
    assert alloc.num_ctx == 4096
    assert alloc.ollama_num_predict == 2048
    assert alloc.max_thinking_tokens == 1200
    assert alloc.max_visible_tokens == 1200
    assert len(alloc.history_messages) < len(long_hist)


def test_fast_speech_caps_visible_at_450() -> None:
    alloc = allocate_context_budget("Sys", [], [], "Hi", mode="fast", io_mode="speech_speech")
    assert alloc.num_ctx == 4096
    assert alloc.ollama_num_predict == 450
    assert alloc.max_thinking_tokens == 0
    assert alloc.max_visible_tokens == 450


def test_fast_text_caps_visible_at_1200_and_keeps_recent_history() -> None:
    hist = [
        MessageRecord(id="1", session_id="s1", role="user", content="oldest turn " * 1000),
        MessageRecord(id="2", session_id="s1", role="assistant", content="recent short answer"),
    ]
    alloc = allocate_context_budget("Sys", [], hist, "Follow-up", mode="fast", io_mode="text_text")
    assert alloc.ollama_num_predict == 1200
    assert alloc.max_visible_tokens == 1200
    assert [m["content"] for m in alloc.history_messages] == ["recent short answer"]


def test_allocate_context_budget_respects_custom_num_ctx() -> None:
    hist = [
        MessageRecord(id="1", session_id="s1", role="user", content="word " * 1100),
        MessageRecord(id="2", session_id="s1", role="assistant", content="reply " * 20),
    ]
    alloc = allocate_context_budget(
        "Sys",
        [],
        hist,
        "Next",
        mode="fast",
        io_mode="text_text",
        num_ctx=8192,
    )
    assert alloc.num_ctx == 8192
    assert len(alloc.history_messages) == 2


def test_allocate_context_budget_injects_session_summary() -> None:
    alloc = allocate_context_budget(
        "Sys",
        [],
        [],
        "Next",
        mode="fast",
        io_mode="text_text",
        session_summary="Prior summary: WireGuard port 51820 confirmed.",
    )
    assert "Prior summary: WireGuard port 51820 confirmed." in alloc.system_prompt
