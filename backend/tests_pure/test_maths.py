"""Pure-python tests (no Django / DB needed):  cd backend && python -m pytest tests_pure -q"""
import os
import sys
from datetime import date, datetime, time, timedelta
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from accounts import totp  # noqa: E402
from attendance.compute import compute_day  # noqa: E402
from billing.calc import compute_invoice, compute_line, is_interstate  # noqa: E402
from core.india import (amount_in_words, financial_year, format_inr, gstin_checksum_char, is_valid_gstin,  # noqa: E402
                        normalize_phone)
from hrm.payroll_calc import compute_payslip  # noqa: E402

D = Decimal


# ---------------------------------------------------------------- GST
def test_inclusive_intrastate_splits_cgst_sgst():
    ln = compute_line(1, 11800, 18, inclusive=True, interstate=False)
    assert ln["taxable"] == D("10000.00")
    assert ln["cgst"] == D("900.00") and ln["sgst"] == D("900.00") and ln["igst"] == 0
    assert ln["total"] == D("11800.00")


def test_exclusive_interstate_is_igst():
    ln = compute_line(2, 500, 18, inclusive=False, interstate=True)
    assert ln["taxable"] == D("1000.00")
    assert ln["igst"] == D("180.00") and ln["cgst"] == 0
    assert ln["total"] == D("1180.00")


def test_percent_and_amount_discount():
    a = compute_line(1, 1000, 0, "percent", 10, gst_bill=False)
    assert a["discount"] == D("100.00") and a["total"] == D("900.00")
    b = compute_line(1, 1000, 18, "amount", 5000)  # capped to line value
    assert b["discount"] == D("1000.00") and b["total"] == 0


def test_non_gst_bill_has_no_tax():
    ln = compute_line(1, 4999, 18, gst_bill=False)
    assert ln["tax"] == 0 and ln["total"] == D("4999.00")


def test_invoice_round_off_and_exchange():
    lines = [compute_line(1, 49990, 18), compute_line(1, 999.40, 18)]
    t = compute_invoice(lines, exchange_adjustment=15000)
    assert t["grand_total"] == D("35989")
    assert t["round_off"] == D("-0.40")
    assert len(t["tax_summary"]) == 1


def test_cgst_sgst_sum_equals_tax_with_odd_paise():
    ln = compute_line(1, 999, 18)
    assert ln["cgst"] + ln["sgst"] == ln["tax"]
    assert ln["taxable"] + ln["tax"] == D("999.00")


def test_place_of_supply():
    assert is_interstate("23", "27") is True
    assert is_interstate("23", "23") is False
    assert is_interstate("23", "") is False


# ---------------------------------------------------------------- India helpers
def test_gstin_checksum():
    assert is_valid_gstin("27AAPFU0939F1ZV")
    assert not is_valid_gstin("27AAPFU0939F1ZX")
    g = "23ABCDE1234F1Z"
    assert is_valid_gstin(g + gstin_checksum_char(g))


def test_phone_and_words():
    assert normalize_phone("+91 98273-31338") == "9827331338"
    assert normalize_phone("12345") == ""
    assert amount_in_words(101) == "Rupees One Hundred One Only"
    assert format_inr(1234567.5) == "₹12,34,567.50"
    assert financial_year(date(2026, 3, 31)) == "25-26"
    assert financial_year(date(2026, 4, 1)) == "26-27"


# ---------------------------------------------------------------- payroll
RULES = {"working_days_rule": "month_days", "late_marks_per_half_day": 3, "half_day_factor": 0.5}


def test_payroll_absence_and_late_deductions():
    r = compute_payslip(base=30000, month_days=30, present=24, absent=2, half_days=2, late_marks=7, rules=RULES,
                        incentives=[{"reason": "Target", "amount": 1500}], deductions=[{"reason": "Broken item", "amount": 200}],
                        advances=[{"reason": "Advance", "amount": 1000}])
    assert r["per_day_rate"] == D("1000.00")
    types = {ln["type"]: ln["amount"] for ln in r["deduction_lines"]}
    assert types["absence"] == D("2000.00")
    assert types["half_day"] == D("1000.00")
    assert types["late"] == D("1000.00")  # 7 lates → 2 half days
    assert r["net"] == D("30000") - D("2000") - D("1000") - D("1000") - D("200") - D("1000") + D("1500")


def test_payroll_fixed_26_and_never_negative():
    r = compute_payslip(base=26000, month_days=31, absent=40, rules={"working_days_rule": "fixed_26"})
    assert r["per_day_rate"] == D("1000.00")
    assert r["net"] == 0


def test_payroll_unpaid_leave():
    r = compute_payslip(base=31000, month_days=31, unpaid_leave=2, paid_leave=1, rules=RULES)
    assert r["total_deductions"] == D("2000.00")


# ---------------------------------------------------------------- attendance
def _dt(h, m, d=date(2026, 11, 2)):
    return datetime.combine(d, time(h, m))


SHIFT = dict(shift_start=time(10, 30), shift_end=time(19, 30), grace=10, half_day_minutes=240, full_day_minutes=420)


def test_full_day_present_and_late():
    r = compute_day([_dt(10, 52), _dt(19, 40), _dt(10, 52)], **SHIFT)
    assert r["status"] == "present" and r["is_late"] and r["late_minutes"] == 22


def test_half_day_and_absent_by_hours():
    assert compute_day([_dt(10, 30), _dt(16, 0)], **SHIFT)["status"] == "half_day"
    assert compute_day([_dt(10, 30), _dt(13, 0)], **SHIFT)["status"] == "absent"


def test_missing_punch_weekly_off_holiday_leave():
    r = compute_day([_dt(10, 25)], **SHIFT)
    assert r["missing_punch"] and r["status"] == "half_day"
    assert compute_day([], is_weekly_off=True, **SHIFT)["status"] == "weekly_off"
    assert compute_day([], is_holiday=True, **SHIFT)["status"] == "holiday"
    assert compute_day([], leave="full", **SHIFT)["status"] == "leave"


def test_overtime_and_early_out():
    r = compute_day([_dt(10, 0), _dt(21, 0)], **SHIFT)
    assert r["overtime_minutes"] == 660 - 540
    r2 = compute_day([_dt(10, 30), _dt(18, 0)], **SHIFT)
    assert r2["early_out_minutes"] == 90


# ---------------------------------------------------------------- 2FA
def test_totp_roundtrip():
    s = totp.new_secret()
    import time as _t

    code = totp._code(s, int(_t.time() // 30))
    assert totp.verify(s, code)
    assert not totp.verify(s, "000000") or code == "000000"


__all__ = ["timedelta"]
