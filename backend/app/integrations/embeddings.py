import httpx

OLLAMA_BASE_URL = "http://localhost:11434"
EMBEDDING_MODEL = "nomic-embed-text"
EXPECTED_DIMENSIONS = 768


def _generate_embedding(text: str) -> list[float]:
    if not text or not text.strip():
        raise ValueError("Text cannot be empty.")

    try:
        response = httpx.post(
            f"{OLLAMA_BASE_URL}/api/embed",
            json={
                "model": EMBEDDING_MODEL,
                "input": text,
            },
            timeout=60.0,
        )
        response.raise_for_status()

        result = response.json()
        embeddings = result.get("embeddings")

        if not embeddings or not embeddings[0]:
            raise ValueError("Ollama returned an empty embedding.")

        embedding = embeddings[0]

        if len(embedding) != EXPECTED_DIMENSIONS:
            raise ValueError(
                f"Expected {EXPECTED_DIMENSIONS} dimensions, "
                f"but received {len(embedding)}."
            )

        return embedding

    except httpx.ConnectError as exc:
        raise RuntimeError(
            "Cannot connect to Ollama. Make sure Ollama is running."
        ) from exc

    except httpx.TimeoutException as exc:
        raise RuntimeError(
            "Ollama embedding request timed out."
        ) from exc

    except httpx.HTTPStatusError as exc:
        raise RuntimeError(
            f"Ollama returned HTTP error: {exc.response.status_code}"
        ) from exc


def generate_document_embedding(text: str) -> list[float]:
    if not text or not text.strip():
        raise ValueError("Text cannot be empty.")

    return _generate_embedding(
        f"search_document: {text}"
    )


def generate_query_embedding(text: str) -> list[float]:
    if not text or not text.strip():
        raise ValueError("Text cannot be empty.")

    return _generate_embedding(
        f"search_query: {text}"
    )


def generate_embedding(text: str) -> list[float]:
    return _generate_embedding(text)
