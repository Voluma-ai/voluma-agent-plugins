"""Render report images from an IFC built by build_ifc_from_spec.py.
Usage: xvfb-run -a python3 render_report_generic.py model.ifc spec.json outdir
Outputs: plan_<storey>.png (sections), dollhouse_<storey>_front/rear.png, dollhouse_whole.png, elevation_<wall>.png
"""
import sys, os, json, numpy as np
import ifcopenshell, ifcopenshell.geom as G, ifcopenshell.util.element as U
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MP, Patch
import trimesh, pyvista as pv
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union
IFC, SPEC, OUT = sys.argv[1:4]; os.makedirs(OUT, exist_ok=True)
S = json.load(open(SPEC)); f = ifcopenshell.open(IFC)
st_ = G.settings(); st_.set(st_.USE_WORLD_COORDS, True)
PAL = ["#cfe3c6", "#f6dcbc", "#e0cdeb", "#c6e8e2", "#c9d9f0", "#f3d1d1", "#e8e2c4", "#d6e6f3"]
COL = {"IfcWall": "#2b2b2b", "IfcColumn": "#2b2b2b", "IfcDoor": "#d64545", "IfcWindow": "#2f8fd8"}
items = []
for e in f.by_type("IfcProduct"):
    if not e.Representation or e.is_a("IfcOpeningElement"): continue
    try: sh = G.create_shape(st_, e)
    except Exception as ex: print("skip", e.Name, ex); continue
    v = np.array(sh.geometry.verts).reshape(-1, 3); fa = np.array(sh.geometry.faces).reshape(-1, 3)
    cont = U.get_container(e) or U.get_aggregate(e)
    items.append((e, trimesh.Trimesh(v, fa, process=False), cont.Name if cont else ""))
# side labels: frame.sides = [label for v- side, label for v+ side]; defaults suit a house with a street front
HAS_EXT = any(w.get("ext") for w in S["walls"])
SIDES = S.get("frame", {}).get("sides") or (["street side", "garden side"] if HAS_EXT else ["front side (v-)", "back side (v+)"])
storeys = S["storeys"]; snames = {s["name"]: s for s in storeys}
import importlib.util as _iu
# same colour table as the IFC builder, so the report matches Voluma
FINISH_COLOURS = [("tile", "#cfd4d6"), ("mahogany", "#8e3b2c"), ("oak", "#c9a978"), ("laminate", "#d2b48c"), ("timber", "#9a8f80"),
                  ("chipboard", "#b8a07a"), ("concrete", "#a9a9a9"), ("vinyl", "#a7b8a0"), ("carpet", "#8a8fa8"), ("plank", "#b08a5a")]
def finish_colour(name):
    n = (name or "").lower()
    for k, c in FINISH_COLOURS:
        if k in n: return c
    return "#e2ddd3"
spcol, spfin = {}, {}
for sp in f.by_type("IfcSpace"):
    fin = U.get_psets(sp).get("Pset_SpaceCoveringRequirements", {}).get("FloorCovering", "TBC")
    spcol[sp.Name] = finish_colour(fin); spfin[sp.Name] = fin
def section(m, z):
    sec = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if sec is None: return None
    polys = [Polygon(p[:, :2]).buffer(0) for p in sec.discrete if len(p) >= 3]
    return unary_union(polys) if polys else None
def draw(ax, g, **kw):
    for q in (g.geoms if isinstance(g, MultiPolygon) else [g]):
        if not q.is_empty: ax.add_patch(MP(np.array(q.exterior.coords), closed=True, **kw))
