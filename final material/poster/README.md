# Poster

TempoQ capstone poster, A3 landscape (420 x 297 mm), CPG 2026-325.

- `TempoQ_Capstone_Poster.pdf`: print file, vector text, A3. Print at 100% (no "fit to page").
- `TempoQ_Capstone_Poster.png`: 300 dpi raster (4961 x 3508) for the portal upload.
- `source/`: the HTML source. `final.html` lays out the sheet at 1587 x 1123 CSS px (A3 at 96 px/in), so every text size of 24 px or more meets the 18 pt guideline minimum.

Rebuild from `source/` with Playwright:

```
node export.js
```

All numbers come from the final report: recall on the 210-circuit benchmark (calibrated anchor), 0 of 37 correct programs failed, and the ibm_fez / ibm_marrakesh hardware runs (derived anchor).
