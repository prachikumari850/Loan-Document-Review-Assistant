import re

def normalize_name(name: str) -> str:
    """
    Normalize a person's name for comparison.

    - Ignore uppercase/lowercase differences.
    - Remove extra spaces.
    - Preserve the actual name characters and word order.
    """
    return re.sub(r"\s+", " ", name.strip()).casefold()


def verify_identity_name(
    identity_name: str | None,
    payslip_name: str | None,
) -> dict:
    """
    Compare the name on an identity document with the payslip.

    Exact normalized matches pass.
    Different names require manual review rather than an
    automatic rejection.
    """

    if not identity_name or not identity_name.strip():
        return {
            "status": "review_required",
            "rule": "identity_name_matching",
            "message": "Name is missing from the identity document.",
            "identity_name": identity_name,
            "payslip_name": payslip_name,
        }

    if not payslip_name or not payslip_name.strip():
        return {
            "status": "review_required",
            "rule": "identity_name_matching",
            "message": "Name is missing from the payslip.",
            "identity_name": identity_name,
            "payslip_name": payslip_name,
        }

    normalized_identity_name = normalize_name(identity_name)
    normalized_payslip_name = normalize_name(payslip_name)

    if normalized_identity_name == normalized_payslip_name:
        return {
            "status": "passed",
            "rule": "identity_name_matching",
            "message": "Identity document name matches the payslip name.",
            "identity_name": identity_name,
            "payslip_name": payslip_name,
        }

    return {
        "status": "review_required",
        "rule": "identity_name_matching",
        "message": "Names do not match exactly. Manual review is required.",
        "identity_name": identity_name,
        "payslip_name": payslip_name,
    }
