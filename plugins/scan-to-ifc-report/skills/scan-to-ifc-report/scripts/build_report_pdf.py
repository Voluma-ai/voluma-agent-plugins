"""IFC report as an A4 PDF, from what the other scripts wrote: spec.json, <model>.ifc.summary.json and the renders folder.

Usage: python3 build_report_pdf.py spec.json <model>.ifc.summary.json renders report.pdf [--notes notes.json] [--labels labels.json]

--notes   optional text from the assistant: {"title": "...", "summary": "one paragraph", "quality": "one paragraph",
          "checks": ["extra site check", ...]}. Everything else comes from the spec and the summary.
--labels  optional JSON that replaces entries of LABELS below, to write the report in the user's language.

Needs reportlab and pillow. The text uses DejaVu Sans from matplotlib's fonts (for m², ≥ and accented names).
Exits 2 when a required image is missing (a plan or a dollhouse per storey); the front elevation is optional.
"""
import argparse, datetime, json, os, sys, tempfile
from collections import OrderedDict

import matplotlib
from PIL import Image as PILImage, ImageChops
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from xml.sax.saxutils import escape

from finishes import finish_colour

# Every heading and label in one place; --labels replaces entries (e.g. a Dutch or German report).
LABELS = {
    "title_suffix": "IFC report", "generated": "Generated", "page": "Page",
    "summary": "Summary", "method": "Method", "levels": "Building and levels", "spaces": "Spaces and floor finishes",
    "finish_types": "Floor finishes by type", "structure": "Walls, columns and roof", "doors": "Doors", "windows": "Windows",
    "plans": "Plans", "dollhouses": "Dollhouse cutaways", "checks": "Data quality and site checks",
    "deliverables": "Deliverables and coordinates",
    "project": "Project", "scan": "Scan", "building": "Building", "storeys_n": "{n} storeys", "storey_1": "1 storey",
    "roof_pitched": "pitched roof", "roof_flat": "flat roof", "roof_none": "no roof scanned",
    "net_area": "Net floor area", "headroom_area": "Area with headroom ≥ 1.5 m", "rooms": "Rooms", "doors_n": "Doors",
    "windows_n": "Windows", "confidence": "Confidence", "conf_counts": "{high} high, {medium} medium, {low} low",
    "storey": "Storey", "floor": "Floor", "ceiling": "Ceiling", "height": "Clear height", "room": "Room",
    "net": "Net m²", "headroom": "≥ 1.5 m m²", "finish": "Floor finish", "finish_conf": "Finish conf.", "outline_conf": "Outline conf.",
    "area": "Area m²", "colour": "Colour", "total": "Total", "not_seen": "not seen (TBC)",
    "walls_ext": "External walls", "walls_int": "Internal walls", "walls_fmt": "{n} walls, {length:.1f} m, {t} m thick",
    "columns": "Columns", "roof": "Roof", "none": "none",
    "roof_pitched_fmt": "pitched, {slopes} slopes, ridge at {ridge:+.2f} m", "roof_flat_fmt": "flat, {n} parts",
    "dormer": "dormer", "dormers": "dormers", "glazed": "glazed roofs or skylights",
    "id": "ID", "conf_short": "Conf.", "description": "Description", "size": "W × H m", "sill": "Sill m", "evidence": "Evidence",
    "elevation": "Front facade", "front": "front", "rear": "rear", "whole": "Whole building",
    "check_room": "{room} ({storey}): outline confidence {conf}. Check the walls on site.",
    "check_finish": "{room} ({storey}): floor finish {finish}, confidence {conf}. Check on site.",
    "check_finish_tbc": "{room} ({storey}): floor finish not seen. Check on site.",
    "check_opening": "{id} {subtype} ({storey}): confidence {conf}. {evidence}",
    "check_rooms_group": "Room outlines with {conf} confidence ({n} rooms): {names}. Check the walls on site.",
    "check_finish_tbc_group": "Floor finish not seen in {n} rooms: {names}. Check on site.",
    "check_finishes_group": "Floor finishes with {conf} confidence ({n} rooms): {names}. Check on site.",
    "check_openings_group": "Doors and windows with medium confidence ({n}): {names}. Check their sizes on site.",
    "files": "Files", "ifc_file": "IFC model", "spec_file": "Building description", "pdf_file": "This report",
    "axes": "Axes", "origin": "IFC origin point", "origin_fmt": "u {u:.3f} m, v {v:.3f} m, height {y:.3f} m (scene)",
    "plan_angle": "Plan rotation", "plan_angle_fmt": "{a:.1f}° about the vertical axis", "slabs_auto": "Floor slabs",
    "slabs_auto_text": "made from the rooms (+0.10 m); no slabs were measured",
}

ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
ap.add_argument("spec"); ap.add_argument("summary"); ap.add_argument("renders"); ap.add_argument("out")
ap.add_argument("--notes"); ap.add_argument("--labels")
A = ap.parse_args()
S = json.load(open(A.spec)); M = json.load(open(A.summary))
NOTES = json.load(open(A.notes)) if A.notes else {}
L = dict(LABELS)
if A.labels: L.update(json.load(open(A.labels)))

