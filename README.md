# Raw Experiment Data For Future Analysis

This repository contains raw data and source artifacts from a thesis experiment
comparing three AI-generated GUI scrapers with the DataGorri baseline.

## Contents

- `00_method/` - one-shot prompt, site list, system mapping, and label-change audit.
- `01_ground_zero/` - GZ01 control page, expected CSV, and control-run evidence.
- `02_manual_run/` - DB01-DB09 evidence grouped by site and system.
- `03_results/` - score tables and evidence index.
- `04_ai_scraper_code/` - Python source code for Systems A, B, and C.

## Baseline Citation

Hackinger, Julian (2018). "DataGorri: a tool for automated data collection of
tabular web content." *Netnomics*, 19(1-2), 31-41.
https://doi.org/10.1007/s11066-018-9125-2

DataGorri code: https://github.com/julhac/datagorri

## Important Notes

- This repository contains evidence artifacts, not the full thesis text.
- Missing files indicate that the artifact was not produced or not available for
  that site-system cell.
- Saved HTML and PDF snapshots document the page states used for the experiment.
- GUI labels/logos in screenshots were added only to identify systems visually.
  The label-change audit records that extraction/parsing files were unchanged.
- DataGorri source code is not copied into this repository; the public project
  repository is linked above.
