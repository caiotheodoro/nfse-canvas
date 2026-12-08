# Brand

The README art. Ink only, no accent hue.

## Palette

| Role | On light `#ffffff` | On dark `#0d1117` |
|---|---|---|
| Loud: mark, pinned cells and their label | `#111111` | `#fffff5` |
| Muted: free cells and their labels, badges | `#666660` | `#9a9a90` |

Flat fills only, on a transparent ground. No gradients, no live text, no raster.

## Mark

A canvas of nine cells. Solid cells are pinned before decoding starts; hollow cells are left for the model. Which cells are solid is the template: each row opens with a pinned run (a field name) and ends in free cells (its value slot).

- Canvas `0 0 56 56`. Cells are 16 square on a pitch of 20, so the gap is 4.
- Solid cells: column one of every row, plus the middle cell of row two.
- Hollow cells: the other five. The wall is 3 wide, the hole is 10 square, cut with the even-odd fill rule.
- `docs/assets/mark-light.svg` and `docs/assets/mark-dark.svg` hold the same path with the ink swapped. No letters.

## Hero

`docs/assets/hero-light.svg`, `hero-dark.svg`. One line of the canvas, drawn twice: the two arms of H1.

- Canvas `0 0 880 278`. Cells are 48 square on a pitch of 58, fourteen to a row, left edge at 39. Hollow walls are 4 wide in the light file and 3.6 in the dark file, where light lines look heavier; nothing else differs but the two tones.
- Top row, the pinned arm: four solid cells for a field name, then ten hollow cells for its value slot. Ten is the width of a rate slot in `canvas.FIELDS`.
- Bottom row, the free arm: the same fourteen positions with nothing pinned, so all are hollow.
- Three labels, lowercase Satoshi Medium at 24, outlined to paths. Each starts at the left edge of the cells it names.

It is an illustration, not a plot. The four name cells are a stand-in: the real count depends on the tokenizer. The pinned line break after each slot is not drawn, and the hero does not show that pinned decoding was slower.

## No figure

The README has no results figure. `docs/RESULTS.md` is the only result file and it is prose and tables; the per-unit run files stay private with the invoices. The table in the README is the record.

## Build

No build step. Mark and hero are static files; edit the paths to change them. The hero labels are outlines, so a new word has to be outlined again.
