"""Measure the colour of every square of chocolate in the two photos.

Each photo has three bars side by side on white paper, and each bar has
8 rows of 3 squares, so there are 72 squares per photo. For each photo:

  1. Find the paper and white-balance against it.
  2. Find each bar, then find its grooves to locate the 24 squares.
  3. Take the median colour of the middle of each square, in OKLab.

Rows are matched to the recipe by lightness (lightest = row 1), so it
doesn't matter which way up the bars are.

Reads   photos/*.jpg, data/recipes.csv
Writes  data/squares.csv           one row per square
        charts/squares_*.jpg       where each colour was taken from
"""

import csv
import os

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

import oklab

HERE = os.path.dirname(os.path.abspath(__file__))

# batch, photo, and which end of the photo the dark row is at
PHOTOS = [
    (1, "batch_1.jpg", "bottom"),
    (2, "batch_2.jpg", "top"),
]

DARK_COCOA_MASS = 71.0  # % cocoa mass of the dark chocolate (the white has none)
BARS = 3                # bars per photo
ROWS, COLS = 8, 3       # squares per bar
PATCH = 0.40            # width of the sampled patch, as a fraction of a square
PAPER = 0.9             # what the paper is white-balanced to (linear light)
SMALL = 8               # photos are shrunk by this much to find the bars
GROOVES = 4             # ...and by this much to find the grooves


def load_recipes():
    """Cocoa mass concentration (%) of each row of each batch, lightest row first."""
    cocoa = {}
    with open(os.path.join(HERE, "data", "recipes.csv")) as f:
        for r in csv.DictReader(f):
            white, dark = float(r["white_g"]), float(r["dark_g"])
            cocoa.setdefault(int(r["batch"]), []).append(round(DARK_COCOA_MASS * dark / (white + dark), 2))
    return cocoa


