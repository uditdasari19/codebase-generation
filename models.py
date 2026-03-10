import os
import tiktoken
import mimetypes

from openai import OpenAI
from dotenv import load_dotenv
import concurrent.futures
import time
import openai
import anthropic
import requests
import re
import base64
from typing import List, Dict, Any, Optional, Union
import httpx

# Import the latest Mistral client
from mistralai import Mistral
import base64
import mimetypes
import cv2


load_dotenv()

################
# Counts tokens using the cl100k_base encoding.
################
def count_tokens(text: str) -> int:
    """Count tokens using the cl100k_base encoding (used by Claude models)."""
    try:
        encoding = tiktoken.get_encoding("cl100k_base")  # Changed from "o200k_base" to "cl100k_base"
        tokens = encoding.encode(text)
        return len(tokens)
    except Exception as e:
        # Approximate token count (roughly 4 chars per token)
        return len(text) // 4

################
# Attempts to split text into chunks of ~32k tokens on intelligent boundaries.
# Uses regex for better detection of sentence boundaries and code structures.
# Ensures chunks don't split inside code blocks, string literals, or mid-sentence.
################
# If the code block is too large, it should be split into multiple chunks.
def chunk_text(text: str) -> list:
    """
    Splits text into chunks of ~32k tokens on intelligent boundaries.
    Uses regex for better detection of sentence boundaries and code structures.
    Ensures chunks don't split inside code blocks, string literals, or mid-sentence.
    """
    encoding = tiktoken.get_encoding("cl100k_base")  # Use consistent encoding
    tokens = encoding.encode(text)
    chunks = []
    i = 0
    
    # Target chunk size increased to 32k
    target_chunk_size = 32000
    max_lookahead = 3000  # Increased lookahead for better boundaries
    
    # Pre-process the text to find all code blocks and string literals
    full_text = text  # Use original text instead of re-encoding/decoding
    
    # Find all code blocks and their token positions
    code_block_pattern = r'```[\s\S]*?```|`[^`]+`|\"{3}[\s\S]*?\"{3}|\'\'\'[\s\S]*?\'\'\'|\"[^\"]*\"|\'[^\']*\''
    code_blocks = []
    
    for match in re.finditer(code_block_pattern, full_text):
        start_pos = len(encoding.encode(full_text[:match.start()]))
        end_pos = len(encoding.encode(full_text[:match.end()]))
        code_blocks.append((start_pos, end_pos))
    
    while i < len(tokens):
        if len(tokens) - i <= target_chunk_size:
            # If remainder is under target size, use as final chunk
            chunks.append(encoding.decode(tokens[i:]))
            break
            
        # Look for boundary after target chunk size
        target_idx = i + target_chunk_size
        
        # Get a section of text to analyze for boundaries
        search_end_idx = min(target_idx + max_lookahead, len(tokens))
        search_text = encoding.decode(tokens[target_idx:search_end_idx])
        
        # Find the best boundary
        best_boundary = None
        best_priority = 0
        best_distance = max_lookahead  # Track distance from target
        
        # Check if target position is inside a code block
        in_code_block = any(start <= target_idx < end for start, end in code_blocks)
        
        if not in_code_block:
            # Priority 4: Section headers (highest priority)
            section_matches = list(re.finditer(r'\n#{1,6} ', search_text))
            if section_matches:
                for match in section_matches:
                    offset = match.start()
                    pos = target_idx + len(encoding.encode(search_text[:offset]))
                    
                    # Check if this position is inside a code block
                    if any(start <= pos < end for start, end in code_blocks):
                        continue
                        
                    distance = abs(pos - target_idx)
                    if best_priority < 4 or (best_priority == 4 and distance < best_distance):
                        best_boundary = pos
                        best_priority = 4
                        best_distance = distance
            
            # Priority 3: Paragraph breaks
            if best_priority < 3:
                paragraph_matches = list(re.finditer(r'\n\s*\n', search_text))
                if paragraph_matches:
                    for match in paragraph_matches:
                        offset = match.start() + 1  # +1 to include the first newline
                        pos = target_idx + len(encoding.encode(search_text[:offset]))
                        
                        # Check if this position is inside a code block
                        if any(start <= pos < end for start, end in code_blocks):
                            continue
                            
                        distance = abs(pos - target_idx)
                        if best_priority < 3 or (best_priority == 3 and distance < best_distance):
                            best_boundary = pos
                            best_priority = 3
                            best_distance = distance
            
            # Priority 2: Sentence boundaries
            if best_priority < 2:
                # Look for sentence endings followed by space and capital letter
                sentence_matches = list(re.finditer(r'[.!?]\s+[A-Z]', search_text))
                if sentence_matches:
                    for match in sentence_matches:
                        offset = match.start() + 1  # +1 to include the punctuation
                        pos = target_idx + len(encoding.encode(search_text[:offset]))
                        
                        # Check if this position is inside a code block
                        if any(start <= pos < end for start, end in code_blocks):
                            continue
                        
                        distance = abs(pos - target_idx)
                        if best_priority < 2 or (best_priority == 2 and distance < best_distance):
                            best_boundary = pos
                            best_priority = 2
                            best_distance = distance
            
            # Priority 1: Any punctuation followed by space
            if best_priority < 1:
                punct_matches = list(re.finditer(r'[.,;:]\s', search_text))
                if punct_matches:
                    for match in punct_matches:
                        offset = match.start() + 1  # +1 to include the punctuation
                        pos = target_idx + len(encoding.encode(search_text[:offset]))
                        
                        # Check if this position is inside a code block
                        if any(start <= pos < end for start, end in code_blocks):
                            continue
                            
                        distance = abs(pos - target_idx)
                        if best_priority < 1 or (best_priority == 1 and distance < best_distance):
                            best_boundary = pos
                            best_priority = 1
                            best_distance = distance
        
        # If we're in a code block or no good boundary found, find the end of the code block
        # or the next safe position
        if best_boundary is None:
            if in_code_block:
                # Find the end of the current code block
                for start, end in code_blocks:
                    if start <= target_idx < end:
                        best_boundary = end
                        break
            
            # If still no boundary, look for any space character as a last resort
            if best_boundary is None:
                space_matches = list(re.finditer(r'\s', search_text))
                if space_matches:
                    for match in space_matches:
                        offset = match.start()
                        pos = target_idx + len(encoding.encode(search_text[:offset]))
                        
                        # Check if this position is inside a code block
                        if any(start <= pos < end for start, end in code_blocks):
                            continue
                            
                        best_boundary = pos
                        break
                
                # If no space found, just use the target index
                if best_boundary is None:
                    best_boundary = target_idx
        
        # Create chunk and continue
        chunk = encoding.decode(tokens[i:best_boundary])
        chunks.append(chunk)
        i = best_boundary

    return chunks

################
# Makes a streaming call to the o4-mini model with the provided parameters.
# Collects the streamed text output, prints it as it arrives, returns the final text.
################
def _stream_openai_call(client: OpenAI, messages: list, reasoning_effort: str, model: str = "o3") -> str:
    response_text = ""
    # Add retry logic for 429/500/503 errors
    for attempt in range(10):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                reasoning_effort=reasoning_effort,
                stream=True
            )
            for chunk in response:
                if chunk.choices[0].delta.content is not None:
                    piece = chunk.choices[0].delta.content
                    print(piece, end="")
                    response_text += piece
            return response_text.strip()
        except openai.OpenAIError as e:
            # Check for the HTTP status
            if hasattr(e, 'http_status') and e.http_status in [429, 500, 502, 503]:
                print(f"Encountered error {e}. Waiting 60 seconds before retry...")
                time.sleep(60)
            else:
                # If it's not one of those status codes, re-raise
                raise e

    # After 10 failed attempts
    return "Apologies, there was a fatal error during computation."

