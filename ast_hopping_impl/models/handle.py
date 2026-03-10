from dataclasses import dataclass, field
from typing import Optional, List, Tuple
import mmh3  # MurmurHash3 for fingerprinting
from tree_sitter import Point

@dataclass
class Handle:
    """A lightweight reference to a code element with semantic information."""
    
    # Unique identifier (e.g. "F:src/core/math.py:42") 
    id: str
    
    # Type of the code element (function, class, module etc)
    element_type: str
    
    # Fully qualified name (e.g. "math.add")
    qualified_name: str
    
    # Location in source file
    byte_span: Optional[Tuple[int, int]] = None  # Give it a default value

    # Start point in the source file
    start_point: Optional[Point] = None

    # End point in the source file
    end_point: Optional[Point] = None
    
    # Parent element ID (e.g. "M:src/core/math.py")
    parent_id: Optional[str] = None
    
    # Child element IDs
    child_ids: List[str] = field(default_factory=list)
    
    # Function/method signature if applicable
    signature: Optional[str] = None
    
    # First few lines of docstring if present 
    docstring_summary: Optional[str] = None
    
    # Token sketch - first k identifiers and fingerprint of rest
    identifier_prefix: List[str] = None  # First k identifiers
    token_fingerprint: bytes = None  # MinHash of remaining tokens

    raw_content: Optional[str] = None
    
    def __post_init__(self):
        if self.identifier_prefix is None:
            self.identifier_prefix = []
        if self.token_fingerprint is None:
            self.token_fingerprint = b''
        if self.child_ids is None:
            self.child_ids = []
            
    def fingerprint_tokens(self, tokens: List[str], k: int = 3):
        """Generate token sketch from token stream.
        
        Args:
            tokens: List of code tokens
            k: Number of leading identifiers to keep
        """
        # Store first k identifiers for prefix
        self.identifier_prefix = tokens[:k]
        
        # Hash remaining tokens into fingerprint
        remaining = ' '.join(tokens[k:])
        self.token_fingerprint = mmh3.hash_bytes(remaining.encode())
