"""Laeuft in der eigenen Umgebung ~/.videoschnitt mit OpenCV und Schrifterkennung.

Aufruf: bildkern.py AUFGABE auftrag.json ergebnis.json
"""
import difflib
import json
import re
import subprocess
import sys

import cv2
import numpy as np


def frame_at(job, t, width):
    h = round(width * job["height"] / job["width"] / 2) * 2
    raw = subprocess.run([job["ffmpeg"], "-v", "error", "-nostdin", "-ss", f"{t:.3f}", "-i", job["video"],
                          "-frames:v", "1", "-vf", f"scale={width}:{h}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout
    return np.frombuffer(raw, np.uint8).reshape(h, width, 3) if len(raw) == h * width * 3 else None


def stream(job, step, width):
    h = round(width * job["height"] / job["width"] / 2) * 2
    size = h * width * 3
    cmd = [job["ffmpeg"], "-v", "error", "-nostdin", "-i", job["video"], "-an", "-vf",
           f"fps=1/{step}:start_time=0:round=down,scale={width}:{h}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=size) as p:
        i = 0
        while True:
            raw = p.stdout.read(size)
            if len(raw) < size:
                break
            yield i * step, np.frombuffer(raw, np.uint8).reshape(h, width, 3)
            i += 1


def cut(img, area):
    h, w = img.shape[:2]
    x, y, aw, ah = area
    return img[int(y * h):max(int(y * h) + 8, int((y + ah) * h)), int(x * w):max(int(x * w) + 8, int((x + aw) * w))]


# ------------------------------------------------------------ Facecam

def border(profile, start, way, median):
    """Sucht vom Gesicht nach aussen die Kante, die im Bild stehen bleibt."""
    best, where = 0.0, None
    i = start
    while 1 <= i < len(profile) - 1:
        if profile[i] > best:
            best, where = profile[i], i
        i += way
    return where if best > max(12.0, 3.5 * median) else None


def face_camera(job):
    width = 1280
    frames = [f for f in (frame_at(job, t, width) for t in job["times"]) if f is not None]
    if not frames:
        return {"found": False}
    h, w = frames[0].shape[:2]
    finder = cv2.FaceDetectorYN.create(job["model"], "", (w, h), 0.7, 0.3, 50)
    spots = []
    for n, img in enumerate(frames):
        _, faces = finder.detect(img)
        for one in faces if faces is not None else []:
            x, y, fw, fh = (float(v) for v in one[:4])
            spots.append((n, x + fw / 2, y + fh / 2, fw, fh))
    clusters = []
    for s in spots:
        for c in clusters:
            cx, cy, size = (np.median([p[k] for p in c]) for k in (1, 2, 3))
            if abs(s[1] - cx) < size * 1.2 and abs(s[2] - cy) < size * 1.2 and 0.5 < s[3] / size < 2:
                c.append(s)
                break
        else:
            clusters.append([s])
    if not clusters:
        return {"found": False}
    best = max(clusters, key=lambda c: len({p[0] for p in c}))
    share = len({p[0] for p in best}) / len(frames)
    if share < 0.35:
        return {"found": False, "faces_seen": len(spots), "share": round(share, 2)}
    cx, cy, fw, fh = (float(np.median([p[k] for p in best])) for k in (1, 2, 3, 4))
    if fw > 0.28 * w:
        return {"found": True, "whole_picture": True, "share": round(share, 2),
                "face": [round(v, 3) for v in (max(0, cx / w - fw / w / 2), max(0, cy / h - fh / h / 2), fw / w, fh / h)]}
    # Rahmen der Facecam: Kanten, die in allen Bildern an derselben Stelle liegen
    gray = [cv2.GaussianBlur(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), (3, 3), 0).astype(np.int16) for f in frames]
    dx = np.min([np.abs(np.diff(g, axis=1)) for g in gray[:12]], axis=0) if len(gray) < 4 else \
        np.percentile([np.abs(np.diff(g, axis=1)) for g in gray[:12]], 30, axis=0)
    dy = np.percentile([np.abs(np.diff(g, axis=0)) for g in gray[:12]], 30, axis=0)
    y0, y1 = max(0, int(cy - fh * 0.9)), min(h - 1, int(cy + fh * 0.9))
    x0, x1 = max(0, int(cx - fw * 0.9)), min(w - 1, int(cx + fw * 0.9))
    cols = np.mean(dx[y0:y1], axis=0)
    rows = np.mean(dy[:, x0:x1], axis=1)
    reach_x, reach_y = int(fw * 5), int(fh * 3)
    med_c, med_r = float(np.median(cols)), float(np.median(rows))
    left = border(cols[:int(cx)][-reach_x:], len(cols[:int(cx)][-reach_x:]) - int(fw * 0.7), -1, med_c)
    left = None if left is None else left + max(0, int(cx) - reach_x)
    right = border(cols[int(cx):int(cx) + reach_x], int(fw * 0.7), 1, med_c)
    right = None if right is None else right + int(cx)
    top = border(rows[:int(cy)][-reach_y:], len(rows[:int(cy)][-reach_y:]) - int(fh * 0.7), -1, med_r)
    top = None if top is None else top + max(0, int(cy) - reach_y)
    low = border(rows[int(cy):int(cy) + reach_y], int(fh * 0.7), 1, med_r)
    low = None if low is None else low + int(cy)
    guessed = []
    if left is None:
        left = 0 if cx < fw * 3 else cx - fw * 2
        guessed.append("links")
    if right is None:
        right = w if w - cx < fw * 3 else cx + fw * 2
        guessed.append("rechts")
    if top is None:
        top = 0 if cy < fh * 1.8 else cy - fh * 1.2
        guessed.append("oben")
    if low is None:
        low = h if h - cy < fh * 2 else cy + fh * 1.5
        guessed.append("unten")
    left, top = max(0, left + (1 if left else 0)), max(0, top + (1 if top else 0))
    right, low = min(w, right), min(h, low)
    cam = [left / w, top / h, (right - left) / w, (low - top) / h]
    return {"found": True, "whole_picture": False, "share": round(share, 2),
            "cam": [round(float(v), 4) for v in cam], "guessed_edges": guessed,
            "face": [round(v, 3) for v in ((cx - fw / 2) / w, (cy - fh / 2) / h, fw / w, fh / h)]}


# ------------------------------------------------------------ Schrift und Vorlagen

def plain(text):
    return re.sub(r"[^a-z0-9äöüß ]+", "", text.lower()).strip()


def like(line, phrase):
    words, want = line.split(), phrase.split()
    best = 0.0
    for i in range(max(1, len(words) - len(want) + 1)):
        best = max(best, difflib.SequenceMatcher(None, " ".join(words[i:i + len(want)]), phrase).ratio())
    glued = phrase.replace(" ", "")
    if len(glued) >= 7 and glued in line.replace(" ", ""):
        best = 1.0
    return best


def read_events(job):
    import logging
    logging.disable(logging.WARNING)
    from rapidocr import RapidOCR
    engine = RapidOCR(params={"Global.use_cls": False, "Det.limit_type": "max", "Det.limit_side_len": job["side"],
                              "Det.box_thresh": 0.6})
    words = [(kind, plain(p), p) for kind, phrases in job["words"].items() for p in phrases]
    hits, looked = [], 0

    def check(t, img):
        nonlocal looked
        looked += 1
        result = engine(cut(img, job["area"]))
        boxes = result.boxes if result.boxes is not None else ()
        for text, sure, box in zip(result.txts or (), result.scores or (), boxes):
            line = plain(text)
            for kind, phrase, shown in words:
                need = 0.9 if len(phrase) <= 6 else 0.82
                if sure >= 0.6 and like(line, phrase) >= need:
                    hits.append({"t": round(t, 2), "type": kind, "word": shown, "read": text,
                                 "box": [int(v) for v in (*np.min(box, axis=0), *np.max(box, axis=0))]})

    for t, img in stream(job, job["step"], 960):
        check(t, img)
    for t in job["extra"]:
        img = frame_at(job, t, 960)
        if img is not None:
            check(t, img)
    hits.sort(key=lambda x: x["t"])
    fixed = fixed_words(job, hits)
    left = [h for h in hits if id(h) not in fixed]
    shown = sorted({h["word"] for h in hits if id(h) in fixed})
    for h in left:
        h.pop("box")
    return {"looked": looked, "hits": left, "fixed": shown}


def fixed_words(job, hits):
    """Steht dieselbe Schrift auch zwischen zwei Funden da, gehoert sie zur Anzeige des Spiels."""
    spots = []
    for h in hits:
        x, y = (h["box"][0] + h["box"][2]) / 2, (h["box"][1] + h["box"][3]) / 2
        for s in spots:
            if s[0]["word"] == h["word"] and abs(s[1] - x) < 60 and abs(s[2] - y) < 15:
                s[3].append(h)
                break
        else:
            spots.append((h, x, y, [h]))
    out = set()
    for first, _, _, group in spots:
        gaps = [(b["t"] - a["t"], a, b) for a, b in zip(group, group[1:]) if b["t"] - a["t"] > 6]
        if group[-1]["t"] - group[0]["t"] < 12:
            continue
        there = seen = 0
        for _, a, b in sorted(gaps, key=lambda g: -g[0])[:6] or [(0, group[0], group[-1])]:
            one, two = frame_at(job, a["t"], 960), frame_at(job, (a["t"] + b["t"]) / 2, 960)
            if one is None or two is None:
                continue
            x0, y0, x1, y1 = a["box"]
            ox, oy = int(job["area"][0] * 960), int(job["area"][1] * one.shape[0])
            # nur der Anfang der Schrift: Zahlen dahinter aendern sich
            x1 = x0 + max(20, int((x1 - x0) * 0.4))
            part = one[oy + y0:oy + y1, ox + x0:ox + x1]
            room = two[max(0, oy + y0 - 6):oy + y1 + 6, max(0, ox + x0 - 6):ox + x1 + 6]
            if min(part.shape[:2]) < 6:
                continue
            seen += 1
            there += float(cv2.matchTemplate(room, part, cv2.TM_CCOEFF_NORMED).max()) > 0.55
        if seen and there / seen >= 0.5:
            out |= {id(h) for h in group}
    return out


def match_events(job):
    small = 960 / job["width"]
    pattern = cv2.imdecode(np.fromfile(job["pattern"], np.uint8), cv2.IMREAD_COLOR)
    if pattern is None:
        return {"error": "Die Vorlage ist kein lesbares Bild."}
    forms = []
    for s in (0.9, 1.0, 1.1):
        p = cv2.resize(pattern, None, fx=small * s, fy=small * s, interpolation=cv2.INTER_AREA)
        if min(p.shape[:2]) >= 8:
            forms.append(p)
    if not forms:
        return {"error": "Die Vorlage ist zu klein."}
    if float(np.std(forms[0])) < 4:
        return {"error": "Die Vorlage ist fast einfarbig, damit findet man nichts."}
    hits, looked = [], 0
    for t, img in stream(job, job["step"], 960):
        looked += 1
        area = cut(img, job["area"])
        best = max((float(cv2.matchTemplate(area, p, cv2.TM_CCOEFF_NORMED).max()) for p in forms
                    if p.shape[0] <= area.shape[0] and p.shape[1] <= area.shape[1]), default=0.0)
        if best >= job["need"]:
            hits.append({"t": round(t, 2), "type": "vorlage", "word": "Vorlage", "read": f"{best:.2f}"})
    return {"looked": looked, "hits": hits}


# ------------------------------------------------------------ Verfolgen

def read_number(job):
    """Liest eine Zahl an fester Stelle, z. B. Platz, Leben, Punkte."""
    import logging
    logging.disable(logging.WARNING)
    from rapidocr import RapidOCR
    engine = RapidOCR(params={"Global.use_cls": False})
    x, y, w, h = job["area"]
    px, py = max(8, round(w * job["width"])), max(8, round(h * job["height"]))
    tall = 96
    wide = max(48, round(px * tall / py / 2) * 2)
    size = wide * tall * 3
    cmd = [job["ffmpeg"], "-v", "error", "-nostdin", "-i", job["video"], "-an", "-vf",
           f"fps=1/{job['step']}:start_time=0:round=down,crop={px}:{py}:{round(x * job['width'])}:{round(y * job['height'])},"
           f"scale={wide}:{tall}:flags=bicubic", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    seen, sheet = [], []

    def look(img):
        """Mehrere Ansichten, die Mehrheit gewinnt: Der Hintergrund hinter der Zahl wechselt staendig."""
        votes = {}
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        bright = cv2.cvtColor(255 - cv2.inRange(gray, 200, 255), cv2.COLOR_GRAY2BGR)
        edge = cv2.copyMakeBorder(img, 8, 8, 24, 24, cv2.BORDER_REPLICATE)
        for view in (edge, cv2.copyMakeBorder(bright, 8, 8, 24, 24, cv2.BORDER_CONSTANT, value=(255, 255, 255))):
            got = engine(view, use_det=False, use_cls=False, use_rec=True)
            for text, sure in zip(got.txts or (), got.scores or ()):
                text = re.sub(r"(?<=\d)[.,'](?=\d{3}(\D|$))", "", text)
                found = re.search(r"\d+", text)
                if found and sure >= 0.7:
                    votes[int(found.group())] = votes.get(int(found.group()), 0) + float(sure)
        return max(votes, key=votes.get) if votes else None

    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=size) as p:
        i = 0
        while True:
            raw = p.stdout.read(size)
            if len(raw) < size:
                break
            img = np.frombuffer(raw, np.uint8).reshape(tall, wide, 3)
            seen.append([round(i * job["step"], 3), look(img)])
            sheet.append(img)
            i += 1
    return {"seen": seen}


def patch_of(img, box):
    x, y, w, h = (int(v) for v in box)
    part = img[max(0, y):y + h, max(0, x):x + w]
    return part.copy() if min(part.shape[:2]) >= 6 else None


def find_again(img, box, patches):
    """Sucht das Objekt rund um die letzte sichere Stelle anhand frueherer Ausschnitte."""
    x, y, w, h = box
    x0, y0 = max(0, int(x - 1.2 * w)), max(0, int(y - 1.2 * h))
    room = img[y0:int(y + 2.2 * h), x0:int(x + 2.2 * w)]
    best = (0.0, None)
    for patch in patches:
        for scale in (0.75, 0.87, 1.0, 1.15, 1.33):
            p = cv2.resize(patch, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
            if p.shape[0] >= room.shape[0] or p.shape[1] >= room.shape[1] or min(p.shape[:2]) < 6:
                continue
            _, value, _, spot = cv2.minMaxLoc(cv2.matchTemplate(room, p, cv2.TM_CCOEFF_NORMED))
            if value > best[0]:
                best = (value, [x0 + spot[0], y0 + spot[1], p.shape[1], p.shape[0]])
    return best


def follow_object(job):
    width = 960
    h = round(width * job["height"] / job["width"] / 2) * 2
    params = cv2.TrackerVit_Params()
    params.net = job["model"]
    tracker = cv2.TrackerVit_create(params)
    x, y, aw, ah = job["area"]
    box = [int(x * width), int(y * h), max(8, int(aw * width)), max(8, int(ah * h))]
    size = h * width * 3
    cmd = [job["ffmpeg"], "-v", "error", "-nostdin", "-ss", f"{job['start']:.3f}", "-t", f"{job['end'] - job['start']:.3f}",
           "-i", job["video"], "-an", "-vf", f"fps={job['rate']}:start_time=0,scale={width}:{h}", "-f", "rawvideo",
           "-pix_fmt", "bgr24", "-"]
    points, lost, weak, before, repaired = [], None, 0, None, 0
    size_now, good, patches = None, list(box), []
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=size) as p:
        i = 0
        while True:
            raw = p.stdout.read(size)
            if len(raw) < size:
                break
            img = np.frombuffer(raw, np.uint8).reshape(h, width, 3)
            t = job["start"] + i / job["rate"]
            small = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2HSV), (64, 36))
            look = cv2.normalize(cv2.calcHist([small], [0, 1], None, [16, 8], [0, 180, 0, 256]), None).flatten()
            # Bildwechsel: dahinter ist es ein anderes Bild, die Spur endet hier
            if before is not None and cv2.compareHist(before, look, cv2.HISTCMP_CORREL) < 0.4:
                lost = {"t": round(t, 2), "why": "Bildwechsel"}
                break
            before = look
            if i == 0:
                tracker.init(img, tuple(box))
                sure = 1.0
                patches = [p for p in [patch_of(img, box)] if p is not None]
                size_now = np.array(box[2:], float)
            else:
                ok, box = tracker.update(img)
                sure = float(tracker.getTrackingScore()) if ok else 0.0
                ratio = np.array(box[2:], float) / size_now
                far = np.hypot(box[0] + box[2] / 2 - good[0] - good[2] / 2, box[1] + box[3] / 2 - good[1] - good[3] / 2)
                # Objekte wachsen nicht schlagartig: dann hat sich der Kasten an etwas anderem festgehalten
                if ratio.max() > 1.45 or ratio.min() < 0.6 or far > 1.5 * size_now.max() or sure < job["need"]:
                    value, found = find_again(img, good, patches)
                    if value > 0.6:
                        box, sure = found, value
                        tracker.init(img, tuple(box))
                        repaired += 1
                    else:
                        box, sure = list(good), 0.0
                else:
                    size_now += 0.06 * (np.array(box[2:], float) - size_now)
                    if sure > 0.55 and i % max(1, job["rate"] // 3) == 0:
                        new = patch_of(img, box)
                        if new is not None:
                            patches = patches[:1] + patches[-3:][1 if len(patches) > 3 else 0:] + [new]
            if sure >= job["need"]:
                good = [int(v) for v in box]
            weak = weak + 1 if sure < job["need"] else 0
            if weak >= max(3, job["rate"] // 3):
                lost = {"t": round(t - weak / job["rate"], 2), "why": "aus den Augen verloren"}
                points = points[:-weak + 1] if weak > 1 else points
                break
            bx, by, bw, bh = box
            points.append([round(t, 3), round((bx + bw / 2) / width, 4), round((by + bh / 2) / h, 4),
                           round(bw / width, 4), round(bh / h, 4), round(sure, 2)])
            i += 1
        p.kill()
    if len(points) < 2:
        return {"error": "Das Objekt liess sich nicht verfolgen. Den Bereich enger um das Objekt legen."}
    # Zittern glaetten, Anfang und Ende bleiben stehen
    data = np.array(points)
    n = 3 if job["rate"] <= 12 else 5
    pad = np.pad(data[:, 1:5], ((n // 2, n // 2), (0, 0)), mode="edge")
    data[:, 1:5] = np.stack([np.convolve(pad[:, k], np.ones(n) / n, mode="valid") for k in range(4)], axis=1)
    return {"points": [[round(float(v), 4) for v in row] for row in data], "lost": lost, "repaired": repaired}


# ------------------------------------------------------------ Freistellen

def cut_out(job):
    """Trennt Personen vom Hintergrund, Bild fuer Bild mit Gedaechtnis gegen Flackern."""
    import onnxruntime
    session = onnxruntime.InferenceSession(job["model"], providers=["CPUExecutionProvider"])
    x, y, aw, ah = job["area"]
    w = round(job["width"] * aw * job["scale"] / 2) * 2
    h = round(job["height"] * ah * job["scale"] / 2) * 2
    size = w * h * 3
    read = [job["ffmpeg"], "-v", "error", "-nostdin", "-ss", f"{job['start']:.3f}", "-t", f"{job['end'] - job['start']:.3f}",
            "-i", job["video"], "-an", "-vf", f"fps={job['rate']}:start_time=0,crop=iw*{aw}:ih*{ah}:iw*{x}:ih*{y},scale={w}:{h}",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    write = [job["ffmpeg"], "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{w}x{h}", "-r", str(job["rate"]),
             "-i", "-", "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", "-q:v", "11", job["target"]]
    memory = [np.zeros([1, 1, 1, 1], np.float32)] * 4
    ratio = np.array([min(1.0, 512 / max(w, h))], np.float32)
    n, covered = 0, []
    with subprocess.Popen(read, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=size) as src, \
            subprocess.Popen(write, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL) as dst:
        while True:
            raw = src.stdout.read(size)
            if len(raw) < size:
                break
            img = np.frombuffer(raw, np.uint8).reshape(h, w, 3).astype(np.float32) / 255
            names = ("r1i", "r2i", "r3i", "r4i")
            front, alpha, *memory = session.run(None, {"src": img.transpose(2, 0, 1)[None], "downsample_ratio": ratio,
                                                       **dict(zip(names, memory))})
            covered.append(float(alpha.mean()))
            out = np.concatenate([front[0], alpha[0]], axis=0).transpose(1, 2, 0)
            dst.stdin.write((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes())
            n += 1
        dst.stdin.close()
    if not n:
        return {"error": "In diesem Zeitraum gibt es kein Bild."}
    return {"frames": n, "covered": round(float(np.mean(covered)), 3), "size": [w, h]}


if __name__ == "__main__":
    with open(sys.argv[2], encoding="utf-8") as f:
        task = json.load(f)
    answer = {"gesicht": face_camera, "schrift": read_events, "zahl": read_number, "vorlage": match_events, "spur": follow_object, "freistellen": cut_out}[sys.argv[1]](task)
    with open(sys.argv[3], "w", encoding="utf-8") as f:
        json.dump(answer, f, ensure_ascii=False)
