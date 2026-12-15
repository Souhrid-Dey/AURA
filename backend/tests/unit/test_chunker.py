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


def test_chunk_text_and_pdf_chunks_preserve_sources_and_pages() -> None:
    from aura_core.rag.chunker import chunk_text, extract_pdf_chunks

    txt_chunks = chunk_text("notes/todo.txt", "First line.\nSecond line.", "sha-t", 10.0)
    assert len(txt_chunks) == 1
    assert "[Source: notes/todo.txt]" in txt_chunks[0].text

    pdf_bytes = (
        b"%PDF-1.4\n"
        b"1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n"
        b"2 0 obj<< /Type /Pages /Kids [3 0 R] /Count 1 >>endobj\n"
        b"3 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>endobj\n"
        b"4 0 obj<< /Length 49 >>stream\nBT /F1 12 Tf 72 120 Td (WireGuard port 51820 PDF) Tj ET\nendstream\nendobj\n"
        b"5 0 obj<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>endobj\n"
        b"xref\n0 6\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000115 00000 n \n0000000241 00000 n \n0000000340 00000 n \ntrailer<< /Size 6 /Root 1 0 R >>\nstartxref\n410\n%%EOF"
    )
    pdf_chunks = extract_pdf_chunks("docs/manual.pdf", pdf_bytes, "sha-p", 20.0)
    assert len(pdf_chunks) >= 1
    assert "docs/manual.pdf" in pdf_chunks[0].text
    assert "Page: 1" in pdf_chunks[0].text
    assert "WireGuard port 51820 PDF" in pdf_chunks[0].text
