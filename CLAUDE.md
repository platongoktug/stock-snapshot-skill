# CLAUDE.md

Instructions for AI coding agents working in this repository.

## Project

Stock snapshot for BIST and US stocks. Python 3.8+, standard library only.

- `SKILL.md`: the agent skill (instructions an agent follows when a user asks about stocks).
- `scripts/snapshot.py`: command line. `scripts/app.py`: local point-and-click page
  (127.0.0.1 only), started by `start.bat` / `start.command` / `start.sh`.
- `scripts/snaplib/`: sources, ratios, quarterly maths, scoring, history, charts, rendering,
  `i18n.py` (Turkish/English report) and `runner.py` (shared by the command line and the app).
- `install-windows.bat` → `scripts/install_shortcut.py` (Desktop/Start Menu shortcuts);
  `scripts/make_icon.py` draws `assets/icon.*`.

## Rules

- Commits show only the repository owner. Do not add `Co-Authored-By` lines, "Generated with"
  footers or any other AI attribution to commits or pull requests.
- Work on a branch and open a pull request; do not commit directly to `main`.
- No pip dependencies. The app stays bound to 127.0.0.1 and keeps its Host/Origin checks.
- Run before every commit: `python -m unittest discover -s tests -v`. All tests must pass.
  Every bug fix gets a regression test with a fixture.
- Live check after source changes: `python scripts/snapshot.py THYAO AKBNK --no-cache` and
  `python scripts/snapshot.py --market us AAPL MSFT --no-cache`; every entry in
  `sources_status` should be ok (optional-key sources may say "skipped").
- Educational tool, not investment advice. No buy/sell/hold wording, price targets, signals,
  forecasts or personalised recommendations anywhere: code, output, docs or examples.
  Analyst ratings and price-target sources are out of scope. Sorting is a view, not a ranking.
- Every number shown keeps its source. A failing source is reported in `sources_status`,
  never filled with guesses.
- Scoring changes update `reference/scoring.md` and its tests in the same commit.
- New data sources are documented in `reference/sources.md`.
- Docs: English in `README.md` and `SKILL.md`, Turkish in `README.tr.md`. New report labels get a
  Turkish entry in `i18n.py`.
