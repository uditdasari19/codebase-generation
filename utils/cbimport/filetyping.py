from typing import Set
import os
import fnmatch
import mimetypes

# Default patterns to ignore (similar to .gitignore)
DEFAULT_IGNORE_PATTERNS = {
    # Python
    '*.pyc', '__pycache__/', '*.pyo', '*.pyd', '.Python', '.env', '.venv/', 'venv/',
    'ENV/', 'env/', 'build/', 'develop-eggs/', 'dist/', 'downloads/', 'eggs/',
    '.eggs/', 'lib/', 'lib64/', 'parts/', 'sdist/', 'var/', '*.egg-info/',
    '.installed.cfg', '*.egg',
    
    # Node
    'node_modules/', 'npm-debug.log*', 'yarn-debug.log*', 'yarn-error.log*',
    '.npm/', '.yarn/',
    
    # IDEs and editors
    '.idea/', '.vscode/', '*.swp', '*.swo', '*.swn', '*.bak',
    
    # OS
    '.DS_Store', 'Thumbs.db'
}

# Common binary file extensions
BINARY_FILE_EXTENSIONS = {
    # Images
    '.jpg', '.jpeg', '.png', '.gif', '.bmp', '.ico', '.webp', '.tiff',
    # Audio
    '.mp3', '.wav', '.ogg', '.m4a', '.flac',
    # Video
    '.mp4', '.avi', '.mov', '.wmv', '.flv', '.mkv',
    # Documents
    '.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx',
    # Archives
    '.zip', '.rar', '.7z', '.tar', '.gz', '.bz2',
    # Executables
    '.exe', '.dll', '.so', '.dylib',
    # Other binary
    '.bin', '.dat', '.db', '.sqlite'
}

def should_ignore_file(filepath: str, ignore_patterns: Set[str] = DEFAULT_IGNORE_PATTERNS) -> bool:
    """Check if a file should be ignored based on patterns."""
    path_parts = filepath.split(os.sep)
    for pattern in ignore_patterns:
        if pattern.endswith('/'):  # Directory pattern
            dir_name = pattern[:-1]
            if dir_name in path_parts:
                return True
        else:  # File pattern
            if any(part.startswith('.') for part in path_parts):  # Hidden files/dirs
                return True
            if any(fnmatch.fnmatch(filepath, pattern) for pattern in ignore_patterns):
                return True
    return False

def get_file_type(filepath: str) -> str:
    """
    Detect file type using file extension and basic content analysis.
    Returns the detected mime type or file type description.
    """
    # Get filename and check if it's a README file first
    filename = os.path.basename(filepath).lower()
    if filename.startswith('readme.') or filename == 'readme':
        return 'text/markdown'
        
    # First try to get mime type from extension
    mime_type, _ = mimetypes.guess_type(filepath)
    if mime_type:
        return mime_type
        
    # If no mime type found, try to determine based on extension
    ext = os.path.splitext(filepath)[1].lower()
    
    # Common text file extensions
    text_extensions = {
        '.txt': 'text/plain',
        '.md': 'text/markdown',
        '.markdown': 'text/markdown',
        '.rst': 'text/x-rst',
        '.csv': 'text/csv',
        '.json': 'application/json',
        '.xml': 'application/xml',
        '.yaml': 'application/x-yaml',
        '.yml': 'application/x-yaml',
        '.ini': 'text/plain',
        '.conf': 'text/plain',
        '.cfg': 'text/plain',
        '.log': 'text/plain',
        '.toml': 'text/plain',
        '.properties': 'text/plain'
    }
    
    # Code file extensions
    code_extensions = {
        '.py': 'text/x-python',
        '.js': 'text/javascript',
        '.ts': 'text/typescript',
        '.html': 'text/html',
        '.css': 'text/css',
        '.java': 'text/x-java',
        '.cpp': 'text/x-c++',
        '.c': 'text/x-c',
        '.h': 'text/x-c',
        '.hpp': 'text/x-c++',
        '.rb': 'text/x-ruby',
        '.php': 'text/x-php',
        '.go': 'text/x-go',
        '.rs': 'text/x-rust',
        '.swift': 'text/x-swift',
        '.sh': 'text/x-shellscript',
        '.bat': 'text/x-bat',
        '.ps1': 'text/x-powershell',
        '.sql': 'text/x-sql',
        '.r': 'text/x-r',
        '.dart': 'text/x-dart',
        '.kt': 'text/x-kotlin'
    }
    
    if ext in text_extensions:
        return text_extensions[ext]
    elif ext in code_extensions:
        return code_extensions[ext]
        
    # Try to detect if it's a text file by reading a small chunk
    try:
        with open(filepath, 'rb') as f:
            chunk = f.read(1024)
            if b'\0' in chunk:  # Binary files typically contain null bytes
                return 'application/octet-stream'
            # Try to decode as text
            try:
                chunk.decode('utf-8')
                return 'text/plain'
            except UnicodeDecodeError:
                return 'application/octet-stream'
    except Exception as e:
        print(f"Error detecting file type for {filepath}: {str(e)}")
        return 'unknown'

def is_binary_or_media_file(filepath: str) -> bool:
    """Determine if a file is binary/media based on its extension and content."""
    # Check extension first
    ext = os.path.splitext(filepath)[1].lower()
    if ext in BINARY_FILE_EXTENSIONS:
        return True
        
    # Get mime type
    mime_type = get_file_type(filepath)
    
    # Known binary mime type prefixes
    binary_mime_prefixes = {
        'image/', 
        'audio/', 
        'video/',
        'application/pdf',
        'application/msword',
        'application/vnd.ms-',
        'application/vnd.openxmlformats-',
        'application/x-executable',
        'application/x-sharedlib',
        'application/x-object',
        'application/x-archive',
        'application/x-dosexec',
        'application/zip',
        'application/x-compress',
        'application/x-tar',
        'application/x-bzip2',
        'application/x-gzip',
        'application/octet-stream'
    }
    
    # Check if it's a known binary mime type
    if mime_type != "unknown":
        return any(mime_type.startswith(prefix) for prefix in binary_mime_prefixes)
    
    # If mime type detection failed, try reading a small chunk
    try:
        with open(filepath, 'rb') as f:
            chunk = f.read(1024)
            return b'\0' in chunk  # Binary files typically contain null bytes
    except Exception:
        return False