# ---- fonts: DejaVu ships with matplotlib, so no font file is needed in the skill ----
_ttf = os.path.join(matplotlib.get_data_path(), "fonts", "ttf")
pdfmetrics.registerFont(TTFont("DejaVu", os.path.join(_ttf, "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DejaVu-Bold", os.path.join(_ttf, "DejaVuSans-Bold.ttf")))
pdfmetrics.registerFontFamily("DejaVu", normal="DejaVu", bold="DejaVu-Bold")
INK, MUTED, RULE, HEAD_BG = colors.HexColor("#222222"), colors.HexColor("#666666"), colors.HexColor("#cccccc"), colors.HexColor("#eeeeea")
ST = {
    "title": ParagraphStyle("title", fontName="DejaVu-Bold", fontSize=18, leading=22, textColor=INK, spaceAfter=2 * mm),
    "sub": ParagraphStyle("sub", fontName="DejaVu", fontSize=9, leading=12, textColor=MUTED, spaceAfter=5 * mm),
    "h1": ParagraphStyle("h1", fontName="DejaVu-Bold", fontSize=13, leading=16, textColor=INK, spaceBefore=6 * mm, spaceAfter=2.5 * mm, keepWithNext=1),
    "h2": ParagraphStyle("h2", fontName="DejaVu-Bold", fontSize=10, leading=13, textColor=INK, spaceBefore=3 * mm, spaceAfter=1.5 * mm, keepWithNext=1),
    "body": ParagraphStyle("body", fontName="DejaVu", fontSize=9, leading=12.5, textColor=INK, alignment=TA_LEFT, spaceAfter=2 * mm),
    "cell": ParagraphStyle("cell", fontName="DejaVu", fontSize=7.5, leading=9.5, textColor=INK),
    "cellb": ParagraphStyle("cellb", fontName="DejaVu-Bold", fontSize=7.5, leading=9.5, textColor=INK),
    "check": ParagraphStyle("check", fontName="DejaVu", fontSize=8.5, leading=11.5, textColor=INK, leftIndent=5 * mm, firstLineIndent=-4 * mm, spaceAfter=1 * mm),
    "caption": ParagraphStyle("caption", fontName="DejaVu", fontSize=7.5, leading=9.5, textColor=MUTED, spaceAfter=3 * mm),
}
PAGE_W, PAGE_H = A4; MARGIN = 16 * mm; FRAME_W = PAGE_W - 2 * MARGIN; FRAME_H = PAGE_H - 2 * MARGIN - 10 * mm


def p(text, style="body"): return Paragraph(escape(str(text)), ST[style])
def cell(text, bold=False): return Paragraph(escape("" if text is None else str(text)), ST["cellb" if bold else "cell"])
def num(x, d=2): return "" if x is None else f"{x:.{d}f}"


def table(rows, widths, header=True, extra=()):
    """Rows of strings become wrapping cells; header row repeats when the table splits over pages."""
    data = [[c if not isinstance(c, (str, int, float, type(None))) else cell(c, header and i == 0) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=[w * FRAME_W for w in widths], repeatRows=1 if header else 0, hAlign="LEFT")
    style = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), 0.3, RULE),
             ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2), ("LEFTPADDING", (0, 0), (-1, -1), 3)]
    if header: style += [("BACKGROUND", (0, 0), (-1, 0), HEAD_BG)]
    t.setStyle(TableStyle(style + list(extra))); return t


