from pathlib import Path

from aura_core.config.settings import AuraSettings
from aura_core.llm.router import route_query
from aura_core.llm.sentence_splitter import SentenceSplitter


def _test_settings() -> AuraSettings:
    return AuraSettings(
        aura_data_dir=Path("."),
        aura_bind_host="127.0.0.1",
        aura_allow_insecure_localhost=True,
        aura_db_key="",
        aura_dev_allow_plaintext_db=True,
        aura_device_tokens_sha256="dev:" + ("a" * 64),
        fast_model="qwen3:4b",
        deep_model="deepseek-r1:14b",
    )


def test_router_auto_fast_for_speech_and_deep_for_analytical_queries() -> None:
    settings = _test_settings()

    fast = route_query(
        prompt="What time is my dentist appointment?",
        reasoning_mode="auto",
        io_mode="speech_speech",
        use_web=False,
        rag_chunk_count=1,
        settings=settings,
    )
    assert fast.model == "qwen3:4b"
    assert fast.think is False
    assert fast.mode == "fast"
    assert fast.max_visible_tokens == 450
    assert fast.ollama_num_predict == 450

    deep = route_query(
        prompt="Compare WireGuard and NetBird step by step",
        reasoning_mode="auto",
        io_mode="text_text",
        use_web=False,
        rag_chunk_count=2,
        settings=settings,
    )
    assert deep.model == "deepseek-r1:14b"
    assert deep.think is True
    assert deep.mode == "deep"
    assert deep.max_thinking_tokens == 1200
    assert deep.max_visible_tokens == 1200
    assert deep.ollama_num_predict == 2048

    forced_fast = route_query(
        prompt="Compare WireGuard and NetBird step by step",
        reasoning_mode="fast",
        io_mode="text_text",
        use_web=True,
        rag_chunk_count=4,
        settings=settings,
    )
    assert forced_fast.mode == "fast"
    assert forced_fast.think is False


def test_sentence_splitter_avoids_decimal_and_abbreviation_false_splits() -> None:
    splitter = SentenceSplitter()
    out: list[str] = []
    for tok in ["Pi is ", "3.14, e.g. ", "a constant. ", "First done! ", "Second?"]:
        out.extend(splitter.push(tok))
    out.extend(splitter.flush())
    assert out == [
        "Pi is 3.14, e.g. a constant.",
        "First done!",
        "Second?",
    ]


def test_sentence_splitter_handles_newlines() -> None:
    splitter = SentenceSplitter()
    out = splitter.push("Line one\nLine two")
    out.extend(splitter.flush())
    assert out == ["Line one", "Line two"]


def test_router_parses_fast_deep_and_folder_directives() -> None:
    settings = _test_settings()

    fast = route_query(
        prompt="/fast Compare WireGuard and NetBird step by step",
        reasoning_mode="auto",
        io_mode="text_text",
        use_web=False,
        rag_chunk_count=3,
        settings=settings,
    )
    assert fast.mode == "fast"
    assert fast.think is False
    assert fast.clean_prompt == "Compare WireGuard and NetBird step by step"
    assert fast.rag_folder is None

    deep_scoped = route_query(
        prompt="/deep #infra/vpn Why?",
        reasoning_mode="auto",
        io_mode="speech_speech",
        use_web=False,
        rag_chunk_count=1,
        settings=settings,
    )
    assert deep_scoped.mode == "deep"
    assert deep_scoped.think is True
    assert deep_scoped.clean_prompt == "Why?"
    assert deep_scoped.rag_folder == "infra/vpn"


def test_sentence_splitter_keeps_code_fences_unsplit_until_closed() -> None:
    splitter = SentenceSplitter()
    text = (
        "Here is code.\n"
        "```python\n"
        "x = 1.5\n"
        "print('Hi! Done?')\n"
        "```\n"
        "Done now!"
    )
    emitted: list[str] = []
    for i in range(0, len(text), 7):
        emitted.extend(splitter.push(text[i : i + 7]))
    emitted.extend(splitter.flush())

    assert emitted[0] == "Here is code."
    assert any("```python" in part and "print('Hi! Done?')" in part and "```" in part for part in emitted)
    assert emitted[-1] == "Done now!"


def test_router_parses_remember_and_nomem_directives() -> None:
    from aura_core.llm.router import extract_prompt_directives

    rem = extract_prompt_directives("/remember My backup bucket is daily age encrypted")
    assert rem.remember_text == "My backup bucket is daily age encrypted"
    assert rem.no_memory is False

    incog = extract_prompt_directives("/nomem /fast What is my server key?")
    assert incog.no_memory is True
    assert incog.mode_override == "fast"
    assert incog.clean_prompt == "What is my server key?"
