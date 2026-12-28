"""Step 2a. Find the table grid on each scanned page and cut out the digit glyphs."""

from pathlib import Path

import numpy as np
import pymupdf
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
MONTHS = [
    "january", "february", "march", "april", "may", "june",
    "july", "august", "september", "october", "november", "december",
]
WIDTH = 2400
GLYPH = (24, 16)


def pages():
    """Yield (key, pdf path, page index). Key is YYYY-MM, or YYYY-00 for a yearly table."""
    for year in range(2021, 2025):
        for index in range(13):
            yield f"{year}-{(index + 1) % 13:02d}", RAW / f"crime-statistics-{year}.pdf", index
    yield "2025-00", RAW / "crime-statistics-january-december-2025.pdf", 0
    for year in (2025, 2026):
        for number, name in enumerate(MONTHS, 1):
            path = RAW / f"crime-statistics-{name}-{year}.pdf"
            if not path.exists():
                path = RAW / f"crime-statistics-{name[:3]}-{year}.pdf"
            if path.exists():
                # September 2025 holds the same table twice; the second scan is straighter.
                yield f"{year}-{number:02d}", path, (1 if (year, number) == (2025, 9) else 0)


def load(path, index, turn=0):
    page = pymupdf.open(path)[index]
    scale = WIDTH / max(page.rect.width, page.rect.height)
    pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csGRAY)
    image = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.stride)[:, : pix.width]
    image = image.astype(np.float32)
    if image.shape[0] > image.shape[1]:
        # One portrait scan (June 2025) is turned the other way.
        image = np.rot90(image, 1 if "jun-2025" in path.name else -1)
    return image


def ink(image):
    background = ndi.uniform_filter(ndi.maximum_filter(image[::4, ::4], 9), 9)
    background = np.kron(background, np.ones((4, 4), np.float32))[: image.shape[0], : image.shape[1]]
    background = np.pad(
        background,
        [(0, image.shape[0] - background.shape[0]), (0, image.shape[1] - background.shape[1])],
        mode="edge",
    )
    return image < background * 0.74


def skew(mask):
    ys, xs = np.nonzero(ndi.binary_opening(mask, np.ones((1, 45))))
    best = (0, 0)
    for angle in np.arange(-0.035, 0.0351, 0.0005):
        hist = np.bincount((ys - xs * angle + 200).astype(int).clip(0))
        best = max(best, (float((hist.astype(float) ** 2).sum()), angle))
    return best[1]


def peaks(profile, floor):
    labels, count = ndi.label(profile > floor)
    return [float(c[0]) for c in ndi.center_of_mass(profile, labels, range(1, count + 1))]


def merge(values, gap):
    out = []
    for value in values:
        if out and value - out[-1][-1] < gap:
            out[-1].append(value)
        else:
            out.append([value])
    return [float(np.mean(group)) for group in out]


def table(image):
    """Return the cleaned ink mask plus 19 row lines and 19 column lines."""
    angle = skew(ink(image))
    image = ndi.rotate(image, np.degrees(angle), reshape=False, order=1, cval=255)
    mask = ink(image)
    # Horizontal and vertical lines can lean by different amounts, so shear the verticals too.
    vertical = ndi.binary_opening(mask, np.ones((40, 1)))
    ys, xs = np.nonzero(vertical)
    best = (0, 0)
    for lean in np.arange(-0.02, 0.0201, 0.0005):
        hist = np.bincount((xs - ys * lean + 100).astype(int).clip(0))
        best = max(best, (float((hist.astype(float) ** 2).sum()), lean))
    image = ndi.affine_transform(
        image, [[1, 0], [best[1], 1]], order=1, cval=255
    )
    mask = ink(image)
    vertical = ndi.binary_opening(mask, np.ones((40, 1)))
    horizontal = ndi.binary_opening(mask, np.ones((1, 45)))
    rows = merge(peaks(horizontal.sum(1), image.shape[1] * 0.18), 12)
    cols = merge(peaks(vertical.sum(0), image.shape[0] * 0.18), 14)
    lines = ndi.binary_dilation(vertical, np.ones((3, 5))) | ndi.binary_dilation(horizontal, np.ones((5, 3)))
    return image, mask & ~lines, rows, cols


# Column widths as a share of the table, in the two layouts the source uses.
LAYOUTS = np.array([
    [251, 102, 109, 97, 95, 66, 138, 141, 97, 108, 77, 83, 75, 117, 118, 127, 89, 97],
    [249, 102, 109, 97, 95, 66, 138, 141, 97, 108, 87, 94, 83, 117, 118, 127, 89, 109],
    [266, 110, 116, 105, 104, 71, 151, 153, 106, 116, 88, 114, 81, 136, 128, 138, 97, 121],
], float)


