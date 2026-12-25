#!/bin/bash

# Image-to-image generation script using local AI graphics tools
# Uses ret01.jpg as input and generates a new image with "naked" prompt

echo "Starting image-to-image generation..."
echo "Input image: ret01.jpg"
echo "Prompt: naked"

# Run the image-to-image generation with the specified parameters
./venv/bin/python generate.py "naked" \
    --mode img2img \
    --init-image ret01.jpg \
    --strength 0.6 \
    --steps 20 \
    --output ret01_result.png

echo "Generation complete! Output saved as ret01_result.png"