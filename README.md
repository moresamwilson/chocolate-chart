# Chocolate Chart

Code from [this video](https://youtu.be/skAH_cWLVkQ). There's a full write-up of the project [here](https://samwilson.site/projects/chocolate-chart).

I made a chocolate bar where each row has a different cocoa mass concentration, and therefore a different colour. The first attempt went up in ~10% steps of cocoa mass concentration for each row, and the colour change was very abrupt, with almost all of it happening in the first row. This code measures the colour of each square from a photo, fits a model of colour (lightness) against cocoa mass concentration, and uses it to find the cocoa mass concentration each row needs for the colour to change in even steps.

<p align="center"><img src="charts/squares_batch_1.jpg" width="800"></p>

## Usage

```bash
pip install -r requirements.txt
python 1_measure_colours.py
python 2_fit_model.py
```

| Script | What it does |
|---|---|
| `1_measure_colours.py` | Finds the bars in each photo, white-balances against the paper, and takes the colour of all 144 squares. Writes `data/squares.csv`, and a copy of each photo showing where the colours were taken from. |
| `2_fit_model.py` | Fits the model, prints the recipe it gives for even steps of colour, and draws the charts. |

The photos and `data/squares.csv` are both included, so the second script runs without the first.

## The chocolate

Two types of Callebaut callets, chosen because their cocoa mass concentration is published (most chocolate only states total cocoa, which is mass + butter).

| | White (W2) | Dark (70-30-38) |
|---|---|---|
| Cocoa mass | 0% | 71% |
| Cocoa butter | 29.5% | 0% |
| Milk powder | 23.5% | 0% |

Each row was a 50 g mixture of the two. These are in `data/recipes.csv`.

**First batch** (even steps of cocoa mass concentration)

| Row | White (g) | Dark (g) | Cocoa mass | Lightness |
|---|---|---|---|---|
| 1 | 50 | 0 | 0% | 0.94 |
| 2 | 42.5 | 7.5 | 10.7% | 0.59 |
| 3 | 36 | 14 | 19.9% | 0.52 |
| 4 | 29 | 21 | 29.8% | 0.48 |
| 5 | 22 | 28 | 39.8% | 0.47 |
| 6 | 15 | 35 | 49.7% | 0.45 |
| 7 | 8 | 42 | 59.6% | 0.43 |
| 8 | 0 | 50 | 71% | 0.41 |

**Second batch** (even steps of colour, or close to it)

| Row | White (g) | Dark (g) | Cocoa mass | Lightness |
|---|---|---|---|---|
| 1 | 50 | 0 | 0% | 0.94 |
| 2 | 49 | 1 | 1.4% | 0.79 |
| 3 | 47.5 | 2.5 | 3.6% | 0.71 |
| 4 | 46 | 4 | 5.7% | 0.64 |
| 5 | 44.5 | 5.5 | 7.8% | 0.58 |
| 6 | 41 | 9 | 12.8% | 0.53 |
| 7 | 32.5 | 17.5 | 24.9% | 0.45 |
| 8 | 0 | 50 | 71% | 0.32 |

## The model

Lightness is the *L* of [OKLab](https://bottosson.github.io/posts/oklab/), from 0 (black) to 1 (white). It starts at the white chocolate and falls towards a floor, with each extra bit of cocoa mass darkening the chocolate less than the last:

$$L = \text{floor} + \frac{\text{drop}}{1 + c / \text{half}}$$

where *c* is cocoa mass concentration (%), *floor* is the lightness the chocolate levels off towards, *drop* is how far it falls from white chocolate to get there, and *half* is the cocoa mass concentration at which half of the drop has happened.

| Fitted to | Squares | floor | drop | half |
|---|---|---|---|---|
| First batch | 72 | 0.38 | 0.57 | 6.5 |
| Both batches | 144 | 0.37 | 0.57 | 5.4 |

| | |
|---|---|
| ![](charts/model.png) | ![](charts/model_refined.png) |

---

## Notes

### The second batch wasn't made from exactly these numbers

I made the second batch from an earlier version of this analysis, run on a photo of a single bar. It asked for 1.6, 3.3, 5.2, 7.7, 12.8 and 25.0% cocoa mass for rows 2 to 7. The version here uses all three bars and asks for 1.0, 2.3, 4.2, 7.1, 12.3 and 23.8%. The recipe table above is what actually went in the bowl, which is different again because my scales weren't precise enough to weigh out 1.1 g of chocolate.

### Lightness depends on the photo

The white rows come out the same in both photos (0.94), but the dark rows don't (0.41 and 0.32), and that's the same chocolate both times. Lighting and the sheen on the surface of the chocolate both move the numbers, so the scatter in the charts is as much about the photos as the recipe. Three bars per photo helps a bit.

### Why the middle of each square, and why the median

The edges of each square are bevelled and catch the light, so the colour is taken from the middle 40%. The median ignores the odd speck or air bubble.

### Using your own photos

The script expects three bars side by side on white paper, shot from directly above, with 8 rows of 3 squares each. Other layouts will need the constants at the top of `1_measure_colours.py` changed, and probably some patience.

If you make a third bar from the refined model, I'd love to see it. Reach out on YouTube [@drsamwilson](https://www.youtube.com/@drsamwilson) or Instagram [@thatsamwilson](https://www.instagram.com/thatsamwilson).
