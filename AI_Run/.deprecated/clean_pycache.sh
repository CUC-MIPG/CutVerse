#!/bin/bash

# Script to remove all __pycache__ directories recursively

echo "Removing all __pycache__ directories..."

# Find and remove all __pycache__ directories
find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null

# Also remove any .pyc files that might be left behind
find . -name "*.pyc" -delete 2>/dev/null

echo "Done! All __pycache__ directories and .pyc files have been removed."
