from backend.app.db.session import SessionLocal
from backend.app.modules.rag.retrieval import retrieve_relevant_chunks
from uuid import UUID


APPLICATION_ID = UUID(
    "0c1b41dc-6d5f-4008-8548-dc4a48b677a6"
)

questions = [
    "What is the applicant's date of birth?",
    "What is the applicant's full name?",
    "What is the monthly net salary?",
    "What is the closing bank balance?",
    "Does the salary match the bank credits?",
    "What is the capital of Japan?",
    "Explain machine learning algorithms.",
    "What is the weather in Delhi?",
]

db = SessionLocal()

try:
    for question in questions:
        print("\n" + "=" * 70)
        print(f"QUESTION: {question}")
        print("=" * 70)

        results = retrieve_relevant_chunks(
            db=db,
            question=question,
            application_id=APPLICATION_ID,
            top_k=5,
        )

        if not results:
            print("No chunks retrieved.")
            continue

        for result in results:
            print(f"\nFile: {result['original_filename']}")
            print(f"Similarity: {result['similarity_score']:.4f}")
            print(f"Page: {result['page_number']}")
            print(f"Content: {result['content'][:250]}")

finally:
    db.close()
