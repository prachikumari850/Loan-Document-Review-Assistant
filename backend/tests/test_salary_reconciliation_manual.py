from decimal import Decimal

def check_salary(gross, deductions, net):
    expected_net = Decimal(str(gross)) - Decimal(str(deductions))
    difference = Decimal(str(net)) - expected_net

    return {
        "status": (
            "passed"
            if abs(difference) <= Decimal("0.01")
            else "failed"
        ),
        "expected_net_salary": str(expected_net),
        "difference": str(difference),
    }


def test_valid_salary():
    result = check_salary(58500, 9400, 49100)

    assert result["status"] == "passed"
    assert result["expected_net_salary"] == "49100"
    assert result["difference"] == "0"


def test_incorrect_salary():
    result = check_salary(58500, 9400, 50000)

    assert result["status"] == "failed"
    assert result["expected_net_salary"] == "49100"
    assert result["difference"] == "900"