"""Generic IFC4 builder for Voluma scan floorplans.

Input: a spec JSON (see spec.json): storeys, slabs, spaces, walls (centrelines in the plan frame u,v),
openings (doors/windows hosted by a wall, a free line, or the roof), columns and a roof profile.
Plan frame (u, v) -> IFC: X = u, Y = -v, Z = scene height.
Usage: python3 build_ifc_from_spec.py spec.json out.ifc
"""
import json, sys
import numpy as np
import ifcopenshell, ifcopenshell.api as api
from ifcopenshell.util.shape_builder import ShapeBuilder
from shapely.geometry import Polygon

S = json.load(open(sys.argv[1])); OUT = sys.argv[2]
f = api.run("project.create_file", version="IFC4")
project = api.run("root.create_entity", f, ifc_class="IfcProject", name=S["project"])
units = [api.run("unit.add_si_unit", f, unit_type=t) for t in ("LENGTHUNIT", "AREAUNIT", "VOLUMEUNIT")]
api.run("unit.assign_unit", f, units=units)
model = api.run("context.add_context", f, context_type="Model")
body = api.run("context.add_context", f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model)
sb = ShapeBuilder(f)

def P(u, v): return (float(u), float(-v))
def place(p, z=0.0):
    m = np.eye(4); m[2, 3] = z
    api.run("geometry.edit_object_placement", f, product=p, matrix=m, is_si=True)
def rep(product, items):
    api.run("geometry.assign_representation", f, product=product, representation=sb.get_representation(body, items))
# ---- colours (shared with render_report_generic.py so Voluma and the report match) ----
COLOURS = {"wall": ("#ecebe6", 0.0), "slab": ("#d9d6cf", 0.0), "roof": ("#b8826a", 0.0), "door": ("#8c3b22", 0.0),
           "window": ("#3a8ee6", 0.55), "skylight": ("#3a8ee6", 0.55), "column": ("#555555", 0.0), "space": ("#9fc5e8", 0.85)}
FINISH_COLOURS = [("tile", "#cfd4d6"), ("mahogany", "#8e3b2c"), ("oak", "#c9a978"), ("laminate", "#d2b48c"), ("timber", "#9a8f80"),
                  ("chipboard", "#b8a07a"), ("concrete", "#a9a9a9"), ("vinyl", "#a7b8a0"), ("carpet", "#8a8fa8"), ("plank", "#b08a5a")]
def finish_colour(name):
    n = (name or "").lower()
    for k, c in FINISH_COLOURS:
        if k in n: return c
    return "#e2ddd3"
_styles = {}
def style_for(key, hexcol, transp=0.0):
    if key not in _styles:
        st = api.run("style.add_style", f, name=key)
        r, g, b = (int(hexcol[i:i + 2], 16) / 255 for i in (1, 3, 5))
        api.run("style.add_surface_style", f, style=st, ifc_class="IfcSurfaceStyleShading",
                attributes={"SurfaceColour": {"Name": None, "Red": r, "Green": g, "Blue": b}, "Transparency": transp})
        _styles[key] = st
    return _styles[key]
def paint(product, key, hexcol=None, transp=None):
    hc, tr = COLOURS.get(key, ("#cccccc", 0.0))
    st = style_for(key + (hexcol or ""), hexcol or hc, tr if transp is None else transp)
    for r in product.Representation.Representations:
        api.run("style.assign_representation_styles", f, shape_representation=r, styles=[st])
_materials = {}
def material(name):
    if name not in _materials: _materials[name] = api.run("material.add_material", f, name=name)
    return _materials[name]

def prism_items(ring, h, holes=None):
    inner = [sb.polyline(hr, closed=True) for hr in holes] if holes else None
    return sb.extrude(sb.profile(sb.polyline(ring, closed=True), inner_curves=inner), magnitude=h)
def prism(product, ring, z0, h, holes=None):
    place(product, z0); rep(product, [prism_items(ring, h, holes)])
def rect_uv(u0, u1, v0, v1): return [P(u0, v0), P(u1, v0), P(u1, v1), P(u0, v1)]
def pset(p, name, props):
    ps = api.run("pset.add_pset", f, product=p, name=name); api.run("pset.edit_pset", f, pset=ps, properties=props)
def qto(p, name, props):
    q = api.run("pset.add_qto", f, product=p, name=name); api.run("pset.edit_qto", f, qto=q, properties=props)
