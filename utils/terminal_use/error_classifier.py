from typing import Dict, Any, List, Optional
import re
from dataclasses import dataclass

@dataclass
class ErrorClassification:
    error_type: str
    confidence: float
    details: str
    suggested_fix: Optional[str] = None

class ErrorClassifier:
    def __init__(self, config: Dict[str, Any]):
        """Initialize the Error Classifier."""
        self.config = config
        
        # Type 1 error patterns (false positives)
        self.type1_patterns = {
            "permission_warning": (
                r"warning:.*permission",
                "Warning about permissions that doesn't affect execution"
            ),
            "deprecation_notice": (
                r"deprecated|will be removed in future",
                "Deprecation notice that doesn't affect current execution"
            ),
            "info_message": (
                r"info:|note:|hint:",
                "Informational message incorrectly marked as error"
            ),
        }
        
        # Type 2 error patterns (false negatives)
        self.type2_patterns = {
            "silent_failure": (
                r"^$",
                "Command produced no output but may have failed"
            ),
            "partial_completion": (
                r"partially completed|incomplete",
                "Command only partially completed but reported success"
            ),
            "resource_exhaustion": (
                r"resource|memory|disk|space",
                "Resource-related issues that weren't properly reported"
            ),
        }

    def classify(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """Classify errors in command output."""
        output = result.get("processed_output", "")
        return_code = result.get("return_code", -1)
        error_type = result.get("error_type")

        classifications = []

        # Check for Type 1 errors (false positives)
        if return_code != 0 and self._is_false_positive(output):
            type1_classification = self._classify_type1(output)
            if type1_classification:
                classifications.append(type1_classification)

        # Check for Type 2 errors (false negatives)
        if return_code == 0 and self._might_have_failed(output):
            type2_classification = self._classify_type2(output)
            if type2_classification:
                classifications.append(type2_classification)

        return {
            "has_errors": bool(classifications),
            "classifications": [
                {
                    "error_type": c.error_type,
                    "confidence": c.confidence,
                    "details": c.details,
                    "suggested_fix": c.suggested_fix
                }
                for c in classifications
            ],
            "error_summary": self._generate_error_summary(classifications)
        }

    def _is_false_positive(self, output: str) -> bool:
        """Check if the error might be a false positive."""
        return any(
            re.search(pattern, output, re.IGNORECASE)
            for pattern, _ in self.type1_patterns.values()
        )

    def _might_have_failed(self, output: str) -> bool:
        """Check if a successful command might have actually failed."""
        return any(
            re.search(pattern, output, re.IGNORECASE)
            for pattern, _ in self.type2_patterns.values()
        )

    def _classify_type1(self, output: str) -> Optional[ErrorClassification]:
        """Classify Type 1 error (false positive)."""
        for error_type, (pattern, description) in self.type1_patterns.items():
            if re.search(pattern, output, re.IGNORECASE):
                confidence = self._calculate_confidence(output, pattern)
                return ErrorClassification(
                    error_type=f"type1_{error_type}",
                    confidence=confidence,
                    details=description,
                    suggested_fix=self._suggest_fix_type1(error_type)
                )
        return None

    def _classify_type2(self, output: str) -> Optional[ErrorClassification]:
        """Classify Type 2 error (false negative)."""
        for error_type, (pattern, description) in self.type2_patterns.items():
            if re.search(pattern, output, re.IGNORECASE):
                confidence = self._calculate_confidence(output, pattern)
                return ErrorClassification(
                    error_type=f"type2_{error_type}",
                    confidence=confidence,
                    details=description,
                    suggested_fix=self._suggest_fix_type2(error_type)
                )
        return None

    def _calculate_confidence(self, output: str, pattern: str) -> float:
        """Calculate confidence score for error classification."""
        # Simple confidence calculation based on pattern matches
        matches = len(re.findall(pattern, output, re.IGNORECASE))
        # More matches = higher confidence, max 0.95
        return min(0.5 + (matches * 0.15), 0.95)

    def _suggest_fix_type1(self, error_type: str) -> str:
        """Suggest fix for Type 1 error."""
        fixes = {
            "permission_warning": "Check if the warning can be safely ignored or use appropriate permissions",
            "deprecation_notice": "Update to use recommended alternative method",
            "info_message": "Can be safely ignored - this is just informational"
        }
        return fixes.get(error_type, "Review the error message carefully to confirm if it's a real error")

    def _suggest_fix_type2(self, error_type: str) -> str:
        """Suggest fix for Type 2 error."""
        fixes = {
            "silent_failure": "Add explicit error checking or use verbose mode",
            "partial_completion": "Add completion verification steps",
            "resource_exhaustion": "Add resource availability checks before execution"
        }
        return fixes.get(error_type, "Add additional validation to verify command success")

    def _generate_error_summary(self, classifications: List[ErrorClassification]) -> str:
        """Generate a human-readable summary of error classifications."""
        if not classifications:
            return "No errors detected"
            
        summary_parts = []
        for c in classifications:
            confidence_str = f"{c.confidence*100:.0f}%"
            summary_parts.append(
                f"{c.error_type} (confidence: {confidence_str}): {c.details}"
            )
        
        return "\n".join(summary_parts)

if __name__ == "__main__":
    # Example usage
    config = {"error_types": ["type1", "type2"], "error_detail_level": "comprehensive"}
    classifier = ErrorClassifier(config)
    result = {
        "processed_output": "warning: some files could not be accessed",
        "return_code": 1,
        "error_type": "permission_denied"
    }
    classification = classifier.classify(result)
    print(classification) 