allx = np.concatenate([m.vertices[:, 0] for e, m, _ in items if e.is_a("IfcWall")])
ally = np.concatenate([m.vertices[:, 1] for e, m, _ in items if e.is_a("IfcWall")])
X0, X1, Y0, Y1 = allx.min() - 0.6, allx.max() + 0.6, ally.min() - 0.6, ally.max() + 1.0
for s in storeys:
    zc = s["elevation"] + min(1.0, (s["ceiling"] - s["elevation"]) * 0.45)
    fig, ax = plt.subplots(figsize=(8, 8 * (Y1 - Y0) / (X1 - X0) + 0.6), dpi=170)
    for e, m, cn in items:
        if e.is_a("IfcSpace") and cn == s["name"]:
            sec = section(m, zc)
            if sec is None or sec.is_empty: continue
            draw(ax, sec, fc=spcol[e.Name], ec="#9a9a9a", lw=0.5, zorder=1)
            q = U.get_psets(e); a = q["Qto_SpaceBaseQuantities"]["NetFloorArea"]; ha = q.get("Voluma_Detection", {}).get("AreaWithHeadroomOver1_5m")
            c = sec.representative_point(); lab = f"{e.Name}\n{a:.2f} m² · {spfin.get(e.Name, '')}" + (f"\n({ha:.2f} m² ≥1.5 m)" if ha and ha < a - 0.3 else "")
            ax.text(c.x, c.y, lab, ha="center", va="center", fontsize=6.5, zorder=5)
    for e, m, cn in items:
        t = e.is_a()
        if t not in COL: continue
        b = m.bounds
        if not (b[0][2] < zc < b[1][2]):
            if t == "IfcWindow" and cn == s["name"]:   # windows above the cut on this storey: dashed outline
                g = unary_union([Polygon(m.vertices[fc][:, :2]).buffer(0) for fc in m.faces]).convex_hull
                draw(ax, g, fc="none", ec=COL[t], lw=0.8, ls="--", zorder=3)
                c = g.centroid; ax.text(c.x, c.y + 0.28, e.Name.split()[0], fontsize=6, color=COL[t], ha="center", zorder=6)
            continue
        sec = section(m, zc)
        if sec is None or sec.is_empty: continue
        draw(ax, sec, fc=COL[t], ec=COL[t], lw=0.4, zorder=3)
        if t in ("IfcDoor", "IfcWindow"):
            c = sec.centroid; ax.text(c.x, c.y + 0.25, e.Name.split()[0], fontsize=6, color=COL[t], ha="center", zorder=6)
    ax.set_aspect("equal"); ax.set_xlim(X0, X1); ax.set_ylim(Y0, Y1)
    ax.text((X0 + X1) / 2, Y1 - 0.35, SIDES[0].upper(), ha="center", fontsize=7, color="#666")
    ax.set_xlabel("x (m, IFC)"); ax.set_ylabel("y (m, IFC)"); ax.tick_params(labelsize=7)
    ax.set_title(f"{s['name']} · section {zc - s['elevation']:.2f} m above floor ({s['elevation']:+.2f} m)", fontsize=10, loc="left")
    ax.grid(color="#eee", lw=0.5); ax.set_axisbelow(True)
    fig.tight_layout(); fig.savefig(f"{OUT}/plan_{s['id']}.png"); plt.close(fig)

# Front elevation from the spec (openings on walls flagged ext and facing front: v minimum)
_uw = [w for w in S["walls"] if w.get("ext") and abs(w["a"][1] - w["b"][1]) < 1e-6]
front_walls = [w for w in _uw if w["a"][1] < min(x["a"][1] for x in _uw) + 0.4] if _uw else []
if front_walls:
    fig, ax = plt.subplots(figsize=(8, 8), dpi=170)
    for w in front_walls:
        s = next(x for x in storeys if x["id"] == w["storey"]); z0 = w.get("bottom", s["elevation"]); z1 = w.get("top", s["ceiling"])
        ax.add_patch(plt.Rectangle((min(w["a"][0], w["b"][0]), z0), abs(w["b"][0] - w["a"][0]), z1 - z0, fc="#efefef", ec="#777", lw=0.8))
    ids = {w["id"] for w in front_walls}
    for o in S["openings"]:
        if o.get("wall") not in ids: continue
        c = "#d64545" if o["kind"] == "door" else "#2f8fd8"; hatch = {"low": "///", "medium": "..", "high": None}[o["conf"]]
        ax.add_patch(plt.Rectangle((o["from"], o["bottom"]), o["to"] - o["from"], o["top"] - o["bottom"], fc="white", ec=c, lw=1.3, hatch=hatch))
        ax.text((o["from"] + o["to"]) / 2, o["top"] + 0.08, f"{o['id']}\n{o['to'] - o['from']:.2f}×{o['top'] - o['bottom']:.2f}", ha="center", va="bottom", fontsize=6, color=c)
    for s in storeys:
        ax.axhline(s["elevation"], color="#aaa", ls="--", lw=0.6); ax.text(ax.get_xlim()[0] if False else min(w["a"][0] for w in front_walls) - 0.1, s["elevation"] + 0.05, f"{s['name']} {s['elevation']:+.2f}", fontsize=6, color="#777", ha="right")
    us = [min(w["a"][0], w["b"][0]) for w in front_walls] + [max(w["a"][0], w["b"][0]) for w in front_walls]
    ax.set_xlim(min(us) - 1.8, max(us) + 0.4); ax.set_ylim(storeys[0]["elevation"] - 0.4, storeys[-1]["ceiling"] + 0.5); ax.set_aspect("equal")
    ax.set_xlabel("position along facade (m)"); ax.set_ylabel("height (m, scene)"); ax.tick_params(labelsize=7)
    ax.set_title("Front facade, seen from inside · width × height in m", fontsize=10, loc="left")
    ax.legend(handles=[Patch(fc="white", ec="#d64545", label="door"), Patch(fc="white", ec="#2f8fd8", label="window"),
                       Patch(fc="white", ec="#555", hatch="..", label="medium conf."), Patch(fc="white", ec="#555", hatch="///", label="low conf.")],
              loc="upper right", fontsize=6, frameon=False)
    fig.tight_layout(); fig.savefig(f"{OUT}/elevation_front.png"); plt.close(fig)

