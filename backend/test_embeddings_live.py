from backend.app.integrations.embeddings import generate_embedding

text = """
The loan applicant earns a monthly net salary of 58500 rupees.
The credit officer must verify salary credits against the bank statement.
"""

embedding = generate_embedding(text)

print("Embedding generated successfully.")
print("Dimensions:", len(embedding))
print("First 5 values:", embedding[:5])
print("Vector data type:", type(embedding))
