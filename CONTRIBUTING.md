# Contributing to Local Graphics AI

Thanks for your interest in improving Local Graphics AI!

## Development setup

```bash
git clone https://github.com/bcmichalsamek/local-graphics-ai.git
cd local-graphics-ai
./install.sh install all
./venv/bin/python -m unittest discover -s tests
```

## Guidelines

- Keep changes focused and consistent with the existing code style.
- Add or update tests in `tests/` for behaviour changes.
- Update documentation in `README.md`, `readme.txt`, and `doc/` when CLI
  options, presets, versions, or release processes change.
- Never commit generated images/videos or local working directories
  (`outputs/`, `output/`, `project/`, `work/`, `input/`, `local/`).
  Release binaries under `release/<version>/<platform>/` are the exception
  and should be updated only as part of a release.
- Do not commit model weights or HuggingFace cache files.

## Release process

1. Update `VERSION` in `tui_core.py`, `doc/changelog.txt`, `readme.txt`, and
   release notes under `doc/release_<version>.txt`.
2. Run tests: `./venv/bin/python -m unittest discover -s tests`.
3. Build local binaries: `./build_release.sh`.
4. Commit changes and tag: `git tag v<version>`.
5. Push branch and tags: `git push origin master --tags`.
6. The GitHub Actions release workflow builds `linux-amd64`, `win64`, and
   `linux-rpi` binaries and attaches archives to the GitHub Release.