################
# Main entry point for calling o3-mini with developer and user prompts. 
# If input is under 50k tokens, calls directly. Otherwise performs multi-pass chunking logic.
################
def _process_chunk_for_questions(chunk: str, model: str = "o3") -> str:
    """
    Helper function to process a single chunk for question detection.
    Makes direct API call and handles streaming output.
    """
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    question_detection_dev_prompt = """
Your task is to analyze text and extract ONLY the direct questions, requests, or prompts that a user is asking about the content. 
Do NOT extract questions that appear within the content itself.

Key Guidelines:
1. Look for clear indicators of user requests like:
   - Direct questions starting with "Can you", "How do I", "What is", etc.
   - Imperative commands like "Explain", "Analyze", "Help me", "Show me"
   - Requests ending with a question mark
   - Requests followed by a colon and then content

2. IGNORE questions that are:
   - Part of code examples or documentation
   - Quoted from articles or papers
   - Part of example conversations or dialogs
   - Rhetorical questions within content
   - Questions in error messages or logs

Examples:

INPUT 1:
Here's my React component:
```jsx
function Button() {
  return <button>Why click me?</button>
}
```
Can you explain why this button's onClick handler isn't working?

OUTPUT 1:
Can you explain why this button's onClick handler isn't working?

INPUT 2:
The paper states: "How does quantum entanglement affect quantum computing? This fundamental question has puzzled physicists for decades."
Please analyze the methods used in this paper to study quantum entanglement.

OUTPUT 2:
Please analyze the methods used in this paper to study quantum entanglement.

INPUT 3:
The error log shows:
Error: Why is the database connection failing?
What's causing these database connection errors in my logs?

OUTPUT 3:
What's causing these database connection errors in my logs?

Format:
- Output ONLY the extracted questions/requests, one per line
- If no user questions/requests are found, output "N"
- Do not include any explanations or additional text

Remember: You are looking for the user's actual questions/requests ABOUT the content, not questions that appear WITHIN the content itself.
"""

    response_text = ""
    
    # Add retry logic for 429/500/503 errors
    for attempt in range(10):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "developer", "content": question_detection_dev_prompt},
                    {"role": "user", "content": chunk}
                ],
                reasoning_effort="medium",
                stream=True
            )
            print(f"\n[Processing chunk for questions...]")
            for piece_chunk in response:
                if piece_chunk.choices[0].delta.content is not None:
                    piece = piece_chunk.choices[0].delta.content
                    print(piece, end="")
                    response_text += piece
            print()  # New line after streaming
            
            return response_text.strip()
        except openai.OpenAIError as e:
            if hasattr(e, 'http_status') and e.http_status in [429, 500, 502, 503]:
                print(f"Encountered error {e}. Waiting 60 seconds before retry...")
                time.sleep(60)
            else:
                raise e
    
    # After 10 failed attempts
    return "Apologies, there was a fatal error during computation."

def _detect_questions_from_chunks(all_chunks: list, model: str = "o3") -> list:
    """
    Detects questions/problems/requests from chunks of text concurrently, with retry logic.
    Returns a list of detected questions or a default directive if none found.
    """
    question_list = []
    retry_count = 0
    
    while retry_count < 2:
        question_detection_responses = []
        found_questions = False
        
        # Process all chunks concurrently
        with concurrent.futures.ThreadPoolExecutor() as executor:
            # Create futures for all chunks
            future_to_chunk = {
                executor.submit(
                    _process_chunk_for_questions, 
                    chunk
                ): chunk for chunk in all_chunks
            }
            
            # Collect results as they complete
            for future in concurrent.futures.as_completed(future_to_chunk):
                try:
                    detect_output = future.result()
                    question_detection_responses.append(detect_output)
                except Exception as e:
                    print(f"Error processing chunk: {e}")
                    question_detection_responses.append("N")  # Fallback on error
        
        # Check for questions in responses
        for resp in question_detection_responses:
            if resp.strip() != "N":
                question_list.append(resp.strip())
                found_questions = True
        
        # Break if questions found, otherwise retry
        if found_questions or retry_count >= 2:
            break
        retry_count += 1

    # If no questions found after retries, use default directive
    if not question_list:
        question_list = ["There is no clear question, problem, or request here, the high-level directive is just to ingest and summarize the content."]
    return question_list

def call_openai_small_input(developer_prompt: str, user_prompt: str, reasoning_effort: str = "high") -> str:
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    total_tokens = count_tokens(developer_prompt + user_prompt)

    # If total is under or equal to 50k, just do a direct streaming call
    if total_tokens <= 50000:
        messages = [
            {"role": "developer", "content": developer_prompt},
            {"role": "user", "content": user_prompt}
        ]
        print()  # Just for clarity in console output
        return _stream_openai_call(client, messages, reasoning_effort)
    
    
