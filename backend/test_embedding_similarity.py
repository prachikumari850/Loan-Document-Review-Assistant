import httpx
import math

OLLAMA_URL = "http://localhost:11434/api/embed"
MODEL = "nomic-embed-text"


def generate_embedding(text: str) -> list[float]:
    response = httpx.post(
        OLLAMA_URL,
        json={
            "model": MODEL,
            "input": text,
        },
        timeout=60.0,
    )

    response.raise_for_status()

    return response.json()["embeddings"][0]


def cosine_similarity(
    vector_a: list[float],
    vector_b: list[float],
) -> float:
    dot_product = sum(
        a * b for a, b in zip(vector_a, vector_b)
    )

    magnitude_a = math.sqrt(sum(a * a for a in vector_a))
    magnitude_b = math.sqrt(sum(b * b for b in vector_b))

    if magnitude_a == 0 or magnitude_b == 0:
        raise ValueError("Cannot compare zero vectors.")

    return dot_product / (magnitude_a * magnitude_b)


sentence_a = "The applicant earns 70000 rupees per month."
sentence_b = "The borrower's monthly income is 70000 rupees."
sentence_c = "The weather is sunny today."

embedding_a = generate_embedding(sentence_a)
embedding_b = generate_embedding(sentence_b)
embedding_c = generate_embedding(sentence_c)

print("Dimensions:", len(embedding_a))

print(
    "A vs B:",
    round(cosine_similarity(embedding_a, embedding_b), 4),
)

print(
    "A vs C:",
    round(cosine_similarity(embedding_a, embedding_c), 4),
)
