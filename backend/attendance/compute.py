"""Daily attendance computation – pure python (datetimes in local time)."""
from datetime import datetime


def compute_day(punches, *, shift_start, shift_end, grace=10, early_grace=10, half_day_minutes=240,
                full_day_minutes=420, is_weekly_off=False, is_holiday=False, leave=None, day=None):
    """punches: list of datetimes for that day (any order, duplicates ok).
    leave: None | 'full' | 'half'. Returns dict with status and minutes."""
    punches = sorted(set(punches or []))
    res = {"first_in": None, "last_out": None, "worked_minutes": 0, "late_minutes": 0, "early_out_minutes": 0,
           "overtime_minutes": 0, "is_late": False, "missing_punch": False, "status": "absent"}
    if punches:
        res["first_in"] = punches[0]
        if len(punches) >= 2:
            res["last_out"] = punches[-1]
            res["worked_minutes"] = int((punches[-1] - punches[0]).total_seconds() // 60)
        else:
            res["missing_punch"] = True
        d = (day or punches[0].date())
        start = datetime.combine(d, shift_start, tzinfo=punches[0].tzinfo)
        end = datetime.combine(d, shift_end, tzinfo=punches[0].tzinfo)
        late = int((punches[0] - start).total_seconds() // 60)
        if late > grace:
            res["late_minutes"], res["is_late"] = late, True
        if res["last_out"]:
            early = int((end - res["last_out"]).total_seconds() // 60)
            if early > early_grace:
                res["early_out_minutes"] = early
            sched = int((end - start).total_seconds() // 60)
            if res["worked_minutes"] > sched:
                res["overtime_minutes"] = res["worked_minutes"] - sched

    if is_holiday and not punches:
        res["status"] = "holiday"
    elif is_weekly_off and not punches:
        res["status"] = "weekly_off"
    elif leave == "full":
        res["status"] = "leave"
    elif not punches:
        res["status"] = "absent"
    elif res["missing_punch"]:
        # single punch: count as half day until corrected
        res["status"] = "half_day" if leave != "half" else "present"
    elif res["worked_minutes"] < half_day_minutes:
        res["status"] = "half_day" if leave == "half" else "absent"
    elif res["worked_minutes"] < full_day_minutes:
        res["status"] = "present" if leave == "half" else "half_day"
    else:
        res["status"] = "present"
    return res
