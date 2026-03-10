import os
from typing import Dict, Any

from utils.cbimport.import_content import import_repo
from utils.cbdbg.structuring import generate_codebase_structure_brief

def importcb(source: str, output_path: str = None, decisive_mode: bool = False) -> Dict[str, Any]:
    """
    Main function to import and analyze a repository.
    
    Args:
        source: GitHub URL or path to local repository
        output_path: Optional path to save the analysis results
        
    Returns:
        Dictionary containing dag and structure
    """
    # Import and analyze the repository
    try:
        print(f"Importing and analyzing repository from: {source}")
        dag, structure = import_repo(source, decisive_mode=decisive_mode)
        
        # Print a brief summary of the imported structure
        print("\nImported Codebase Structure:")
        print(generate_codebase_structure_brief(structure))
        
        # Save results if output_path is provided
        if output_path:
            os.makedirs(output_path, exist_ok=True)
            import json
            
            # Convert FileNode objects to dictionaries for JSON serialization
            serializable_dag = {}
            for key, value in dag.items():
                try:
                    if 'info' in value and value['info'] is not None:
                        serializable_dag[key] = {
                            'info': {
                                'filename': value['info'].filename,
                                'filepath': value['info'].filepath,
                                'file_description': value['info'].file_description,
                                'programming_language': value['info'].programming_language,
                                'dependencies': value['info'].dependencies
                            },
                            'dependencies': value.get('dependencies', []),
                            'analysis': value.get('analysis', {})
                        }
                        if 'rawc' in value:
                            serializable_dag[key]['rawc'] = value['rawc']
                except Exception as e:
                    print(f"Error serializing data for {key}: {str(e)}")
                    # Create a minimal entry for this file
                    serializable_dag[key] = {
                        'info': {
                            'filename': os.path.basename(key),
                            'filepath': key,
                            'file_description': f"Error during serialization: {str(e)}",
                            'programming_language': "Unknown",
                            'dependencies': []
                        },
                        'dependencies': [],
                        'analysis': {
                            'programming_language': 'Unknown',
                            'overall_summary': f"Error during serialization: {str(e)}"
                        }
                    }
                    if 'rawc' in value:
                        serializable_dag[key]['rawc'] = value['rawc']
            
            with open(os.path.join(output_path, 'dag.json'), 'w') as f:
                json.dump(serializable_dag, f, indent=2)
                
            with open(os.path.join(output_path, 'structure.json'), 'w') as f:
                json.dump(structure, f, indent=2)
                
            print(f"\nAnalysis results saved to: {output_path}")
        
        return {
            "dag": dag,
            "structure": structure
        }
    except Exception as e:
        print(f"Error in importcb: {str(e)}")
        # Return empty structures on error
        return {
            "dag": {},
            "structure": {},
            "error": str(e)
        }