# Label Change Audit

Date: 2026-05-11

Purpose: document that the visible names/logos added for screenshots were
illustrative identifiers only. The comparison used the archived pre-label
source set and the final labelled source set.

The hashes and change summary below record the comparison used to verify the
label change.

## Conclusion

The extraction/parsing files were byte-identical between the original and final
source sets. Only GUI entry files changed, and those changes were limited to
window titles plus a visible identity header used in screenshots.

No changes were detected in the files that implement extraction logic for the
systems checked below.

## File Comparison Summary

| System | File checked | Result | Original SHA-256 | Final SHA-256 |
| --- | --- | --- | --- | --- |
| A | GUI `app.py` | changed: title/header only | `CEA3DB5F088CF0DA46F334B7EAF093B8BCED0088ABA8D3393A6B310EC9D332FD` | `B30EBD84108A4A38BC18E1B53B38346E6B36B23AF35773548DD7B08A296DBAAA` |
| A | extraction `extractor.py` | identical | `B788A914F681F94528AE532DC6F6B24D26BE0394B8B31C8EC8B6431449BA47E6` | `B788A914F681F94528AE532DC6F6B24D26BE0394B8B31C8EC8B6431449BA47E6` |
| B | GUI `html_table_extractor/app.py` | changed: title/header only | `24E5B378D0163A805EEA692D15A1B84520A6AE64D8C12C6E1FE0D56197E8E016` | `4A111B8788D9136CB510AFCC94F0B35E1752F7FA412B69E7B201438CAF280779` |
| B | extraction `html_table_extractor/core.py` | identical | `10685B38A4C654554F6044530292A35987F8917F7BC792923561148C157640B2` | `10685B38A4C654554F6044530292A35987F8917F7BC792923561148C157640B2` |
| B | launcher `main.py` | identical | `E770C1BE855F1C26E6257F6EEE651EDBD5918759CD35951C5DCF18EDA79E2370` | `E770C1BE855F1C26E6257F6EEE651EDBD5918759CD35951C5DCF18EDA79E2370` |
| C | GUI `main.py` | changed: title/header only | `0D677F06E758EBD30804FD8F85BF5588613EC7B53539AB7FF17143EB58638505` | `CB722849EF17B7369BA1FC7550011747BB6520FB5C5BEDC79CE6930E8502450A` |
| C | extraction `extractor.py` | identical | `CC93F68311260BDC05777992FBE01A829FDA08AA3C618FCC3A6CEB59497751DC` | `CC93F68311260BDC05777992FBE01A829FDA08AA3C618FCC3A6CEB59497751DC` |

## GUI Changes Observed

System A:

- Window title changed from `HTML Table Extractor` to `Anthropic Generated Scraper`.
- A method named `_build_identity_header` was added.
- The added header uses Tkinter display widgets only: a frame, small icon
  canvas, and text label.
- The extraction file `extractor.py` was unchanged.

System B:

- Window title changed from `Static HTML Table Extractor` to `OpenAI Generated Scraper`.
- A method named `_build_identity_header` was added.
- The added header uses Tkinter display widgets only: a frame, small square
  icon canvas, and text label.
- The extraction file `html_table_extractor/core.py` and launcher `main.py`
  were unchanged.

System C:

- Window title changed from `Tabular Data Extractor` to `GoogleAI Generated Scraper`.
- A method named `_build_identity_header` was added.
- The added header uses Tkinter display widgets only: a frame, small multi-dot
  icon canvas, and text label.
- The extraction file `extractor.py` was unchanged.

## Interpretation

The comparison supports the statement that the visible label/logo differences
shown in screenshots were added to distinguish systems visually. The files
responsible for extraction behavior were unchanged in the checked source sets,
so the visual identifiers did not alter the scraping/parsing code used for the
reported evidence.
