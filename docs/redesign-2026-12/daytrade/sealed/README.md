# Sealed-period records

Written only by `python -m dtlab.sealed` (see `trading/dtlab/sealed.py` and section 6.1 of `../prereg.md`).

- `nominations.json` — the registry of nominated candidates (at most 3 in the whole project).
- `sealed-runs.log` — one line per run on a sealed period, appended before the result is shown.
- `specs/` — the candidate files exactly as nominated (their hash is in the registry).

Each file is committed right after the run that wrote it. Nothing here is edited by hand.
