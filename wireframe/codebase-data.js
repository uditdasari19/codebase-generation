import fs from 'fs';
import path from 'path';

export default function handler(req, res) {
  try {
    // Go up one directory from the current directory and access codebase_output
    const dagPath = path.join(process.cwd(), '..', 'codebase_output', 'dag.json');
    const folderStructurePath = path.join(process.cwd(), '..', 'codebase_output', 'folder_structure.json');
    
    // Check if files exist
    if (!fs.existsSync(dagPath) || !fs.existsSync(folderStructurePath)) {
      console.error('Files not found at paths:', { dagPath, folderStructurePath });
      return res.status(404).json({ error: 'Codebase data files not found' });
    }
    
    // Read and parse the files
    const dagData = JSON.parse(fs.readFileSync(dagPath, 'utf8'));
    const folderStructureData = JSON.parse(fs.readFileSync(folderStructurePath, 'utf8'));
    
    // Return the data
    res.status(200).json({ 
      dag: dagData, 
      folderStructure: folderStructureData 
    });
  } catch (error) {
    console.error('Error reading codebase data:', error);
    res.status(500).json({ error: 'Failed to load codebase data', message: error.message });
  }
}