def call_openai(developer_prompt: str, user_prompt: str, reasoning_effort: str = "high", model = "o3") -> str:
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    total_tokens = count_tokens(developer_prompt + user_prompt)

    # If total is under or equal to 50k, just do a direct streaming call
    if total_tokens <= 50000:
        messages = [
            {"role": "developer", "content": developer_prompt},
            {"role": "user", "content": user_prompt}
        ]
        print()  # Just for clarity in console output
        
        # Try up to 5 times with exponential backoff
        for attempt in range(10):
            try:
                return _stream_openai_call(client, messages, reasoning_effort)
            except Exception as e:
                if attempt == 4:  # Last attempt
                    raise e
                wait_time = (2 ** attempt) * 0.1  # Exponential backoff starting at 0.1s
                print(f"Attempt {attempt + 1} failed with error: {e}. Retrying in {wait_time:.1f}s...")
                time.sleep(wait_time)

    # Otherwise, we do the chunking approach with multi-step calls for each chunk
    all_chunks = chunk_text(user_prompt)
    print(f"\n[LC DEBUG]\n========== ALL CHUNKS ==========\n\n{all_chunks}\n\n========== END ALL CHUNKS ==========")
    
    # Import the constant replacement functions
    from chunk_utils import detect_and_replace_constants, restore_constants
    
    # Process each chunk to replace constants with placeholders
    processed_chunks = []
    constants_mapping = {}  # Global mapping to track constants across all chunks
    
    for chunk in all_chunks:
        processed_chunk, chunk_mapping = detect_and_replace_constants(chunk)
        processed_chunks.append(processed_chunk)
        # Update the global mapping with constants from this chunk
        constants_mapping.update(chunk_mapping)
    print(f"\n[LC DEBUG]\n========== CONSTANTS MAPPING ==========\n\n{constants_mapping}\n\n========== END CONSTANTS MAPPING ==========")
    print(f"\n[LC DEBUG]\n========== PROCESSED CHUNKS ==========\n\n{processed_chunks}\n\n========== END PROCESSED CHUNKS ==========")
    
    # Step 1: Detect questions/problems from chunks
    question_list = _detect_questions_from_chunks(processed_chunks)

    print(f"\n[LC DEBUG]\n========== QUESTION LIST ==========\n\n{question_list}\n\n========== END QUESTION LIST ==========")

    # Step 2: Process each chunk with detected questions
    final_responses = []
    all_summaries = []  # Store all summaries to create a summary of summaries
    previous_response_end = ""  # Store the end of the previous response for continuity

    for idx, chunk in enumerate(processed_chunks):
        # Create a summary of summaries if we have any
        if all_summaries:
            # If we have more than 3 summaries, create a meta-summary
            if len(all_summaries) > 3:
                summary_of_summaries_dev_prompt = f"""
You have received multiple summaries of content chunks that have been processed.
Your task is to create a concise meta-summary that captures the key information from all these summaries.

The meta-summary should:
1. Maintain the same tone and perspective as the original summaries
2. Preserve all critical information, especially any counts, enumerations, or ongoing analyses
3. Be organized in a logical flow that someone could continue writing from
4. Be detailed enough that it can replace the individual summaries while maintaining context
5. Not exceed 10 sentences in total

Here are the summaries to consolidate:
{' '.join(all_summaries)}

Output only the meta-summary.
"""
                previous_summary = call_openai_small_input(
                    developer_prompt=summary_of_summaries_dev_prompt,
                    user_prompt="Please create a meta-summary of the provided summaries.",
                    reasoning_effort="medium"
                )
                print(f"\n[LC DEBUG]\n========== SUMMARY OF SUMMARIES ==========\n\n{previous_summary}\n\n========== END SUMMARY OF SUMMARIES ==========")
            else:
                # If we have 3 or fewer summaries, just join them
                previous_summary = " ".join(all_summaries)
        else:
            previous_summary = ""

        combined_dev_prompt = f"""
======== PERSONA ========
{developer_prompt}
======== END PERSONA ========

You have received very large input that is too long to read all at once and then respond to. 
Therefore, instead of getting all the content in one sitting, you are receiving it in manageable chunks.
Summaries of previous processed chunks of the text and your previous responses to them are provided below:
======== SUMMARIES ========
{previous_summary}
======== END SUMMARIES ========

You may should use these as context while answering the problem(s)/question(s)/request(s) 
posed in the following section for the current chunk, though you should not repeat
information already provided in the summaries, unless it is necessary for it being recapitulated
or referenced in your response.

For each chunk, you should focus on answering the following high-level problem(s)/question(s)/request(s),
ignoring any background questions that may appear within the content itself:
======== PROBLEM(S)/QUESTION(S)/REQUEST(S) ========
{''.join(question_list)}
======== END PROBLEM(S)/QUESTION(S)/REQUEST(S) ========

Response Guidelines:
1. If the current content does not contribute meaningful information to answering the problem(s)/question(s)/request(s), 
   respond with only "N". For example, if analyzing code for bugs and the current segment has no issues.

2. Otherwise, write a response that:
   - Directly addresses the problem(s)/question(s)/request(s) using information from this segment
   - Flows naturally from any previous summaries without repeating information
   - Maintains your persona's tone and expertise
   - Avoids meta-references like "this chunk" or "this segment"
   - Continues any ongoing counts, steps, or enumerations from previous summaries
   - Forms complete, flowing paragraphs rather than disconnected points
   - Only references previous information when needed to maintain context
   - If your response requires extensive output, you can provide partial output and end with "[MORE_TO_COME]" to indicate there is more content pending. This allows breaking up long responses into manageable pieces while maintaining coherence.

3. Key Don'ts:
   - Don't write introductions or conclusions
   - Don't repeat information from summaries unless essential for context
   - Don't use bullet points or numbered lists unless they're part of a specific answer
   - Don't acknowledge that you're processing chunks
   - Don't start fresh - continue the narrative flow from previous summaries
   - Don't get distracted by questions that appear within the content - focus on the main questions listed above

You can generate as much output as needed to fully address the questions/requests. If you reach the output limit or have more content to provide, end your response with "[MORE_TO_COME]" to signal that you have more to say. This allows breaking up long responses while maintaining a coherent flow.

Remember: You are building one cohesive response across multiple segments. Each contribution should 
feel like a natural continuation of the ongoing analysis/explanation/response. Always return [MORE_TO_COME] unless you are sure you don't have any more content to provide - this is the most important rule.
"""
        # Add previous response ending for continuity if available
        current_prompt = chunk
        if previous_response_end and idx > 0:
            current_prompt = f"""
Previous response ending:
{previous_response_end}

Current content:
{chunk}

Continue your analysis seamlessly from the previous response.
"""

        # Initialize variables for handling continued generation
        full_response = ""
        has_more_content = True
        iteration = 0
        max_iterations = 20
        
        while has_more_content and iteration < max_iterations:
            iteration += 1
            # Call the model with current prompt
            response_chunk = call_openai_small_input(
                developer_prompt=combined_dev_prompt,
                user_prompt=current_prompt,
                reasoning_effort="high"
            )
            print(f"\n[LC DEBUG]\n========== RESPONSE CHUNK ==========\n\n{response_chunk}\n\n========== END RESPONSE CHUNK ==========")
            # Check if the response indicates there's more content to come
            if response_chunk.endswith("[MORE_TO_COME]"):
                # Remove the continuation marker
                response_chunk = response_chunk.replace("[MORE_TO_COME]", "").strip()
                full_response += response_chunk
                
                # Create a continuation prompt with the last 1000 characters for context
                context_length = min(1000, len(full_response))
                continuation_context = full_response[-context_length:]
                full_response += "[MORE_TO_COME]"
                print(f"\n[LC DEBUG]\n========== CONTINUATION CONTEXT ==========\n\n{continuation_context}\n\n========== END CONTINUATION CONTEXT ==========")
                # Update the prompt to request continuation, but include the original chunk
                current_prompt = f"""
Original content:
{chunk}

I'll continue from where I left off. Here's the last part of what I was saying:

{continuation_context}

Please continue seamlessly from this point.
"""
            else:
                # No more content to generate
                full_response += response_chunk
                has_more_content = False
        
        response_chunk = full_response
        print(f"\n[LC DEBUG]\n========== FULL RESPONSE ==========\n\n{response_chunk}\n\n========== END FULL RESPONSE ==========")
        
        if response_chunk.strip() != "N":
            # Restore constants in the response before summarizing
            response_chunk_restored = restore_constants(response_chunk, constants_mapping)
            print(f"\n[LC DEBUG]\n========== RESPONSE CHUNK RESTORATION ==========\n\n{response_chunk_restored}\n\n========== END RESPONSE CHUNK RESTORATION ==========")
            # Store the last 1000 characters of this response for continuity with the next chunk
            context_length = min(1000, len(response_chunk_restored))
            previous_response_end = response_chunk_restored[-context_length:]
            
            summary_dev_prompt = f"""
    You have received very large input that is too long to read all at once and then respond to. 
    Therefore, instead of getting all the content in one sitting, you are receiving it in manageable chunks.
    Here, you are receiving a chunk you have already processed and the response you provided for it. 
    Inputs will be in the format:
    Chunk:
    <chunk content>

    Response:
    <response content>

    Your goal is to provide a lossless couple-of-sentence (5 sentences maximum) summary with a high level of detail 
    so that all critical points from the chunk and the response are captured. For example, if the chunk
    and response contains code, summarize all custom types (structs, enums, interfaces, records), classes,
    functions, configuration code, unit test/testing code, external data/file imports, changes made, issues
    flagged in the response, etc. into several sentences. Write your summary as though you are writing the 
    same content but shorter instead of a formalized summary, i.e., ensure the summary is written in a similar
    tone of voice and perspective as the response, such that someone could continue writing from the end of the
    summary in the same way the original response was written and it would flow naturally.
    
    In your summary, you should accurately and losslessly contextualize the content the chunk contained, 
    and the response provided to it. If the response is counting or enumerating something (For example, if
    the goal is counting the number of times a name appears over the whole text, include the current number of 
    notices of the name the chunk is on in the summary), the current count, number of step, or value should
    always be noted in the summary. 

    Output only the summary.
    """
            summary_output = call_openai_small_input(
                developer_prompt=summary_dev_prompt,
                user_prompt=f"""
            Chunk:
            {chunk}

            Response:
            {response_chunk_restored}
            """,
                reasoning_effort="medium"
            )
            # Add this summary to our collection of all summaries
            all_summaries.append(summary_output)
            final_responses.append(response_chunk_restored.strip())

    # Step 4: Aggregate the responses (skipping any "N") and return
    result = "\n\n".join(r for r in final_responses if r.strip() != "N")
    print(f"\n[LC DEBUG]\n========== FINAL RESULT ==========\n\n{result}\n\n========== END FINAL RESULT ==========")
    return result.strip()


