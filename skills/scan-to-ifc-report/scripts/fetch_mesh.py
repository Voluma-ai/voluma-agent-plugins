"""Download the collision mesh of a Voluma LCC2 scene.

Usage: python3 fetch_mesh.py <lcc2 index url> [outdir]        (outdir defaults to "mesh")

Reads root.meshFiles from the .lcc2 JSON index, resolves every path against the index URL and saves the binary PLY
tiles as <outdir>/t00.ply, t01.ply, ... (the names common.load_tiles() reads). Writes <outdir>/tiles.json with the
source URL, size and SHA-256 of every tile. Standard library only, so it runs before the other packages are installed.

Only https URLs on the same host as the index are fetched: the index is data from the scene, not a trusted list.
Exit codes: 0 ok, 2 the index has no collision mesh, 3 a download failed or a tile is not a PLY file.
"""
import hashlib, json, os, sys, urllib.error, urllib.parse, urllib.request

TIMEOUT = 60
HEADERS = {"User-Agent": "voluma-agent-plugins-fetch-mesh/0.1"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=TIMEOUT) as r:
        return r.read()


def fail(code, message):
    print(message, file=sys.stderr)
    sys.exit(code)


def main():
    if len(sys.argv) < 2:
        fail(1, __doc__)
    index_url = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else "mesh"
    base = urllib.parse.urlsplit(index_url)
    if base.scheme != "https":
        fail(1, "The index URL must be https.")
    try:
        index = json.loads(get(index_url))
    except urllib.error.HTTPError as e:
        # 403 from a chat sandbox usually means its network allowlist does not include this host.
        hint = f" If this shell only allows listed domains, {base.netloc} has to be allowed." if e.code == 403 else ""
        fail(3, f"Could not download the index: HTTP {e.code} from {base.netloc}.{hint}")
    except (urllib.error.URLError, TimeoutError, ValueError) as e:
        fail(3, f"Could not read the index: {e}")
    root = index.get("root") if isinstance(index, dict) else None
    files = root.get("meshFiles") if isinstance(root, dict) else None
    paths = [p.strip() for p in files if isinstance(p, str) and p.strip()] if isinstance(files, list) else []
    if not paths:
        # An older XGRIDS .lcc file (no "root" key) has no mesh index at all; its LCC2 export of the same scan usually does.
        if isinstance(index, dict) and root is None and "splats" in index:
            fail(2, "This scene uses an older XGRIDS .lcc file, which has no collision mesh. "
                    "Point the scene at the LCC2 export of the scan (.lcc2), then try again.")
        fail(2, "This scene has no collision mesh (the scan was exported without one), so it cannot be measured.")

    os.makedirs(out, exist_ok=True)
    tiles, total = [], 0
    for i, path in enumerate(paths):
        url = urllib.parse.urljoin(index_url, path)
        u = urllib.parse.urlsplit(url)
        if u.scheme != "https" or u.netloc != base.netloc:
            fail(3, f"Tile {i} points outside {base.netloc} ({url}); not downloaded.")
        try:
            data = get(url)
        except (urllib.error.URLError, TimeoutError) as e:
            fail(3, f"Could not download tile {i} ({url}): {e}")
        if not data.startswith(b"ply"):
            fail(3, f"Tile {i} ({url}) is not a PLY file.")
        name = f"t{i:02d}.ply"
        with open(os.path.join(out, name), "wb") as f:
            f.write(data)
        tiles.append({"file": name, "url": url, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
        total += len(data)
    with open(os.path.join(out, "tiles.json"), "w", encoding="utf-8") as f:
        json.dump({"index": index_url, "tiles": tiles, "bytes": total}, f, indent=1)
    print(f"{len(tiles)} tiles, {total} bytes -> {out}/")


if __name__ == "__main__":
    main()
