import httpx


OLLAMA_BASE_URL = "http://localhost:11434"
EMBEDDING_MODEL = "nomic-embed-text"
EXPECTED_DIMENSIONS = 768


def generate_embedding(text: str) -> list[float]:
    """
    Generate a 768-dimensional embedding using Ollama.

    Args:
        text: Text content to convert into an embedding.

    Returns:
        A list containing 768 floating-point numbers.
    """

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
