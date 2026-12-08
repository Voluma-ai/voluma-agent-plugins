"""Builds the Voluma scene patch (the presentation) from spec.json.
Markers: Walk (first person) spawn, '3D floorplan' (orbit, IFC model + opening rulers + dimmer + light),
one label marker per storey (orbit, clip box keeping the storey, room area rulers). Ids negative (new).
--splat-transform: the scene's scene.properties.splat.transform (get_scene). The mesh is measured in the splat's own
coordinates, so every position, rotation and scale is moved into scene coordinates with it (rotation about y and
uniform scale only). Upload <out> with request_upload and apply it with patch_scene(patch_url=...). When the patch is
larger than --max-bytes it is also written as parts (<out>_part1.json, ...) for a patch_scene without patch_url:
send them in order; parents come first."""
import json, math, sys
import argparse
ap = argparse.ArgumentParser()
ap.add_argument("ifc_url"); ap.add_argument("--summary", required=True, help="<model>.ifc.summary.json written by build_ifc_from_spec.py (IFC origin point)"); ap.add_argument("--spec", default="spec.json"); ap.add_argument("--out", default="scene_patch.json")
ap.add_argument("--thumb-prefix", default=None, help="e.g. https://assets.voluma.ai/<client>/<project>/<slug>-thumb- (files <prefix>walk.jpg, 3d.jpg, <storey id lower>.jpg)")
ap.add_argument("--first-id", type=int, default=-7000001, help="first (negative) marker id; pick one not used in the scene")
ap.add_argument("--splat-transform", default=None, help='JSON of scene.properties.splat.transform, e.g. {"position":{"x":1,"y":0,"z":2},"rotation":{"x":0,"y":1.27,"z":0},"scale":{"x":1,"y":1,"z":1}}')
ap.add_argument("--max-bytes", type=int, default=15000, help="also split the patch into parts of about this size, for a patch_scene without patch_url")
A = ap.parse_args()
S = json.load(open(A.spec)); IFC_URL = A.ifc_url; THUMB = A.thumb_prefix
def thumb(key): return {"thumbnail": {"url": THUMB + key + ".jpg"}} if THUMB else {}
a = math.radians(S["frame"]["angle_deg"]); C, Sn = math.cos(a), math.sin(a)
def xz(u, v): return (u * C - v * Sn, u * Sn + v * C)
# Splat transform: scene = position + Ry(rotation.y) * (scale * splat-local). Other rotations or a non-uniform scale
# cannot be expressed with the yaw-only marker rotations below, so they stop the script.
T = json.loads(A.splat_transform) if A.splat_transform else {}
TP = {k: float((T.get("position") or {}).get(k, 0)) for k in "xyz"}; TR = {k: float((T.get("rotation") or {}).get(k, 0)) for k in "xyz"}
TSv = [float((T.get("scale") or {}).get(k, 1)) for k in "xyz"]
if abs(TR["x"]) > 1e-6 or abs(TR["z"]) > 1e-6 or max(TSv) - min(TSv) > 1e-6:
    sys.exit("The splat is tilted (rotation about x or z) or scaled unevenly; this script only supports a rotation about y and a uniform scale. Ask the user to reset the splat transform.")
TS, TY = TSv[0], TR["y"]; TC, TSn = math.cos(TY), math.sin(TY)
def W(x, y, z):
    """splat-local -> scene coordinates (three.js rotation about +y)."""
    x, y, z = x * TS, y * TS, z * TS
    # 3 decimals (1 mm): finer than the measurement, and every digit is patch size.
    return {"x": round(TP["x"] + x * TC + z * TSn, 3), "y": round(TP["y"] + y, 3), "z": round(TP["z"] - x * TSn + z * TC, 3)}
def P(u, y, v): x, z = xz(u, v); return W(x, y, z)
def SC(sx, sy, sz): return {"x": round(sx * TS, 3), "y": round(sy * TS, 3), "z": round(sz * TS, 3)}
ROT = {"x": 0, "y": round(-a + TY, 5), "z": 0}
nid = [A.first_id]
def new_id():
    nid[0] -= 1; return nid[0] + 1
