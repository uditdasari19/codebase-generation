from typing import Dict, Any, Optional, List
from openai import OpenAI

from tenacity import retry, stop_after_attempt, wait_exponential
from dotenv import load_dotenv
import os
import json

# Load environment variables
load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

class LLMComparator:
    """
    This class is used to compare the output of a command with the expected behavior.
    It uses LLM to analyze the output and provide a structured analysis.
    """
    def __init__(self, config: Dict[str, Any]):
        """Initialize the LLM Comparator."""
        self.config = config
        self.openai_api_key = os.getenv("OPENAI_API_KEY")
        if self.openai_api_key:
            # Comparison criteria
            self.criteria = {
                "functionality": "Does the output achieve the intended functionality?",
                "completeness": "Is the output complete or partial?",
                "correctness": "Are there any errors or unexpected behaviors?",
                "efficiency": "Is the output efficient and optimal?",
            }

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
    def compare(self, expected_behavior: str, actual_output: Dict[str, Any]) -> Dict[str, Any]:
        """Compare actual output with expected behavior."""
        if not self.openai_api_key:
            return {
                "error": "OpenAI API key not found",
                "comparison_successful": False
            }

        try:
            # Extract relevant information from actual output
            output_text = actual_output.get("processed_output", "")
            error_type = actual_output.get("error_type")
            success = actual_output.get("success", False)

            # Prepare comparison prompt
            comparison_prompt = self._prepare_comparison_prompt(
                expected_behavior,
                output_text,
                error_type,
                success
            )

            # Get LLM analysis
            analysis = self._get_llm_analysis(comparison_prompt)

            # Process and structure the analysis
            structured_analysis = self._structure_analysis(analysis)

            return {
                "comparison_successful": True,
                "analysis": structured_analysis,
                "semantic_match_score": self._calculate_match_score(structured_analysis),
                "discrepancies": self._identify_discrepancies(structured_analysis),
                "suggestions": self._generate_suggestions(structured_analysis)
            }

        except Exception as e:
            return {
                "error": f"Comparison failed: {str(e)}",
                "comparison_successful": False
            }

    def _prepare_comparison_prompt(
        self,
        expected_behavior: str,
        actual_output: str,
        error_type: Optional[str],
        success: bool
    ) -> str:
        """Prepare the prompt for LLM analysis."""
        return f"""
Compare the following command execution results:

Expected Behavior:
{expected_behavior}

Actual Output:
{actual_output}

Success: {success}
Error Type: {error_type if error_type else 'None'}

Analyze the results based on these criteria:
{json.dumps(self.criteria, indent=2)}

Provide a structured analysis including:
1. Match assessment for each criterion (0-1 score)
2. Identified discrepancies
3. Suggestions for improvement

Respond in JSON format with these keys:
{{"criteria_scores": {{}}, "discrepancies": [], "suggestions": []}}
"""

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
    def _get_llm_analysis(self, prompt: str) -> Dict[str, Any]:
        """Get analysis from LLM."""
        try:
            response = client.chat.completions.create(model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are an expert in analyzing command execution results. Provide detailed, structured analysis in JSON format."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            max_tokens=500,
            response_format={"type": "json_object"}
            )
            return json.loads(response.choices[0].message.content)
        except Exception as e:
            raise ValueError(f"LLM analysis failed: {str(e)}")

    def _structure_analysis(self, raw_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """Structure and validate the LLM analysis."""
        structured = {
            "criteria_scores": {},
            "discrepancies": [],
            "suggestions": []
        }

        # Validate and process criteria scores
        for criterion, score in raw_analysis.get("criteria_scores", {}).items():
            if isinstance(score, (int, float)) and 0 <= score <= 1:
                structured["criteria_scores"][criterion] = score

        # Validate and process discrepancies
        discrepancies = raw_analysis.get("discrepancies", [])
        structured["discrepancies"] = [
            str(d) for d in discrepancies if isinstance(d, (str, int, float))
        ]

        # Validate and process suggestions
        suggestions = raw_analysis.get("suggestions", [])
        structured["suggestions"] = [
            str(s) for s in suggestions if isinstance(s, (str, int, float))
        ]

        return structured

    def _calculate_match_score(self, analysis: Dict[str, Any]) -> float:
        """Calculate overall semantic match score."""
        scores = analysis.get("criteria_scores", {})
        if not scores:
            return 0.0

        # Calculate weighted average of scores
        weights = {
            "functionality": 0.4,
            "completeness": 0.3,
            "correctness": 0.2,
            "efficiency": 0.1
        }

        total_score = 0
        total_weight = 0

        for criterion, score in scores.items():
            weight = weights.get(criterion, 0.1)
            total_score += score * weight
            total_weight += weight

        return total_score / total_weight if total_weight > 0 else 0.0

    def _identify_discrepancies(self, analysis: Dict[str, Any]) -> List[str]:
        """Process and prioritize discrepancies."""
        discrepancies = analysis.get("discrepancies", [])

        # Filter out empty or invalid discrepancies
        valid_discrepancies = [d for d in discrepancies if d and isinstance(d, str)]

        # Sort by potential impact (simple heuristic: length of description)
        return sorted(valid_discrepancies, key=len, reverse=True)

    def _generate_suggestions(self, analysis: Dict[str, Any]) -> List[str]:
        """Generate actionable suggestions based on analysis."""
        suggestions = analysis.get("suggestions", [])

        # Filter out empty or invalid suggestions
        valid_suggestions = [s for s in suggestions if s and isinstance(s, str)]

        # Prioritize suggestions (simple heuristic: length of suggestion)
        return sorted(valid_suggestions, key=len, reverse=True)

if __name__ == "__main__":
    # Example usage
    config = {
        "semantic_matching_threshold": 0.85,
        "llm_comparison_enabled": True
    }
    comparator = LLMComparator(config)
    result = comparator.compare(
        "List all files in the current directory",
        {
            "processed_output": "file1.txt\nfile2.txt",
            "success": True,
            "error_type": None
        }
    )
    print(json.dumps(result, indent=2)) 