"""Payroll maths – pure python. Basic salary calculation (not a tax/PF/ESI system).

per_day_rate = (base + allowances) / divisor, divisor depends on rule:
  month_days  – calendar days in month (weekly offs & holidays are paid)
  fixed_26    – fixed number (settings.fixed_days)
  exclude_offs – working days only (month days − weekly offs − holidays)
Deductions: absent days × rate, unpaid leave × rate, half days × (1 − half_day_factor) × rate,
late marks: every N lates = half day (or fixed amount per late), plus manual deductions / advance recovery.
Incentives are added. Net never goes below zero."""
from decimal import ROUND_HALF_UP, Decimal


def _q(x):
    return Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def compute_payslip(*, base, allowances=0, month_days, weekly_offs=0, holidays=0, present=0, half_days=0, absent=0,
                    paid_leave=0, unpaid_leave=0, late_marks=0, incentives=(), deductions=(), advances=(), rules=None):
    rules = rules or {}
    base, allowances = Decimal(str(base or 0)), Decimal(str(allowances or 0))
    gross = base + allowances
    rule = rules.get("working_days_rule", "month_days")
    if rule == "fixed_26":
        divisor = Decimal(str(rules.get("fixed_days") or 26))
    elif rule == "exclude_offs":
        divisor = Decimal(max(month_days - weekly_offs - holidays, 1))
    else:
        divisor = Decimal(month_days)
    rate = gross / divisor if divisor else Decimal("0")
    hd_factor = Decimal(str(rules.get("half_day_factor", 0.5)))

    lines = []
    absent_ded = _q(rate * Decimal(str(absent)))
    if absent_ded:
        lines.append({"label": f"Absent {absent} day(s) × ₹{_q(rate)}", "amount": absent_ded, "type": "absence"})
    unpaid_ded = _q(rate * Decimal(str(unpaid_leave)))
    if unpaid_ded:
        lines.append({"label": f"Unpaid leave {unpaid_leave} day(s)", "amount": unpaid_ded, "type": "unpaid_leave"})
    half_ded = _q(rate * (1 - hd_factor) * Decimal(str(half_days)))
    if half_ded:
        lines.append({"label": f"Half day {half_days} × {float(1 - hd_factor):g} day", "amount": half_ded, "type": "half_day"})
    late_ded, label = Decimal("0"), ""
    per_n = int(rules.get("late_marks_per_half_day") or 0)
    if rules.get("late_deduction_mode") == "per_late_amount":
        late_ded = _q(Decimal(str(rules.get("late_deduction_amount") or 0)) * late_marks)
        label = f"Late marks {late_marks} × ₹{rules.get('late_deduction_amount')}"
    elif per_n:
        halfs = late_marks // per_n
        late_ded = _q(rate * Decimal("0.5") * halfs)
        label = f"Late marks {late_marks} (every {per_n} = half day → {halfs} half day)"
    if late_ded:
        lines.append({"label": label, "amount": late_ded, "type": "late"})
    for d in deductions:
        lines.append({"label": d["reason"], "amount": _q(d["amount"]), "type": "other"})
    for a in advances:
        lines.append({"label": f"Advance recovery – {a['reason']}", "amount": _q(a["amount"]), "type": "advance"})
    inc = [{"label": i["reason"], "amount": _q(i["amount"])} for i in incentives]
    total_ded = sum((ln["amount"] for ln in lines), Decimal("0"))
    total_inc = sum((i["amount"] for i in inc), Decimal("0"))
    net = max(Decimal("0"), _q(gross - total_ded + total_inc))
    return {
        "base": _q(base), "allowances": _q(allowances), "gross": _q(gross), "divisor": str(divisor), "per_day_rate": _q(rate),
        "attendance": {"month_days": month_days, "weekly_offs": weekly_offs, "holidays": holidays, "present": present,
                       "half_days": half_days, "absent": absent, "paid_leave": paid_leave, "unpaid_leave": unpaid_leave,
                       "late_marks": late_marks},
        "deduction_lines": lines, "incentive_lines": inc, "total_deductions": _q(total_ded),
        "total_incentives": _q(total_inc), "net": net,
    }
