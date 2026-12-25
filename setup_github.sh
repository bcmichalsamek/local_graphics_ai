#!/bin/bash

# GitHub repository setup script for Local Graphics AI project

echo "Setting up GitHub repository for Local Graphics AI project"

# Initialize git if not already done
if [ ! -d ".git" ]; then
    echo "Initializing Git repository..."
    git init
fi

# Add all files
echo "Adding all files to Git..."
git add .

# Create initial commit
echo "Creating initial commit..."
git commit -m "Initial commit: Local Graphics AI project"

# Set up remote repository (replace with your actual GitHub username)
echo "Setting up remote repository..."
git remote add origin https://github.com/bcmichalsamek/local-graphics-ai.git

echo ""
echo "Repository setup complete!"
echo ""
echo "Next steps:"
echo "1. Push to GitHub: git push -u origin main"
echo "2. Make sure you have Git credentials configured"
echo "3. Review the .gitignore file to ensure sensitive files are excluded"
echo ""
echo "Note: You may need to authenticate with GitHub if using HTTPS."