# Brand

The README art. Ink only, no accent hue.

## Palette

| Role | On light `#ffffff` | On dark `#0d1117` |
|---|---|---|
| Ink: mark, pinned cells | `#111111` | `#fffff5` |
| Muted: free cells in the hero, badges | `#666660` | `#9a9a90` |

Flat fills only. No gradients, no text, no raster.

## Mark

A canvas of nine cells. Solid cells are pinned before decoding starts; hollow cells are left for the model. Which cells are solid is the template: each row opens with a pinned run (a field name) and ends in free cells (its value slot).

- Canvas `0 0 56 56`. Cells are 16 square on a pitch of 20, so the gap is 4.
- Solid cells: column one of every row, plus the middle cell of row two.
- Hollow cells: the other five. The wall is 3 wide, the hole is 10 square, cut with the even-odd fill rule.
- `docs/assets/mark-light.svg` and `docs/assets/mark-dark.svg` hold the same path with the ink swapped. No letters.

## Hero

`docs/assets/hero-light.svg`, `hero-dark.svg`. The mark's canvas at five denoising steps, drawn twice.

- Canvas `0 0 1160 462`. Cells are 56 square on a pitch of 70; each canvas is 196 wide, canvases sit 45 apart, rows 70 apart.
- Top row, the pinned arm: the four ink cells never change. The five free cells are muted and their walls thicken until the hole closes.
- Bottom row, the free arm: no cell is pinned, so all nine are muted and all nine fill in.
- Wall widths are 10.5, 14 and 19.04, then solid. Cells close at different steps because the model accepts positions at different steps.

It is an illustration of the two arms of H1, not a plot. The order and pace of the cells carry no measurement, and the hero does not show that pinned decoding was slower.

## No figure

The README has no results figure. `docs/RESULTS.md` is the only result file and it is prose and tables; the per-unit run files stay private with the invoices. The table in the README is the record.

## Build

No build step. Mark and hero are static files; edit the paths to change them.
