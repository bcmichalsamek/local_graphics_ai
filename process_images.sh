#!/bin/bash

# Comprehensive image processing script for Atari graphics AI project
# Processes ret01.jpg and ret02.jpg with different prompts

echo "Starting comprehensive image processing..."

# Process ret01.jpg with "naked" prompt
echo "Processing ret01.jpg with 'naked' prompt..."
./venv/bin/python generate.py "naked" \
    --mode img2img \
    --init-image ret01.jpg \
    --strength 0.6 \
    --steps 20 \
    --output ret01_naked.png

# Process ret02.jpg with "naked" prompt
echo "Processing ret02.jpg with 'naked' prompt..."
./venv/bin/python generate.py "naked" \
    --mode img2img \
    --init-image ret02.jpg \
    --strength 0.6 \
    --steps 20 \
    --output ret02_naked.png

# Process ret01.jpg with "atari game character" prompt
echo "Processing ret01.jpg with 'atari game character' prompt..."
./venv/bin/python generate.py "atari game character" \
    --mode img2img \
    --init-image ret01.jpg \
    --strength 0.7 \
    --steps 15 \
    --output ret01_character.png

echo "All processing complete!"
echo "Generated files:"
ls -la ret01_*.png ret02_*.png