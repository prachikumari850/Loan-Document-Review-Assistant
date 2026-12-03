from backend.app.modules.rag.text_cleaner import clean_rag_text


def test_removes_synthetic_header_and_page_number():
    text = (
        "SYNTHETIC TEST DATA\n"
        "FICTIONAL SAMPLE — NOT VALID FOR IDENTITY, BANKING OR EMPLOYMENT USE\n"
        "Page 1\n"
        "SALARY SLIP\n"
        "Net salary payable INR 58,500.00"
    )

    result = clean_rag_text(text)

    assert "SYNTHETIC TEST DATA" not in result
    assert "FICTIONAL SAMPLE" not in result
    assert "Page 1" not in result
    assert "SALARY SLIP" in result
    assert "Net salary payable INR 58,500.00" in result


def test_preserves_identity_information():
    text = (
        "Page 1\n"
        "Full name\n"
        "Aarav Mehta\n"
        "Date of birth\n"
        "14 August 1996"
    )

    result = clean_rag_text(text)

    assert "Aarav Mehta" in result
    assert "14 August 1996" in result


def test_preserves_bank_transactions():
    text = (
        "Page 1\n"
        "30 Jan 2026\n"
        "Salary credit - NORTHSTAR ANALYTICS\n"
        "58,500.00"
    )

    result = clean_rag_text(text)

    assert "30 Jan 2026" in result
    assert "Salary credit - NORTHSTAR ANALYTICS" in result
    assert "58,500.00" in result


def test_empty_text_returns_empty_string():
    assert clean_rag_text("") == ""
    assert clean_rag_text("   ") == ""
