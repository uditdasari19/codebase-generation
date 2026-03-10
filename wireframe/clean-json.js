const fs = require('fs');
const path = require('path');

// Paths to the JSON files
const publicDir = path.join(__dirname, 'public', 'codebase_output');
const dagFilePath = path.join(publicDir, 'dag.json');
const folderStructureFilePath = path.join(publicDir, 'folder_structure.json');

// Recursive function to remove rawc and rawc_lines from any object
function removeRawcRecursively(obj) {
  if (!obj || typeof obj !== 'object') return;
  
  // Remove rawc, rawc_lines, and lines if they exist directly in this object
  if ('rawc' in obj) delete obj.rawc;
  if ('rawc_lines' in obj) delete obj.rawc_lines;
  if ('lines' in obj) delete obj.lines;
  
  // Process all properties recursively
  for (const key in obj) {
    if (obj[key] && typeof obj[key] === 'object') {
      removeRawcRecursively(obj[key]);
    }
  }
}

// Function to remove rawc and rawc_lines from the JSON file
function cleanJsonFile(filePath) {
  console.log(`Cleaning file: ${filePath}`);
  
  try {
    // Read the file
    const fileContent = fs.readFileSync(filePath, 'utf8');
    const data = JSON.parse(fileContent);
    
    // Process the entire data structure recursively
    removeRawcRecursively(data);
    
    // Write the cleaned data back to the file
    fs.writeFileSync(filePath, JSON.stringify(data, null, 2));
    console.log(`Successfully cleaned ${filePath}`);
    
    // Return the original and new file sizes for comparison
    const originalSize = fileContent.length;
    const newSize = JSON.stringify(data, null, 2).length;
    return { originalSize, newSize };
  } catch (error) {
    console.error(`Error cleaning ${filePath}:`, error);
    return { error: error.message };
  }
}

// Create the directory if it doesn't exist
if (!fs.existsSync(publicDir)) {
  fs.mkdirSync(publicDir, { recursive: true });
  console.log(`Created directory: ${publicDir}`);
}

// Clean both files
const dagResult = cleanJsonFile(dagFilePath);
const folderStructureResult = cleanJsonFile(folderStructureFilePath);

// Print results
if (!dagResult.error) {
  const dagReduction = ((dagResult.originalSize - dagResult.newSize) / dagResult.originalSize * 100).toFixed(2);
  console.log(`dag.json: Reduced size by ${dagReduction}% (${dagResult.originalSize} → ${dagResult.newSize} bytes)`);
}

if (!folderStructureResult.error) {
  const folderReduction = ((folderStructureResult.originalSize - folderStructureResult.newSize) / folderStructureResult.originalSize * 100).toFixed(2);
  console.log(`folder_structure.json: Reduced size by ${folderReduction}% (${folderStructureResult.originalSize} → ${folderStructureResult.newSize} bytes)`);
}

console.log('JSON cleaning complete!'); 