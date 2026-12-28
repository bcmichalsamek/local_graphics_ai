# Contributing to Local Graphics AI

Thanks for your interest in improving Local Graphics AI!

## Development setup

```bash
# Required once per machine to fetch the Git LFS-stored generate binary
git lfs install
git clone https://github.com/bcmichalsamek/local-graphics-ai.git
cd local-graphics-ai
git lfs pull
./install.sh install all
./venv/bin/python -m unittest discover -s tests
```

Unit tests do not require the release binaries or Git LFS objects, so the
source checkout works without `git lfs pull` for normal development.

## Guidelines

- Keep changes focused and consistent with the existing code style.
- Add or update tests in `tests/` for behaviour changes.
- Update documentation in `README.md`, `readme.txt`, and `doc/` when CLI
  options, presets, versions, or release processes change.
- Never commit generated images/videos or local working directories
  (`outputs/`, `output/`, `project/`, `work/`, `input/`, `local/`).
  Release binaries under `release/<version>/<platform>/` are the exception
  and should be updated only as part of a release.
- Large release files (>100 MB) must be stored with Git LFS. `.gitattributes`
  already routes `release/**/generate*` through LFS. Before committing release
  binaries, run `git lfs install` once and confirm the file is tracked with
  `git lfs ls-files` (it should show an object ID, not a plain git blob).
- Do not commit model weights or HuggingFace cache files.

## Release process

1. Ensure Git LFS is available in the clone: `git lfs install` (once per
   machine) and `git lfs pull`.
2. Update `VERSION` in `tui_core.py`, `doc/changelog.txt`, `readme.txt`, and
   release notes under `doc/release_<version>.txt`.
3. Run tests: `./venv/bin/python -m unittest discover -s tests`.
4. Build local binaries: `./build_release.sh`.
5. Verify checksums:
   `cd release/<version>/<platform> && sha256sum -c SHA256SUMS`.
6. Check LFS tracking: `git lfs ls-files` lists
   `release/<version>/<platform>/generate`.
7. Commit changes and tag: `git tag v<version>`.
8. Push branch and tags: `git push origin master --tags` (the LFS pre-push
   hook uploads the `generate` object with the branch push). If needed,
   explicitly upload with `git lfs push --all origin`.
9. The GitHub Actions release workflow builds `linux-x86_64`,
   `windows-x86_64`, and `linux-arm64` binaries and attaches archives to the
   GitHub Release.
