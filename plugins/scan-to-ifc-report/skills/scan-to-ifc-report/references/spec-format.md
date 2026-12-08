# spec.json format

`spec.json` is the one description of the building that every script reads: the IFC builder, the renders, the thumbnails and the scene patch.

## Rules
- Plan coordinates are `[u, v]` in metres; heights are scene y.
- `frame.angle_deg` rotates scene (x, z) about +y into the plan frame, so walls align with u and v. IFC X = u, IFC Y = -v, IFC Z = scene y.
- **Storeys** are listed bottom to top, each with `id`, `name`, `elevation` (floor) and `ceiling`.
- **Walls** have `id`, a centreline `a`-`b`, thickness `t` and `ext` (facade or party wall). A wall runs along u or along v.
- **Openings** sit in one of three places:
  - in a wall: `wall` = wall id, `from`/`to` along the wall in its own coordinate, `bottom`/`top`;
  - on a free `line`: `axis`, `at` and `storey`, for a gap with no wall around it;
  - in the `roof`: `"roof": true` with `u0`, `u1`, `v0`, `v1` (needs a pitched roof profile).
- Every opening has `kind` (door or window), `conf` (high, medium or low) and an `evidence` text.
- **Spaces** have `name`, `storey`, `poly`, `conf`, `covering` and `covering_conf`. Stair spaces have "Stair" in the name; they get no room ruler.
- **Slabs** may be left out for an interior-only scan. The first slab's first point becomes the IFC origin.
- **Roof**: `profile_inner` is the underside as a (v, y) polyline, extruded from `u0` to `u1`. See "Works for any building type" in SKILL.md for flat roofs, dormers and skylights.
- `frame.sides` optionally names the v- and v+ sides, for example `["corridor side", "window side"]`.

## Example
A complete, made-up two-storey detached house with a pitched roof, a roof window and a stair opening in the first floor slab. It builds as it stands.

