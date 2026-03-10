"""Pattern matching and fix generation system."""

from .base import (
    Pattern,
    PatternMatch,
    BasePatternMatcher,
    FixTemplate,
    BaseFixGenerator,
    ValidationError,
    FixValidator
)
from .common import (
    COMMON_PATTERNS,
    COMMON_FIX_TEMPLATES,
    get_language_patterns,
    get_language_fix_templates
)
from .language.javascript_patterns import JavaScriptPatternMatcher, JavaScriptFixGenerator

__all__ = [
    # Base classes
    'Pattern',
    'PatternMatch',
    'BasePatternMatcher',
    'FixTemplate',
    'BaseFixGenerator',
    'ValidationError',
    'FixValidator',
    
    # Common patterns and templates
    'COMMON_PATTERNS',
    'COMMON_FIX_TEMPLATES',
    'get_language_patterns',
    'get_language_fix_templates',
    
    # Language-specific implementations
    'JavaScriptPatternMatcher',
    'JavaScriptFixGenerator'
] 