def kv(rows): return table([[cell(k, True), cell(v)] for k, v in rows], [0.32, 0.68], header=False)


TRIM_DIR = tempfile.mkdtemp(prefix="voluma-report-")


def trimmed(path, pad=12):
    """Copy of the image without its white margin (matplotlib and the renders leave a wide one)."""
    im = PILImage.open(path).convert("RGB")
    box = ImageChops.difference(im, PILImage.new("RGB", im.size, (255, 255, 255))).getbbox()
    if not box: return path
    box = (max(box[0] - pad, 0), max(box[1] - pad, 0), min(box[2] + pad, im.width), min(box[3] + pad, im.height))
    out = os.path.join(TRIM_DIR, os.path.basename(path)); im.crop(box).save(out); return out


def image(path, width=FRAME_W, max_h=FRAME_H * 0.62):
    """Trimmed, scaled to the given width, then down to max_h, so a tall render never overflows the page."""
    path = trimmed(path); w, h = PILImage.open(path).size; iw = width; ih = iw * h / w
    if ih > max_h: ih = max_h; iw = ih * w / h
    return Image(path, width=iw, height=ih)


# ---- required images: fail loudly, with every missing name ----
storeys = S["storeys"]; SNAME = {s["id"]: s["name"] for s in storeys}
def render(name): return os.path.join(A.renders, name)
required = [f"plan_{s['id']}.png" for s in storeys] + [f"dollhouse_{s['id']}_{side}.png" for s in storeys for side in ("front", "rear")] \
    + ["dollhouse_whole_front.png", "dollhouse_whole_rear.png"]
missing = [n for n in required if not os.path.exists(render(n))]
if missing:
    print(f"missing images in {A.renders}: {', '.join(missing)} (run render_report_generic.py first)", file=sys.stderr); sys.exit(2)

# ---- data from the summary (positional lists, as build_ifc_from_spec.py writes them) and the spec ----
SPACE = {(sp["storey"], sp["name"]): sp for sp in S["spaces"]}
rooms = [dict(storey=r[0], name=r[1], area=r[2], height=r[3], headroom=r[4], **{k: SPACE.get((r[0], r[1]), {}).get(k) for k in ("conf", "covering", "covering_conf")})
         for r in M["rooms"]]
OPEN = {o["id"]: o for o in S["openings"]}
openings = [dict(id=o[0], kind=o[1], subtype=o[2], width=o[3], height=o[4], sill=o[5], conf=o[6], storey=o[7], evidence=OPEN.get(o[0], {}).get("evidence", ""))
            for o in M["openings"]]
roof = S.get("roof") or {}
pitched = bool(roof.get("profile_inner"))
show_headroom = pitched and any(r["headroom"] < r["area"] - 0.05 for r in rooms)
net_total = sum(r["area"] for r in rooms); headroom_total = sum(r["headroom"] for r in rooms)
counts = M.get("counts", {})
conf_items = [r["conf"] or "medium" for r in rooms] + [o["conf"] for o in openings]
conf_n = {c: conf_items.count(c) for c in ("high", "medium", "low")}
ifc_name = os.path.basename(A.summary)[: -len(".summary.json")] if A.summary.endswith(".summary.json") else "model.ifc"

story = []
title = NOTES.get("title") or f"{S.get('project', 'Building')} · {L['title_suffix']}"
story += [p(title, "title"), p(f"{S.get('scene', '')} · {L['generated']} {datetime.date.today().isoformat()}", "sub")]

