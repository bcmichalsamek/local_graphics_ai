
name: Release Binaries

on:
  push:
    tags:
      - "v*"
  workflow_dispatch:

permissions:
  contents: write

jobs:
  build:
    name: Build ${{ matrix.platform }}
    runs-on: ${{ matrix.os }}

    strategy:
      fail-fast: false
      matrix:
        include:
          - platform: linux-amd64
            os: ubuntu-22.04
          - platform: windows-amd64
            os: windows-latest
          - platform: linux-arm64
            os: ubuntu-24.04-arm

    steps:
      - name: Checkout
        uses: actions/checkout@v4
        with:
          lfs: false

      - name: Set up Python 3.11
        uses: actions/setup-python@v5
        with:
          python-version: "3.11"

      - name: Install Linux build dependencies
        if: runner.os == 'Linux'
        shell: bash
        run: |
          sudo apt-get update
          sudo apt-get install -y gcc g++ make patchelf ffmpeg

      - name: Create venv and install dependencies
        shell: bash
        run: |
          python -m venv venv

          if [ -d venv/Scripts ]; then
            PY="venv/Scripts/python.exe"
          else
            PY="venv/bin/python"
          fi

          "$PY" -m pip install --upgrade pip

          # CPU-only PyTorch, native wheel for runner architecture.
          "$PY" -m pip install --disable-pip-version-check \
            --index-url https://download.pytorch.org/whl/cpu \
            "torch==2.4.1"

          "$PY" -m pip install --disable-pip-version-check \
            "numpy<2" \
            "diffusers==0.36.0" \
            "transformers==4.46.3" \
            "accelerate==1.0.1" \
            "pillow==10.4.0" \
            "huggingface_hub==0.36.2" \
            "sentencepiece==0.2.0" \
            "safetensors==0.5.3" \
            tqdm \
            "textual==6.2.1"

      - name: Build release binaries
        shell: bash
        env:
          PLATFORM: ${{ matrix.platform }}
        run: bash build_release.sh

      - name: Package release archive
        shell: bash
        env:
          PLATFORM: ${{ matrix.platform }}
        run: |
          python - <<'PY'
          import os
          import tarfile
          import zipfile
          from pathlib import Path

          version = (
              Path("tui_core.py")
              .read_text(encoding="utf-8")
              .split('VERSION = "', 1)[1]
              .split('"', 1)[0]
          )

          platform = os.environ["PLATFORM"]
          src = Path("release") / version / platform
          out_dir = Path("artifacts")
          out_dir.mkdir(parents=True, exist_ok=True)

          if not src.is_dir():
              raise SystemExit(f"Missing build directory: {src}")

          files = sorted(p for p in src.rglob("*") if p.is_file())

          if not files:
              raise SystemExit(f"No release files found in {src}")

          if platform == "windows-amd64":
              archive = out_dir / f"local-graphics-ai-{version}-{platform}.zip"

              with zipfile.ZipFile(
                  archive, "w", zipfile.ZIP_DEFLATED
              ) as zf:
                  for path in files:
                      zf.write(path, path.relative_to(src))
          else:
              archive = out_dir / f"local-graphics-ai-{version}-{platform}.tar.gz"

              with tarfile.open(archive, "w:gz") as tf:
                  for path in files:
                      tf.add(path, arcname=path.relative_to(src))

          print(f"Created {archive}")
          print(f"Included {len(files)} files")
          PY

      - name: Upload build artifact
        uses: actions/upload-artifact@v4
        with:
          name: binaries-${{ matrix.platform }}
          path: artifacts/*
          if-no-files-found: error
          retention-days: 7

  release:
    name: Publish GitHub Release
    needs: build
    if: startsWith(github.ref, 'refs/tags/v')
    runs-on: ubuntu-latest

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Download artifacts
        uses: actions/download-artifact@v4
        with:
          path: artifacts
          merge-multiple: true

      - name: Prepare release notes
        shell: bash
        run: |
          VERSION="${GITHUB_REF_NAME#v}"

          if [ -f "doc/release_${VERSION}.txt" ]; then
            cp "doc/release_${VERSION}.txt" release_body.md
          else
            echo "Release ${GITHUB_REF_NAME}" > release_body.md
          fi

      - name: Verify release artifacts
        shell: bash
        run: |
          set -euo pipefail

          ls -lh artifacts/

          for platform in linux-amd64 windows-amd64 linux-arm64; do
            count=$(find artifacts -maxdepth 1 -type f -name "*-${platform}.*" | wc -l)
            if [ "$count" -ne 1 ]; then
              echo "Expected exactly one archive for $platform, found $count"
              exit 1
            fi
          done

      - name: Create GitHub Release
        uses: softprops/action-gh-release@v2
        with:
          body_path: release_body.md
          files: artifacts/*
          fail_on_unmatched_files: true
