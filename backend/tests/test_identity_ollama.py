import json
from datetime import date
from unittest.mock import Mock

import pytest

from backend.app.integrations.ollama import (
    attach_identity_evidence,
    extract_identity_fields,
)


SAMPLE_DOCUMENT = """
SYNTHETIC TEST DATA
SYNTHETIC IDENTITY PROFILE
Applicant Information
Field
Sample value
Full name
Aarav Mehta
Date of birth
14 August 1996
PAN reference
TEST-PAN-0001 (NON-VALID)
Aadhaar reference
XXXX-XXXX-TEST (NON-VALID)
"""


def test_identity_evidence_is_attached_from_document():
    data = {
        "full_name": "Aarav Mehta",
        "date_of_birth": "1996-08-14",
        "document_type": "OTHER",
        "pan_reference_masked": "TEST-PAN-0001 (NON-VALID)",
        "aadhaar_reference_masked": "XXXX-XXXX-TEST (NON-VALID)",
        "full_name_evidence": "fake evidence",
        "date_of_birth_evidence": "fake evidence",
    }

    result = attach_identity_evidence(data, SAMPLE_DOCUMENT)

    assert result["document_type"] == "IDENTITY_PROFILE"
    assert result["full_name_evidence"] == "Full name\nAarav Mehta"
    assert result["date_of_birth_evidence"] == (
        "Date of birth\n14 August 1996"
    )


def test_unsupported_identity_references_are_removed():
    document_without_references = """
    Full name
    Aarav Mehta
    Date of birth
    14 August 1996
    """

    data = {
        "full_name": "Aarav Mehta",
        "date_of_birth": "1996-08-14",
        "document_type": "IDENTITY_PROFILE",
        "pan_reference_masked": "FAKE-PAN-VALUE",
        "aadhaar_reference_masked": "FAKE-AADHAAR-VALUE",
    }

    result = attach_identity_evidence(
        data,
        document_without_references,
    )

    assert result["pan_reference_masked"] is None
    assert result["aadhaar_reference_masked"] is None


def test_extract_identity_fields_uses_ollama(monkeypatch):
    ollama_response = {
        "full_name": "Aarav Mehta",
        "date_of_birth": "1996-08-14",
        "document_type": "IDENTITY_PROFILE",
        "pan_reference_masked": "TEST-PAN-0001 (NON-VALID)",
        "aadhaar_reference_masked": "XXXX-XXXX-TEST (NON-VALID)",
        "full_name_evidence": None,
        "date_of_birth_evidence": None,
    }

    mock_response = Mock()
    mock_response.json.return_value = {
        "response": json.dumps(ollama_response)
    }

    monkeypatch.setattr(
        "backend.app.integrations.ollama.httpx.post",
        lambda *args, **kwargs: mock_response,
    )

    result = extract_identity_fields(SAMPLE_DOCUMENT)

    assert result.full_name == "Aarav Mehta"
    assert result.date_of_birth == date(1996, 8, 14)
    assert result.document_type == "IDENTITY_PROFILE"

    # References come from the original document, not Ollama formatting.
    assert result.pan_reference_masked == "TEST-PAN-0001"
    assert result.aadhaar_reference_masked == "XXXX-XXXX-TEST"

    assert result.full_name_evidence == "Full name\nAarav Mehta"


def test_empty_identity_document_is_rejected():
    with pytest.raises(ValueError, match="cannot be empty"):
        extract_identity_fields("   ")