# 1. Summary
building = (L["storeys_n"].format(n=len(storeys)) if len(storeys) != 1 else L["storey_1"]) + ", " + \
    (L["roof_pitched"] if pitched else L["roof_flat"] if roof else L["roof_none"])
summary_rows = [(L["project"], S.get("project", "")), (L["scan"], S.get("scene", "")), (L["building"], building),
                (L["net_area"], f"{net_total:.2f} m²")]
if show_headroom: summary_rows.append((L["headroom_area"], f"{headroom_total:.2f} m²"))
summary_rows += [(L["rooms"], len(rooms)), (L["doors_n"], counts.get("IfcDoor", sum(o["kind"] == "door" for o in openings))),
                 (L["windows_n"], counts.get("IfcWindow", sum(o["kind"] == "window" for o in openings))),
                 (L["confidence"], L["conf_counts"].format(**conf_n))]
story += [p(L["summary"], "h1"), kv(summary_rows)]
if NOTES.get("summary"): story += [Spacer(1, 3 * mm), p(NOTES["summary"])]

# 2. Method
if S.get("method"): story += [p(L["method"], "h1"), p(S["method"])]

# 3. Building and levels
lv = [[L["storey"], L["floor"], L["ceiling"], L["height"], L["rooms"], L["net"]]]
for s in storeys:
    rs = [r for r in rooms if r["storey"] == s["id"]]
    lv.append([s["name"], f"{s['elevation']:+.2f} m", f"{s['ceiling']:+.2f} m", f"{s['ceiling'] - s['elevation']:.2f} m", len(rs), num(sum(r["area"] for r in rs))])
story += [p(L["levels"], "h1"), table(lv, [0.28, 0.14, 0.14, 0.16, 0.12, 0.16])]

# 4. Spaces and floor finishes
head = [L["storey"], L["room"], L["net"]] + ([L["headroom"]] if show_headroom else []) + [L["finish"], L["finish_conf"], L["outline_conf"]]
widths = [0.15, 0.25, 0.1] + ([0.11] if show_headroom else []) + ([0.2] if show_headroom else [0.31]) + [0.1, 0.09]
sp_rows = [head]
for r in rooms:
    sp_rows.append([SNAME.get(r["storey"], r["storey"]), r["name"], num(r["area"])] + ([num(r["headroom"])] if show_headroom else [])
                   + [r["covering"] or L["not_seen"], r["covering_conf"] or ("low" if not r["covering"] else ""), r["conf"] or ""])
sp_rows.append(["", L["total"], num(net_total)] + ([num(headroom_total)] if show_headroom else []) + ["", "", ""])
story += [p(L["spaces"], "h1"), table(sp_rows, widths, extra=[("FONTNAME", (0, -1), (-1, -1), "DejaVu-Bold")])]

by_finish = OrderedDict()
for r in rooms:
    k = r["covering"] or L["not_seen"]; by_finish.setdefault(k, []).append(r)
fin_rows = [[L["finish"], L["colour"], L["area"], L["rooms"]]]; swatches = []
for i, (k, rs) in enumerate(sorted(by_finish.items(), key=lambda kv_: -sum(r["area"] for r in kv_[1])), start=1):
    fin_rows.append([k, "", num(sum(r["area"] for r in rs)), ", ".join(r["name"] for r in rs)])
    swatches.append(("BACKGROUND", (1, i), (1, i), colors.HexColor(finish_colour(None if k == L["not_seen"] else k))))
story += [p(L["finish_types"], "h2"), table(fin_rows, [0.25, 0.1, 0.12, 0.53], extra=swatches)]

# 5. Walls, columns and roof
def walls_line(ws):
    if not ws: return L["none"]
    ln = sum(((w["b"][0] - w["a"][0]) ** 2 + (w["b"][1] - w["a"][1]) ** 2) ** 0.5 for w in ws)
    ts = sorted({w["t"] for w in ws}); t = f"{ts[0]:.2f}" if len(ts) == 1 else f"{ts[0]:.2f}–{ts[-1]:.2f}"
    return L["walls_fmt"].format(n=len(ws), length=ln, t=t)
