# Commands and Preferences

## Important Commands
- **Time Machine Commands**: 
  - `python main.py time list` - List all snapshots
  - `python main.py time create <directory>` - Create a new snapshot
  - `python main.py time create <directory> --no-auto-description` - Create snapshot without AI-generated description
  - `python main.py time restore <snapshot_id> <target_dir>` - Restore a snapshot
  - `python main.py time index <snapshot_id>` - Index a specific snapshot
  - `python main.py time index --all` - Index all snapshots
  - `python main.py time search <snapshot_id> "<query>"` - Search a specific snapshot
  - `python main.py time diff <snapshot_id1> <snapshot_id2>` - Show differences between snapshots

## Code Style Preferences
- Python indentation: 4 spaces
- Max line length: 88 characters

## Debugging Tips
- If snapshot indexing fails with "Auto indexing module not available", make sure to run from the project root directory
- The project uses sentence-transformers for semantic search indexing