trig_self = [{"on": "click", "sources": {"scene": True}, "responses": [{"type": "action", "action": {"type": "marker"}}]}]
def trig_to(mid): return [{"on": "click", "sources": {"scene": True}, "responses": [{"type": "action", "action": {"type": "marker", "markerId": mid}}]}]
us = [w["a"][0] for w in S["walls"]] + [w["b"][0] for w in S["walls"]]
vs = [w["a"][1] for w in S["walls"]] + [w["b"][1] for w in S["walls"]]
u0, u1, v0, v1 = min(us), max(us), min(vs), max(vs); uc, vc = (u0 + u1) / 2, (v0 + v1) / 2
ybot, ytop = S["storeys"][0]["elevation"], S["storeys"][-1]["ceiling"]
def orbit_vp(target_y, dist=1.0):
    # camera above the street side, looking at the building centre
    return {"mode": "orbit", "target": P(uc, target_y, vc), "position": P(uc - 7 * dist, target_y + 13 * dist, vc - 13 * dist),
            "travel": {"ease": "ease.in.out", "duration": 2}}
def ruler(title, pts, color, parent, trig_parent=None):
    cx = sum(p["x"] for p in pts) / len(pts); cy = sum(p["y"] for p in pts) / len(pts); cz = sum(p["z"] for p in pts) / len(pts)
    return {"id": new_id(), "title": title, "parentId": parent,
            "shape": {"geometry": "ruler", "color": color, "measure": {"points": pts},
                      "transform": {"position": {"x": round(cx, 3), "y": round(cy, 3), "z": round(cz, 3)}}},
            "properties": {"label": {"offset": {"y": 0.09}}, "visibility": {"inMenu": False}, "triggers": trig_to(trig_parent or parent)}}
M = []
# Walk spawn: middle of the largest ground-floor room
gf = S["storeys"][0]; big = max([s for s in S["spaces"] if s["storey"] == gf["id"]], key=lambda s: abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(s["poly"], s["poly"][1:] + s["poly"][:1]))))
from shapely.geometry import Polygon
rp = Polygon(big["poly"]).representative_point(); spawn = P(rp.x, gf["elevation"] + 2.0, rp.y)
walk = new_id()
WALK_ROT = {"x": 0, "y": round(-a + math.pi + TY, 4), "z": 0}
M.append({"id": walk, "title": "Walk (first person)", "shape": {"geometry": "none", "transform": {"position": spawn, "rotation": WALK_ROT, "scale": {"x": 1, "y": 1, "z": 1}}},
          "properties": {"label": {"show": True, "offset": {"y": 0.09}, **thumb("walk")}, "triggers": trig_self,
                         "viewpoint": {"mode": "firstPerson", "position": spawn, "rotation": WALK_ROT, "travel": {"ease": "ease.in.out", "duration": 2}}}})
# 3D floorplan
# Voluma moves the IFC's first geometry point (first slab ring point, at the slab underside) to the marker origin,
# so the marker sits at that point in scene coordinates.
_o = json.load(open(A.summary))["origin_uyv"]; IFC_POS = P(_o[0], _o[1], _o[2])
fp = new_id()
M.append({"id": fp, "title": "3D floorplan", "shape": {"geometry": "none", "transform": {"position": P(uc, ytop + 2.5, vc), "rotation": {"x": 0, "y": 0, "z": 0}, "scale": {"x": 1, "y": 1, "z": 1}}},
          "properties": {"label": {"show": True, "offset": {"y": 0.09}, **thumb("3d")}, "triggers": trig_self, "viewpoint": orbit_vp((ybot + ytop) / 2, 1.15)}})
model = new_id()
M.append({"id": model, "title": "Floorplan model (IFC)", "parentId": fp,
          "shape": {"geometry": "gltf", "model": {"url": IFC_URL, "bimInspection": True, "bimInspectionOnClick": True}, "collisions": "none",
                    "transform": {"position": IFC_POS, "rotation": ROT, "scale": SC(1, 1, 1)}},
          "properties": {"label": {"show": False}, "visibility": {"inMenu": False}, "triggers": trig_self}})