```json
{
 "project": "Example house",
 "scene": "Voluma scene 1234 (Example house), XGRIDS LCC2 example.lcc2",
 "frame": {"description": "Plan frame (u, v) = scene (x, z); u across the house (west to east), v from the front facade (street, v<0) to the garden (v>0). Heights are scene y.", "angle_deg": 0, "ifc_axes": "IFC X = u, IFC Y = -v, IFC Z = scene y"},
 "method": "LCC2 collision mesh (24 PLY tiles, 1.2 M triangles), surface sampled at 2 cm; wall faces from normal-filtered 1D density peaks, levels from horizontal-face height histograms, openings from depth maps of each facade plane, roof from sloped downward faces.",
 "storeys": [
  {"id": "GF", "name": "Ground floor", "elevation": 0.0, "ceiling": 2.6},
  {"id": "F1", "name": "First floor", "elevation": 2.85, "ceiling": 5.3}
 ],
 "slabs": [
  {"name": "Ground floor slab", "storey": "GF", "top": 0.0, "thickness": 0.2, "poly": [[-4.1, -5.1], [4.1, -5.1], [4.1, 5.1], [-4.1, 5.1]]},
  {"name": "First floor slab", "storey": "F1", "top": 2.85, "thickness": 0.25, "poly": [[-4.1, -5.1], [4.1, -5.1], [4.1, 5.1], [-4.1, 5.1]], "holes": [[[2.6, 1.0], [3.9, 1.0], [3.9, 4.0], [2.6, 4.0]]]}
 ],
 "spaces": [
  {"name": "Living room", "storey": "GF", "conf": "high", "poly": [[-3.9, -4.9], [3.9, -4.9], [3.9, -0.1], [-3.9, -0.1]], "covering": "oak parquet", "covering_conf": "high"},
  {"name": "Kitchen", "storey": "GF", "conf": "high", "poly": [[-3.9, 0.1], [-0.1, 0.1], [-0.1, 4.9], [-3.9, 4.9]], "covering": "ceramic tiles", "covering_conf": "high"},
  {"name": "Hall and stair", "storey": "GF", "conf": "medium", "poly": [[0.1, 0.1], [3.9, 0.1], [3.9, 4.9], [0.1, 4.9]], "covering": "concrete", "covering_conf": "low"},
  {"name": "Bedroom 1", "storey": "F1", "conf": "high", "poly": [[-3.9, -4.9], [-0.1, -4.9], [-0.1, -0.1], [-3.9, -0.1]], "covering": "carpet", "covering_conf": "medium"},
  {"name": "Bedroom 2", "storey": "F1", "conf": "medium", "poly": [[0.1, -4.9], [3.9, -4.9], [3.9, -0.1], [0.1, -0.1]], "covering": "laminate", "covering_conf": "low"},
  {"name": "Bathroom", "storey": "F1", "conf": "high", "poly": [[-3.9, 0.1], [-0.1, 0.1], [-0.1, 4.9], [-3.9, 4.9]], "covering": "ceramic tiles", "covering_conf": "high"},
  {"name": "Stair landing", "storey": "F1", "conf": "medium", "poly": [[0.1, 0.1], [3.9, 0.1], [3.9, 4.9], [0.1, 4.9]]}
 ],
 "walls": [
  {"id": "GF-F", "name": "Front facade (GF)", "storey": "GF", "a": [-4.0, -5.0], "b": [4.0, -5.0], "t": 0.2, "ext": true},
  {"id": "GF-R", "name": "Rear facade (GF)", "storey": "GF", "a": [-4.0, 5.0], "b": [4.0, 5.0], "t": 0.2, "ext": true},
  {"id": "GF-W", "name": "West gable (GF)", "storey": "GF", "a": [-4.0, -5.0], "b": [-4.0, 5.0], "t": 0.2, "ext": true},
  {"id": "GF-E", "name": "East gable (GF)", "storey": "GF", "a": [4.0, -5.0], "b": [4.0, 5.0], "t": 0.2, "ext": true},
  {"id": "GF-I1", "name": "Living room rear wall", "storey": "GF", "a": [-4.0, 0.0], "b": [4.0, 0.0], "t": 0.12},
  {"id": "GF-I2", "name": "Kitchen / hall wall", "storey": "GF", "a": [0.0, 0.0], "b": [0.0, 5.0], "t": 0.1},
  {"id": "F1-F", "name": "Front knee wall (F1)", "storey": "F1", "a": [-4.0, -5.0], "b": [4.0, -5.0], "t": 0.2, "ext": true, "top": 3.65},
  {"id": "F1-R", "name": "Rear knee wall (F1)", "storey": "F1", "a": [-4.0, 5.0], "b": [4.0, 5.0], "t": 0.2, "ext": true, "top": 3.65},
  {"id": "F1-W", "name": "West gable (F1)", "storey": "F1", "a": [-4.0, -5.0], "b": [-4.0, 5.0], "t": 0.2, "ext": true},
  {"id": "F1-E", "name": "East gable (F1)", "storey": "F1", "a": [4.0, -5.0], "b": [4.0, 5.0], "t": 0.2, "ext": true},
  {"id": "F1-I1", "name": "Bedrooms rear wall", "storey": "F1", "a": [-4.0, 0.0], "b": [4.0, 0.0], "t": 0.1},
  {"id": "F1-I2", "name": "Middle wall (F1)", "storey": "F1", "a": [0.0, -5.0], "b": [0.0, 5.0], "t": 0.1}
 ],
 "openings": [
  {"id": "D01", "kind": "door", "subtype": "front entrance door", "wall": "GF-F", "from": 1.0, "to": 2.0, "bottom": 0.0, "top": 2.1, "conf": "high", "evidence": "recess 1.00 x 2.10 m in the front facade, frame visible"},
  {"id": "W01", "kind": "window", "subtype": "living room front window", "wall": "GF-F", "from": -3.0, "to": -1.0, "bottom": 0.9, "top": 2.2, "conf": "high", "evidence": "glass recess 2.00 x 1.30 m"},
  {"id": "W02", "kind": "window", "subtype": "kitchen rear window", "wall": "GF-R", "from": -3.0, "to": -1.5, "bottom": 1.0, "top": 2.1, "conf": "medium", "evidence": "glass recess, partly hidden by a blind"},
  {"id": "D02", "kind": "door", "subtype": "rear garden door", "wall": "GF-R", "from": 1.5, "to": 2.4, "bottom": 0.0, "top": 2.1, "conf": "medium", "evidence": "gap in the rear facade, glazed leaf"},
  {"id": "D03", "kind": "door", "subtype": "living room door", "wall": "GF-I1", "from": 0.5, "to": 1.4, "bottom": 0.0, "top": 2.05, "conf": "low", "evidence": "gap in the wall; door leaf not visible"},
  {"id": "D04", "kind": "door", "subtype": "kitchen door", "wall": "GF-I2", "from": 2.0, "to": 2.9, "bottom": 0.0, "top": 2.05, "conf": "medium", "evidence": "gap 0.90 m with frame"},
  {"id": "W03", "kind": "window", "subtype": "roof window, front slope (bedroom 1)", "roof": true, "u0": -3.0, "u1": -2.2, "v0": -3.6, "v1": -2.8, "conf": "medium", "evidence": "hole in the front roof slope"},
  {"id": "W04", "kind": "window", "subtype": "east gable window (bedroom 2)", "wall": "F1-E", "from": -3.0, "to": -1.6, "bottom": 3.8, "top": 4.9, "conf": "high", "evidence": "glass recess 1.40 x 1.10 m"},
  {"id": "W05", "kind": "window", "subtype": "west gable window (bathroom)", "wall": "F1-W", "from": 1.5, "to": 2.4, "bottom": 4.0, "top": 4.8, "conf": "medium", "evidence": "frosted glass, recess partly in shadow"},
  {"id": "D05", "kind": "door", "subtype": "bedroom 2 door", "wall": "F1-I1", "from": 1.5, "to": 2.3, "bottom": 2.85, "top": 4.9, "conf": "medium", "evidence": "gap 0.80 m from the landing"},
  {"id": "D06", "kind": "door", "subtype": "bedroom 1 door", "wall": "F1-I2", "from": -1.2, "to": -0.4, "bottom": 2.85, "top": 4.9, "conf": "low", "evidence": "gap between the bedrooms; door leaf not visible"},
  {"id": "D07", "kind": "door", "subtype": "bathroom door", "wall": "F1-I2", "from": 1.0, "to": 1.8, "bottom": 2.85, "top": 4.9, "conf": "medium", "evidence": "gap 0.80 m from the landing"}
 ],
 "columns": [],
 "roof": {"name": "Main pitched roof", "u0": -4.2, "u1": 4.2, "thickness": 0.25, "profile_inner": [[-5.3, 3.5], [0.0, 7.6], [5.3, 3.5]]},
 "notes": ["The garden shed behind the house is outside the model.", "The stair itself is not modelled; the slab has an opening where it is."]
}
```