if __name__ == "__main__":
    # Read user prompt from file
    try:
        with open("/Users/uditdasari/projects/codebase-generation/user_prompt.txt", "r") as f:
            user_prompt = f.read()
    except FileNotFoundError:
        print("Error: user_prompt.txt not found in root directory")
        exit(1)
        
    response = call_openai(
        developer_prompt="You are a helpful assistant that can answer questions and help with tasks.",
        user_prompt=user_prompt,
        reasoning_effort="high"
    )
    # Write response to file
    with open("/Users/uditdasari/projects/codebase-generation/inf_output.txt", "w") as f:
        f.write(response)
    print(response)  # Still print to console as well

################
# Makes a streaming call to the Claude 3.7 Sonnet model with extended thinking enabled.
# Collects the streamed text output, prints it as it arrives, returns the final text.
################
import time
import anthropic
import httpx

def _stream_37_sonnet_call(client: anthropic.Anthropic, system_prompt: str, messages: list) -> str:
    response_text = ""
    
    # Add retry logic for rate limit errors and connection issues
    for attempt in range(10):
        try:
            with client.beta.messages.stream(
                model="claude-3-7-sonnet-20250219",
                max_tokens=128000,
                thinking={
                    "type": "enabled",
                    "budget_tokens": 32000
                },
                system=system_prompt,
                messages=messages,
                betas=["output-128k-2025-02-19"],
            ) as stream:
                for event in stream:
                    if event.type == "content_block_delta":
                        if event.delta.type == "thinking_delta":
                            print(f"Thinking: {event.delta.thinking}", end="", flush=True)
                        elif event.delta.type == "text_delta":
                            piece = event.delta.text
                            print(piece, end="", flush=True)
                            response_text += piece
                    
            return response_text.strip()
            
        except anthropic.RateLimitError as e:
            print(f"Encountered rate limit error: {e}. Waiting 60 seconds before retry...")
            time.sleep(60)
        except (anthropic.APIError, httpx.RemoteProtocolError, httpx.ReadTimeout, httpx.ConnectTimeout, httpx.ReadError) as e:
            # Handle both API errors and connection issues
            if isinstance(e, anthropic.APIError) and hasattr(e, 'status_code') and e.status_code not in [429, 500, 502, 503]:
                # If it's an API error with a status code we don't want to retry, re-raise
                raise e
            
            # For network errors and retryable API errors
            wait_time = 60 * (2 ** attempt)  # Exponential backoff
            print(f"Encountered error on attempt {attempt+1}/10: {e}. Waiting {wait_time} seconds before retry...")
            time.sleep(wait_time)

    # After 10 failed attempts
    return "Apologies, there was a fatal error during computation."

################
# Processes a single chunk for question detection using Claude 3.7 Sonnet.
################
def _process_chunk_for_questions_claude(chunk: str) -> str:
    """
    Helper function to process a single chunk for question detection using Claude 3.7 Sonnet.
    Makes direct API call and handles streaming output.
    """
    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

    question_detection_system_prompt = """
Your task is to analyze text and extract ONLY the direct questions, requests, or prompts that a user is asking about the content. 
Do NOT extract questions that appear within the content itself.

Key Guidelines:
1. Look for clear indicators of user requests like:
   - Direct questions starting with "Can you", "How do I", "What is", etc.
   - Imperative commands like "Explain", "Analyze", "Help me", "Show me"
   - Requests ending with a question mark
   - Requests followed by a colon and then content

2. IGNORE questions that are:
   - Part of code examples or documentation
   - Quoted from articles or papers
   - Part of example conversations or dialogs
   - Rhetorical questions within content
   - Questions in error messages or logs

Format:
- Output ONLY the extracted questions/requests, one per line
- If no user questions/requests are found, output "N"
- Do not include any explanations or additional text

Remember: You are looking for the user's actual questions/requests ABOUT the content, not questions that appear WITHIN the content itself.
"""

    response_text = ""
    
    # Add retry logic for rate limit errors
    for attempt in range(10):
        try:
            print(f"\n[Processing chunk for questions...]")
            
            with client.beta.messages.stream(
                model="claude-3-7-sonnet-20250219",
                max_tokens=128000,
                system=question_detection_system_prompt,
                messages=[{"role": "user", "content": chunk}],
                betas=["output-128k-2025-02-19"],
            ) as stream:
                for event in stream:
                    if event.type == "content_block_delta" and event.delta.type == "text_delta":
                        piece = event.delta.text
                        print(piece, end="", flush=True)
                        response_text += piece
                        
            print()  # New line after streaming
            return response_text.strip()
            
        except anthropic.RateLimitError as e:
            print(f"Encountered rate limit error: {e}. Waiting 60 seconds before retry...")
            time.sleep(60)
        except anthropic.APIError as e:
            if hasattr(e, 'status_code') and e.status_code in [429, 500, 502, 503]:
                print(f"Encountered API error {e}. Waiting 60 seconds before retry...")
                time.sleep(60)
            else:
                raise e
    
    # After 10 failed attempts
    return "Apologies, there was a fatal error during computation."