# scan dimmer: a tiny keep-inside clip box far above the building hides the scan while the model is shown
M.append({"id": new_id(), "title": "Scan dimmer", "parentId": fp,
          "shape": {"geometry": "box", "color": "#ffd65a", "shader": {"type": "clip", "color": "#ffd65a", "scope": "all", "enabled": True, "insideOut": True, "brightness": 0.66, "falloffStart": 0.1},
                    "transform": {"position": P(uc, ytop + 12, vc), "rotation": ROT, "scale": SC(0.5, 0.5, 0.5)}},
          "properties": {"label": {"show": False}, "visibility": {"inMenu": False}, "viewpoint": {"inFlythrough": False}, "triggers": trig_self}})
M.append({"id": new_id(), "title": "Light", "parentId": fp,
          "shape": {"geometry": "light", "color": "#e3d9c0", "light": {"splats": {"enabled": False}, "intensity": 5},
                    "transform": {"position": P(uc + 10, ytop + 10, vc - 12), "rotation": {"x": 2.3562, "y": 0, "z": 0}, "scale": {"x": 1, "y": 1, "z": 1}}},
          "properties": {"label": {"show": False}, "visibility": {"inMenu": False}, "viewpoint": {"inFlythrough": False}, "triggers": trig_self}})
# Opening rulers for doors and windows in the outer walls and the roof (width; height for doors and the first window
# per wall). Interior doors stay in the IFC and the report: dozens of rulers would clutter the 3D floorplan.
WD = {w["id"]: w for w in S["walls"]}; seen = set()
for o in S["openings"]:
    if not o.get("roof") and not ("wall" in o and WD[o["wall"]].get("ext")): continue
    col = "#ff6b6b" if o["kind"] == "door" else "#48dbfb"
    conf = "" if o["conf"] == "high" else f" ({o['conf']} conf.)"
    if o.get("roof"):
        pr = (S.get("roof") or {}).get("profile_inner") or [[o["v0"], ytop], [o["v1"], ytop]]; import numpy as np
        y0 = float(np.interp(o["v0"], [q[0] for q in pr], [q[1] for q in pr])) - 0.05
        M.append(ruler(f"{o['id']} {o['subtype']}{conf} · width", [P(o["u0"], y0, o["v0"]), P(o["u1"], y0, o["v0"])], col, fp)); continue
    if "wall" in o:
        w = WD[o["wall"]]; axis = "u" if abs(w["a"][1] - w["b"][1]) < 1e-6 else "v"; c = w["a"][1] if axis == "u" else w["a"][0]
        st = next(s for s in S["storeys"] if s["id"] == w["storey"])
    else:
        axis = "u" if o["line"]["axis"] == "v" else "v"; c = o["line"]["at"]; st = next(s for s in S["storeys"] if s["id"] == o["line"]["storey"])
    off = -(w["t"] / 2 + 0.06) * (1 if c > (vc if axis == "u" else uc) else -1) if "wall" in o else 0.0
    cc = c + off
    def pt(t, y): return P(t, y, cc) if axis == "u" else P(cc, y, t)
    yb = o["bottom"] + (0.08 if o["kind"] == "door" else 0.0)
    M.append(ruler(f"{o['id']} {o['subtype']}{conf} · width", [pt(o["from"], yb), pt(o["to"], yb)], col, fp))
    key = (o.get("wall"), o["kind"])
    if o["kind"] == "door" or key not in seen:
        M.append(ruler(f"{o['id']} · height", [pt(o["from"] + 0.08, o["bottom"]), pt(o["from"] + 0.08, o["top"])], col, fp))
    seen.add(key)
