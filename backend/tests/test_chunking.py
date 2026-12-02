from backend.app.modules.rag.chunking import chunk_text


def test_chunk_text_returns_chunks():
    text = "A" * 2500

    chunks = chunk_text(text)

    assert len(chunks) == 3
    assert chunks[0].chunk_index == 0
    assert chunks[1].chunk_index == 1
    assert chunks[2].chunk_index == 2


def test_chunks_have_overlap():
    text = "A" * 1200

    chunks = chunk_text(
        text,
        chunk_size=1000,
        chunk_overlap=150,
    )

    assert chunks[0].content[-150:] == chunks[1].content[:150]


def test_empty_text_returns_empty_list():
    assert chunk_text("") == []


def test_page_number_is_preserved():
    chunks = chunk_text("Sample loan policy text.", page_number=3)

    assert chunks[0].page_number == 3


def test_invalid_overlap_raises_error():
    try:
        chunk_text("Sample text", chunk_size=100, chunk_overlap=100)
        assert False, "Expected ValueError"
    except ValueError:
        pass