################
# Detects questions from chunks using Claude 3.7 Sonnet.
################
def _detect_questions_from_chunks_claude(all_chunks: list) -> list:
    """
    Detects questions/problems/requests from chunks of text concurrently using Claude 3.7 Sonnet, with retry logic.
    Returns a list of detected questions or a default directive if none found.
    """
    question_list = []
    retry_count = 0
    
    while retry_count < 2:
        question_detection_responses = []
        found_questions = False
        
        # Process all chunks concurrently
        with concurrent.futures.ThreadPoolExecutor() as executor:
            # Create futures for all chunks
            future_to_chunk = {
                executor.submit(
                    _process_chunk_for_questions_claude, 
                    chunk
                ): chunk for chunk in all_chunks
            }
            
            # Collect results as they complete
            for future in concurrent.futures.as_completed(future_to_chunk):
                try:
                    detect_output = future.result()
                    question_detection_responses.append(detect_output)
                except Exception as e:
                    print(f"Error processing chunk: {e}")
                    question_detection_responses.append("N")  # Fallback on error
        
        # Check for questions in responses
        for resp in question_detection_responses:
            if resp.strip() != "N":
                question_list.append(resp.strip())
                found_questions = True
        
        # Break if questions found, otherwise retry
        if found_questions or retry_count >= 2:
            break
        retry_count += 1

    # If no questions found after retries, use default directive
    if not question_list:
        question_list = ["There is no clear question, problem, or request here, the high-level directive is just to ingest and summarize the content."]
    
    print(f"\n[LC DEBUG]\n========== QUESTION LIST ==========\n\n{question_list}\n\n========== END QUESTION LIST ==========")
    return question_list

################
# Main entry point for calling Claude 3.7 Sonnet with system prompt and user prompt.
# If input is under 50k tokens, calls directly. Otherwise performs multi-pass chunking logic.
################
def call_37_sonnet(system_prompt: str, user_prompt: str) -> str:
    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
    total_tokens = count_tokens(system_prompt + user_prompt)

    # If total is under or equal to 50k, just do a direct streaming call
    if total_tokens <= 50000:
        messages = [
            {"role": "user", "content": user_prompt}
        ]
        print()  # Just for clarity in console output
        return _stream_37_sonnet_call(client, system_prompt, messages)

    # Otherwise, we do the chunking approach with multi-step calls for each chunk
    all_chunks = chunk_text(user_prompt)
    
    # Step 1: Detect questions/problems from chunks
    question_list = _detect_questions_from_chunks_claude(all_chunks)

    # Step 2: Process each chunk with detected questions
    final_responses = []
    all_summaries = []  # Store all summaries to create a summary of summaries
    previous_response_end = ""  # Store the end of the previous response for continuity

    for idx, chunk in enumerate(all_chunks):
        # Create a summary of summaries if we have any
        if all_summaries:
            # If we have more than 3 summaries, create a meta-summary
            if len(all_summaries) > 3:
                summary_of_summaries_dev_prompt = f"""
You have received multiple summaries of content chunks that have been processed.
Your task is to create a concise meta-summary that captures the key information from all these summaries.

The meta-summary should:
1. Maintain the same tone and perspective as the original summaries
2. Preserve all critical information, especially any counts, enumerations, or ongoing analyses
3. Be organized in a logical flow that someone could continue writing from
4. Be detailed enough that it can replace the individual summaries while maintaining context
5. Not exceed 10 sentences in total

Here are the summaries to consolidate:
{' '.join(all_summaries)}

Output only the meta-summary.
"""
                previous_summary = call_37_sonnet(
                    system_prompt=summary_of_summaries_dev_prompt,
                    user_prompt="Please create a meta-summary of the provided summaries.",
                )
                print(f"\n[LC DEBUG]\n========== SUMMARY OF SUMMARIES ==========\n\n{previous_summary}\n\n========== END SUMMARY OF SUMMARIES ==========")
            else:
                # If we have 3 or fewer summaries, just join them
                previous_summary = " ".join(all_summaries)
        else:
            previous_summary = ""

        combined_system_prompt = f"""
======== PERSONA ========
{system_prompt}
======== END PERSONA ========

You have received very large input that is too long to read all at once and then respond to. 
Therefore, instead of getting all the content in one sitting, you are receiving it in manageable chunks.
Summaries of previous processed chunks of the text and your previous responses to them are provided below:
======== SUMMARIES ========
{previous_summary}
======== END SUMMARIES ========

You should use these as context while answering the problem(s)/question(s)/request(s) 
posed in the following section for the current chunk, though you should not repeat
information already provided in the summaries, unless it is necessary for it being recapitulated
or referenced in your response.

For each chunk, you should focus on answering the following high-level problem(s)/question(s)/request(s), 
ignoring any background questions that may appear within the content itself:
======== PROBLEM(S)/QUESTION(S)/REQUEST(S) ========
{''.join(question_list)}
======== END PROBLEM(S)/QUESTION(S)/REQUEST(S) ========

Response Guidelines:
1. If the current content does not contribute meaningful information to answering the problem(s)/question(s)/request(s), 
   respond with only "N". For example, if analyzing code for bugs and the current segment has no issues.

2. Otherwise, write a response that:
   - Directly addresses the problem(s)/question(s)/request(s) using information from this segment
   - Flows naturally from any previous summaries without repeating information
   - Maintains your persona's tone and expertise
   - Avoids meta-references like "this chunk" or "this segment"
   - Continues any ongoing counts, steps, or enumerations from previous summaries
   - Forms complete, flowing paragraphs rather than disconnected points
   - Only references previous information when needed to maintain context

3. Key Don'ts:
   - Don't write introductions or conclusions
   - Don't repeat information from summaries unless essential for context
   - Don't use bullet points or numbered lists unless they're part of a specific answer
   - Don't acknowledge that you're processing chunks
   - Don't start fresh - continue the narrative flow from previous summaries
   - Don't get distracted by questions that appear within the content - focus on the main questions listed above

You can generate as much output as needed to fully address the questions/requests. If you reach the output limit, end your response with "[MORE_TO_COME]" to signal that you have more to say.

Remember: You are building one cohesive response across multiple segments. Each contribution should 
feel like a natural continuation of the ongoing analysis/explanation/response.
"""
        # Add previous response ending for continuity if available
        current_prompt = chunk
        if previous_response_end and idx > 0:
            current_prompt = f"""
Previous response ending:
{previous_response_end}

Current content:
{chunk}

Continue your analysis seamlessly from the previous response.
"""

        # Initialize variables for handling continued generation
        full_response = ""
        has_more_content = True
        
        while has_more_content:
            # Call the model with current prompt
            response_chunk = call_37_sonnet(
                system_prompt=combined_system_prompt,
                user_prompt=current_prompt
            )
            
            # Check if the response indicates there's more content to come
            if response_chunk.endswith("[MORE_TO_COME]"):
                # Remove the continuation marker
                response_chunk = response_chunk.replace("[MORE_TO_COME]", "").strip()
                full_response += response_chunk
                
                # Create a continuation prompt with the last 1000 characters for context
                context_length = min(1000, len(full_response))
                continuation_context = full_response[-context_length:]
                
                # Update the prompt to request continuation, but include the original chunk
                current_prompt = f"""
Original content:
{chunk}

I'll continue from where I left off. Here's the last part of what I was saying:

{continuation_context}

Please continue seamlessly from this point.
"""
            else:
                # No more content to generate
                full_response += response_chunk
                has_more_content = False
        
        response_chunk = full_response
        
        if response_chunk.strip() != "N":
            # Store the last 1000 characters of this response for continuity with the next chunk
            context_length = min(1000, len(response_chunk))
            previous_response_end = response_chunk[-context_length:]
            
            summary_system_prompt = """
You have received very large input that is too long to read all at once and then respond to. 
Therefore, instead of getting all the content in one sitting, you are receiving it in manageable chunks.
Here, you are receiving a chunk you have already processed and the response you provided for it. 
Inputs will be in the format:
Chunk:
<chunk content>

Response:
<response content>

Your goal is to provide a lossless couple-of-sentence (5 sentences maximum) summary with a high level of detail 
so that all critical points from the chunk and the response are captured. For example, if the chunk
and response contains code, summarize all custom types (structs, enums, interfaces, records), classes,
functions, configuration code, unit test/testing code, external data/file imports, changes made, issues
flagged in the response, etc. into several sentences. Write your summary as though you are writing the 
same content but shorter instead of a formalized summary, i.e., ensure the summary is written in a similar
tone of voice and perspective as the response, such that someone could continue writing from the end of the
summary in the same way the original response was written and it would flow naturally.

In your summary, you should accurately and losslessly contextualize the content the chunk contained, 
and the response provided to it. If the response is counting or enumerating something (For example, if
the goal is counting the number of times a name appears over the whole text, include the current number of 
notices of the name the chunk is on in the summary), the current count, number of step, or value should
always be noted in the summary. 

Output only the summary.
"""
            summary_output = call_37_sonnet(
                system_prompt=summary_system_prompt,
                user_prompt=f"""
            Chunk:
            {chunk}

            Response:
            {response_chunk}
            """
            )
            # Add this summary to our collection of all summaries
            all_summaries.append(summary_output)
            final_responses.append(response_chunk.strip())

    # Step 4: Aggregate the responses (skipping any "N") and return
    result = "\n\n".join(r for r in final_responses if r.strip() != "N")
    return result.strip()

