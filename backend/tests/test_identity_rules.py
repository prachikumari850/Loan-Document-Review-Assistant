from backend.app.modules.verification.identity_rules import (
    normalize_name,
    verify_identity_name,
)


def test_exact_name_match_passes():
    result = verify_identity_name(
        identity_name="Aarav Mehta",
        payslip_name="Aarav Mehta",
    )

    assert result["status"] == "passed"


def test_uppercase_difference_passes():
    result = verify_identity_name(
        identity_name="AARAV MEHTA",
        payslip_name="Aarav Mehta",
    )

    assert result["status"] == "passed"


def test_extra_spaces_are_ignored():
    result = verify_identity_name(
        identity_name="  Aarav    Mehta  ",
        payslip_name="Aarav Mehta",
    )

    assert result["status"] == "passed"


def test_different_names_require_review():
    result = verify_identity_name(
        identity_name="Aarav Mehta",
        payslip_name="Arjun Mehta",
    )

    assert result["status"] == "review_required"


def test_missing_identity_name_requires_review():
    result = verify_identity_name(
        identity_name=None,
        payslip_name="Aarav Mehta",
    )

    assert result["status"] == "review_required"


def test_missing_payslip_name_requires_review():
    result = verify_identity_name(
        identity_name="Aarav Mehta",
        payslip_name=None,
    )

    assert result["status"] == "review_required"


def test_normalize_name():
    result = normalize_name("  AARAV    MEHTA  ")

    assert result == "aarav mehta"