rows5 = [(L["walls_ext"], walls_line([w for w in S["walls"] if w.get("ext")])),
         (L["walls_int"], walls_line([w for w in S["walls"] if not w.get("ext")]))]
cols = S.get("columns") or []
rows5.append((L["columns"], "; ".join(f"{c['id']} {c['name']} ({c['u1'] - c['u0']:.2f} × {c['v1'] - c['v0']:.2f} m, {c['conf']})" for c in cols) or L["none"]))
if roof:
    if pitched:
        pr = roof["profile_inner"]; desc = L["roof_pitched_fmt"].format(slopes=len(pr) - 1, ridge=max(y for _, y in pr))
    else:
        desc = L["roof_flat_fmt"].format(n=len(roof.get("flat_roofs", [])))
    extra_parts = []
    if roof.get("dormer_cuts"): n = len(roof["dormer_cuts"]); extra_parts.append(f"{n} {L['dormer'] if n == 1 else L['dormers']}")
    glazed = [fr for fr in roof.get("flat_roofs", []) if fr.get("glazed")]
    if glazed: extra_parts.append(f"{len(glazed)} {L['glazed']}")
    rows5.append((L["roof"], f"{roof.get('name', '')}: {desc}" + (f" ({', '.join(extra_parts)})" if extra_parts else "")))
story += [p(L["structure"], "h1"), kv(rows5)]

# 6 and 7. Doors and windows
def openings_table(kind):
    rows = [[L["id"], L["description"], L["storey"], L["size"]] + ([L["sill"]] if kind == "window" else []) + [L["conf_short"], L["evidence"]]]
    for o in openings:
        if o["kind"] != kind: continue
        rows.append([o["id"], o["subtype"], o["storey"], f"{o['width']:.2f} × {o['height']:.2f}"] + ([num(o["sill"])] if kind == "window" else []) + [o["conf"], o["evidence"]])
    w = [0.07, 0.25, 0.13, 0.11] + ([0.07] if kind == "window" else []) + [0.1, 0.34 if kind != "window" else 0.27]
    return table(rows, w) if len(rows) > 1 else p(L["none"])
story += [p(L["doors"], "h1"), openings_table("door"), p(L["windows"], "h1"), openings_table("window")]
if os.path.exists(render("elevation_front.png")):
    story += [KeepTogether([p(L["elevation"], "h2"), image(render("elevation_front.png"), max_h=FRAME_H * 0.36)])]

# 8. Plans, one page per storey
story += [PageBreak(), p(L["plans"], "h1")]
for i, s in enumerate(storeys):
    if i: story.append(PageBreak())
    story += [image(render(f"plan_{s['id']}.png"), max_h=FRAME_H * 0.88)]

# 9. Dollhouse cutaways: front and rear of each storey side by side, then the whole building
story += [PageBreak(), p(L["dollhouses"], "h1")]
def pair(a, b, caption):
    half = FRAME_W / 2 - 2 * mm
    t = Table([[image(a, half, FRAME_H * 0.3), image(b, half, FRAME_H * 0.3)]], colWidths=[FRAME_W / 2] * 2, hAlign="LEFT")
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    return KeepTogether([p(caption, "h2"), t])
for s in storeys:
    story.append(pair(render(f"dollhouse_{s['id']}_front.png"), render(f"dollhouse_{s['id']}_rear.png"), f"{s['name']} · {L['front']} / {L['rear']}"))
story.append(pair(render("dollhouse_whole_front.png"), render("dollhouse_whole_rear.png"), f"{L['whole']} · {L['front']} / {L['rear']}"))

