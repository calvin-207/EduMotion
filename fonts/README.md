# EduMotion font cache

The Marker on Paper adaptation uses the two open-font families specified by its upstream style guide:

- **LXGW Marker Gothic** for Chinese glyphs — SIL Open Font License 1.1.
- **Kalam Regular/Bold** for Latin text and numerals — SIL Open Font License 1.1.

Run `python scripts/download_fonts.py` or simply run `edumotion compose` on a Marker on Paper lesson. The bootstrap downloads TTF sources from a pinned Google Fonts repository commit and converts them to compact WOFF2 files for HyperFrames. TTF and WOFF2 files are cached locally and ignored by Git; WOFF2 files are copied into each HyperFrames project's `assets/fonts/` directory when composing.

Sources:
- https://github.com/google/fonts/tree/4662aa00aa3cbe69de11428b65ead922c2ab9683/ofl/lxgwmarkergothic
- https://github.com/google/fonts/tree/4662aa00aa3cbe69de11428b65ead922c2ab9683/ofl/kalam

See `OFL-LXGW-Marker-Gothic.txt` and `OFL-Kalam.txt` for the licences.