def pick_columns(cols):
    best = (9, None)
    for start in range(len(cols) - 18):
        window = np.array(cols[start : start + 19])
        share = np.diff(window) / (window[-1] - window[0])
        error = min(np.abs(share - w / w.sum()).sum() for w in LAYOUTS)
        best = min(best, (error, start))
    if best[0] > 0.12:
        raise ValueError(f"column layout not recognised ({best[0]:.3f})")
    return np.array(cols[best[1] : best[1] + 19])


def pick_rows(rows):
    """Faint lines go missing, so fit 19 evenly spaced lines through the ones we have."""
    rows = np.array(rows)
    gaps = np.diff(rows)
    pitch = np.median(gaps[(gaps > 50) & (gaps < 75)])
    best = (-1, None)
    for bottom in rows:
        index = np.round((bottom - rows) / pitch)
        near = (np.abs(bottom - rows - index * pitch) < 9) & (index >= 0) & (index <= 18)
        if near.sum() >= 6 and near.sum() > best[0]:
            slope, offset = np.polyfit(index[near], rows[near], 1)
            best = (near.sum(), offset + slope * np.arange(18, -1, -1))
    return best[1]


def normalise(patch):
    height, width = patch.shape
    scale = min(GLYPH[0] / height, GLYPH[1] / width)
    grid_y = (np.arange(GLYPH[0]) + 0.5) / scale - 0.5
    grid_x = (np.arange(GLYPH[1]) + 0.5 - GLYPH[1] / 2) / scale + width / 2 - 0.5
    yy, xx = np.meshgrid(grid_y, grid_x, indexing="ij")
    return ndi.map_coordinates(patch.astype(np.float32), [yy, xx], order=1, cval=0)


def split_cell(cell):
    """Cut one table cell into digits. The threshold adapts to how faded the ink is."""
    paper = np.percentile(cell, 80)
    dark = np.sort(cell, axis=None)[: max(12, cell.size // 200)].mean()
    if paper - dark < 25:
        return []
    level = ((paper - cell) / (paper - dark)).clip(0, 1)
    mask = level > 0.38
    labels, count = ndi.label(mask, np.ones((3, 3)))
    parts = []
    for number, box in enumerate(ndi.find_objects(labels), 1):
        top, bottom, left, right = box[0].start, box[0].stop, box[1].start, box[1].stop
        # Leftovers of the table lines hug the border of the cell; digits never do.
        rule = (left <= 1 or right >= cell.shape[1] - 1) and right - left < 9
        rule |= (top <= 1 or bottom >= cell.shape[0] - 1) and bottom - top < 9
        if (labels[box] == number).sum() < 9 or rule:
            continue
        parts.append([left, right, top, bottom])
    parts.sort()
    joined = []
    for part in parts:
        last = joined[-1] if joined else None
        if last and min(last[1], part[1]) - max(last[0], part[0]) >= 0.35 * min(
            last[1] - last[0], part[1] - part[0]
        ):
            last[:] = [min(last[0], part[0]), max(last[1], part[1]),
                       min(last[2], part[2]), max(last[3], part[3])]
        else:
            joined.append(part)
    if not joined:
        return []
    tallest = max(b - t for _, _, t, b in joined)
    out = []
    for left, right, top, bottom in joined:
        if bottom - top < 0.6 * tallest or bottom - top < 12:
            continue
        width, height = right - left, bottom - top
        cuts = [0, width]
        if width / height > 0.95:
            # Two digits touch: cut where the column of ink is thinnest.
            pieces = max(2, round(width / height / 0.68))
            ink_by_x = level[top:bottom, left:right].sum(0)
            cuts = [0]
            for k in range(1, pieces):
                centre = width * k / pieces
                span = np.arange(max(1, int(centre - 5)), min(width - 1, int(centre + 6)))
                cuts.append(int(span[np.argmin(ink_by_x[span])]))
            cuts.append(width)
        cuts = sorted(set(cuts))
        for a, b in zip(cuts, cuts[1:]):
            patch = level[top:bottom, left + a : left + b]
            out.append((left + a, (b - a) / height, normalise(patch)))
    return out


def glyphs(image, rows, cols):
    """Return (row, column, x, width/height, picture) for each digit.

    Rows run from -2 to 19, two spare on each side, so a table that was located a
    line or two off can still be aligned later with the help of the printed totals.
    """
    pitch = np.diff(rows).mean()
    out = []
    for r in range(-2, 20):
        top = int(round(rows[0] + r * pitch))
        for c in range(17):
            cell = image[max(0, top + 5) : int(top + pitch - 7), int(cols[c + 1]) + 6 : int(cols[c + 2]) - 7]
            if cell.shape[0] > 25:
                out += [(r, c, *piece) for piece in split_cell(cell)]
    return out


def read(job):
    key, path, index = job
    image, _, rows, cols = table(load(path, index))
    return key, glyphs(image, pick_rows(rows), pick_columns(cols))
