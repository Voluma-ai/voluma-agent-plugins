---
name: scan-to-ifc-report
description: Turn a Voluma LCC2 scan scene into an IFC model, a Voluma presentation (walk, 3D floorplan, one cutaway view per storey, rulers) and an IFC report with plans and dollhouse cutaways. Use whenever the user gives a Voluma scene or scan to model, measure, turn into a floorplan or IFC/BIM model, or report on.
---

# Voluma scan -> IFC + presentation + report

Always deliver BOTH outputs, every time:
1. **Voluma presentation** in the user's scene: Walk, 3D floorplan with the coloured IFC, one view per storey with a dollhouse clip box, rulers and thumbnails.
2. **IFC report** with images, as a PDF (A4), sent together with the IFC and `spec.json`.

The user reviews and saves the Studio changes; never say they are saved. Always pass `scene_id` to Voluma live tools (the user switches tabs).

## What this needs
- The Voluma connector, the MCP server `voluma` from the voluma plugin: `list_scenes`, `get_scene`, `get_studio_status`, `get_open_scene`, `patch_scene`, `show_control`, `request_upload`. If these tools are missing, the connector is not signed in: tell the user how to connect it (the voluma plugin's `scenes` skill has the steps for each app; if the voluma plugin is not installed, ask the user to install it from the same marketplace) and stop. Never use voluma.ai in a browser instead.
- The scene open in Voluma Studio (the user's browser) for the upload and presentation steps.
- A shell with Python 3 that can reach `assets.voluma.ai` (downloads) and the upload host in the signed address `request_upload` returns (`*.r2.cloudflarestorage.com`). If downloads fail with 403, the shell most likely only allows listed websites: tell the user to allow `assets.voluma.ai` and `de1028f560703af57f221aeee8a0ba4b.r2.cloudflarestorage.com` (in the Claude app: Settings > Capabilities > Allowed websites; on Team and Enterprise plans their admin does this), and stop.
- A way to look at the scan for floor finishes (a browser tool on the scene's view page). Without one, ask the user for the finishes or record them as TBC.

## Works for any building type
Decide the type first and say it in one line to the user; the scripts adapt to what spec.json contains:
- **Storeys**: 1 to n, listed bottom to top (`id` short, e.g. GF, F1, F2, B for basement). Per-storey views, plans, clip boxes and thumbnails are made for each.
- **Interior-only scan** (apartment, office floor; no facades or roof scanned): walls without `ext`, no `roof`, `slabs` may be omitted (the builder makes a 0.10 m floor slab per storey from the spaces). No elevation image; plans and dollhouses are labelled "front side (v-) / back side (v+)" unless `frame.sides` names them (e.g. ["corridor side", "window side"]). Leave out the Roof and Facade parts of the report.
- **With exterior**: facade/party walls `ext: true`; the front elevation is drawn from the ext walls on the lowest-v line. Put the street side at v < 0.
- **Roof**: pitched = `roof.profile_inner` (underside (v, y) polyline, extruded `u0..u1`) + optional `dormer_cuts`, `flat_roofs` on dormers; flat roof only = `roof.flat_roofs` without `profile_inner`; glazed roofs/skylights = a `flat_roofs` entry with `"glazed": true` (keep it separate from the solid roof area); roof windows in a pitched slope = openings with `"roof": true`. No roof scanned = no `roof` key. Headroom areas (>= 1.5 m) only differ from net areas under a pitched roof; drop that column otherwise.
- **Rotation**: any angle; set `frame.angle_deg` so walls align with u/v.
- **Limits**: walls run along u or v only, so a facade that is off square follows its average line; a hipped roof keeps only its front and rear slopes; dormer roofs are flat; a bay window's projection is not modelled. Write each simplification you make in `notes`.

## Setup (every new session)
- The scripts are in the `scripts/` folder next to this file. Set `VT` to its absolute path (in Claude: `${CLAUDE_SKILL_DIR}/scripts`) and run them as `python3 "$VT/<script>"`.
- Work in a new folder `<scene-slug>/` under the current working directory and run the scripts from there. Your own measuring code that imports `common.py` needs `PYTHONPATH="$VT"`.
- Python packages: `ifcopenshell trimesh networkx pyvista shapely matplotlib pillow scipy reportlab`. Check first whether they import. If not, install them into a virtual environment (`python3 -m venv .venv`, then `.venv/bin/pip install ...`) and use that Python; never install into the system Python. Where `venv` is missing (Debian and Ubuntu without `python3-venv`) and `uv` is available, use `uv venv .venv` and `uv pip install --python .venv/bin/python ...`; otherwise ask the user. `fetch_mesh.py` needs no packages.
- The renders open an off-screen window. On a Linux machine without a display, run them under `xvfb-run -a`; elsewhere run them directly.

## 0. Find the scene
- `list_scenes(search=...)`, `get_studio_status`, `get_open_scene(scene_id)`. `get_scene(scene_id)` gives `scene.mainSplat.url`: for an LCC2 scan that is the `.lcc2` index. An older `.lcc` file has no collision mesh: ask the user to point the scene at the scan's `.lcc2` export.
- Note `scene.properties.splat.transform`. Measuring happens in the splat's own coordinates; `make_scene_patch.py --splat-transform` moves the presentation into scene coordinates. It supports a move, a rotation about y and a uniform scale; a tilted or unevenly scaled splat stops it: ask the user to reset that transform.
- Check sibling scenes (e.g. an older "floorplan" scene of the same address) for rooms or rulers to cross-check, and for first-person views of every room (used for floor finishes).

## 1. Get the mesh into the working folder
- `python3 "$VT/fetch_mesh.py" <lcc2 index url> mesh` reads `root.meshFiles` from the index (binary PLY collision-mesh tiles under `data/mesh/`) and saves them as `mesh/t00.ply`..., with sizes and SHA-256 in `mesh/tiles.json`.
- Exit code 2 = the scene has no collision mesh (the message says whether it is an older `.lcc` file). Tell the user; this skill cannot measure such a scene.
- `common.load_tiles()` converts LCC2 raw -> scene: `scene = (-x_raw, z_raw, y_raw)`.

## 2. Measure (Python with `common.py`)
- `samples(mesh, 0.02)` = 2 cm surface samples + normals; save them as `.npy`.
- **Levels**: histogram of horizontal sample heights (normal up = floors, down = ceilings).
- **Rotation**: `wall_angle(normals)`; plan frame `u = x cos a + z sin a`, `v = -x sin a + z cos a` (u across, v street->garden). Put it in `spec.json` `frame.angle_deg`.
- **Plans**: per-storey 2D density images of vertical samples (2.5 cm bins, red grid every 0.5 m); look at them, then get exact faces with `peaks(...)` in strips.
- **Openings**: depth maps (median v or u per 4 cm cell) of every facade/partition plane; glass and frames show as recesses or gaps. Rear glazing shows mullions.
- **Roof**: top view of sloped downward faces coloured by height; holes = roof windows/dormers; fit a (v, y) profile polyline.
- **Floor finishes (always)**: look at every room's floor in the scan viewer (the scene's view page) and judge it: ceramic tiles, laminate (light oak / mahogany), timber planks, vinyl, concrete, carpet, chipboard. Store `covering` + `covering_conf` per space (high = pattern clearly visible, medium = partly hidden or under a rug, low/TBC = unreadable). Also re-check room uses and small windows (toilet, bathroom) in the imagery.
  - The viewer needs a browser with WebGL. The Claude desktop app's built-in browser has no GPU and cannot draw the scene; use Claude in Chrome, or in a shell headless Chromium (Playwright) with `--enable-unsafe-webgpu --use-angle=vulkan --ignore-gpu-blocklist` and the view URL plus `?vlamBackend=webgl` (screenshots of the WebGPU canvas come out black).
  - The clearest view is from above, one screenshot per room: once the presentation is saved, focus the storey marker (its clip box cuts the storey away 1.65 m above the floor) and place the camera 3 to 4 m above the room centre looking down. In the page: `$pinia._s.get('markers')` → `focus(<storey marker>)`, then `$pinia._s.get('gs3dViewerStore').syncOrbitCameraPose(position, target)` (three.js vectors; `getCamera().position.constructor` gives the class). Before the presentation exists, stand in the room at eye height and look steeply down instead.
  - If no browser can draw the scene, ask the user for the finishes or record them as TBC. When you judge them after the presentation was applied, update the room ruler titles (`<room> · floor: <finish>`) with one small `patch_scene` and upload the rebuilt IFC and thumbnails again with `overwrite: true`.
- Record everything in `spec.json`. Confidence high / medium / low with evidence text for every opening.
- **Before writing `spec.json`, read [references/spec-format.md](references/spec-format.md)**: the field rules and a worked example.

## 3. Build the IFC and the images
- `python3 "$VT/build_ifc_from_spec.py" spec.json <slug>.ifc` -> also writes `<slug>.ifc.summary.json` (IFC origin point `origin_uyv`, rooms with areas and headroom areas, openings, counts). IFC4, metres, IFC X = u, Y = -v, Z = height; walls along v clipped to the roof profile; openings + fillings; Pset_*Common, Qto_*, `Voluma_Detection` psets; per space `AreaWithHeadroomOver1_5m`.
- **Colours are in the IFC** (Voluma shows an unstyled IFC in one default colour): every element gets an IfcSurfaceStyle; floors get an IfcCovering FLOORING coloured by finish. The report renders use the same colours, so Voluma and the PDF match.
- `python3 "$VT/render_report_generic.py" <slug>.ifc spec.json renders` -> plan_<storey>.png, elevation_front.png, dollhouse_<storey>_front/rear.png (cut 1.6 m above the floor), dollhouse_whole_front/rear.png. Look at every image before using it.
- `python3 "$VT/thumbs.py" <slug>.ifc spec.json renders <slug>-thumb-` -> walk/3d/<storey>.jpg (256x160). Look at them.

## 4. Get the IFC and thumbnails into Voluma
- Files: `<slug>.ifc` and every `<slug>-thumb-*.jpg`. They belong in the scene's project, where they are served as `https://assets.voluma.ai/<client>/<project>/<file>`.
- For each file call `request_upload(scene_id, file_name, size_bytes, content_type)` (`application/octet-stream` for the IFC, `image/jpeg` for thumbnails). Tell the user first that Studio will ask them to allow each file, one after another, and how many. Ask for one file at a time and send it before asking for the next. If a request times out, ask the user whether to try again: they may have missed the dialog. It returns a signed address: send the file with exactly the PUT, headers and size it gives (`curl --fail -X PUT -H "Content-Type: ..." --data-binary @<file> '<url>'`). Uploads are kept at once, so upload only the files listed above (and `scene_patch.json` in step 5).
- If the user does not allow a file, stop uploading and ask what they want. If a file exists, ask before passing `overwrite: true`.
- If `request_upload` is not available, or the PUT cannot reach the upload host from this shell, the user uploads instead: give them the folder and file names and ask them to drop the files on the Files tab of the scene's Studio (`/edit/<client>/<project>/<slug>`). Wait until they say it is done.
- Verify every URL: download it without cache and compare its SHA-256 with the local file.
- If that tab is the only Studio tab of the scene, live patches land there; leave it open for the user to review.

## 5. Voluma presentation - `make_scene_patch.py`
- `python3 "$VT/make_scene_patch.py" <ifc_url> --summary <slug>.ifc.summary.json --thumb-prefix https://assets.voluma.ai/<client>/<project>/<slug>-thumb- --first-id <unused negative id>` -> `scene_patch.json`. Pass `--splat-transform '<scene.properties.splat.transform as JSON>'` when the splat is moved, rotated or scaled.
- Apply it as a file, so the patch does not pass through you: `request_upload(scene_id, "scene_patch.json", <its size on disk in bytes>, "application/json")` (overwrite: true when revising), PUT it as in step 4, then `patch_scene(scene_id, patch_url=<publicUrl>)`. Tell the user Studio asks to allow this file too, and that it stays in the project's Files. Do not read the patch file into the conversation.
- Fallback, when `patch_scene` has no `patch_url` (older server) or the upload is not allowed: a large presentation is also written as `scene_patch_part1.json`, ...: send the parts with `patch_scene(scene_id, patch)` in order (each call carries the whole part). A small patch goes as one `patch`.
- What it builds: scene carousel on (titles), selection `hideOtherChildren`, first person toggledOn with floorY = ground floor; **Walk (first person)** spawn in the biggest ground-floor room; **3D floorplan** (orbit from the street side; IFC model with bimInspection, rotation y = -angle, positioned at the IFC origin point; a tiny keep-inside clip box far above the house that hides the scan; a light; width/height rulers for every door and window); **one marker per storey** (orbit; keep-inside clip box from 0.1 m below the floor to 1.65 m above it; room rulers titled `<room> · floor: <finish>`; stairs skipped); thumbnails on Walk, 3D floorplan and every storey marker.
- **IFC origin shift**: Voluma moves the file's first geometry point (first slab ring point, at the slab top) to the marker origin; the builder writes that point to the summary and the script places the marker there. If the user's Studio is visible, confirm with show_control on `editor.marker-properties.marker|allow-bim-inspection` ("First point of the file"), and ask the user to check that the model lines up with the scan.
- New markers have negative ids. A later patch on them must include `title` and `shape.geometry`. To revise an unsaved presentation, remove the old negative ids (`removeMarkers` in the patch, or in its first part) and re-add with a fresh `--first-id`; patching the old ids after the marker list changed mixes markers up. Rulers are made for outside doors and windows only; interior doors are in the IFC and the report.

## 6. Report (PDF)
- `python3 "$VT/build_report_pdf.py" spec.json <slug>.ifc.summary.json renders <slug>-report.pdf --notes notes.json` -> an A4 PDF with every section: Summary, Method, Building and levels, Spaces and floor finishes (net + headroom >= 1.5 m under a pitched roof + finish + confidence, and a finish-by-type table with the Voluma colours), Walls/columns/roof, Doors, Windows (+ front elevation when there is one), Plans (one page per storey), Dollhouse cutaways (front and rear per storey + whole building), Data quality and site checks, Deliverables and coordinates. All numbers come from the summary and `spec.json`, so fix those, not the PDF.
- `notes.json` is the only text you write: `{"summary": "<one paragraph: type of building, what was scanned, the main findings>", "quality": "<one paragraph on scan coverage>", "checks": ["<site checks the generated list misses>"]}`. The site checks list already holds every room, finish and opening below high confidence and the spec's `notes`.
- For a report in the user's language, pass `--labels labels.json` with translations of the `LABELS` entries at the top of the script (write the notes in that language too).
- It stops with exit code 2 and the missing names when a plan or dollhouse image is missing: run step 3 again.
- Look at every page before sending (for example `pdftoppm -r 60 -png <slug>-report.pdf page` and a contact sheet).
- If the user wants a report they can edit, and Claude's Docs connector is available, build it as a doc instead: [references/report-claude-docs.md](references/report-claude-docs.md).

## 7. Wrap-up
Send the PDF, the IFC and `spec.json` (or give their paths). Report: what is in Voluma (and that the user must review and Save), area totals, floor finishes, confidence summary and site checks, and anything you could not verify (e.g. model alignment if the Studio viewport did not render).