def shrink(rgb):
    h, w, _ = rgb.shape
    im = Image.fromarray((rgb * 255).round().astype(np.uint8))
    return np.asarray(im.resize((w // SMALL, h // SMALL)), np.float64) / 255.0


def saturation(rgb):
    mx, mn = rgb.max(2), rgb.min(2)
    return np.where(mx > 1e-6, (mx - mn) / (mx + 1e-6), 0.0)


def chocolate_mask(small):
    """Chocolate is either coloured (white chocolate is a pale yellow) or
    dark. The paper is neither."""
    value, sat = small.max(2), saturation(small)
    paper_sat = np.median(sat[value > 0.6])
    return (sat > max(0.07, paper_sat * 3)) | (value < 0.5)


def paper_colour(small, mask):
    """Median colour of the paper, in linear light."""
    paper = small[~mask]
    bright = paper[paper.max(1) > 0.6]  # drop shadows and specks
    return np.median(oklab.srgb_to_linear(bright), axis=0)


def split_bars(mask):
    """Cut the photo into one vertical strip per bar. Returns (left, right)
    for each strip, in shrunken pixels."""
    filled = mask.sum(0) > 0.2 * mask.sum(0).max()
    edges = np.flatnonzero(np.diff(np.r_[0, filled.astype(int), 0]))
    runs = sorted(zip(edges[::2], edges[1::2]), key=lambda r: r[0] - r[1])[:BARS]
    assert len(runs) == BARS, f"expected {BARS} bars side by side, found {len(runs)}"
    runs.sort()
    cuts = [0] + [(runs[i][1] + runs[i + 1][0]) // 2 for i in range(BARS - 1)] + [mask.shape[1]]
    return list(zip(cuts[:-1], cuts[1:]))


def find_bar(small):
    """Corners of the bar (top left, top right, bottom right, bottom left)
    in a strip that has been turned so the bar lies on its side with the
    dark row on the left. Uses PCA, so a slight tilt is fine."""
    mask = ndimage.binary_fill_holes(chocolate_mask(small))
    labels, n = ndimage.label(mask)
    if n > 1:  # keep the biggest blob only
        sizes = ndimage.sum(np.ones_like(labels), labels, range(1, n + 1))
        mask = ndimage.binary_fill_holes(labels == np.argmax(sizes) + 1)

    ys, xs = np.where(mask)
    pts = np.column_stack([xs, ys]).astype(float)
    centre = pts.mean(0)
    _, vecs = np.linalg.eigh((pts - centre).T @ (pts - centre))
    axes = vecs[:, ::-1]  # long axis first
    proj = (pts - centre) @ axes
    (u0, v0), (u1, v1) = proj.min(0), proj.max(0)
    corners = np.array([[u0, v0], [u1, v0], [u1, v1], [u0, v1]]) @ axes.T + centre

    total, diff = corners.sum(1), corners[:, 0] - corners[:, 1]
    tl, tr = corners[np.argmin(total)], corners[np.argmax(diff)]
    br, bl = corners[np.argmax(total)], corners[np.argmin(diff)]
    if np.linalg.norm(tr - tl) < np.linalg.norm(bl - tl):  # long edge along the top
        tl, tr, br, bl = tr, br, bl, tl

    def point(u, v):
        top, bottom = tl + u * (tr - tl), bl + u * (br - bl)
        return top + v * (bottom - top)

    # The blob can include a sliver of shadow or paper. Straighten the bar
    # out and trim the box back to where the chocolate actually ends.
    w, h = 800, 300
    U, V = np.meshgrid(np.linspace(0, 1, w), np.linspace(0, 1, h))
    sx, sy = np.moveaxis(point(U[..., None], V[..., None]), -1, 0)
    flat = np.dstack([ndimage.map_coordinates(small[..., c], [sy, sx], order=1, mode="nearest") for c in range(3)])
    value, sat = flat.max(2), saturation(flat)
    middle = slice(h // 3, 2 * h // 3)
    left = np.flatnonzero(value[middle].mean(0) < 0.6)[0]    # the dark end: paper to chocolate
    right = np.flatnonzero(sat[middle].mean(0) > 0.06)[-1]   # the white end is still coloured
    brown = slice(int(left + 0.1 * (right - left)), int(left + 0.7 * (right - left)))
    dark = np.flatnonzero(value[:, brown].mean(1) < 0.6)
    u0, u1, v0, v1 = left / w, (right + 1) / w, dark[0] / h, (dark[-1] + 1) / h
    return np.array([point(u0, v0), point(u1, v0), point(u1, v1), point(u0, v1)])


def even_grid(corners):
    """Centres of an even ROWS x COLS grid laid over the bar: a first
    guess at where the squares are."""
    tl, tr, br, bl = corners
    centres = []
    for j in range(COLS):
        for i in range(ROWS):
            u, v = (i + 0.5) / ROWS, (j + 0.5) / COLS
            top, bottom = tl + u * (tr - tl), bl + u * (br - bl)
            centres.append(top + v * (bottom - top))
    return np.array(centres)


def fit_lines(profile, origin, n, start, period):
    """Slide and stretch n + 1 evenly spaced lines until they sit on the
    peaks of `profile`. `profile` starts at pixel `origin`; `start` and
    `period` are first guesses."""
    line = ndimage.gaussian_filter1d(profile, 0.08 * period)
    pos = np.arange(len(line)) + origin + 0.5
    best = (-1.0, start, period)
    for q in period * np.linspace(0.9, 1.1, 41):
        for s in start + period * np.linspace(-0.45, 0.45, 91):
            score = np.interp(s + q * np.arange(n + 1), pos, line, left=0, right=0).sum()
            if score > best[0]:
                best = (score, s, q)
    return best[1] + best[2] * np.arange(n + 1)


def square_centres(edges, xs, ys, cell_w, cell_h):
    """Centre of every square of one bar, from where its grooves are.

    The bars are at a slight angle in the photos, so the rows aren't
    perfectly regular and an even grid drifts onto the bevelled edges of
    some squares. Instead, evenly spaced lines are fitted to the grooves
    down each column of squares and along each row, and each square's
    centre is the middle of the four lines around it.

    `edges` is how fast lightness changes across the photo (shrunk by
    GROOVES): high on grooves, low on the flat tops. xs and ys are the
    even grid's centres, in full pixels, and so is what's returned."""
    w, h = cell_w / GROOVES, cell_h / GROOVES
    bx, by = xs.min() / GROOVES - w / 2, ys.min() / GROOVES - h / 2
    nx = int(round((xs.max() - xs.min()) / cell_w)) + 1
    ny = int(round((ys.max() - ys.min()) / cell_h)) + 1
    edges = np.minimum(edges, np.percentile(edges, 97))  # so the bar's outline can't outvote the grooves

    def span(lo, hi, limit):
        return int(max(lo, 0)), int(min(hi, limit))

    y0, y1 = span(by - 0.6 * h, by + (ny + 0.6) * h, edges.shape[0])
    ylines = []
    for i in range(nx):  # down the middle of each column
        x0, x1 = span(bx + (i + 0.25) * w, bx + (i + 0.75) * w, edges.shape[1])
        ylines.append(fit_lines(edges[y0:y1, x0:x1].mean(1), y0, ny, by, h))
    ylines = np.array(ylines)

    x0, x1 = span(bx - 0.6 * w, bx + (nx + 0.6) * w, edges.shape[1])
    xlines = []
    for j in range(ny):  # along the middle of each row
        top, bottom = ylines[:, j].mean(), ylines[:, j + 1].mean()
        r0, r1 = span(top + 0.25 * (bottom - top), top + 0.75 * (bottom - top), edges.shape[0])
        xlines.append(fit_lines(edges[r0:r1, x0:x1].mean(0), x0, nx, bx, w))
    xlines = np.array(xlines)

    i = np.clip(np.round((xs / GROOVES - bx) / w - 0.5).astype(int), 0, nx - 1)
    j = np.clip(np.round((ys / GROOVES - by) / h - 0.5).astype(int), 0, ny - 1)
    return (xlines[j, i] + xlines[j, i + 1]) / 2 * GROOVES, (ylines[i, j] + ylines[i, j + 1]) / 2 * GROOVES


def measure_bar(srgb, linear, edges, x0, x1, dark_end):
    """Colour of the 24 squares of the bar between columns x0 and x1."""
    strip = srgb[:, x0:x1]
    h, w, _ = strip.shape
    # Turn the strip so the bar lies on its side with the dark row on the
    # left; `back` takes points in the turned strip back to the photo.
    if dark_end == "bottom":
        turned = np.rot90(strip, -1)
        back = lambda p: np.column_stack([x0 + p[:, 1], h - 1 - p[:, 0]])
    else:
        turned = np.rot90(strip, 1)
        back = lambda p: np.column_stack([x0 + w - 1 - p[:, 1], p[:, 0]])

    corners = find_bar(shrink(turned)) * SMALL
    row_h = np.linalg.norm(corners[1] - corners[0]) / ROWS  # in the photo, rows run down
    col_w = np.linalg.norm(corners[3] - corners[0]) / COLS
    half = PATCH * min(row_h, col_w) / 2
    guess = back(even_grid(corners))
    xs, ys = square_centres(edges, guess[:, 0], guess[:, 1], col_w, row_h)

    squares = []
    for n, (x, y) in enumerate(zip(xs, ys)):
        patch = linear[int(y - half):int(y + half), int(x - half):int(x + half)].reshape(-1, 3)
        rgb = np.median(patch, axis=0)
        squares.append({"line": n % ROWS, "x": x, "y": y, "half": half, "rgb": rgb, "lab": oklab.linear_to_oklab(rgb)})

    # Number the rows by lightness, lightest first.
    mean_L = {i: np.mean([s["lab"][0] for s in squares if s["line"] == i]) for i in range(ROWS)}
    row = {i: n + 1 for n, i in enumerate(sorted(mean_L, key=mean_L.get, reverse=True))}
    for s in squares:
        s["row"] = row[s["line"]]
    return squares


def measure_photo(batch, photo, dark_end, cocoa):
    im = Image.open(os.path.join(HERE, "photos", photo)).convert("RGB")
    W, H = im.size
    srgb = np.asarray(im, np.float64) / 255.0
    small = shrink(srgb)
    mask = chocolate_mask(small)

    # White balance: scale each channel, in linear light, until the paper
    # is a neutral grey.
    gain = PAPER / paper_colour(small, mask)
    linear = np.clip(oklab.srgb_to_linear(srgb) * gain, 0, 1)

    # How fast lightness changes across the photo, for finding the grooves.
    g = GROOVES
    blocks = linear[:H // g * g, :W // g * g].reshape(H // g, g, W // g, g, 3).mean((1, 3))
    L = ndimage.gaussian_filter(oklab.linear_to_oklab(blocks)[..., 0], 1.5)
    edges = np.hypot(ndimage.sobel(L, 0), ndimage.sobel(L, 1))

    squares = []
    for bar, (x0, x1) in enumerate(split_bars(mask), start=1):
        for s in measure_bar(srgb, linear, edges, x0 * SMALL, min(x1 * SMALL, W), dark_end):
            s.update(batch=batch, bar=bar, cocoa_mass=cocoa[s["row"] - 1])
            squares.append(s)

    # A copy of the white-balanced photo with the sampled patches outlined.
    check = Image.fromarray((oklab.linear_to_srgb(linear) * 255).round().astype(np.uint8))
    check = check.resize((W // 3, H // 3))
    draw = ImageDraw.Draw(check)
    for s in squares:
        x, y, r = s["x"] / 3, s["y"] / 3, s["half"] / 3
        draw.rectangle([x - r - 1, y - r - 1, x + r + 1, y + r + 1], outline=(40, 40, 40), width=4)
        draw.rectangle([x - r, y - r, x + r, y + r], outline=(255, 255, 255), width=2)
    check.save(os.path.join(HERE, "charts", f"squares_batch_{batch}.jpg"), quality=85)

    print(f"{photo}: {len(squares)} squares, white balance gain {np.round(gain, 3)}")
    for row in range(1, ROWS + 1):
        L = np.mean([s["lab"][0] for s in squares if s["row"] == row])
        print(f"  row {row}  {cocoa[row - 1]:5.2f}% cocoa mass  lightness {L:.3f}")
    return squares


def main():
    os.makedirs(os.path.join(HERE, "charts"), exist_ok=True)
    recipes = load_recipes()
    squares = []
    for batch, photo, dark_end in PHOTOS:
        squares += measure_photo(batch, photo, dark_end, recipes[batch])

    out = os.path.join(HERE, "data", "squares.csv")
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["batch", "bar", "row", "cocoa_mass", "L", "a", "b", "hex"])
        for s in sorted(squares, key=lambda s: (s["batch"], s["bar"], s["row"])):
            r, g, b = (oklab.linear_to_srgb(s["rgb"]) * 255).round().astype(int)
            w.writerow([s["batch"], s["bar"], s["row"], s["cocoa_mass"],
                        *(f"{v:.4f}" for v in s["lab"]), f"#{r:02X}{g:02X}{b:02X}"])
    print(f"\nwrote {len(squares)} squares to data/squares.csv")


if __name__ == "__main__":
    main()