## Other parts
Made-up fragments for parts the example does not have, written to fit the example house. Each builds when added to it.

A column (`columns`):
```json
{"id": "C01", "name": "Column in the living room", "storey": "GF", "u0": -0.15, "u1": 0.15, "v0": -2.6, "v1": -2.3, "bottom": 0.0, "top": 2.6, "conf": "medium"}
```

A door on a free `line`, for a gap with no wall around it (`openings`):
```json
{"id": "D08", "kind": "door", "subtype": "opening to the landing", "from": 0.5, "to": 1.3, "bottom": 2.85, "top": 4.9, "conf": "low", "evidence": "free gap with no wall around it", "line": {"axis": "v", "at": 2.0, "storey": "F1"}}
```

A dormer: a cut through the roof slope plus its flat roof (inside `roof`). Its front and side walls are ordinary F1 walls with a `top`.
```json
"dormer_cuts": [{"u0": 1.0, "u1": 2.6, "v0": -5.3, "v1": -3.4, "y0": 3.6, "y1": 5.5}],
"flat_roofs": [{"name": "Front dormer roof", "u0": 0.95, "u1": 2.65, "v0": -5.05, "v1": -3.4, "y": 5.5, "t": 0.15}]
```

A glazed roof or skylight in a flat roof is a `flat_roofs` entry with `"glazed": true`, for example `{"name": "Glazed roof, rear extension", "u0": -3.0, "u1": -1.0, "v0": 5.2, "v1": 7.0, "y": 2.9, "t": 0.05, "glazed": true}`.
