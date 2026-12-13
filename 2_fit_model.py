"""Fit a model of lightness against cocoa mass concentration, then use it
backwards to get the concentration each row needs for the colour to
change in even steps.

The model has three numbers:

    lightness = floor + drop / (1 + cocoa_mass / half)

  floor  the lightness the chocolate levels off towards
  drop   how far lightness falls from white chocolate down to the floor
  half   the cocoa mass concentration (%) at which half of the drop has happened

It's fitted twice: to the first batch only (which is what the second
batch was made from), then to every square of both batches.

Reads   data/squares.csv
Writes  charts/model.png, charts/model_refined.png
"""

import csv
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import curve_fit

HERE = os.path.dirname(os.path.abspath(__file__))

DARK_COCOA_MASS = 71.0  # % cocoa mass of the dark chocolate
ROWS = 8
MIXTURE_G = 50          # grams of chocolate mixed for each row

BLUE = "#04357f"
MARKERS = {1: "o", 2: "s"}
LABELS = {1: "First batch", 2: "Second batch"}


def lightness(cocoa, floor, drop, half):
    return floor + drop / (1 + cocoa / half)


def cocoa_for(L, floor, drop, half):
    """The model backwards: the cocoa mass concentration that gives
    lightness L."""
    return half * (drop / (L - floor) - 1)


def fit(squares):
    """Least squares fit. Returns (floor, drop, half) and the RMS error."""
    cocoa = np.array([s["cocoa_mass"] for s in squares])
    L = np.array([s["L"] for s in squares])
    params, _ = curve_fit(lightness, cocoa, L, p0=(0.4, 0.55, 5), maxfev=20000)
    return params, np.sqrt(np.mean((L - lightness(cocoa, *params)) ** 2))


def report(name, squares):
    params, error = fit(squares)
    floor, drop, half = params
    print(f"\n{name} ({len(squares)} squares)")
    print(f"  lightness = {floor:.3f} + {drop:.3f} / (1 + cocoa_mass / {half:.2f})    RMS error {error:.3f}")
    print("  even steps of lightness from white to dark:")
    print("    row  lightness  cocoa mass  white (g)  dark (g)")
    steps = np.linspace(lightness(0, *params), lightness(DARK_COCOA_MASS, *params), ROWS)
    for row, L in enumerate(steps, start=1):
        cocoa = cocoa_for(L, *params)
        dark = MIXTURE_G * cocoa / DARK_COCOA_MASS
        print(f"    {row:>3}  {L:9.3f}  {cocoa:9.1f}%  {MIXTURE_G - dark:9.1f}  {dark:8.1f}")
    return params


def new_chart():
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.set_xlabel("Cocoa mass (%)")
    ax.set_ylabel("Lightness (OKLab)")
    ax.set_ylim(0, 1)
    ax.spines[["top", "right"]].set_visible(False)
    return fig, ax


def save(fig, name):
    fig.tight_layout()
    fig.savefig(os.path.join(HERE, "charts", name), dpi=200)
    plt.close(fig)


def model_chart(squares, params, name):
    """Every square against its cocoa mass concentration, in the colour
    that was measured, with the fitted curve."""
    fig, ax = new_chart()
    x = np.linspace(0, 80, 400)
    ax.plot(x, lightness(x, *params), color=BLUE, lw=2, zorder=1)
    batches = sorted({s["batch"] for s in squares})
    for batch in batches:
        mine = [s for s in squares if s["batch"] == batch]
        ax.scatter([s["cocoa_mass"] for s in mine], [s["L"] for s in mine], c=[s["hex"] for s in mine],
                   marker=MARKERS[batch], s=36, edgecolors="#1d1d1b", linewidths=0.5, zorder=2,
                   label=LABELS[batch])
    floor, drop, half = params
    ax.text(0.97, 0.93, f"$L = {floor:.2f} + \\dfrac{{{drop:.2f}}}{{1 + c\\,/\\,{half:.1f}}}$",
            transform=ax.transAxes, ha="right", va="top", color=BLUE, fontsize=13)
    if len(batches) > 1:
        legend = ax.legend(loc="lower center", ncols=2, frameon=False)
        for handle in legend.legend_handles:
            handle.set_facecolor("white")
    ax.set_xlim(0, 80)
    save(fig, name)


def main():
    with open(os.path.join(HERE, "data", "squares.csv")) as f:
        squares = [{**r, "batch": int(r["batch"]), "row": int(r["row"]),
                    "cocoa_mass": float(r["cocoa_mass"]), "L": float(r["L"])}
                   for r in csv.DictReader(f)]
    first = [s for s in squares if s["batch"] == 1]

    os.makedirs(os.path.join(HERE, "charts"), exist_ok=True)
    model_chart(first, report("Model from the first batch", first), "model.png")
    model_chart(squares, report("Refined model, from both batches", squares), "model_refined.png")
    print("\nwrote charts/model.png, charts/model_refined.png")


if __name__ == "__main__":
    main()