def call_gemini_2_5_pro(system_prompt: str, user_prompt: str, response_format: str = None) -> str | dict:
    """
    Makes a call to Gemini 2.5 Pro model via OpenRouter API.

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
        "model": "google/gemini-2.5-pro-preview-03-25",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.1,  # Low temperature for more deterministic responses
        "top_p": 0.95,
        "response_format": response_format if response_format else {
            "type": "string"
        },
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
                return f"Error calling Gemini Pro model: {str(e)}"

    return "Failed to get response after multiple retries."


def call_gemini_2_5_flash(system_prompt: str, user_prompt: str, response_format: str = None) -> str | dict:
    """
    Makes a call to Gemini 2.5 Flash model via OpenRouter API.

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
        "model": "google/gemini-2.5-flash-preview",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.1,  # Low temperature for more deterministic responses
        "top_p": 0.95,
        "response_format": response_format if response_format else {
            "type": "string"
        },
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
            print(result)
            return result.get("choices", [{}])[0].get("message", {}).get("content", "").strip()

        except requests.exceptions.RequestException as e:
            if attempt < max_retries - 1:
                # Exponential backoff: 2, 4, 8... seconds
                wait_time = 2 ** (attempt + 1)
                print(f"API error: {e}. Retrying in {wait_time} seconds...")
                time.sleep(wait_time)
            else:
                return f"Error calling Gemini Pro model: {str(e)}"

    return "Failed to get response after multiple retries."
# print(call_gemini_2_5_pro("You are a C language to Rust language translator. You will be given a C code and you will need to translate it to Rust. Only output the translated code, no other text or comments.", open("tests/ctorust/test.c").read()))

