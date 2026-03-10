import logging
import os
import time
import requests
from typing import Dict, Any, Optional


def call_qwen_coder(
    system_prompt: str, user_prompt: str, max_tokens: int = 4096
) -> str:
    """
    Makes a call to Qwen 2.5 Coder 32B Instruct model via OpenRouter API.

    Args:
        system_prompt: The system prompt to guide the model's behavior
        user_prompt: The user's input/code context
        max_tokens: Maximum number of tokens to generate (default: 4096)

    Returns:
        The generated text response from the model
    """
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise ValueError("OPENROUTER_API_KEY environment variable not set")

    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    payload = {
        "model": "qwen/qwen-2.5-coder-32b-instruct",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "max_tokens": max_tokens,
        "temperature": 0.1,  # Low temperature for more deterministic code completions
        "top_p": 0.95,
    }

    # Add retry logic for API errors
    max_retries = 3
    for attempt in range(max_retries):
        try:
            response = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers=headers,
                json=payload,
            )
            response.raise_for_status()

            result = response.json()
            return result["choices"][0]["message"]["content"].strip()

        except requests.exceptions.RequestException as e:
            if attempt < max_retries - 1:
                # Exponential backoff: 2, 4, 8... seconds
                wait_time = 2 ** (attempt + 1)
                print(f"API error: {e}. Retrying in {wait_time} seconds...")
                time.sleep(wait_time)
            else:
                return f"Error calling Qwen Coder model: {str(e)}"

    return "Failed to get response after multiple retries."


def call_olympic_coder(
    system_prompt: str, user_prompt: str, max_tokens: int = 4096
) -> str:
    """
    Makes a call to Open-R1 Olympic Coder 32B model via OpenRouter API.

    Args:
        system_prompt: The system prompt to guide the model's behavior
        user_prompt: The user's input/code context
        max_tokens: Maximum number of tokens to generate (default: 4096)

    Returns:
        The generated text response from the model
    """
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise ValueError("OPENROUTER_API_KEY environment variable not set")

    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    payload = {
        "model": "open-r1/olympiccoder-32b:free",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "max_tokens": max_tokens,
        "temperature": 0.1,  # Low temperature for more deterministic code completions
        "top_p": 0.95,
    }

    # Add retry logic for API errors
    max_retries = 3
    for attempt in range(max_retries):
        try:
            response = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers=headers,
                json=payload,
            )
            response.raise_for_status()

            result = response.json()
            logging.info(f"Result of call_olympic_coder: {result}")
            return result["choices"][0]["message"]["content"].strip()

        except requests.exceptions.RequestException as e:
            if attempt < max_retries - 1:
                # Exponential backoff: 2, 4, 8... seconds
                wait_time = 2 ** (attempt + 1)
                print(f"API error: {e}. Retrying in {wait_time} seconds...")
                time.sleep(wait_time)
            else:
                return f"Error calling Olympic Coder model: {str(e)}"

    return "Failed to get response after multiple retries."


# Test code for Olympic Coder and Qwen Coder with timing
if __name__ == "__main__":
    # Example usage with code autocomplete request
    system_prompt = "You are a helpful coding assistant. Complete the code based on the context provided."
    user_prompt = """
    def calculate_statistics(data):
        # Calculate basic statistics for a list of numbers.
        if not data:
            return None
            
        # Calculate mean
        mean = sum(data) / len(data)
        
        # Calculate median
        sorted_data = sorted(data)
        n = len(sorted_data)
        if n % 2 == 0:
            median = (sorted_data[n//2 - 1] + sorted_data[n//2]) / 2
        else:
            median = sorted_data[n//2]
            
        # Now calculate standard deviation
    """

    # Test Olympic Coder
    print("Testing Olympic Coder API call for code autocomplete...")
    olympic_start_time = time.time()
    olympic_response = call_olympic_coder(system_prompt, user_prompt)
    olympic_end_time = time.time()
    olympic_duration = olympic_end_time - olympic_start_time

    print(f"\nResponse from Olympic Coder (took {olympic_duration:.2f} seconds):")
    print("-" * 50)
    print(olympic_response)
    print("-" * 50)

    # Test Qwen Coder
    print("\nTesting Qwen Coder API call for code autocomplete...")
    qwen_start_time = time.time()
    qwen_response = call_qwen_coder(system_prompt, user_prompt)
    qwen_end_time = time.time()
    qwen_duration = qwen_end_time - qwen_start_time

    print(f"\nResponse from Qwen Coder (took {qwen_duration:.2f} seconds):")
    print("-" * 50)
    print(qwen_response)
    print("-" * 50)

    # Compare times
    print("\nPerformance Comparison:")
    print(f"Olympic Coder: {olympic_duration:.2f} seconds")
    print(f"Qwen Coder: {qwen_duration:.2f} seconds")
    print(f"Difference: {abs(olympic_duration - qwen_duration):.2f} seconds")
    faster_model = "Olympic Coder" if olympic_duration < qwen_duration else "Qwen Coder"
    print(f"Faster model: {faster_model}")
