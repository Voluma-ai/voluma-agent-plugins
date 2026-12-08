"""Shared helpers: plan frame from spec.json (frame.angle_deg) or env A_DEG, mesh + samples."""
import json, os, numpy as np, trimesh, glob
def angle_deg():
    if os.path.exists('spec.json'):
        try: return json.load(open('spec.json'))['frame']['angle_deg']
        except Exception: pass
    return float(os.environ.get('A_DEG', '0'))
A_DEG = angle_deg(); a = np.radians(A_DEG); C, S = np.cos(a), np.sin(a)
def to_uv(x, z): return x * C + z * S, -x * S + z * C
def from_uv(u, v): return u * C - v * S, u * S + v * C
def load_tiles(pattern='mesh/t*.ply'):
    """LCC2 collision-mesh tiles -> one mesh in scene axes (x, y up, z): scene = (-x_raw, z_raw, y_raw)."""
    ms = []
    for f in sorted(glob.glob(pattern)):
        m = trimesh.load(f, process=False); v = np.asarray(m.vertices)
        ms.append(trimesh.Trimesh(np.c_[-v[:, 0], v[:, 2], v[:, 1]], m.faces, process=False))
    return trimesh.util.concatenate(ms)
def samples(mesh, step=0.02):
    p, fi = trimesh.sample.sample_surface(mesh, int(mesh.area / step ** 2), seed=1)
    return p, mesh.face_normals[fi]
def wall_angle(n):
    """Rotation of the walls in xz: circular mean of 4x the angle of near-horizontal normals (deg)."""
    h = np.abs(n[:, 1]) < 0.2; t = np.arctan2(n[h, 2], n[h, 0]) * 4
    return np.degrees(np.arctan2(np.sin(t).mean(), np.cos(t).mean()) / 4)
def peaks(U, V, Y, nu, nv, axis, lo, hi, other_lo, other_hi, y0, y1, res=0.02, k=6):
    """Wall faces: 1D density peaks of vertical samples whose normal points along `axis` ('u' or 'v'), inside a strip."""
    if axis == 'u': a_, b_, na = U, V, np.abs(nu)
    else: a_, b_, na = V, U, np.abs(nv)
    s = (na > 0.8) & (b_ > other_lo) & (b_ < other_hi) & (Y > y0) & (Y < y1) & (a_ > lo) & (a_ < hi)
    h, e = np.histogram(a_[s], bins=np.arange(lo, hi + res, res)); out = []
    for i in np.argsort(h)[::-1]:
        if h[i] < 10: break
        if all(abs(e[i] - o) > 0.08 for o, _ in out): out.append((e[i] + res / 2, h[i]))
        if len(out) >= k: break
    return sorted(out)
