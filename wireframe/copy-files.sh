#!/bin/bash

# This script copies the codebase_output files to the public directory for access

# Create public directory if it doesn't exist
mkdir -p public/codebase_output

# Copy the JSON files
cp ../../codebase_output/dag.json public/codebase_output/
cp ../../codebase_output/folder_structure.json public/codebase_output/

echo "Files copied to public/codebase_output/"
echo "You can now access them via fetch('/codebase_output/dag.json')" 