def brep(product, verts, faces):
    place(product, 0.0)
    pts = [f.createIfcCartesianPoint([float(c) for c in v]) for v in verts]
    fs = [f.createIfcFace([f.createIfcFaceOuterBound(f.createIfcPolyLoop([pts[i] for i in fc]), True)]) for fc in faces]
    rep(product, [f.createIfcFacetedBrep(f.createIfcClosedShell(fs))])

def prism_vy(product, poly_vy, u0, u1):
    pts = list(poly_vy.exterior.coords)[:-1]
    if Polygon(pts).exterior.is_ccw: pts = pts[::-1]
    n = len(pts)
    verts = [(u0, -v, y) for v, y in pts] + [(u1, -v, y) for v, y in pts]
    faces = [list(range(n))[::-1], [n + i for i in range(n)]] + [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
    brep(product, verts, faces)
def under_roof(v0, v1, z0, z1, extra):
    from shapely.geometry import box
    R = S.get("roof"); rect = box(min(v0, v1), z0, max(v0, v1), z1)
    if not R or not R.get("profile_inner"): return rect
    pr = R["profile_inner"]
    top = [(v, y + extra) for v, y in pr]
    region = Polygon([(pr[0][0] - 20, top[0][1])] + top + [(pr[-1][0] + 20, top[-1][1]), (pr[-1][0] + 20, -50), (pr[0][0] - 20, -50)])
    g = rect.intersection(region)
    return g if not g.is_empty else rect

site = api.run("root.create_entity", f, ifc_class="IfcSite", name="Site")
bldg = api.run("root.create_entity", f, ifc_class="IfcBuilding", name=S["project"])
api.run("aggregate.assign_object", f, relating_object=project, products=[site])
api.run("aggregate.assign_object", f, relating_object=site, products=[bldg])
place(site); place(bldg)
ST, SD = {}, {s["id"]: s for s in S["storeys"]}
for s in S["storeys"]:
    st = api.run("root.create_entity", f, ifc_class="IfcBuildingStorey", name=s["name"]); st.Elevation = s["elevation"]
    api.run("aggregate.assign_object", f, relating_object=bldg, products=[st]); place(st, s["elevation"]); ST[s["id"]] = st

# Slabs. Interior-only scans may give none: then one thin floor slab per storey is made from its spaces (+0.10 m).
if not S.get("slabs"):
    from shapely.ops import unary_union as _uu
    S["slabs"] = []
    for s in S["storeys"]:
        sp = [Polygon(x["poly"]) for x in S["spaces"] if x["storey"] == s["id"]]
        if not sp: continue
        g = _uu(sp).buffer(0.10, join_style=2)
        g = max(g.geoms, key=lambda q: q.area) if g.geom_type == "MultiPolygon" else g
        S["slabs"].append({"name": f"{s['name']} floor", "storey": s["id"], "top": s["elevation"], "thickness": 0.10,
                           "poly": [[round(x, 3), round(y, 3)] for x, y in list(g.exterior.coords)[:-1]], "auto": True})
for sl in S.get("slabs", []):
    e = api.run("root.create_entity", f, ifc_class="IfcSlab", name=sl["name"], predefined_type="FLOOR")
    api.run("spatial.assign_container", f, relating_structure=ST[sl["storey"]], products=[e])
    holes = [[P(*q) for q in h] for h in sl.get("holes", [])]
    prism(e, [P(*q) for q in sl["poly"]], sl["top"] - sl["thickness"], sl["thickness"], holes or None)
    paint(e, "slab")

# Headroom: ceiling height at (u, v) from the storey ceiling, the roof profile and flat dormer roofs
def ceiling_at(storey, u, v):
    c = storey["ceiling"]; R = S.get("roof")
    if not R: return c
    pr = R.get("profile_inner") or []; vs = [q[0] for q in pr]
    roof_y = (np.interp(v, vs, [q[1] for q in pr], left=-99, right=-99) if vs[0] <= v <= vs[-1] else 99) if pr else 99
    for fr in R.get("flat_roofs", []):
        if fr["u0"] <= u <= fr["u1"] and fr["v0"] <= v <= fr["v1"] and fr["y"] > storey["elevation"] + 0.5 and abs(fr["y"] - fr.get("y_end", fr["y"])) < 1e-6:
            roof_y = max(roof_y, fr["y"])
    return min(c, roof_y)
def headroom_area(sp, s, limit=1.5, step=0.05):
    poly = Polygon(sp["poly"]); x0, y0, x1, y1 = poly.bounds; n = 0
    from shapely.geometry import Point
    for u in np.arange(x0 + step / 2, x1, step):
        for v in np.arange(y0 + step / 2, y1, step):
            if poly.contains(Point(u, v)) and ceiling_at(s, u, v) - s["elevation"] >= limit: n += 1
    return round(n * step * step, 2)

# Spaces
rooms = []
for sp in S["spaces"]:
    s = SD[sp["storey"]]; h = round(sp.get("height", s["ceiling"] - s["elevation"]), 2)
    area = round(Polygon(sp["poly"]).area, 2)
    e = api.run("root.create_entity", f, ifc_class="IfcSpace", name=sp["name"]); e.LongName = sp["name"]
    api.run("aggregate.assign_object", f, relating_object=ST[sp["storey"]], products=[e])
    prism(e, [P(*q) for q in sp["poly"]], s["elevation"], h)
    pset(e, "Pset_SpaceCommon", {"Reference": sp["name"], "IsExternal": False})
    pset(e, "Pset_SpaceCoveringRequirements", {"FloorCovering": sp.get("covering", "TBC")})
    paint(e, "space")
    cv = api.run("root.create_entity", f, ifc_class="IfcCovering", name=f"Floor finish - {sp['name']}", predefined_type="FLOORING")
    api.run("spatial.assign_container", f, relating_structure=ST[sp["storey"]], products=[cv])
    prism(cv, [P(*q) for q in sp["poly"]], s["elevation"], 0.015)
    paint(cv, "finish", finish_colour(sp.get("covering")))
    api.run("material.assign_material", f, products=[cv], material=material(sp.get("covering", "TBC")))
    pset(cv, "Pset_CoveringCommon", {"Reference": sp.get("covering", "TBC")})
    pset(cv, "Voluma_Detection", {"FloorFinish": sp.get("covering", "TBC"), "Confidence": sp.get("covering_conf", "low"),
                                  "Method": "judged from the scan imagery (first-person views)"})
    qto(e, "Qto_SpaceBaseQuantities", {"NetFloorArea": area, "GrossFloorArea": area, "Height": h, "NetVolume": round(area * h, 2)})
    ha = headroom_area(sp, s); ha = area if ha > area - 0.1 else ha  # grid noise on full-height rooms
    pset(e, "Voluma_Detection", {"Confidence": sp.get("conf", "medium"), "AreaWithHeadroomOver1_5m": ha})
    rooms.append((sp["storey"], sp["name"], area, h, ha))

# Walls
W, WD = {}, {}
for w in S["walls"]:
    s = SD[w["storey"]]; z0 = w.get("bottom", s["elevation"]); z1 = w.get("top", s["ceiling"])
    (u0, v0), (u1, v1) = w["a"], w["b"]; t = w["t"] / 2
    if abs(v1 - v0) < 1e-6:  # along u
        ring = rect_uv(min(u0, u1), max(u0, u1), v0 - t, v0 + t); L = abs(u1 - u0); w["axis"] = "u"
    else:
        ring = rect_uv(u0 - t, u0 + t, min(v0, v1), max(v0, v1)); L = abs(v1 - v0); w["axis"] = "v"
    e = api.run("root.create_entity", f, ifc_class="IfcWall", name=w["name"])
    api.run("spatial.assign_container", f, relating_structure=ST[w["storey"]], products=[e])
    if w["axis"] == "v" and S.get("roof") and not w.get("no_roof_clip"):
        g = under_roof(v0, v1, z0, z1, (S.get("roof") or {}).get("thickness", 0.25) if w.get("ext") else 0.0)
        if g.geom_type != "Polygon": g = max(g.geoms, key=lambda q: q.area)
        prism_vy(e, g, u0 - t, u0 + t); z1 = g.bounds[3]
    else:
        prism(e, ring, z0, z1 - z0)
    paint(e, "wall")
    pset(e, "Pset_WallCommon", {"IsExternal": bool(w.get("ext")), "Reference": w["id"]})
    qto(e, "Qto_WallBaseQuantities", {"Length": round(L, 2), "Width": w["t"], "Height": round(z1 - z0, 2)})
    W[w["id"]] = e; WD[w["id"]] = w

# Columns
for c in S.get("columns", []):
    e = api.run("root.create_entity", f, ifc_class="IfcColumn", name=f"{c['id']} {c['name']}")
    api.run("spatial.assign_container", f, relating_structure=ST[c["storey"]], products=[e])
    prism(e, rect_uv(c["u0"], c["u1"], c["v0"], c["v1"]), c["bottom"], c["top"] - c["bottom"])
    paint(e, "column")
    pset(e, "Voluma_Detection", {"Id": c["id"], "Confidence": c["conf"], "Method": "isolated vertical surfaces in plan"})

# Roof: profile in (v, y) extruded along u, split into one slab per segment
R = S.get("roof"); roof_slabs = []
if R:
    # pitched roof = profile_inner (a (v, y) polyline of the underside, extruded u0..u1); flat roofs only = flat_roofs
    roof = api.run("root.create_entity", f, ifc_class="IfcRoof", name=R.get("name", "Roof"),
                   predefined_type="GABLE_ROOF" if R.get("profile_inner") else "FLAT_ROOF")
    api.run("spatial.assign_container", f, relating_structure=ST[S["storeys"][-1]["id"]], products=[roof])
    pr = R.get("profile_inner") or []; t = R.get("thickness", 0.25)
    for i in range(len(pr) - 1):
        (va, ya), (vb, yb) = pr[i], pr[i + 1]
        quad = [(va, ya), (vb, yb), (vb, yb + t), (va, ya + t)]
        verts = [(R["u0"], -v, y) for v, y in quad] + [(R["u1"], -v, y) for v, y in quad]
        faces = [[0, 1, 2, 3], [7, 6, 5, 4], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]]
        e = api.run("root.create_entity", f, ifc_class="IfcSlab", name=f"Roof slope {i + 1}", predefined_type="ROOF")
        api.run("spatial.assign_container", f, relating_structure=ST[S["storeys"][-1]["id"]], products=[e])
        brep(e, verts, faces); paint(e, "roof"); roof_slabs.append((e, va, vb))
    for k, cut in enumerate(R.get("dormer_cuts", [])):
        for e, va, vb in roof_slabs:
            if max(cut["v0"], min(va, vb)) < min(cut["v1"], max(va, vb)):
                op = api.run("root.create_entity", f, ifc_class="IfcOpeningElement", name=f"Dormer opening {k + 1}")
                prism(op, rect_uv(cut["u0"], cut["u1"], cut["v0"], cut["v1"]), cut["y0"], cut["y1"] - cut["y0"] + 0.6)
                api.run("feature.add_feature", f, feature=op, element=e)
    for fr in R.get("flat_roofs", []):
        e = api.run("root.create_entity", f, ifc_class="IfcSlab", name=fr["name"], predefined_type="ROOF")
        api.run("spatial.assign_container", f, relating_structure=ST[S["storeys"][-1]["id"]], products=[e])
        y0, y1 = fr["y"], fr.get("y_end", fr["y"]); t2 = fr["t"]
        quad = [(fr["v0"], y0), (fr["v1"], y1), (fr["v1"], y1 + t2), (fr["v0"], y0 + t2)]
        verts = [(fr["u0"], -v, y) for v, y in quad] + [(fr["u1"], -v, y) for v, y in quad]
        brep(e, verts, [[0, 1, 2, 3], [7, 6, 5, 4], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]])
        paint(e, "skylight" if fr.get("glazed") else "roof")