# 10. Data quality and site checks: everything not measured with high confidence, the spec's notes and the assistant's own checks
# More than GROUP_AT items of one kind become one line with their names, so a large house does not get a list of 80 checks.
GROUP_AT = 4
def grouped(items, single, group, **kw):
    """items: [(name, single-line kwargs)]; one line each, or one grouped line naming them all."""
    if len(items) > GROUP_AT: return [group.format(n=len(items), names=", ".join(n for n, _ in items), **kw)]
    return [single.format(**a) for _, a in items]
checks = []
for conf in ("low", "medium"):
    rs = [r for r in rooms if (r["conf"] or "medium") == conf]
    checks += grouped([(f"{r['name']} ({SNAME.get(r['storey'], r['storey'])})", dict(room=r["name"], storey=SNAME.get(r["storey"], r["storey"]), conf=conf)) for r in rs],
                      L["check_room"], L["check_rooms_group"], conf=conf)
tbc = [r for r in rooms if not r["covering"]]
checks += grouped([(f"{r['name']} ({SNAME.get(r['storey'], r['storey'])})", dict(room=r["name"], storey=SNAME.get(r["storey"], r["storey"]))) for r in tbc],
                  L["check_finish_tbc"], L["check_finish_tbc_group"])
for conf in ("low", "medium"):   # low ones name their finish; many medium ones become one line
    rs = [r for r in rooms if r["covering"] and (r["covering_conf"] or "low") == conf]
    single = [(f"{r['name']} ({SNAME.get(r['storey'], r['storey'])})", dict(room=r["name"], storey=SNAME.get(r["storey"], r["storey"]), finish=r["covering"], conf=conf)) for r in rs]
    checks += [L["check_finish"].format(**a) for _, a in single] if conf == "low" else grouped(single, L["check_finish"], L["check_finishes_group"], conf=conf)
def opening_line(o):
    ev = (o["evidence"] or "").strip(); ev = ev[:1].upper() + ev[1:]
    return L["check_opening"].format(**{**o, "evidence": ev}).strip()
checks += [opening_line(o) for o in openings if o["conf"] == "low"]   # low ones keep their evidence, one line each
med = [o for o in openings if o["conf"] == "medium"]
checks += [L["check_openings_group"].format(n=len(med), names=", ".join(o["id"] for o in med))] if len(med) > GROUP_AT else [opening_line(o) for o in med]
checks += list(S.get("notes") or []) + list(NOTES.get("checks") or [])
story += [PageBreak(), p(L["checks"], "h1")]
if NOTES.get("quality"): story.append(p(NOTES["quality"]))
story += [Paragraph("☐&nbsp;&nbsp;" + escape(c), ST["check"]) for c in checks] or [p(L["none"])]

# 11. Deliverables and coordinates
fr = S.get("frame", {}); o = M.get("origin_uyv") or [0, 0, 0]
rows11 = [(L["ifc_file"], ifc_name), (L["spec_file"], os.path.basename(A.spec)), (L["pdf_file"], os.path.basename(A.out)),
          (L["axes"], fr.get("ifc_axes", "IFC X = u, IFC Y = -v, IFC Z = scene y")),
          (L["plan_angle"], L["plan_angle_fmt"].format(a=fr.get("angle_deg", 0))),
          (L["origin"], L["origin_fmt"].format(u=o[0], y=o[1], v=o[2]))]
if M.get("slabs_auto"): rows11.append((L["slabs_auto"], L["slabs_auto_text"]))
story += [p(L["deliverables"], "h1"), kv(rows11)]
if fr.get("description"): story.append(p(fr["description"], "caption"))


def footer(canvas, doc):
    canvas.saveState(); canvas.setFont("DejaVu", 7); canvas.setFillColor(MUTED)
    canvas.drawString(MARGIN, 9 * mm, title); canvas.drawRightString(PAGE_W - MARGIN, 9 * mm, f"{L['page']} {doc.page}")
    canvas.restoreState()


doc = SimpleDocTemplate(A.out, pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN, topMargin=MARGIN, bottomMargin=MARGIN + 6 * mm,
                        title=title, author="Voluma")
doc.build(story, onFirstPage=footer, onLaterPages=footer)
print("wrote", A.out, f"({len(checks)} site checks)")
