from uuid import UUID

from backend.app.db.session import SessionLocal
from backend.app.modules.rag.retrieval import retrieve_relevant_chunks


DOCUMENT_ID = UUID(
    "7ac7af6f-e771-4a3e-8ee8-f26413e86333"
)


def main():
    question = "What is the applicant's date of birth?"

    db = SessionLocal()

    try:
        results = retrieve_relevant_chunks(
            db=db,
            question=question,
            document_id=DOCUMENT_ID,
            top_k=3,
        )

        print("\nQuestion:", question)
        print("Retrieved chunks:", len(results))

        for index, result in enumerate(results, start=1):
            print(f"\n--- Result {index} ---")
            print("Chunk ID:", result["chunk_id"])
            print("Page:", result["page_number"])
            print("Similarity:", round(result["similarity_score"], 4))
            print("Content:", result["content"])

    finally:
        db.close()


if __name__ == "__main__":
    main()
