from aura_core.rag.chunker import chunk_markdown


def test_empty_markdown_returns_no_chunks() -> None:
    assert chunk_markdown("empty.md", "   \n\n  ", "abc", 1.0) == []


def test_preserves_headings_bounds_and_deterministic_ids() -> None:
    md = (
        "# Overview\n"
        "AURA runs on ARM64.\n\n"
        "## Networking\n"
        + ("WireGuard uses Curve25519 keys for peer tunnels. " * 45)
    )
    chunks_a = chunk_markdown("arch.md", md, "sha-1", 100.0, max_chars=500, overlap_chars=80)
    chunks_b = chunk_markdown("arch.md", md, "sha-1", 100.0, max_chars=500, overlap_chars=80)

    assert len(chunks_a) >= 3
    assert chunks_a[0].heading == "Overview"
    assert all(c.heading == "Networking" for c in chunks_a[1:])
    assert all(len(c.text) <= 500 for c in chunks_a)
    assert [c.chunk_id for c in chunks_a] == [c.chunk_id for c in chunks_b]
    assert chunks_a[0].source_path == "arch.md"
    assert chunks_a[0].file_sha256 == "sha-1"


def test_extracts_frontmatter_tags_and_heading_breadcrumbs() -> None:
    md = (
        "---\n"
        "tags: [wireguard, networking]\n"
        "---\n"
        "# Infrastructure\n"
        "Top note.\n\n"
        "## Peers\n"
        "Peer config details.\n"
    )
    chunks = chunk_markdown("infra/vpn.md", md, "sha-2", 200.0)
    assert chunks[-1].heading == "Peers"
    assert "infra/vpn.md" in chunks[-1].text
    assert "Infrastructure > Peers" in chunks[-1].text
    assert "wireguard" in chunks[-1].text
    assert "---" not in chunks[0].text
