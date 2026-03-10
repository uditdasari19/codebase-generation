import json
import re
from typing import Dict, Tuple, Optional

from models import call_llm_small_input

def detect_and_replace_constants(text: str) -> Tuple[str, Dict[str, str]]:
    """
    Detects mathematical or scientific constants in text and replaces them with descriptive placeholders.
    
    Args:
        text: The input text chunk to process
        
    Returns:
        Tuple containing:
            - Modified text with constants replaced by placeholders
            - Dictionary mapping placeholders to their original values
    """
    prompt = f"""
    Analyze the following text and identify any mathematical or scientific constants (like digits of pi, 
    mathematical series, scientific constants, etc.). Replace these constants with descriptive placeholders 
    using the format [CONST:descriptor].

    For example:
    - "The first digits of pi are 3.14159265358979323846" → "The first digits of pi are [CONST:pi_first_20_digits]"
    - "Avogadro's number is 6.02214076×10^23" → "Avogadro's number is [CONST:avogadro_number]"

    After processing the text, provide a JSON mapping of all placeholders to their original values.

    Text to process:
    {text}

    Respond in the following format:
    PROCESSED_TEXT:
    <the text with constants replaced by placeholders>

    CONSTANTS_MAPPING:
    <JSON dictionary mapping placeholders to their original values>

    Only replace actual constants that take significant space. Do not replace simple numbers or brief references.
    """
    
    response = call_llm_small_input(prompt, text, "high")
    
    # Extract the processed text and constants mapping from the response
    processed_text = ""
    constants_mapping = {}
    
    text_match = re.search(r"PROCESSED_TEXT:\s*(.*?)(?=CONSTANTS_MAPPING:|$)", response, re.DOTALL)
    if text_match:
        processed_text = text_match.group(1).strip()
    
    mapping_match = re.search(r"CONSTANTS_MAPPING:\s*(.*?)$", response, re.DOTALL)
    if mapping_match:
        mapping_text = mapping_match.group(1).strip()
        try:
            constants_mapping = json.loads(mapping_text)
        except json.JSONDecodeError:
            # If JSON parsing fails, try to extract the mapping manually
            pattern = r'\[CONST:([^\]]+)\]'
            placeholders = re.findall(pattern, processed_text)
            
            # Create a mapping based on what we can find in the text
            for placeholder in placeholders:
                if f"[CONST:{placeholder}]" in processed_text and placeholder not in constants_mapping:
                    constants_mapping[f"[CONST:{placeholder}]"] = "Unknown original value"
    
    return processed_text, constants_mapping


def restore_constants(text: str, constants_mapping: Dict[str, str]) -> str:
    """
    Restores constants from their placeholders using the provided mapping.
    
    Args:
        text: Text with placeholders
        constants_mapping: Dictionary mapping placeholders to their original values
        
    Returns:
        Text with constants restored
    """
    result = text
    for placeholder, original in constants_mapping.items():
        result = result.replace(placeholder, original)
    return result


if __name__ == "__main__":
    # Test case: Complex scientific text with multiple constants
    test_text = """In my advanced physics research, I've been studying the relationships between fundamental constants 
    and their applications in quantum mechanics. The calculations begin with the speed of light (299,792,458 m/s) 
    interacting with Planck's constant (6.62607015×10^−34 J⋅Hz^−1). When we combine these with the gravitational 
    constant (6.67430×10^−11 m³⋅kg^−1⋅s^−2), we start to see interesting patterns. The really fascinating part comes 
    when we look at the first 100 digits of pi (3.141592653589793238462643383279502884197169399375105820974944592307
    816406286208998628034825342117067) and how they relate to quantum phenomena. This becomes even more intriguing 
    when we factor in Avogadro's number (6.02214076×10^23 mol^−1) and the Boltzmann constant (1.380649×10^−23 J⋅K^−1).
    The electron rest mass (9.1093837015×10^−31 kg) also plays a crucial role in these calculations."""
    
    processed, mapping = detect_and_replace_constants(test_text)
    print("Original:", test_text)
    print("Processed:", processed)
    print("Mapping:", mapping)
    print("Restored:", restore_constants(processed, mapping))