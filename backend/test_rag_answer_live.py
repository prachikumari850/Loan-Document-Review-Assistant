from uuid import UUID

from backend.app.db.session import SessionLocal
from backend.app.modules.rag.answer import generate_rag_answer


DOCUMENT_ID = UUID(
    "7ac7af6f-e771-4a3e-8ee8-f26413e86333"
)


def main():
    question = "What is the applicant's date of birth?"

    db = SessionLocal()

    try:
        result = generate_rag_answer(
            db=db,
            question=question,
            document_id=DOCUMENT_ID,
            top_k=3,
        )

        print("\nQUESTION:")
        print(result["question"])

        print("\nGENERATED ANSWER:")
        print(result["answer"])

        print("\nSOURCES:")

        for source in result["sources"]:
            print("Document ID:", source["document_id"])
            print("Chunk ID:", source["chunk_id"])
            print("Page:", source["page_number"])
            print("Similarity:", round(source["similarity_score"], 4))

    finally:
        db.close()


if __name__ == "__main__":
    main()