# Storey markers with keep-inside clip boxes and room rulers
PAL = ["#7bc96f", "#f5a623", "#bd10e0", "#50e3c2", "#4a90d9", "#ff6b9d", "#ffd65a", "#9b59b6"]
for i, s in enumerate(S["storeys"]):
    sid = new_id()
    M.append({"id": sid, "title": s["name"], "shape": {"geometry": "none", "transform": {"position": P(uc - 2.5 + i * 2.5, ytop + 1.0 + i * 0.6, vc), "rotation": {"x": 0, "y": 0, "z": 0}, "scale": {"x": 1, "y": 1, "z": 1}}},
              "properties": {"label": {"show": True, "offset": {"y": 0.09}, **thumb(s["id"].lower())}, "triggers": trig_self, "viewpoint": orbit_vp(s["elevation"], 0.95)}})
    # cut 1.65 m above the floor so the rooms can be looked into from above (dollhouse view)
    h = 1.75
    M.append({"id": new_id(), "title": f"{s['name']} clip", "parentId": sid,
              "shape": {"geometry": "box", "color": "#ffd65a", "shader": {"type": "clip", "color": "#ffd65a", "scope": "all", "enabled": True, "insideOut": True, "brightness": 0.66, "falloffStart": 0.1},
                        "transform": {"position": P(uc, s["elevation"] - 0.1 + h / 2, vc), "rotation": ROT, "scale": SC(u1 - u0 + 0.6, h, v1 - v0 + 0.6)}},
              "properties": {"label": {"show": False}, "visibility": {"inMenu": False}, "triggers": trig_self}})
    for j, sp in enumerate([x for x in S["spaces"] if x["storey"] == s["id"] and "stair" not in x["name"].lower()]):
        cov = sp.get("covering", "TBC"); name = sp["name"] + f" · floor: {cov}" + ("" if sp.get("covering_conf", "high") == "high" else f" ({sp.get('covering_conf')} conf.)")
        M.append(ruler(name, [P(p[0], s["elevation"] + 0.03, p[1]) for p in sp["poly"]], PAL[j % len(PAL)], sid))
patch = {"format": "voluma.scene-patch", "version": 1,
         "scene": {"properties": {"camera": {"firstPerson": {"mode": "toggledOn", "floorY": P(uc, S["storeys"][0]["elevation"], vc)["y"]}},
                                  "appearance": {"carousel": {"show": True, "showTitles": True}},
                                  "interaction": {"selection": {"mode": "hideOtherChildren"}, "visitors": {"measure": True}}}},
         "markers": M}
# A new marker without transform.rotation or transform.scale gets 0 and 1 (Studio's scene document fills them), so
# leave the defaults out: with dozens of rulers they are a large part of the patch.
for m in M:
    t = m["shape"]["transform"]
    if all(t.get("rotation", {}).get(k, 0) == 0 for k in "xyz"): t.pop("rotation", None)
    if all(t.get("scale", {}).get(k, 1) == 1 for k in "xyz"): t.pop("scale", None)
json.dump(patch, open(A.out, "w", encoding="utf-8"), separators=(",", ":"), ensure_ascii=False)
print(len(M), "markers; walk", walk, "fp", fp, "model", model)
# Fallback when patch_scene has no patch_url: each call carries the whole patch as tool input, so keep each call
# small. Parents before their children.
def size(x): return len(json.dumps(x, separators=(",", ":"), ensure_ascii=False))
if size(patch) > A.max_bytes:
    order = [m for m in M if "parentId" not in m] + [m for m in M if "parentId" in m]; parts, cur, n = [], [], 0
    for m in order:
        if cur and n + size(m) > A.max_bytes: parts.append(cur); cur, n = [], 0
        cur.append(m); n += size(m)
    parts.append(cur); base = A.out[:-5] if A.out.endswith(".json") else A.out
    for i, part in enumerate(parts, 1):
        q = {"format": patch["format"], "version": patch["version"], "markers": part}
        if i == 1: q["scene"] = patch["scene"]
        open(f"{base}_part{i}.json", "w", encoding="utf-8").write(json.dumps(q, separators=(",", ":"), ensure_ascii=False))
    print(f"also written as {len(parts)} parts: {base}_part1.json ... {base}_part{len(parts)}.json; send them in order")
