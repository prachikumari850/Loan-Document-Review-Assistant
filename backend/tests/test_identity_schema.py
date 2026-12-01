import pytest
from datetime import date
from pydantic import ValidationError

from backend.app.schemas.identity import IdentityExtraction


def test_valid_identity_extraction():
    identity = IdentityExtraction(
        full_name="Aarav Mehta",
        date_of_birth=date(1996, 8, 14),
        document_type="IDENTITY_PROFILE",
        pan_reference_masked="TEST-PAN-0001 (NON-VALID)",
        aadhaar_reference_masked="XXXX-XXXX-TEST (NON-VALID)",
        full_name_evidence="Full name: Aarav Mehta",
        date_of_birth_evidence="Date of birth: 14 August 1996",
    )

    assert identity.full_name == "Aarav Mehta"
    assert identity.date_of_birth == date(1996, 8, 14)
    assert identity.document_type == "IDENTITY_PROFILE"


def test_optional_fields_can_be_missing():
    identity = IdentityExtraction()

    assert identity.full_name is None
    assert identity.date_of_birth is None
    assert identity.pan_reference_masked is None


def test_date_string_is_converted_to_date():
    identity = IdentityExtraction(
        date_of_birth="1996-08-14"
    )

    assert identity.date_of_birth == date(1996, 8, 14)


def test_invalid_date_is_rejected():
    with pytest.raises(ValidationError):
        IdentityExtraction(
            date_of_birth="not-a-date"
        )


def test_invalid_document_type_is_rejected():
    with pytest.raises(ValidationError):
        IdentityExtraction(
            document_type="DRIVING_LICENSE"
        )


def test_unexpected_fields_are_rejected():
    with pytest.raises(ValidationError):
        IdentityExtraction(
            full_name="Aarav Mehta",
            full_pan_number="ABCDE1234F",
        )


def test_identity_document_types_are_supported():
    for document_type in ["PAN", "AADHAAR", "IDENTITY_PROFILE", "OTHER"]:
        identity = IdentityExtraction(document_type=document_type)
        assert identity.document_type == document_type

