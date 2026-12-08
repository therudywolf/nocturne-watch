# Contributing

Thanks for your interest in the project.

## Licence

The project is distributed under the **PolyForm Noncommercial License 1.0.0** ([LICENSE](LICENSE), [NOTICE](NOTICE)). By contributing you license your work under the same licence and allow the project owner to relicense it later.

Do not submit art you did not draw yourself. The wolf is fan art, see [NOTICE](NOTICE).

## Quick start

```
pip install -r requirements.txt
python tools/gen_watchface.py
python tools/check_refs.py
python tools/measure.py --check
```

On Windows use `python -X utf8` for every script. The first two commands must leave `git status` clean when you have not changed anything. Building the apps needs JDK 17 and the Android SDK 36, see [docs/BUILD.md](docs/BUILD.md).

## Rules of the project

- **Edit the generators, never the generated files.** Everything under `watchface/src/main/res` (`watchface.xml`, strings, images, fonts) is produced by `tools/*.py`. Change the generator and commit the regenerated output together with it. The one exception is the wolf: `wolf_*`, `eyes_*` and `howl*` come from a sprite generator that is not in this repository. They are committed as they are, and `tools/make_assets.py` keeps them when that generator is absent, so a pull request cannot redraw the wolf.
- **The battery budget is a hard gate.** `python tools/measure.py --check` must pass. Economy mode (the default) has no per-frame data source and no self-running animation.
- **Never nest one WFF configuration inside another configuration's option.** It crashes the Samsung watch face runtime. `tools/check_refs.py` checks for it.
- **Never rename or remove a released configuration id or option id**, only append new ones. Users keep their settings by id.
- **Mark what is unproven.** Anything new that was not seen working on a real watch goes into the pull request description (and into the docs) as unproven.
- **No real-watch screenshots in the repository.** They show personal data (calendar entries, health values). Commit only synthetic renders (`tools/preview.py`, `tools/docs_images.py`).
- **No secrets, hosts or addresses in the repository.** No update URLs, server names, LAN addresses, keys or local paths. Use placeholders such as `updates.example.org`, `192.0.2.10`, `<WATCH_IP>`. Install the hooks once: `pre-commit install` (gitleaks runs there and in CI).
- Commit messages: [Conventional Commits](https://www.conventionalcommits.org/) in English (`feat:`, `fix:`, `docs:`, `chore:`).
- Code comments in Russian are fine; keep new ones in the language of the surrounding file.

## Style

- Python 3.12, standard library plus Pillow and fontTools.
- Lint: `ruff check tools pusher` (rules E9 and F, see `pyproject.toml`).
- Scripts call `fsio.utf8_stdio()` first and use `fsio.adb_path()` to find `adb`.

## Pull request

- One logical change per pull request.
- Run the four commands from the quick start before you push.
- A pull request that changes the look of the face includes the before and after `preview.png` and the output of `measure.py --check`.
- Fill in the checklist of the pull request template.