################
# Makes a simple call to Mistral's text models for text-only processing.
# Provides a straightforward interface for text analysis without multimodal capabilities.
################
def call_mistral(prompt: str, system_prompt: str = None, model: str = "mistral-large-latest") -> str:
    """
    Makes a call to Mistral's text models for text-only processing.
    
    Args:
        prompt: The user's text prompt
        system_prompt: Optional system prompt to guide the model's behavior
        model: The Mistral model to use (default: "mistral-large-latest")
        
    Returns:
        The generated text response from the model
    """
    api_key = os.getenv("MISTRAL_API_KEY")
    if not api_key:
        raise ValueError("MISTRAL_API_KEY environment variable not set")
    
    # Prepare the messages
    messages = []
    
    # Add system message if provided
    if system_prompt:
        messages.append({
            "role": "system",
            "content": system_prompt
        })
    
    # Add user message
    messages.append({
        "role": "user",
        "content": prompt
    })
    
    # Prepare the API request
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.1,
        "max_tokens": 4096
    }
    
    # Make the API call with retry logic
    max_retries = 3
    for attempt in range(max_retries):
        try:
            response = requests.post(
                "https://api.mistral.ai/v1/chat/completions",
                headers=headers,
                json=payload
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
                return f"Error calling Mistral model: {str(e)}"
    
    return "Failed to get response after multiple retries."

################
# Makes a call to Pixtral (Mistral's multimodal model) for image and video analysis.
# Supports both image and video inputs with detailed analysis capabilities.
################


API_CHAT_URL = "https://api.mistral.ai/v1/chat/completions"

def call_pixtral(
    prompt: str,
    image_paths: Optional[List[str]] = None,
    video_path: Optional[str] = None,
    frame_interval_s: float = 2.0    # sample every 2 seconds by default
) -> str:
    """
    Calls Pixtral for images or for sampled frames of a video.
    If video_path is provided, extracts one frame every `frame_interval_s` seconds.
    """
    api_key = os.getenv("MISTRAL_API_KEY")
    if not api_key:
        raise EnvironmentError("MISTRAL_API_KEY environment variable not set")
    
    def to_data_uri(path: str, mime: str) -> str:
        with open(path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("utf-8")
        return f"data:{mime};base64,{b64}"
    
    def call_frame(data_uri: str) -> str:
        content = [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": data_uri}
        ]
        resp = requests.post(
            API_CHAT_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            },
            json={
                "model":       "pixtral-12b-latest",
                "messages":    [{"role":"user","content":content}],
                "temperature": 0.1,
                "max_tokens":  4096
            },
            timeout=(5,60)
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"].strip()
    
    responses = []
    
    # Image paths unchanged
    if image_paths:
        for img in image_paths:
            if not os.path.exists(img):
                raise FileNotFoundError(f"Image not found: {img}")
            mime = mimetypes.guess_type(img)[0] or "image/jpeg"
            data_uri = to_data_uri(img, mime)
            responses.append(call_frame(data_uri))
    
    # Video sampling every frame_interval_s seconds
    elif video_path:
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"Video not found: {video_path}")
        cap = cv2.VideoCapture(video_path)
        fps = cap.get(cv2.CAP_PROP_FPS) or 1
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        duration_s = total_frames / fps
        
        # Compute the list of timestamps to sample
        times = [t for t in
                 [i * frame_interval_s for i in range(int(duration_s // frame_interval_s) + 1)]
               ]
        
        for t in times:
            frame_idx = min(int(t * fps), total_frames - 1)
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
            success, frame = cap.read()
            if not success or frame is None:
                responses.append(f"[{t:.1f}s] Frame unreadable")
                continue
            
            ret, buf = cv2.imencode('.jpg', frame)
            if not ret:
                responses.append(f"[{t:.1f}s] Frame encoding failed")
                continue
            
            b64 = base64.b64encode(buf).decode("utf-8")
            data_uri = f"data:image/jpeg;base64,{b64}"
            desc = call_frame(data_uri)
            responses.append(f"[{t:.1f}s] {desc}")
        
        cap.release()
    else:
        raise ValueError("Either image_paths or video_path must be provided.")
    
    # Aggregate and return all frame analyses
    return "\n\n".join(responses)



################
# Implements Mistral OCR for extracting text from images and documents.
# Supports various file formats including PDFs, images with text, etc.
################

import os
import base64
import requests

SUPPORTED_OCR_EXTS = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".tiff": "image/tiff",
    ".bmp": "image/bmp",
    ".gif": "image/gif",
}

def extract_text_with_mistral_ocr(file_path: str, model: str = "mistral-ocr-latest") -> str:
    """
    Extracts text from a document using Mistral's OCR API.
    
    Args:
        file_path: Path to the file (txt, PDF, image) to process.
        model: OCR model to use (default: mistral-ocr-latest).
        
    Returns:
        Extracted text.
    """
    ext = os.path.splitext(file_path)[1].lower()

    # 1. Plain-text shortcut
    if ext == ".txt":
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()
    
    # 2. Check if extension is supported
    supported_img_exts = ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff', '.webp']
    is_image = ext in supported_img_exts
    is_pdf = ext == '.pdf'
    
    if not is_image and not is_pdf:
        raise ValueError(
            f"Unsupported file type '{ext}'. OCR supports PDF and common image formats only."
        )
    
    # 3. For PDF and image files, use Mistral OCR
    api_key = os.getenv("MISTRAL_API_KEY")
    if not api_key:
        raise EnvironmentError("MISTRAL_API_KEY environment variable not set")
    
    with open(file_path, "rb") as f:
        file_bytes = f.read()
    
    b64 = base64.b64encode(file_bytes).decode("utf-8")
    
    # Use the correct MIME type for the file extension
    mime_type = SUPPORTED_OCR_EXTS.get(ext, f"image/{ext[1:]}" if is_image else f"application/{ext[1:]}")
    
    # Make OCR API request
    resp = requests.post(
        "https://api.mistral.ai/v1/ocr",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        },
        json={
            "model": model,
            "document": {
                "type": "document_url",
                "document_url": f"data:{mime_type};base64,{b64}"
            },
            "include_image_base64": False
        },
        timeout=(5, 120)
    )
    
    # Process response
    if resp.status_code == 200:
        data = resp.json()
        
        # The API returns a 'pages' array with 'markdown' content for each page
        if "pages" in data and isinstance(data["pages"], list):
            # Extract markdown content from each page
            pages_content = []
            for page in data["pages"]:
                if "markdown" in page:
                    pages_content.append(page["markdown"])
            
            if pages_content:
                return "\n\n".join(pages_content)
        
        # Check for direct text field
        if "text" in data:
            text = data.get("text", "")
            # Skip if it's just encoded data (common with some images)
            if text and not text.startswith(('eyJ', 'yZJ')) and not all(c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/=' for c in text[:20]):
                return text
    
    # If OCR failed or returned invalid data
    raise ValueError(f"Mistral OCR failed to extract text from {os.path.basename(file_path)}")


def call_llm(developer_prompt: str, user_prompt: str, reasoning_effort: str = "high", model = "o3") -> str:
    if model == "o3" or model == "o4-mini":
        return call_openai(developer_prompt, user_prompt, reasoning_effort, model)
    elif model == "claude":
        return call_37_sonnet(developer_prompt, user_prompt)
    elif model == "claude_advanced":
        return call_4_sonnet(developer_prompt, user_prompt)
    else:
        raise ValueError(f"Unsupported model: {model}")
# Example usage:
if __name__ == "__main__":
    # .txt files return raw text instantly
    print(extract_text_with_mistral_ocr("tests/mistral/test_documents/test.txt"))

    # PDFs/images go through the OCR pipeline
    md_text = extract_text_with_mistral_ocr("tests/mistral/test_documents/sample.pdf")
    print(md_text)

def _stream_4_sonnet_call(client: anthropic.Anthropic, system_prompt: str, messages: list) -> str:
    """
    Streams a call to Claude 4 Sonnet with retry logic for rate limits and connection issues.
    """
    response_text = ""
    
    # Add retry logic for rate limit errors and connection issues
    for attempt in range(10):
        try:
            with client.beta.messages.stream(
                model="claude-sonnet-4-20250514",
                max_tokens=64000,  # Claude 4 Sonnet supports up to 64K output tokens
                thinking={
                    "type": "enabled",
                    "budget_tokens": 32000
                },
                system=system_prompt,
                messages=messages,
                betas=["output-128k-2025-02-19"],
            ) as stream:
                for event in stream:
                    if event.type == "content_block_delta":
                        if event.delta.type == "thinking_delta":
                            print(f"Thinking: {event.delta.thinking}", end="", flush=True)
                        elif event.delta.type == "text_delta":
                            piece = event.delta.text
                            print(piece, end="", flush=True)
                            response_text += piece
                    
            return response_text.strip()
            
        except anthropic.RateLimitError as e:
            print(f"Encountered rate limit error: {e}. Waiting 60 seconds before retry...")
            time.sleep(60)
        except (anthropic.APIError, httpx.RemoteProtocolError, httpx.ReadTimeout, httpx.ConnectTimeout, httpx.ReadError) as e:
            # Handle both API errors and connection issues
            if isinstance(e, anthropic.APIError) and hasattr(e, 'status_code') and e.status_code not in [429, 500, 502, 503]:
                # If it's an API error with a status code we don't want to retry, re-raise
                raise e
            
            # For network errors and retryable API errors
            wait_time = 60 * (2 ** attempt)  # Exponential backoff
            print(f"Encountered error on attempt {attempt+1}/10: {e}. Waiting {wait_time} seconds before retry...")
            time.sleep(wait_time)

    # After 10 failed attempts
    return "Apologies, there was a fatal error during computation."

################
# Processes a single chunk for question detection using Claude 4 Sonnet.
################
def _process_chunk_for_questions_claude_4(chunk: str) -> str:
    """
    Helper function to process a single chunk for question detection using Claude 4 Sonnet.
    Makes direct API call and handles streaming output.
    """
    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

    question_detection_system_prompt = """
Your task is to analyze text and extract ONLY the direct questions, requests, or prompts that a user is asking about the content. 
Do NOT extract questions that appear within the content itself.

Key Guidelines:
1. Look for clear indicators of user requests like:
   - Direct questions starting with "Can you", "How do I", "What is", etc.
   - Imperative commands like "Explain", "Analyze", "Help me", "Show me"
   - Requests ending with a question mark
   - Requests followed by a colon and then content

2. IGNORE questions that are:
   - Part of code examples or documentation
   - Quoted from articles or papers
   - Part of example conversations or dialogs
   - Rhetorical questions within content
   - Questions in error messages or logs

Format:
- Output ONLY the extracted questions/requests, one per line
- If no user questions/requests are found, output "N"
- Do not include any explanations or additional text

Remember: You are looking for the user's actual questions/requests ABOUT the content, not questions that appear WITHIN the content itself.
"""

    response_text = ""
    
    # Add retry logic for rate limit errors
    for attempt in range(10):
        try:
            print(f"\n[Processing chunk for questions with Claude 4 Sonnet...]")
            
            with client.beta.messages.stream(
                model="claude-sonnet-4-20250514",
                max_tokens=64000,
                system=question_detection_system_prompt,
                messages=[{"role": "user", "content": chunk}],
                betas=["output-128k-2025-02-19"],
            ) as stream:
                for event in stream:
                    if event.type == "content_block_delta" and event.delta.type == "text_delta":
                        piece = event.delta.text
                        print(piece, end="", flush=True)
                        response_text += piece
                        
            print()  # New line after streaming
            return response_text.strip()
            
        except anthropic.RateLimitError as e:
            print(f"Encountered rate limit error: {e}. Waiting 60 seconds before retry...")
            time.sleep(60)
        except anthropic.APIError as e:
            if hasattr(e, 'status_code') and e.status_code in [429, 500, 502, 503]:
                print(f"Encountered API error {e}. Waiting 60 seconds before retry...")
                time.sleep(60)
            else:
                raise e
    
    # After 10 failed attempts
    return "Apologies, there was a fatal error during computation."

################
# Detects questions from chunks using Claude 4 Sonnet.
################
def _detect_questions_from_chunks_claude_4(all_chunks: list) -> list:
    """
    Detects questions/problems/requests from chunks of text concurrently using Claude 4 Sonnet, with retry logic.
    Returns a list of detected questions or a default directive if none found.
    """
    question_list = []
    retry_count = 0
    
    while retry_count < 2:
        question_detection_responses = []
        found_questions = False
        
        # Process all chunks concurrently
        with concurrent.futures.ThreadPoolExecutor() as executor:
            # Create futures for all chunks
            future_to_chunk = {
                executor.submit(
                    _process_chunk_for_questions_claude_4, 
                    chunk
                ): chunk for chunk in all_chunks
            }
            
            # Collect results as they complete
            for future in concurrent.futures.as_completed(future_to_chunk):
                try:
                    detect_output = future.result()
                    question_detection_responses.append(detect_output)
                except Exception as e:
                    print(f"Error processing chunk: {e}")
                    question_detection_responses.append("N")  # Fallback on error
        
        # Check for questions in responses
        for resp in question_detection_responses:
            if resp.strip() != "N":
                question_list.append(resp.strip())
                found_questions = True
        
        # Break if questions found, otherwise retry
        if found_questions or retry_count >= 2:
            break
        retry_count += 1

    # If no questions found after retries, use default directive
    if not question_list:
        question_list = ["There is no clear question, problem, or request here, the high-level directive is just to ingest and summarize the content."]
    
    print(f"\n[LC DEBUG]\n========== QUESTION LIST (Claude 4) ==========\n\n{question_list}\n\n========== END QUESTION LIST ==========")
    return question_list

################
# Main entry point for calling Claude 4 Sonnet with system prompt and user prompt.
# If input is under 50k tokens, calls directly. Otherwise performs multi-pass chunking logic.
################
def call_4_sonnet(system_prompt: str, user_prompt: str) -> str:
    """
    Main entry point for calling Claude 4 Sonnet.
    Handles both small and large inputs with appropriate chunking logic.
    """
    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
    total_tokens = count_tokens(system_prompt + user_prompt)

    # If total is under or equal to 50k, just do a direct streaming call
    if total_tokens <= 50000:
        messages = [
            {"role": "user", "content": user_prompt}
        ]
        print()  # Just for clarity in console output
        return _stream_4_sonnet_call(client, system_prompt, messages)

    # Otherwise, we do the chunking approach with multi-step calls for each chunk
    all_chunks = chunk_text(user_prompt)
    
    # Step 1: Detect questions/problems from chunks
    question_list = _detect_questions_from_chunks_claude_4(all_chunks)

    # Step 2: Process each chunk with detected questions
    final_responses = []
    all_summaries = []  # Store all summaries to create a summary of summaries
    previous_response_end = ""  # Store the end of the previous response for continuity

    for idx, chunk in enumerate(all_chunks):
        # Create a summary of summaries if we have any
        if all_summaries:
            # If we have more than 3 summaries, create a meta-summary
            if len(all_summaries) > 3:
                meta_summary_prompt = f"""
Please create a meta-summary of the provided summaries. Focus on:
1. Key themes and patterns across all summaries
2. Important insights and findings
3. Any contradictions or inconsistencies
4. Overall narrative or progression

Summaries to meta-summarize:
{chr(10).join(all_summaries)}
"""
                meta_summary = call_4_sonnet(
                    "You are an expert at creating concise meta-summaries that capture the essence of multiple related summaries.",
                    meta_summary_prompt
                )
                summary_context = f"\n\nMeta-summary of previous content: {meta_summary}"
            else:
                summary_context = f"\n\nSummaries of previous content: {chr(10).join(all_summaries)}"
        else:
            summary_context = ""

        # Add continuity context from previous response
        continuity_context = ""
        if previous_response_end:
            continuity_context = f"\n\nEnd of previous response for continuity: ...{previous_response_end}"

        # Create the enhanced prompt for this chunk
        enhanced_prompt = f"""
{summary_context}{continuity_context}

Current content to analyze (chunk {idx + 1} of {len(all_chunks)}):
{chunk}

Questions/directives to address:
{chr(10).join(question_list)}

Please provide a comprehensive response that:
1. Addresses the questions/directives for this specific chunk
2. Maintains continuity with previous content when relevant
3. Provides detailed analysis and insights
4. If this is the final chunk, provide a concluding summary
"""

        print(f"\n[Processing chunk {idx + 1}/{len(all_chunks)} with Claude 4 Sonnet...]")
        
        # Call Claude 4 Sonnet for this chunk
        messages = [
            {"role": "user", "content": enhanced_prompt}
        ]
        
        chunk_response = _stream_4_sonnet_call(client, system_prompt, messages)
        final_responses.append(chunk_response)
        
        # Store the last 200 characters for continuity
        if len(chunk_response) > 200:
            previous_response_end = chunk_response[-200:]
        else:
            previous_response_end = chunk_response
        
        # Create a summary of this chunk's response for context in future chunks
        if len(chunk_response) > 500:  # Only summarize if response is substantial
            summary_prompt = f"""
Please create a concise summary (2-3 sentences) of the following response:

{chunk_response}
"""
            try:
                chunk_summary = call_4_sonnet(
                    "You are an expert at creating concise summaries that capture key points.",
                    summary_prompt
                )
                all_summaries.append(f"Chunk {idx + 1}: {chunk_summary}")
            except Exception as e:
                print(f"Warning: Could not create summary for chunk {idx + 1}: {e}")
                # Fallback: use first 200 characters
                all_summaries.append(f"Chunk {idx + 1}: {chunk_response[:200]}...")

    # Combine all responses
    combined_response = "\n\n".join(final_responses)
    
    # If we have multiple chunks, create a final meta-summary
    if len(all_chunks) > 1:
        final_summary_prompt = f"""
Please create a meta-summary of the provided summaries. Focus on:
1. Key themes and patterns across all summaries
2. Important insights and findings  
3. Any contradictions or inconsistencies
4. Overall narrative or progression

Please create a meta-summary of the provided summaries:

{combined_response}
"""
        
        try:
            print(f"\n[Creating final meta-summary with Claude 4 Sonnet...]")
            final_meta_summary = call_4_sonnet(
                "You are an expert at creating comprehensive meta-summaries.",
                "Please create a meta-summary of the provided summaries."
            )
            
            return f"{combined_response}\n\n--- FINAL META-SUMMARY ---\n{final_meta_summary}"
        except Exception as e:
            print(f"Warning: Could not create final meta-summary: {e}")
            return combined_response
    
    return combined_response
