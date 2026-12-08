"""Carousel thumbnails (256x160 JPG): walk (interior IFC render from the Walk spawn), 3d (whole building),
one per storey (its street-side dollhouse). Usage: xvfb-run -a python3 thumbs.py model.ifc spec.json renders_dir out_prefix
-> <out_prefix>walk.jpg, 3d.jpg, <storey id lower>.jpg"""
import sys, json, numpy as np
from PIL import Image, ImageChops
IFC, SPEC, RD, OUT = sys.argv[1:5]; S = json.load(open(SPEC))
def fit(im, w=256, h=160):
    im = im.convert('RGB'); bg = Image.new('RGB', im.size, im.getpixel((0, 0)))
    b = ImageChops.difference(im, bg).getbbox(); im = im.crop(b) if b else im
    r = max(w / im.width, h / im.height); im = im.resize((int(im.width * r + 1), int(im.height * r + 1)), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2; return im.crop((x, y, x + w, y + h))
fit(Image.open(f'{RD}/dollhouse_whole_front.png')).save(OUT + '3d.jpg', quality=85)
for s in S['storeys']:
    fit(Image.open(f"{RD}/dollhouse_{s['id']}_front.png")).save(OUT + s['id'].lower() + '.jpg', quality=85)
import pyvista as pv, ifcopenshell, ifcopenshell.geom as G
from shapely.geometry import Polygon
f = ifcopenshell.open(IFC); st = G.settings(); st.set(st.USE_WORLD_COORDS, True)
p = pv.Plotter(off_screen=True, window_size=(960, 600)); p.set_background('#dfe6ee')
for e in f.by_type('IfcProduct'):
    if not e.Representation or e.is_a('IfcOpeningElement') or e.is_a('IfcSpace'): continue
    sh = G.create_shape(st, e); v = np.array(sh.geometry.verts).reshape(-1, 3); fa = np.array(sh.geometry.faces).reshape(-1, 3)
    c = {'IfcDoor': '#8c3b22', 'IfcWindow': '#7fb6ea', 'IfcColumn': '#555555', 'IfcCovering': '#c9a978'}.get(e.is_a(), '#d9d6cf' if e.is_a('IfcSlab') else '#ecebe6')
    p.add_mesh(pv.PolyData(v, np.hstack([np.full((len(fa), 1), 3), fa]).ravel()), color=c, ambient=0.55, diffuse=0.6)
gf = S['storeys'][0]
big = max([s for s in S['spaces'] if s['storey'] == gf['id']], key=lambda s: Polygon(s['poly']).area)
u0, v0, u1, v1 = Polygon(big['poly']).bounds; z = gf['elevation'] + 1.6
# stand just inside one end of the room's longer side and look along it (IFC X = u, Y = -v), so the view shows the room, not a wall
if u1 - u0 >= v1 - v0: eye, look = (u0 + 0.3, -(v0 + v1) / 2), (u1, -(v0 + v1) / 2)
else: eye, look = ((u0 + u1) / 2, -(v0 + 0.3)), ((u0 + u1) / 2, -v1)
p.camera_position = [(*eye, z), (*look, z - 0.3), (0, 0, 1)]; p.camera.view_angle = 75
import os, tempfile
WALK = os.path.join(tempfile.gettempdir(), '_walk.png')  # the system temp folder, so this also runs on Windows
p.enable_anti_aliasing('ssaa'); p.screenshot(WALK); fit(Image.open(WALK)).save(OUT + 'walk.jpg', quality=85)
print('thumbs written with prefix', OUT)