# Openings
summary = []
def storey_for(z):
    best = S["storeys"][0]
    for s in S["storeys"]:
        if z >= s["elevation"] - 0.05: best = s
    return best
for o in S["openings"]:
    a, b = o.get("from"), o.get("to"); z0, z1 = o.get("bottom"), o.get("top")
    host = None
    if o.get("roof"):
        # vertical box through the roof slope at (u0..u1, v0..v1)
        cut = rect_uv(o["u0"], o["u1"], o["v0"], o["v1"]); fill = cut
        vm = (o["v0"] + o["v1"]) / 2; pr = R["profile_inner"]  # roof windows need a pitched roof profile; for a flat-roof skylight use a flat_roofs entry with "glazed": true
        for i in range(len(pr) - 1):
            if min(pr[i][0], pr[i + 1][0]) <= vm <= max(pr[i][0], pr[i + 1][0]):
                ya = np.interp(o["v0"], [pr[i][0], pr[i + 1][0]], [pr[i][1], pr[i + 1][1]])
                yb = np.interp(o["v1"], [pr[i][0], pr[i + 1][0]], [pr[i][1], pr[i + 1][1]])
                host = roof_slabs[i][0]
        z0, z1 = min(ya, yb) - 0.05, max(ya, yb) + R["thickness"] + 0.05
        width, height = round(o["u1"] - o["u0"], 2), round(o["v1"] - o["v0"], 2)
        fz0, fh = min(ya, yb) + 0.05, max(ya, yb) - min(ya, yb) + 0.1
        st = storey_for(min(ya, yb) - 0.3); external = True
    else:
        if "wall" in o:
            w = WD[o["wall"]]; host = W[o["wall"]]; external = bool(w.get("ext")); st = SD[w["storey"]]
            axis = w["axis"]; c = w["a"][1] if axis == "u" else w["a"][0]; t = w["t"] / 2 + 0.05
        else:
            ln = o["line"]; axis = "u" if ln["axis"] == "v" else "v"; c = ln["at"]; t = 0.1; external = False; st = SD[ln["storey"]]
        if axis == "u":
            cut = rect_uv(a, b, c - t, c + t); fill = rect_uv(a, b, c - 0.03, c + 0.03)
        else:
            cut = rect_uv(c - t, c + t, a, b); fill = rect_uv(c - 0.03, c + 0.03, a, b)
        width, height = round(b - a, 2), round(z1 - z0, 2); fz0, fh = z0, z1 - z0
    op = None
    if host is not None:
        op = api.run("root.create_entity", f, ifc_class="IfcOpeningElement", name=f"Opening {o['id']}")
        prism(op, cut, z0, z1 - z0); api.run("feature.add_feature", f, feature=op, element=host)
    sill = round((o.get("bottom", z0) - st["elevation"]), 2) if not o.get("roof") else None
    props = {"Id": o["id"], "Confidence": o["conf"], "Method": S.get("method", "")[:250], "Width": width, "Height": height,
             "Subtype": o.get("subtype", ""), "Evidence": o.get("evidence", "")}
    if sill is not None: props["SillHeightAboveFloor"] = sill
    if o["kind"] == "door":
        el = api.run("root.create_entity", f, ifc_class="IfcDoor", name=f"{o['id']} {o.get('subtype', 'door')}", predefined_type="DOOR")
        el.OverallWidth, el.OverallHeight = width, height
        sub = o.get("subtype", "")
        el.OperationType = "SLIDING_TO_LEFT" if "sliding" in sub else "SINGLE_SWING_LEFT"
        pset(el, "Pset_DoorCommon", {"Reference": o["id"], "IsExternal": external})
        qto(el, "Qto_DoorBaseQuantities", {"Width": width, "Height": height, "Area": round(width * height, 2)})
    else:
        el = api.run("root.create_entity", f, ifc_class="IfcWindow", name=f"{o['id']} {o.get('subtype', 'window')}",
                     predefined_type="SKYLIGHT" if o.get("roof") else "WINDOW")
        el.OverallWidth, el.OverallHeight = width, height; el.PartitioningType = "SINGLE_PANEL"
        pset(el, "Pset_WindowCommon", {"Reference": o["id"], "IsExternal": external})
        qto(el, "Qto_WindowBaseQuantities", {"Width": width, "Height": height, "Area": round(width * height, 2)})
    api.run("spatial.assign_container", f, relating_structure=ST[st["id"]], products=[el])
    if o.get("roof"):
        tt = R["thickness"]; quad = [(o["v0"], ya + 0.03), (o["v1"], yb + 0.03), (o["v1"], yb + tt - 0.03), (o["v0"], ya + tt - 0.03)]
        prism_vy(el, Polygon(quad), o["u0"], o["u1"])
    else:
        prism(el, fill, fz0, fh)
    paint(el, "door" if o["kind"] == "door" else "window")
    pset(el, "Voluma_Detection", props)
    if op is not None: api.run("feature.add_filling", f, opening=op, element=el)
    summary.append((o["id"], o["kind"], o.get("subtype", ""), width, height, sill, o["conf"], st["name"]))

f.write(OUT)
_s0 = S["slabs"][0]
json.dump({"origin_uyv": [_s0["poly"][0][0], _s0["top"] - _s0["thickness"], _s0["poly"][0][1]], "slabs_auto": bool(_s0.get("auto")),
           "rooms": rooms, "openings": summary,
           "counts": {c: len(f.by_type(c)) for c in ("IfcBuildingStorey", "IfcSpace", "IfcSlab", "IfcWall", "IfcColumn", "IfcOpeningElement", "IfcDoor", "IfcWindow", "IfcRoof")}},
          open(OUT + ".summary.json", "w"), indent=1)
print("wrote", OUT)
for r in rooms: print("ROOM", r)
for s in summary: print("OPEN", s)
