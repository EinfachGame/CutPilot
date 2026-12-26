"""Zeichnet 3D-Modelle mit durchsichtigem Hintergrund. Laeuft in der eigenen Umgebung, braucht nur numpy.

Liest STL, OBJ, GLB/GLTF und 3MF und baut Schrift, Wuerfel, Muenze und Karte selbst.
"""
import base64
import json
import math
import os
import re
import struct
import subprocess
import sys
import urllib.parse
import xml.etree.ElementTree as ET
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

MOST = 2_000_000  # Dreiecke


class Mangel(Exception):
    pass


# ---------------------------------------------------------------- Teile
# Ein Teil: tri (n,3,3) Punkte, uv (n,3,2) oder None, col (n,3) 0..1, tex Bild (h,w,4) oder None, pixel hart oder weich

def part(tri, col=(0.8, 0.8, 0.8), uv=None, tex=None, sharp=False):
    tri = np.asarray(tri, np.float32).reshape(-1, 3, 3)
    col = np.asarray(col, np.float32)
    return {"tri": tri, "uv": None if uv is None else np.asarray(uv, np.float32).reshape(-1, 3, 2),
            "col": np.broadcast_to(col, (len(tri), 3)).copy(), "tex": tex, "sharp": sharp}


def picture(ffmpeg, source, data=None):
    """Bild ueber FFmpeg als RGBA lesen."""
    cmd = [ffmpeg, "-v", "error", "-i", "pipe:0" if data is not None else str(source), "-frames:v", "1",
           "-vf", "scale='min(2048,iw)':-2:flags=neighbor,format=rgba", "-c:v", "pam", "-f", "image2pipe", "-"]
    feed = {"input": data} if data is not None else {"stdin": subprocess.DEVNULL}
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **feed)
    if p.returncode or not p.stdout:
        raise Mangel(f"Das Bild {Path(str(source)).name} laesst sich nicht lesen.")
    head, body = p.stdout.split(b"ENDHDR\n", 1)
    w, h = (int(re.search(rb"%s (\d+)" % k, head)[1]) for k in (b"WIDTH", b"HEIGHT"))
    return np.frombuffer(body[:w * h * 4], np.uint8).reshape(h, w, 4).astype(np.float32) / 255


