import io

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from core.india import amount_in_words
from core.pdfkit import ACCENT, DARK, LINE, MUTED, fonts, inr


def render_payslip_pdf(d):
    reg, bold, _ = fonts()
    h = ParagraphStyle("h", fontName=bold, fontSize=15, leading=18, textColor=DARK)
    n = ParagraphStyle("n", fontName=reg, fontSize=9, leading=12)
    s = ParagraphStyle("s", fontName=reg, fontSize=8, leading=10, textColor=MUTED)
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=14 * mm, bottomMargin=14 * mm,
                            title=f"Payslip {d['month']}")
    data = d["data"]
    story = [Paragraph(d["shop"], h), Paragraph(d["address"], s), Spacer(1, 4 * mm),
             Paragraph(f"<b>Payslip for {d['month_label']}</b>", ParagraphStyle("t", parent=n, fontSize=12, textColor=ACCENT)),
             Spacer(1, 3 * mm)]
    info = Table([["Employee", d["name"], "Code", d["code"]], ["Designation", d["designation"], "Department", d["department"]],
                  ["Per-day rate", inr(data["per_day_rate"]), "Days basis", data["divisor"]]],
                 colWidths=[28 * mm, 60 * mm, 28 * mm, 62 * mm])
    info.setStyle(TableStyle([("FONTNAME", (0, 0), (-1, -1), reg), ("FONTSIZE", (0, 0), (-1, -1), 9),
                              ("GRID", (0, 0), (-1, -1), 0.3, LINE), ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f5f3ff")),
                              ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#f5f3ff"))]))
    story += [info, Spacer(1, 4 * mm)]
    a = data["attendance"]
    att = Table([["Month days", "Present", "Half days", "Absent", "Paid leave", "Unpaid leave", "Weekly off", "Holidays", "Late"],
                 [a["month_days"], a["present"], a["half_days"], a["absent"], a["paid_leave"], a["unpaid_leave"],
                  a["weekly_offs"], a["holidays"], a["late_marks"]]])
    att.setStyle(TableStyle([("FONTNAME", (0, 0), (-1, -1), reg), ("FONTSIZE", (0, 0), (-1, -1), 8),
                             ("GRID", (0, 0), (-1, -1), 0.3, LINE), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f9fafb")),
                             ("ALIGN", (0, 0), (-1, -1), "CENTER")]))
    story += [att, Spacer(1, 4 * mm)]
    earn = [["Earnings", "Amount"], ["Basic / fixed salary", inr(data["base"])], ["Allowances", inr(data["allowances"])]]
    earn += [[i["label"], inr(i["amount"])] for i in data["incentive_lines"]]
    ded = [["Deductions (what was cut and why)", "Amount"]] + [[x["label"], inr(x["amount"])] for x in data["deduction_lines"]]
    if len(ded) == 1:
        ded.append(["No deductions", inr(0)])
    rows = max(len(earn), len(ded))
    earn += [["", ""]] * (rows - len(earn))
    ded += [["", ""]] * (rows - len(ded))
    t = Table([e + dd for e, dd in zip(earn, ded)], colWidths=[55 * mm, 28 * mm, 67 * mm, 28 * mm])
    t.setStyle(TableStyle([("FONTNAME", (0, 0), (-1, -1), reg), ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                           ("FONTNAME", (0, 0), (-1, 0), bold), ("LINEBELOW", (0, 0), (-1, 0), 0.8, ACCENT),
                           ("ALIGN", (1, 0), (1, -1), "RIGHT"), ("ALIGN", (3, 0), (3, -1), "RIGHT"),
                           ("BOX", (0, 0), (-1, -1), 0.4, LINE), ("LINEAFTER", (1, 0), (1, -1), 0.4, LINE)]))
    story += [t, Spacer(1, 3 * mm)]
    tot = Table([["Gross", inr(data["gross"]), "Total deductions", inr(data["total_deductions"])],
                 ["Incentives", inr(data["total_incentives"]), "NET PAY", inr(data["net"])]],
                colWidths=[55 * mm, 28 * mm, 67 * mm, 28 * mm])
    tot.setStyle(TableStyle([("FONTNAME", (0, 0), (-1, -1), reg), ("FONTNAME", (2, 1), (3, 1), bold),
                             ("FONTSIZE", (0, 0), (-1, -1), 9), ("ALIGN", (1, 0), (1, -1), "RIGHT"), ("ALIGN", (3, 0), (3, -1), "RIGHT"),
                             ("BACKGROUND", (2, 1), (3, 1), colors.HexColor("#ede9fe"))]))
    story += [tot, Spacer(1, 2 * mm), Paragraph(f"Net pay in words: {amount_in_words(data['net'])}", n)]
    if data.get("note"):
        story.append(Paragraph(data["note"], s))
    story += [Spacer(1, 10 * mm), Paragraph("This is a computer generated payslip.", s)]
    doc.build(story)
    return buf.getvalue()


def payslip_pdf_bytes(ps):
    from datetime import date

    from site_settings.service import get_setting

    b = get_setting("business")
    y, m = map(int, ps.run.month.split("-"))
    e = ps.employee
    return render_payslip_pdf({
        "shop": b.get("shop_name"), "address": f"{b.get('address_line1')}, {b.get('address_line2')}, {b.get('city')}",
        "month": ps.run.month, "month_label": date(y, m, 1).strftime("%B %Y"), "name": e.user.get_full_name() or e.user.username,
        "code": e.employee_code, "designation": e.designation, "department": e.department.name if e.department_id else "",
        "data": ps.data})
