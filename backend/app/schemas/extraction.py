from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class PayslipExtraction(BaseModel):
    """
    Structured information extracted from a payslip.
    Missing or unreadable values must remain None.
    """

    model_config = ConfigDict(extra="forbid")

    employee_name: str | None = Field(
        default=None,
        description="Employee's full name exactly as shown in the payslip.",
    )

    gross_salary: Decimal | None = Field(
        default=None,
        description="Gross earnings before deductions.",
    )

    total_deductions: Decimal | None = Field(
        default=None,
        description="Total deductions shown in the payslip.",
    )

    net_salary: Decimal | None = Field(
        default=None,
        description="Final net salary payable after deductions.",
    )

    employee_name_evidence: str | None = Field(
        default=None,
        description="Exact text from the payslip supporting the employee name.",
    )

    gross_salary_evidence: str | None = Field(
        default=None,
        description="Exact text from the payslip supporting gross salary.",
    )

    total_deductions_evidence: str | None = Field(
        default=None,
        description="Exact text from the payslip supporting total deductions.",
    )

    net_salary_evidence: str | None = Field(
        default=None,
        description="Exact text from the payslip supporting net salary.",
    )
