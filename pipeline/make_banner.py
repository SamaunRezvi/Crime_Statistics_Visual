"""Draw the two animated 3D pictures of the README from the merged data. Writes docs/*.svg.

GitHub blocks scripts inside images, so every frame is projected here and stored as SVG animation.
"""

import json
from math import cos, pi, radians, sin
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = json.loads((ROOT / "public" / "data" / "analysis.json").read_text(encoding="utf-8"))
FONT = "'Times New Roman', Times, Tinos, serif"
INTRO = 3.2  # seconds until all bars stand
TURN = 18  # seconds for one swing of the camera
FRAMES = 24


class Camera:
    def __init__(self, x, y, pitch, low, high):
        self.x, self.y = x, y
        self.rise, self.tilt = cos(radians(pitch)), sin(radians(pitch))
        middle, reach = (low + high) / 2, (high - low) / 2
        # Yaw stays inside one quarter turn, so the drawing order of the boxes never changes.
        self.yaws = [radians(middle - reach * cos(2 * pi * k / FRAMES)) for k in range(FRAMES + 1)]

    def at(self, point, k=0):
        x, y, z = point
        yaw = self.yaws[k]
        return (self.x + x * cos(yaw) - y * sin(yaw),
                self.y + (x * sin(yaw) + y * cos(yaw)) * self.tilt - z * self.rise)

    def path(self, corners, k=0):
        return " ".join(f"{a:.1f},{b:.1f}" for a, b in (self.at(c, k) for c in corners))


def faces(x, y, w, d, h, z=0):
    """The three sides of a box that this camera can see: right, front, top."""
    a, b, t = x + w, y + d, z + h
    return ([(a, y, z), (a, b, z), (a, b, t), (a, y, t)],
            [(x, b, z), (a, b, z), (a, b, t), (x, b, t)],
            [(x, y, t), (a, y, t), (a, b, t), (x, b, t)])


def turning(camera, corners):
    frames = ";".join(camera.path(corners, k) for k in range(FRAMES + 1))
    return f'<animate attributeName="points" begin="{INTRO}s" dur="{TURN}s" repeatCount="indefinite" values="{frames}"/>'


def box(camera, x, y, w, d, h, colors, start=None):
    out = []
    for full, flat, color in zip(faces(x, y, w, d, h), faces(x, y, w, d, 0), colors):
        grow = ""
        if start is not None:
            a, b = camera.path(flat), camera.path(full)
            grow = (f'<animate attributeName="points" dur="{INTRO}s" values="{a};{a};{b};{b}" '
                    f'keyTimes="0;{start:.3f};{start + 0.2:.3f};1"/>')
        out.append(f'<polygon points="{camera.path(full)}" fill="{color}">{grow}{turning(camera, full)}</polygon>')
    return "".join(out)


def following(camera, point, dx=0, dy=0):
    """Text or groups that stay attached to a point in the turning scene."""
    spots = [camera.at(point, k) for k in range(FRAMES + 1)]
    frames = ";".join(f"{a + dx:.1f},{b + dy:.1f}" for a, b in spots)
    x, y = spots[0]
    return (f'transform="translate({x + dx:.1f},{y + dy:.1f})"',
            f'<animateTransform attributeName="transform" type="translate" begin="{INTRO}s" dur="{TURN}s" '
            f'repeatCount="indefinite" values="{frames}"/>')


def mix(a, b, t):
    pair = zip((int(a[i : i + 2], 16) for i in (1, 3, 5)), (int(b[i : i + 2], 16) for i in (1, 3, 5)))
    return "#" + "".join(f"{round(p + (q - p) * t):02x}" for p, q in pair)


def shades(top):
    return mix(top, "#071528", 0.55), mix(top, "#071528", 0.3), top


