# Contributing

Bug reports and ideas are welcome in **Issues**. Only the owner can push to this repository. To suggest a code change, fork it and open a pull request. The owner decides what gets merged.

## Reporting a bug

Please include:

- your Windows version, graphics card, and display scaling
- what Than was doing (a screenshot or a short clip helps)
- the last lines of `%LOCALAPPDATA%\Than\than.log`. Read them first and remove anything you'd rather not share.

## Working on the code

You need Python 3.11 or newer. Node.js is only needed to redraw the art.

```bash
git clone <your fork>
cd than
python -m venv .venv
.venv\Scripts\activate
pip install -e .[dev]
python -m than
```

Set the `THAN_HOME` environment variable to a scratch folder to keep test data away from your real Than.

Before opening a pull request:

```bash
pytest
ruff check .
ruff format --check .
```

- Read [Architecture](docs/ARCHITECTURE.md) first. `than/core` must not import Qt or psutil.
- Every new behaviour needs a test and a row in [Test cases](docs/TEST_CASES.md).
- Keep the promises in the README's privacy section. `tests/test_privacy.py` checks them.
- Than's own character and original props only. No characters or logos from games, films or brands.

## Adding an idle trick

1. Add an entry to the animations in `tools/dragon.js`: `n` is the number of frames (10 per second), `k` the most typical frame, and `f` draws frame `t` at stage `s`.
2. Run `python tools/build_sprites.py`.
3. Add its name and weight to `IDLE_WEIGHTS` in `than/core/brain.py`.

Keep movement believable: thrown things follow `toss`, tails follow `whip`, walking feet use `gait`.

## Releasing (owner only)

1. Update `version` in `pyproject.toml` and `than/__init__.py`, and add a section to `CHANGELOG.md`.
2. Commit and push to `main`.
3. On GitHub, open **Actions**, **Release**, then press **Run workflow**.

It runs the tests, tags the version and publishes `than.zip`. The download link in the README always points to the latest one.