def read_stl(path):
    raw = path.read_bytes()
    n = struct.unpack("<I", raw[80:84])[0] if len(raw) >= 84 else 0
    if len(raw) == 84 + 50 * n and n:
        kind = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
        return [part(np.frombuffer(raw, kind, n, 84)["v"])]
    text = raw.decode("latin-1")
    if "vertex" not in text:
        raise Mangel("Die STL-Datei ist beschaedigt.")
    v = np.array([line.split()[1:4] for line in text.splitlines() if line.strip().startswith("vertex")], np.float32)
    return [part(v[:len(v) // 3 * 3])]


def read_obj(path, ffmpeg):
    mats, now, groups = {}, None, {}
    v, vt = [], []

    def materials(file):
        name = None
        for line in file.read_text("utf-8", "replace").splitlines():
            w = line.split(None, 1)
            if len(w) < 2:
                continue
            if w[0] == "newmtl":
                name = w[1].strip()
                mats[name] = {"col": (0.8, 0.8, 0.8), "tex": None}
            elif w[0] == "Kd" and name:
                mats[name]["col"] = tuple(float(x) for x in w[1].split()[:3])
            elif w[0] == "map_Kd" and name:
                file_in = (file.parent / w[1].split(" -")[0].strip().replace("\\", "/")).resolve()
                if file_in.is_file():
                    mats[name]["tex"] = picture(ffmpeg, file_in)

    def index(word, count):
        i = int(word)
        return i - 1 if i > 0 else count + i

    for line in path.read_text("utf-8", "replace").splitlines():
        w = line.split()
        if not w:
            continue
        if w[0] == "v":
            v.append([float(x) for x in w[1:4]])
        elif w[0] == "vt":
            vt.append([float(w[1]), float(w[2]) if len(w) > 2 else 0.0])
        elif w[0] == "mtllib":
            file = path.parent / line.split(None, 1)[1].strip()
            if file.is_file():
                materials(file)
        elif w[0] == "usemtl":
            now = line.split(None, 1)[1].strip() if len(w) > 1 else None
        elif w[0] == "f":
            spots = [(x.split("/") + [""])[:2] for x in w[1:]]
            for a in range(1, len(spots) - 1):
                three = (spots[0], spots[a], spots[a + 1])
                groups.setdefault(now, []).append([(index(p, len(v)), index(t, len(vt)) if t else -1) for p, t in three])
    out = []
    if not v:
        raise Mangel("In der OBJ-Datei sind keine Flaechen.")
    v = np.array(v, np.float32)
    vt = np.array(vt or [[0, 0]], np.float32)
    for name, faces in groups.items():
        f = np.array(faces)
        if f[..., 0].min() < 0 or f[..., 0].max() >= len(v) or f[..., 1].max() >= len(vt):
            raise Mangel("Die OBJ-Datei ist beschaedigt.")
        m = mats.get(name, {"col": (0.8, 0.8, 0.8), "tex": None})
        uv = vt[f[..., 1]] * [1, -1] + [0, 1] if m["tex"] is not None and (f[..., 1] >= 0).all() else None
        out.append(part(v[f[..., 0]], (1, 1, 1) if uv is not None else m["col"], uv, m["tex"] if uv is not None else None,
                        uv is not None and max(m["tex"].shape[:2]) <= 128))
    return out


def read_gltf(path, ffmpeg):
    raw = path.read_bytes()
    body = b""
    if raw[:4] == b"glTF":
        at, doc = 12, None
        while at + 8 <= len(raw):
            size, kind = struct.unpack("<II", raw[at:at + 8])
            if kind == 0x4E4F534A:
                doc = json.loads(raw[at + 8:at + 8 + size])
            elif kind == 0x004E4942:
                body = raw[at + 8:at + 8 + size]
            at += 8 + size
    else:
        doc = json.loads(raw.decode("utf-8"))
    if not doc:
        raise Mangel("Die GLB-Datei ist beschaedigt.")
    if any("draco" in x or "meshopt" in x for x in doc.get("extensionsRequired", [])):
        raise Mangel("Diese GLB-Datei ist gepackt (Draco). Beim Speichern in Blender die Kompression ausschalten.")

    def link(uri):
        if uri.startswith("data:"):
            return base64.b64decode(uri.split(",", 1)[1])
        file = (path.parent / urllib.parse.unquote(uri)).resolve()
        if path.parent.resolve() not in file.parents or not file.is_file():
            raise Mangel(f"Zum Modell fehlt die Datei {uri}.")
        return file.read_bytes()

    buffers = [link(b["uri"]) if "uri" in b else body for b in doc.get("buffers", [])]

    def view(i):
        x = doc["bufferViews"][i]
        return buffers[x["buffer"]], x.get("byteOffset", 0), x["byteLength"], x.get("byteStride")

    def values(i):
        a = doc["accessors"][i]
        kind = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[a["componentType"]]
        wide = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[a["type"]]
        if "bufferView" not in a:
            return np.zeros((a["count"], wide), np.float32)
        data, start, _, stride = view(a["bufferView"])
        cell = np.dtype(kind).itemsize * wide
        out = np.ndarray((a["count"], wide), kind, data, start + a.get("byteOffset", 0), (stride or cell, np.dtype(kind).itemsize))
        return out / float(np.iinfo(kind).max) if a.get("normalized") else out

    pictures = {}

    def texture(i):
        tex = doc["textures"][i]
        src = tex.get("source", (tex.get("extensions", {}).get("EXT_texture_webp") or {}).get("source"))
        if src is None:
            return None, False
        if src not in pictures:
            img = doc["images"][src]
            if "bufferView" in img:
                data, start, size, _ = view(img["bufferView"])
                data = data[start:start + size]
            else:
                data = link(img["uri"])
            pictures[src] = picture(ffmpeg, "im Modell", data)
        hard = "sampler" in tex and doc["samplers"][tex["sampler"]].get("magFilter") == 9728
        return pictures[src], hard

    def matrix(node):
        if "matrix" in node:
            return np.array(node["matrix"], np.float64).reshape(4, 4).T
        x, y, z, w = node.get("rotation", (0, 0, 0, 1))
        m = np.eye(4)
        m[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                              [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                              [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * node.get("scale", (1, 1, 1))
        m[:3, 3] = node.get("translation", (0, 0, 0))
        return m

    out = []

    def walk(i, above, depth=0):
        if depth > 200:
            raise Mangel("Die GLB-Datei ist beschaedigt.")
        node = doc["nodes"][i]
        m = above @ matrix(node)
        for prim in doc["meshes"][node["mesh"]]["primitives"] if "mesh" in node else []:
            if prim.get("mode", 4) != 4 or "POSITION" not in prim["attributes"]:
                continue
            pos = values(prim["attributes"]["POSITION"]).astype(np.float64) @ m[:3, :3].T + m[:3, 3]
            idx = values(prim["indices"])[:, 0].astype(np.int64) if "indices" in prim else np.arange(len(pos))
            idx = idx[:len(idx) // 3 * 3].reshape(-1, 3)
            if np.linalg.det(m[:3, :3]) < 0:
                idx = idx[:, ::-1]
            mat = doc["materials"][prim["material"]] if "material" in prim else {}
            pbr = mat.get("pbrMetallicRoughness", {})
            # Farben stehen linear in der Datei, gezeichnet wird in normalen Bildwerten
            col = np.clip(np.array(pbr.get("baseColorFactor", (1, 1, 1, 1))[:3], np.float64), 0, 1) ** (1 / 2.2)
            tex, hard, uv = None, False, None
            if "baseColorTexture" in pbr:
                name = f"TEXCOORD_{pbr['baseColorTexture'].get('texCoord', 0)}"
                if name in prim["attributes"]:
                    tex, hard = texture(pbr["baseColorTexture"]["index"])
                    uv = values(prim["attributes"][name]).astype(np.float32)[idx] if tex is not None else None
            p = part(pos[idx], col, uv, tex, hard)
            if "COLOR_0" in prim["attributes"]:
                p["col"] *= np.clip(values(prim["attributes"]["COLOR_0"]).astype(np.float32)[idx][..., :3].mean(1), 0, 1) ** (1 / 2.2)
            out.append(p)
        for child in node.get("children", []):
            walk(child, m, depth + 1)

    scene = doc.get("scenes", [{"nodes": range(len(doc.get("nodes", [])))}])[doc.get("scene", 0)]
    for i in scene.get("nodes", []):
        walk(i, np.eye(4))
    return out


def read_3mf(path):
    def tag(e):
        return e.tag.rsplit("}", 1)[-1]

    def attr(e, name):
        return next((v for k, v in e.attrib.items() if k.rsplit("}", 1)[-1] == name), None)

    def move(e):
        t = [float(x) for x in (attr(e, "transform") or "1 0 0 0 1 0 0 0 1 0 0 0").split()]
        return np.array(t).reshape(4, 3)

    def hexa(s):
        return tuple(int(s[k:k + 2], 16) / 255 for k in (1, 3, 5))

    files = {}
    with zipfile.ZipFile(path) as box:
        names = [n for n in box.namelist() if n.lower().endswith(".model")]
        if sum(box.getinfo(n).file_size for n in names) > 1_500_000_000:
            raise Mangel("Die 3MF-Datei ist zu gross.")
        for n in names:
            root, colors, objects = ET.fromstring(box.read(n)), {}, {}
            for e in root.iter():
                if tag(e) in ("basematerials", "colorgroup"):
                    colors[attr(e, "id")] = [hexa(attr(c, "displaycolor") or attr(c, "color") or "#CCCCCC") for c in e]
                elif tag(e) == "object":
                    objects[attr(e, "id")] = e
            files["/" + n.lstrip("/")] = (root, colors, objects)
    out = []

    def add(file, number, m, depth=0):
        if depth > 20 or file not in files or number not in files[file][2]:
            raise Mangel("Die 3MF-Datei ist beschaedigt.")
        _, colors, objects = files[file]
        obj = objects[number]
        if attr(obj, "type") in ("support", "solidsupport"):
            return
        base = colors.get(attr(obj, "pid"), [])
        k = int(attr(obj, "pindex") or 0)
        own = base[k] if k < len(base) else (0.8, 0.8, 0.8)
        for e in obj:
            if tag(e) == "mesh":
                v = f = None
                for x in e:
                    if tag(x) == "vertices":
                        v = np.array([[float(q.get("x")), float(q.get("y")), float(q.get("z"))] for q in x], np.float64)
                    elif tag(x) == "triangles":
                        rows = list(x)
                        f = np.array([[int(q.get("v1")), int(q.get("v2")), int(q.get("v3"))] for q in rows]).reshape(-1, 3)
                        col = np.array([colors[q.get("pid")][int(q.get("p1", 0))] if q.get("pid") in colors else own for q in rows])
                if v is not None and f is not None and len(f):
                    out.append(part((v @ m[:3] + m[3])[f], col))
            elif tag(e) == "components":
                for c in e:
                    inner = move(c)
                    both = np.vstack([inner[:3] @ m[:3], inner[3] @ m[:3] + m[3]])
                    add(attr(c, "path") or file, attr(c, "objectid"), both, depth + 1)

    main = "/3D/3dmodel.model" if "/3D/3dmodel.model" in files else next(iter(files), None)
    if not main:
        raise Mangel("In der 3MF-Datei ist kein Modell.")
    for item in files[main][0].iter():
        if tag(item) == "item":
            add(attr(item, "path") or main, attr(item, "objectid"), move(item))
    return out


# ---------------------------------------------------------------- Eigene Formen (y zeigt nach oben, vorne ist +z)

def quad(a, b, c, d):
    """Zwei Dreiecke, a links oben, dann links unten, rechts unten, rechts oben."""
    return [[a, b, c], [a, c, d]], [[[0, 0], [0, 1], [1, 1]], [[0, 0], [1, 1], [1, 0]]]


def cube(col, tex):
    out, uvs = [], []
    for ax in range(3):
        for s in (1, -1):
            n = np.zeros(3)
            n[ax] = s
            up = np.array([0, 1, 0]) if ax != 1 else np.array([0, 0, -s])
            right = np.cross(up, n)
            t, uv = quad(n + up - right, n - up - right, n - up + right, n + up + right)
            out += t
            uvs += uv
    return [part(out, (1, 1, 1) if tex is not None else col, uvs if tex is not None else None, tex,
                 tex is not None and max(tex.shape[:2]) <= 128)]


def coin(col, tex, side, thick=0.09, steps=96):
    a = np.linspace(0, 2 * np.pi, steps + 1)
    ring = np.stack([np.cos(a), np.sin(a), np.zeros_like(a)], 1)
    z = np.array([0, 0, thick])
    inner = ring * 0.88
    rim, face = [], []
    low = np.array([0, 0, thick * 0.72])
    for p, q, u, w in zip(ring, ring[1:], inner, inner[1:]):
        rim += [[p + z, p - z, q - z], [p + z, q - z, q + z]]
        for s in (1, -1):
            order = (lambda t: t) if s > 0 else (lambda t: t[::-1])
            rim += [order([p + s * z, q + s * z, w + s * z]), order([p + s * z, w + s * z, u + s * z]),
                    order([u + s * z, w + s * z, w + s * low]), order([u + s * z, w + s * low, u + s * low])]
            face.append((s, order([s * low, u + s * low, w + s * low])))
    out = [part(rim, side)]
    tri = np.array([f for _, f in face])
    sign = np.array([s for s, _ in face])[:, None]
    uv = np.stack([0.5 + tri[..., 0] * sign / 1.76, 0.5 - tri[..., 1] / 1.76], -1)
    back = part(tri + np.array([0, 0, 0]), col)
    out.append(back)
    if tex is not None:  # Bild knapp vor die Flaeche, damit durchsichtige Bilder die Muenze zeigen
        out.append(part(tri + sign[..., None] * [0, 0, 0.004], (1, 1, 1), uv, tex))
    return out


def card(tex, side, thick=0.05):
    h, w = tex.shape[:2]
    x, y = (1, h / w) if w >= h else (w / h, 1)
    out = []
    for s in (1, -1):
        t, uv = quad([-x * s, y, s * thick], [-x * s, -y, s * thick], [x * s, -y, s * thick], [x * s, y, s * thick])
        out.append(part(t, (1, 1, 1), uv, tex, max(w, h) <= 128))
    walls = []
    c = [(-x, y), (-x, -y), (x, -y), (x, y)]
    for (ax, ay), (bx, by) in zip(c, c[1:] + c[:1]):
        walls += quad([ax, ay, thick], [ax, ay, -thick], [bx, by, -thick], [bx, by, thick])[0]
    return out if (tex[..., 3] < 0.5).any() else out + [part(walls, side)]


def lettering(mask, col, side, depth):
    """Schrift aus einer Maske: vorne und hinten die Maske, dazwischen Waende entlang der Umrisse."""
    ys, xs = np.nonzero(mask > 0.5)
    if not len(ys):
        raise Mangel("Die Schrift ergibt kein Bild. Andere Schriftart oder andere Zeichen nehmen.")
    m = np.pad(mask[ys.min():ys.max() + 1, xs.min():xs.max() + 1], 3)
    h, w = m.shape
    scale, tall = 2 / max(w, h), depth
    a, b, c, d = m[:-1, :-1], m[:-1, 1:], m[1:, 1:], m[1:, :-1]
    code = (a > .5) * 1 + (b > .5) * 2 + (c > .5) * 4 + (d > .5) * 8
    yy, xx = np.mgrid[0:h - 1, 0:w - 1].astype(np.float32)

    def cross(p, q):
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.clip(np.nan_to_num((0.5 - p) / (q - p), nan=.5), 0, 1)
    edge = {"t": (xx + cross(a, b), yy), "r": (xx + 1, yy + cross(b, c)), "b": (xx + cross(d, c), yy + 1), "l": (xx, yy + cross(a, d))}
    # Linien so gerichtet, dass das Innere links liegt
    lines = {1: ["tl"], 2: ["rt"], 3: ["rl"], 4: ["br"], 5: ["tl", "br"], 6: ["bt"], 7: ["bl"], 8: ["lb"], 9: ["tb"],
             10: ["rt", "lb"], 11: ["rb"], 12: ["lr"], 13: ["tr"], 14: ["lt"]}
    walls = []
    for k, pairs in lines.items():
        hit = code == k
        if hit.any():
            for p, q in pairs:
                (px, py), (qx, qy) = edge[p], edge[q]
                walls.append(np.stack([px[hit], py[hit], qx[hit], qy[hit]], 1))
    e = np.concatenate(walls)
    px, py, qx, qy = ((e[:, 0] - (w - 1) / 2) * scale, -(e[:, 1] - (h - 1) / 2) * scale,
                      (e[:, 2] - (w - 1) / 2) * scale, -(e[:, 3] - (h - 1) / 2) * scale)
    z = np.full_like(px, tall)
    P, Q, p, q = (np.stack(v, 1) for v in ((px, py, z), (qx, qy, z), (px, py, -z), (qx, qy, -z)))
    out = [part(np.concatenate([np.stack([P, q, p], 1), np.stack([P, Q, q], 1)]), side)]
    tex = np.ones((h, w, 4), np.float32)
    tex[..., 3] = m
    x, y = w * scale / 2, h * scale / 2
    for s in (1, -1):
        t, uv = quad([-x, y, s * tall], [-x, -y, s * tall], [x, -y, s * tall], [x, y, s * tall])
        t = [f if s > 0 else f[::-1] for f in t]
        uv = [f if s > 0 else f[::-1] for f in uv]
        out.append(part(t, col, uv, tex))
    return out


# ---------------------------------------------------------------- Zeichnen

def smooth_normals(tri):
    flat = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    size = np.linalg.norm(flat, axis=1, keepdims=True)
    unit = flat / np.maximum(size, 1e-20)
    spots = tri.reshape(-1, 3)
    key = np.round((spots - spots.min(0)) / max(np.ptp(spots, 0).max(), 1e-9) * 60000).astype(np.int64)
    key = key[:, 0] * 70001 * 70001 + key[:, 1] * 70001 + key[:, 2]
    _, where = np.unique(key, return_inverse=True)
    total = np.zeros((where.max() + 1, 3))
    for k in range(3):
        total[:, k] = np.bincount(where, np.repeat(flat[:, k], 3))
    total /= np.maximum(np.linalg.norm(total, axis=1, keepdims=True), 1e-20)
    corner = total[where].reshape(-1, 3, 3)
    near = np.einsum("ijk,ik->ij", corner, unit) > 0.62
    return np.where(near[..., None], corner, unit[:, None]).astype(np.float32)


def raster(p, w, h, solid=None):
    """Welches Dreieck ist an welchem Bildpunkt vorne? p: (n,3,3) mit Bildpunkten und Tiefe."""
    depth = np.full(w * h, np.inf, np.float32)
    front = np.full(w * h, -1, np.int32)
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    x0, y0 = np.floor(x.min(1) - .5).astype(int).clip(0), np.floor(y.min(1) - .5).astype(int).clip(0)
    x1, y1 = np.ceil(x.max(1) + .5).astype(int).clip(max=w), np.ceil(y.max(1) + .5).astype(int).clip(max=h)
    area = (x[:, 1] - x[:, 0]) * (y[:, 2] - y[:, 0]) - (x[:, 2] - x[:, 0]) * (y[:, 1] - y[:, 0])
    good = (x1 > x0) & (y1 > y0) & (np.abs(area) > 1e-9)
    size = np.maximum(x1 - x0, y1 - y0)

    def put(ids, px, py):
        """ids (k,1), px/py (k,m): Bildpunkte pruefen und die vordersten behalten."""
        cx, cy = px + .5, py + .5
        X, Y, Z = x[ids[:, 0]], y[ids[:, 0]], z[ids[:, 0]]
        A = area[ids[:, 0], None]
        u = ((X[:, 1:2] - cx) * (Y[:, 2:3] - cy) - (X[:, 2:3] - cx) * (Y[:, 1:2] - cy)) / A
        v = ((X[:, 2:3] - cx) * (Y[:, 0:1] - cy) - (X[:, 0:1] - cx) * (Y[:, 2:3] - cy)) / A
        t = 1 - u - v
        inside = (u >= -1e-6) & (v >= -1e-6) & (t >= -1e-6) & (px < w) & (py < h)
        spot = (py * w + px)[inside]
        far = (u * Z[:, 0:1] + v * Z[:, 1:2] + t * Z[:, 2:3])[inside].astype(np.float32)
        who = np.broadcast_to(ids, px.shape)[inside]
        near = far < depth[spot]
        spot, far, who, u, v = spot[near], far[near], who[near], u[inside][near], v[inside][near]
        if solid is not None and len(who):
            ok = solid(who, u, v)
            spot, far, who = spot[ok], far[ok], who[ok]
        order = np.argsort(-far, kind="stable")
        depth[spot[order]] = far[order]
        front[spot[order]] = who[order]

    for k in (2, 3):
        ids = np.nonzero(good & (size <= k) & ((size > 2) | (k == 2)))[0]
        dy, dx = (g.ravel() for g in np.mgrid[0:k, 0:k])
        for i in range(0, len(ids), 200_000):
            some = ids[i:i + 200_000, None]
            put(some, x0[some] + dx, y0[some] + dy)
    # Groessere Dreiecke Zeile fuer Zeile: nur die wirklich bedeckten Punkte werden berechnet
    ids = np.nonzero(good & (size > 3))[0]
    if len(ids):
        rows = (y1 - y0)[ids]
        cuts = np.searchsorted(np.cumsum(rows), np.arange(400_000, rows.sum() + 400_000, 400_000)) + 1
        for some in np.split(ids, np.unique(np.minimum(cuts, len(ids)))):
            if not len(some):
                continue
            rows = (y1 - y0)[some]
            who = np.repeat(some, rows)
            row = np.arange(rows.sum()) - np.repeat(np.cumsum(rows) - rows, rows) + y0[who]
            cy = row + .5
            left, right = np.full(len(who), np.inf), np.full(len(who), -np.inf)
            for m in range(3):
                ax, ay, bx, by = x[who, m], y[who, m], x[who, m - 1], y[who, m - 1]
                hit = (np.minimum(ay, by) <= cy) & (np.maximum(ay, by) >= cy) & (ay != by)
                at = ax[hit] + (cy[hit] - ay[hit]) * (bx[hit] - ax[hit]) / (by[hit] - ay[hit])
                left[hit], right[hit] = np.minimum(left[hit], at), np.maximum(right[hit], at)
            ok = right >= left
            who, row = who[ok], row[ok]
            lo = np.ceil(left[ok] - .5 - 1e-6).astype(int).clip(0)
            wide = (np.floor(right[ok] - .5 + 1e-6).astype(int).clip(max=w - 1) - lo + 1).clip(0)
            total = np.cumsum(wide)
            for part_ in np.split(np.arange(len(who)), np.unique(np.searchsorted(total, np.arange(1_500_000, (total[-1] if len(total) else 0), 1_500_000)))):
                n = wide[part_]
                if not n.sum():
                    continue
                px = np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n) + np.repeat(lo[part_], n)
                put(np.repeat(who[part_], n)[:, None], px[:, None], np.repeat(row[part_], n)[:, None])
    return front.reshape(h, w)


def sample(tex, uv, sharp):
    h, w = tex.shape[:2]
    u, v = uv[..., 0] % 1.0, uv[..., 1] % 1.0
    u, v = np.where((uv[..., 0] == 1), 1.0, u), np.where((uv[..., 1] == 1), 1.0, v)
    if sharp:
        return tex[np.minimum((v * h).astype(int), h - 1), np.minimum((u * w).astype(int), w - 1)]
    x, y = np.clip(u * w - .5, 0, w - 1), np.clip(v * h - .5, 0, h - 1)
    a, b = x.astype(int), y.astype(int)
    c, d = np.minimum(a + 1, w - 1), np.minimum(b + 1, h - 1)
    fx, fy = (x - a)[..., None], (y - b)[..., None]
    return (tex[b, a] * (1 - fx) + tex[b, c] * fx) * (1 - fy) + (tex[d, a] * (1 - fx) + tex[d, c] * fx) * fy


def turn(yaw, pitch, roll):
    a, b, c = (math.radians(v) for v in (yaw, pitch, roll))
    ry = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
    rx = np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]])
    rz = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return rz @ rx @ ry


FAR = 4.6


class Scene:
    def __init__(self, job):
        self.job = job
        parts = build(job)
        total = sum(len(p["tri"]) for p in parts)
        if not total:
            raise Mangel("In der Datei sind keine Flaechen.")
        if total > MOST:
            raise Mangel(f"Das Modell hat {total} Dreiecke, moeglich sind {MOST}. In Blender mit Decimate verkleinern.")
        self.tri = np.concatenate([p["tri"] for p in parts]).astype(np.float64)
        if not np.isfinite(self.tri).all():
            raise Mangel("Das Modell enthaelt ungueltige Zahlen.")
        if job["up"] == "z":
            self.tri = self.tri[..., [0, 2, 1]] * [1, 1, -1]
        lo, hi = self.tri.min((0, 1)), self.tri.max((0, 1))
        self.tri -= (lo + hi) / 2
        self.tri /= max(np.sqrt((self.tri ** 2).sum(-1)).max(), 1e-12)
        self.floor = self.tri[..., 1].min()
        self.normal = smooth_normals(self.tri)
        self.col = np.concatenate([p["col"] for p in parts])
        self.which = np.concatenate([np.full(len(p["tri"]), i) for i, p in enumerate(parts)])
        self.uv = np.concatenate([p["uv"] if p["uv"] is not None else np.zeros((len(p["tri"]), 3, 2), np.float32) for p in parts])
        self.tex = [(p["tex"], p["sharp"]) for p in parts]
        self.see = any(t is not None and (t[..., 3] < 0.5).any() for t, _ in self.tex)
        spots = np.unique(np.round(self.tri.reshape(-1, 3), 2), axis=0)
        self.spots = spots[np.unique(np.linspace(0, len(spots) - 1, 6000).astype(int))]
        self.fit()

    def place(self, points, pose):
        """Drehen, vergroessern, verschieben, dann die Kamera leicht von oben."""
        size = max(pose["size"], 1e-4)
        q = points @ turn(pose["turn"], pose["tilt"], pose["roll"]).T * size
        q = q + [pose["x"], pose["y"], 0]
        return q @ turn(0, self.job["camera"], 0).T

    def flat(self, q):
        """Perspektive: Bild in Einheiten auf Hoehe der Mitte."""
        away = np.maximum(FAR - q[..., 2], 0.4)
        return np.stack([q[..., 0] * FAR / away, -q[..., 1] * FAR / away, away], -1)

    def shade_points(self, points, pose):
        """Punkte entlang des Lichts auf den Boden werfen."""
        q = points @ turn(pose["turn"], pose["tilt"], pose["roll"]).T * max(pose["size"], 1e-4) + [pose["x"], pose["y"], 0]
        drop = q[..., 1] - self.floor
        g = np.stack([q[..., 0] + drop * 0.35, np.full_like(drop, self.floor), q[..., 2] - drop * 0.25], -1)
        return g @ turn(0, self.job["camera"], 0).T

    def fit(self):
        box = []
        for pose in self.job["poses"]:
            sets = [self.flat(self.place(self.spots, pose))]
            if self.job["shadow"]:
                sets.append(self.flat(self.shade_points(self.spots, pose)))
            for s in sets:
                box.append([*s[:, :2].min(0), *s[:, :2].max(0)])
        box = np.array(box)
        lo, hi = box[:, :2].min(0) - 0.05, box[:, 2:].max(0) + 0.05
        if self.job["shadow"]:
            lo, hi = lo - 0.08, hi + 0.08
        zoom = self.job["pixels"] / max(hi - lo)
        self.w, self.h = (max(16, round(v * zoom / 2) * 2) for v in hi - lo)
        self.lo, self.zoom = lo, zoom

    def screen(self, q, fine):
        p = self.flat(q)
        p[..., :2] = (p[..., :2] - self.lo) * self.zoom * fine
        return p

    def draw(self, pose):
        job, fine = self.job, self.job["fine"]
        w, h = self.w * fine, self.h * fine
        out = np.zeros((self.h, self.w, 4), np.float32)  # Farbe schon mit Deckkraft malgenommen
        if pose["alpha"] <= 0 or pose["size"] <= 0.002:
            return np.zeros((self.h, self.w, 4), np.uint8)
        q = self.place(self.tri, pose)
        p = self.screen(q, fine)

        def solid(who, u, v):
            ok = np.ones(len(who), bool)
            kind = self.which[who]
            for k in np.unique(kind):
                tex, sharp = self.tex[k]
                if tex is not None and (tex[..., 3] < 0.5).any():
                    s = kind == k
                    # Perspektive macht auf so kurzen Strecken nichts aus, wenn richtig gewichtet wird
                    ok[s] = sample(tex, self.mix(self.uv, p, who[s], u[s], v[s]), sharp)[..., 3] >= 0.5
            return ok

        front = raster(p, w, h, solid if self.see else None)
        # Liegt ein ganzer Bildpunkt in einem Dreieck, reicht eine Berechnung in seiner Mitte
        block = front.reshape(self.h, fine, self.w, fine).transpose(0, 2, 1, 3).reshape(self.h, self.w, -1)
        whole = (block == block[..., :1]).all(-1) & (block[..., 0] >= 0)
        hard = [k for k, (tex, sharp) in enumerate(self.tex) if tex is not None and sharp]
        if hard:
            whole &= ~np.isin(self.which[block[..., 0]], hard)
        wy, wx = np.nonzero(whole)
        ys, xs = np.nonzero((front >= 0) & ~whole.repeat(fine, 0).repeat(fine, 1))
        count = len(wy)
        if count + len(ys):
            who = np.concatenate([block[wy, wx, 0], front[ys, xs]])
            a, b, c = p[who, 0], p[who, 1], p[who, 2]
            area = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
            cx, cy = np.concatenate([(wx + .5) * fine, xs + .5]), np.concatenate([(wy + .5) * fine, ys + .5])
            u = ((b[:, 0] - cx) * (c[:, 1] - cy) - (c[:, 0] - cx) * (b[:, 1] - cy)) / area
            v = ((c[:, 0] - cx) * (a[:, 1] - cy) - (a[:, 0] - cx) * (c[:, 1] - cy)) / area
            spin = turn(0, job["camera"], 0) @ turn(pose["turn"], pose["tilt"], pose["roll"])
            n = self.mix(self.normal, p, who, u, v) @ spin.T
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
            spot = self.mix(q, p, who, u, v)
            look = np.array([0, 0, FAR]) - spot
            look /= np.linalg.norm(look, axis=1, keepdims=True)
            n *= np.where((n * look).sum(1, keepdims=True) < 0, -1, 1)  # auch falsch herum gespeicherte Flaechen
            col = self.col[who].astype(np.float32)
            kind = self.which[who]
            for k in np.unique(kind):
                tex, sharp = self.tex[k]
                if tex is not None:
                    s = kind == k
                    col[s] *= sample(tex, self.mix(self.uv, p, who[s], u[s], v[s]), sharp)[..., :3]
            lit = self.light(col, n.astype(np.float32), look.astype(np.float32))
            np.add.at(out, (ys // fine, xs // fine), np.concatenate([lit[count:], np.ones((len(ys), 1))], 1) / fine ** 2)
            out[wy, wx, :3], out[wy, wx, 3] = lit[:count], 1
        if job["shadow"]:
            out = self.ground(out, pose)
        return finish(out, pose["alpha"])

    @staticmethod
    def mix(values, p, who, u, v):
        """Eckwerte auf der Flaeche mischen, perspektivisch richtig."""
        z = p[who, :, 2]
        g = np.stack([u, v, 1 - u - v], 1) / z
        g /= g.sum(1, keepdims=True)
        return np.einsum("ij,ijk->ik", g, values[who])

    def light(self, col, n, look):
        """Hauptlicht links oben, weiches Gegenlicht, Glanz je nach Material."""
        shine, power, metal = {"matt": (0.06, 12, 0), "glanz": (0.35, 50, 0), "metall": (0.75, 38, 1)}[self.job["material"]]
        key = np.float32([-0.5, 0.75, 0.75]) / np.linalg.norm([-0.5, 0.75, 0.75])
        fill = np.float32([0.8, 0.1, 0.5]) / np.linalg.norm([0.8, 0.1, 0.5])
        base = np.maximum(col, 0) ** 2.2
        sky = 0.5 + 0.5 * n[:, 1:2]
        glow = 0.30 + 0.22 * sky + 0.78 * np.maximum(n @ key, 0)[:, None] + 0.18 * np.maximum(n @ fill, 0)[:, None]
        half = key + look
        half /= np.linalg.norm(half, axis=1, keepdims=True)
        spark = np.maximum((n * half).sum(1), 0)[:, None] ** power * shine
        rim = (1 - np.clip((n * look).sum(1), 0, 1))[:, None] ** 3 * 0.18
        if metal:  # Metall spiegelt eine einfache Umgebung: heller Himmel, dunkler Horizont
            back = 2 * (n * look).sum(1, keepdims=True) * n - look
            up, side = back[:, 1:2], back[:, 0:1]
            glow = 0.45 * glow + 0.2 + 0.8 * np.clip(up * 1.8 + 0.35, 0, 1) ** 2 + 0.25 * np.clip(-up, 0, 1) \
                + 0.9 * np.exp(-((side + up * 0.6 + 0.35) / 0.22) ** 2) + 0.5 * np.exp(-((side + up * 0.6 - 0.45) / 0.12) ** 2)
        out = base * glow + (base * 0.8 + 0.2 if metal else 1) * spark + rim * (base * 0.5 + 0.5)
        out = out + base * self.job["glow"] * 1.5
        # Helles weich begrenzen, sonst verlieren weisse Modelle jede Form
        out = np.where(out > 0.6, 0.6 + 0.4 * np.tanh((out - 0.6) / 0.75), out)
        return np.clip(out, 0, 1) ** (1 / 2.2)

    def ground(self, out, pose):
        p = self.screen(self.shade_points(self.tri, pose), 1)
        dark = (raster(p, self.w, self.h) >= 0).astype(np.float32)
        r = max(2, round(self.zoom * 0.035))
        for axis in (0, 1, 0, 1):  # viermal gemittelt sieht aus wie ein weicher Schatten
            pad = [(0, 0), (0, 0)]
            pad[axis] = (r + 1, r)
            c = np.cumsum(np.pad(dark, pad), axis)
            n = dark.shape[axis]
            dark = (np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis) - np.take(c, np.arange(n), axis)) / (2 * r + 1)
        out[..., 3] += (1 - out[..., 3]) * dark * 0.45
        return out


def finish(out, alpha):
    a = out[..., 3:4]
    flat = np.where(a > 0, out[..., :3] / np.maximum(a, 1e-6), 0)
    # Farbe ein Stueck ueber den Rand ziehen, sonst entstehen dunkle Saeume beim Verkleinern im Video
    for _ in range(2):
        empty = a[..., 0] <= 0
        total, count = np.zeros_like(flat), np.zeros_like(a)
        full = (~empty[..., None] | (flat.sum(-1, keepdims=True) > 0)).astype(np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            total += np.roll(flat * full, (dy, dx), (0, 1))
            count += np.roll(full, (dy, dx), (0, 1))
        flat = np.where((full == 0) & (count > 0), total / np.maximum(count, 1), flat)
    return (np.clip(np.concatenate([flat, a * alpha], -1), 0, 1) * 255 + 0.5).astype(np.uint8)


# ---------------------------------------------------------------- Auftrag

def build(job):
    col, side = job["color"], job["side"]
    tex = picture(job["ffmpeg"], job["image"]) if job.get("image") else None
    kind = job["kind"]
    if kind == "text":
        raw = np.fromfile(job["mask"], np.uint8).reshape(job["mask_size"][1], job["mask_size"][0])
        return lettering(raw.astype(np.float32) / 255, col, side, job["depth"])
    if kind == "wuerfel":
        return cube(col, tex)
    if kind == "muenze":
        return coin(col, tex, side)
    if kind == "karte":
        return card(tex, side)
    path = Path(job["file"])
    try:
        end = path.suffix.lower()
        parts = read_stl(path) if end == ".stl" else read_obj(path, job["ffmpeg"]) if end == ".obj" else \
            read_3mf(path) if end == ".3mf" else read_gltf(path, job["ffmpeg"])
    except (KeyError, IndexError, ValueError, TypeError, struct.error, zipfile.BadZipFile, ET.ParseError) as e:
        raise Mangel(f"{path.name} laesst sich nicht lesen, die Datei ist beschaedigt oder ungewoehnlich ({type(e).__name__}).") from None
    if job.get("recolor"):
        for p in parts:
            p.update(col=np.broadcast_to(np.float32(col), p["col"].shape).copy(), tex=None, uv=None)
    return parts


SCENE = None


def begin(job):
    global SCENE
    SCENE = Scene(job)


def one(pose):
    return SCENE.draw(pose).tobytes()


def film(job):
    begin(job)
    scene, poses = SCENE, job["poses"]
    size = [scene.w, scene.h]
    if job.get("still"):
        write = [job["ffmpeg"], "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{scene.w}x{scene.h}", "-i", "-",
                 "-frames:v", "1", "-update", "1", job["target"]]
        poses = poses[:1]
    else:
        write = [job["ffmpeg"], "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{scene.w}x{scene.h}", "-r", job["rate"],
                 "-i", "-", "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", "-q:v", "9", job["target"]]
    workers = min(max(1, (os.cpu_count() or 2)), 6, len(poses))
    if len(scene.tri) > 400_000:
        workers = min(workers, 2)  # grosse Modelle brauchen viel Speicher
    with subprocess.Popen(write, stdin=subprocess.PIPE, stderr=subprocess.PIPE) as dst:
        if workers > 1 and len(poses) > 5:
            with ProcessPoolExecutor(workers, initializer=begin, initargs=(job,)) as pool:
                for frame in pool.map(one, poses, chunksize=2):
                    dst.stdin.write(frame)
        else:
            for pose in poses:
                dst.stdin.write(one(pose))
        dst.stdin.close()
        err = dst.stderr.read().decode("utf-8", "replace")
    if dst.returncode:
        raise Mangel(f"Das Video konnte nicht geschrieben werden: {err[-300:]}")
    return {"size": size, "frames": len(poses), "triangles": len(scene.tri)}


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        task = json.load(f)
    try:
        answer = film(task)
    except Mangel as e:
        answer = {"error": str(e)}
    except MemoryError:
        answer = {"error": "Der Speicher reicht nicht. Kleineres --groesse nehmen oder das Modell vereinfachen."}
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(answer, f, ensure_ascii=False)