def banner():
    totals = [row[DATA["columns"].index("total_cases")] for row in DATA["national"]]
    months = DATA["months"]
    quiet = months.index("2024-08")
    model = DATA["counterfactual"]["total_cases"]
    expected = model["expected"][model["months"].index("2024-08")]
    step, row, width, depth = 34, 50, 23, 23
    camera = Camera(742, 112, 43, 9, 33)
    height = lambda cases: cases / 18896 * 82
    low, high = min(totals), max(totals)
    body = []

    floor = [(-14, -14, 0), (12 * step + 6, -14, 0), (12 * step + 6, 6 * row - 8, 0), (-14, 6 * row - 8, 0)]
    body.append(f'<polygon points="{camera.path(floor)}" fill="#14305a" fill-opacity=".55" stroke="#3d6296" stroke-opacity=".7">{turning(camera, floor)}</polygon>')
    ghost = ""
    for i, cases in enumerate(totals):
        year, month = divmod(i, 12)
        x, y = month * step, year * row
        tone = "#f47230" if i == quiet else mix("#1d5fb4", "#8cc4ff", ((cases - low) / (high - low)) ** 1.6)
        body.append(box(camera, x, y, width, depth, height(cases), shades(tone), 0.02 + 0.75 * i / len(totals)))
        if i == quiet:
            for side in faces(x, y, width, depth, height(expected) - height(cases), height(cases)):
                ghost += (f'<polygon points="{camera.path(side)}" fill="#ffd9c2" fill-opacity=".13" stroke="#ffc9a8" '
                          f'stroke-width="1.3" stroke-dasharray="4 3">{turning(camera, side)}</polygon>')
            top = (x + width / 2, y + depth / 2, height(expected))
    ghost += '<animate attributeName="opacity" dur="3.6s" values="0;0;1" keyTimes="0;.85;1"/>'
    for year in range(6):
        place, move = following(camera, (-32, year * row + depth / 2, 0), 0, 6)
        body.append(f'<text {place} text-anchor="end" font-size="15" fill="#b9d2f0">{2021 + year}{move}</text>')
    for month, name in ((0, "Jan"), (3, "Apr"), (6, "Jul"), (9, "Oct")):
        place, move = following(camera, (month * step + width / 2, 6 * row - 4, 0), 0, 17)
        body.append(f'<text {place} text-anchor="middle" font-size="15" fill="#b9d2f0">{name}{move}</text>')
    place, move = following(camera, top)
    note = (f'<g {place}>{move}<path d="M0 0V-44" stroke="#ffc9a8" stroke-width="1.4"/>'
            '<rect x="-83" y="-84" width="166" height="42" rx="5" fill="#0b1c35" fill-opacity=".92" stroke="#f47230"/>'
            '<text text-anchor="middle" y="-67" font-size="15" font-weight="700" fill="#fff">August 2024</text>'
            f'<text text-anchor="middle" y="-50" font-size="14" fill="#ffd9c2">{totals[quiet]:,} of {expected:,.0f} expected</text></g>')
    label = (f"Turning 3D chart of registered cases per month, January 2021 to November 2026. "
             f"August 2024 stands out with {totals[quiet]:,} cases against about {expected:,.0f} expected")
    text = f'''<g fill="#fff">
<text x="56" y="112" font-size="17" fill="#9cc7f7">Bangladesh Police crime statistics, 2021-2026</text>
<text font-size="51" font-weight="700" letter-spacing="-.8"><tspan x="54" y="172">The month the</tspan><tspan x="54" y="224">case books</tspan><tspan x="54" y="276">went quiet</tspan></text>
<text font-size="19" fill="#d3e3f6"><tspan x="56" y="320">{sum(totals):,} registered cases, {len(totals)} months,</tspan><tspan x="56" y="345">{len(DATA["units"])} police units, {len(DATA["crimes"])} crime types</tspan></text></g>'''
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="440" viewBox="0 0 1200 440" role="img" aria-label="{label}" font-family="{FONT}">
<defs><linearGradient id="sky" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#0a1830"/><stop offset="1" stop-color="#16386a"/></linearGradient></defs>
<rect width="1200" height="440" rx="14" fill="url(#sky)"/>
{"".join(body)}<g>{ghost}{note}</g>{text}</svg>'''


def pipeline():
    steps = [("Download", "28 scanned PDFs"), ("Read", "71 monthly tables"), ("Prove", "53 sums per table"),
             ("Analyse", "5 forecast models"), ("Publish", "12 live charts")]
    camera = Camera(0, 0, 32, 24, 46)
    out, gap = [], 232
    path = f"M136 128H{136 + gap * 4}"
    out.append(f'<path d="{path}" stroke="#4f7fbd" stroke-width="2.5" stroke-dasharray="3 8" stroke-linecap="round"><animate attributeName="stroke-dashoffset" dur="1.4s" values="22;0" repeatCount="indefinite"/></path>')
    for n, (name, detail) in enumerate(steps):
        cx = 136 + gap * n
        camera.x, camera.y = cx, 128
        plates = ""
        # Three stacked plates per step; the one that carries the proof is orange, as in the banner.
        for level in range(3):
            tone = "#f47230" if n == 2 else mix("#2f7fdc", "#8cc4ff", level / 2)
            for side, color in zip(faces(-34, -34, 68, 68, 11, level * 20), shades(mix(tone, "#ffffff", 0.08 * level))):
                plates += f'<polygon points="{camera.path(side)}" fill="{color}">{turning(camera, side)}</polygon>'
        lift = f'<animateTransform attributeName="transform" type="translate" dur="5s" begin="{-n}s" repeatCount="indefinite" calcMode="spline" keyTimes="0;.12;.3;1" keySplines=".3 0 .3 1;.3 0 .3 1;0 0 1 1" values="0,0;0,-12;0,0;0,0"/>'
        out.append(f'<ellipse cx="{cx}" cy="138" rx="62" ry="30" fill="#050d1c" opacity=".45"/><g>{lift}{plates}</g>'
                   f'<text x="{cx}" y="204" text-anchor="middle" font-size="23" font-weight="700" fill="#fff">{name}</text>'
                   f'<text x="{cx}" y="228" text-anchor="middle" font-size="17" fill="#c5daf3">{detail}</text>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="256" viewBox="0 0 1200 256" role="img" aria-label="Pipeline in five steps: download 28 scanned PDFs, read 71 monthly tables, prove them against 53 printed sums each, analyse, publish 12 live charts" font-family="{FONT}">
<rect width="1200" height="256" rx="14" fill="#0e2140"/>
{"".join(out)}</svg>'''


if __name__ == "__main__":
    target = ROOT / "docs"
    target.mkdir(exist_ok=True)
    for name, drawing in (("readme-hero.svg", banner()), ("readme-pipeline.svg", pipeline())):
        (target / name).write_text(drawing + "\n", encoding="utf-8", newline="\n")
        print(name, len(drawing) // 1024, "KB")
