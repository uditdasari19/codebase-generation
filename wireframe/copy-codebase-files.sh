#!/bin/bash

# This script copies the JSON files from the project root to the Next.js public folder
# and then removes rawc, rawc_lines, and lines entries from the JSON files
# Run this script before starting the Next.js development server

# Create the destination directory if it doesn't exist
mkdir -p public/codebase_output

# Copy the JSON files
cp ../codebase_output/dag.json ../codebase_output/folder_structure.json public/codebase_output/

echo "JSON files copied successfully to public/codebase_output/"

# Clean the JSON files (remove rawc, rawc_lines, and lines)
echo "Cleaning JSON files to remove rawc, rawc_lines, and lines entries..."
node clean-json.js

echo "Done! JSON files are ready for visualization." 