# Dollhouse renders
def style(e):
    t = e.is_a()
    if t == "IfcSpace": return None
    if t == "IfcSlab" and "glazed" in (e.Name or "").lower(): return dict(color="#3a8ee6", opacity=0.45)
    if t == "IfcSlab" and e.PredefinedType == "ROOF": return dict(color="#b8826a")
    if t == "IfcSlab": return dict(color="#d9d6cf")
    if t == "IfcCovering":
        mats = [m.Name for m in (U.get_materials(e) or [])]
        return dict(color=finish_colour(mats[0] if mats else ""))
    if t == "IfcDoor": return dict(color="#8c3b22")
    if t == "IfcWindow": return dict(color="#3a8ee6", opacity=0.85)
    if t == "IfcColumn": return dict(color="#555555")
    return dict(color="#ecebe6", ambient=0.35, diffuse=0.7)
cx, cy = (allx.min() + allx.max()) / 2, (ally.min() + ally.max()) / 2
span = max(np.ptp(allx), np.ptp(ally))
def render(fname, cut, title, cam_dir, label_storey=None, floor_tint=True):
    p = pv.Plotter(off_screen=True, window_size=(1800, 1300)); p.set_background("white")
    lp, labels = [], []
    for e, m, cn in items:
        if e.is_a("IfcSpace"):
            if label_storey and cn == label_storey:
                b = m.bounds; sec = section(m, b[0][2] + 0.5)
                if sec is not None and not sec.is_empty:
                    c = sec.representative_point(); lp.append((c.x, c.y, b[0][2] + 0.05)); labels.append(e.Name)
                    if False:
                        for q in (sec.geoms if isinstance(sec, MultiPolygon) else [sec]):
                            xy = np.array(q.exterior.coords)[:-1]
                            if len(xy) < 3: continue
                            poly = pv.PolyData(np.c_[xy, np.full(len(xy), b[0][2] + 0.01)], faces=np.r_[len(xy), np.arange(len(xy))]).triangulate()
                            p.add_mesh(poly, color=spcol[e.Name])
            continue
        kw = style(e)
        if kw is None: continue
        mm = pv.wrap(m)
        if cut is not None:
            if m.bounds[0][2] >= cut: continue
            if m.bounds[1][2] > cut:
                try: mm = mm.clip_closed_surface(normal=(0, 0, -1), origin=(0, 0, cut))
                except Exception: mm = mm.clip(normal=(0, 0, 1), origin=(0, 0, cut))
        if mm.n_points == 0: continue
        mm = mm.extract_surface().triangulate()
        try: mm = mm.compute_normals(auto_orient_normals=True, split_vertices=True)
        except Exception: pass
        p.add_mesh(mm, **kw)
    if labels:
        p.add_point_labels(np.array(lp), labels, font_size=20, point_size=1, shape_opacity=0.75, shape_color="white",
                           text_color="#222222", always_visible=True, show_points=False, margin=4)
    p.add_text(title, position="upper_left", font_size=13, color="#222222")
    d = np.array(cam_dir, float); d /= np.linalg.norm(d)
    zf = (cut - 1.5) if cut is not None else (storeys[0]["elevation"] + storeys[-1]["ceiling"]) / 2
    focal = (cx, cy, zf)
    H = storeys[-1]["ceiling"] - storeys[0]["elevation"] + (1.5 if S.get("roof") else 0.3)
    dist = span * 1.9 if cut is not None else max(span, H * 1.3) * 2.3
    p.camera_position = [tuple(np.array(focal) + d * dist), focal, (0, 0, 1)]
    p.enable_anti_aliasing("ssaa"); p.screenshot(fname); p.close()
FRONT = (-0.55, 0.9, 0.95); REAR = (0.6, -0.9, 0.95)   # IFC +Y is the street side
for s in storeys:
    cut = s["elevation"] + 1.6
    render(f"{OUT}/dollhouse_{s['id']}_front.png", cut, f"{s['name']} · cut 1.60 m above floor ({s['elevation']:+.2f} m) · " + SIDES[0], FRONT, s["name"])
    render(f"{OUT}/dollhouse_{s['id']}_rear.png", cut, f"{s['name']} · cut 1.60 m above floor · " + SIDES[1], REAR, s["name"])
render(f"{OUT}/dollhouse_whole_front.png", None, "Whole building · " + SIDES[0], FRONT)
render(f"{OUT}/dollhouse_whole_rear.png", None, "Whole building · " + SIDES[1], REAR)
print("ok")
