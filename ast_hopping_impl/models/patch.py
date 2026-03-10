from dataclasses import dataclass
from typing import Optional

@dataclass
class Patch:
    """A patch representing a code change to be applied.
    
    Attributes:
        id: The handle ID where the patch should be applied
        diff: The unified diff string showing the change context and modifications, including
              the surrounding code before and after the change location to provide context
              for where the update should be applied
    """
    id: str
    diff: str
