"""
Terminal watcher module that processes and narrates terminal output.

This module captures terminal output and periodically processes chunks of it
through an LLM to provide a clean, coherent narrative of what's happening.
"""

import sys
import threading
import time
import queue
from collections import deque
import os
import datetime
from typing import Optional, List, Deque

from openai import OpenAI
import openai
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Initialize OpenAI client
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# Queue for terminal output
terminal_queue = queue.Queue()
# Deque for storing the last chunks of terminal output
terminal_history: Deque[str] = deque(maxlen=10)  # Keep last 10 chunks

# Whether watcher is running
watcher_running = False
# Lock for synchronized access
watcher_lock = threading.Lock()

# Thread objects
watcher_thread = None
processor_thread = None

class WatcherConfig:
    """Configuration for the terminal watcher."""
    # How often to process the queue (seconds)
    PROCESS_INTERVAL = 10
    # Maximum tokens to process in one batch
    MAX_TOKENS = 5000
    # Maximum characters to process (approximation for token limit)
    MAX_CHARS = 15000  # Roughly 5000 tokens
    # Whether to save narratives to file
    SAVE_TO_FILE = True
    # Output directory for narratives
    OUTPUT_DIR = "watcher_logs"
    # Whether to print narratives to terminal
    PRINT_TO_TERMINAL = True

def count_tokens_approx(text: str) -> int:
    """
    Approximate token count by character count (rough estimation).
    On average, 1 token is about 3-4 characters in English.
    """
    return len(text) // 3

def create_output_dir():
    """Create output directory if it doesn't exist."""
    if WatcherConfig.SAVE_TO_FILE:
        os.makedirs(WatcherConfig.OUTPUT_DIR, exist_ok=True)

class StreamCapture:
    """Capture and redirect stdout to both the terminal and our queue."""
    
    def __init__(self, stream, suppress_output=False):
        self.stream = stream
        self.buffer = ""
        self.watcher_prefix = "[WATCHER"  # Used to identify watcher output
        self.error_prefix = "[ERROR"      # Used to identify error output
        self.suppress_output = suppress_output
        
        # Initialize rich console for error formatting
        from rich.console import Console
        from rich.panel import Panel
        from rich.text import Text
        self.console = Console(file=self.stream)
    
    def write(self, text):
        # Always write watcher and error output to terminal
        if self.watcher_prefix in text:
            # If it's watcher output, write directly 
            self.stream.write(text)
            self.stream.flush()
            return
        elif "Error:" in text or "ERROR:" in text or "Exception:" in text or "Traceback" in text:
            # Format error messages with rich
            from rich.panel import Panel
            from rich.text import Text
            
            # Clean the text for display
            clean_text = text.strip()
            if clean_text:
                error_panel = Panel(
                    Text(clean_text, style="bold red"),
                    title="[bold red]ERROR DETECTED[/bold red]",
                    border_style="red"
                )
                self.console.print(error_panel)
                
                # Also mark this as an error message so we don't put it in the queue
                text = f"[ERROR] {text}"
        elif not self.suppress_output:
            # For normal output, write to stream if not suppressed
            self.stream.write(text)
            self.stream.flush()
            
        # Skip adding watcher's and error output to the queue to avoid feedback loops
        if self.watcher_prefix in text or self.error_prefix in text:
            return
            
        # Add to our queue
        terminal_queue.put(text)
        
        # Store in buffer
        self.buffer += text
    
    def flush(self):
        self.stream.flush()

def extract_ast(code_snippet: str) -> str:
    """
    Extract abstract syntax tree from a Python code snippet.
    
    Args:
        code_snippet: Python code snippet
        
    Returns:
        String representation of the AST, or empty string if extraction fails
    """
    import ast
    
    # Try to parse the code snippet
    try:
        # Find Python code blocks in the output
        code_blocks = []
        lines = code_snippet.split('\n')
        current_block = []
        in_block = False
        
        for line in lines:
            # Very simple heuristic - lines with Python-like structures
            if ('def ' in line or 'class ' in line or '    ' in line or 
                '=' in line or 'import ' in line or 'from ' in line):
                current_block.append(line)
                in_block = True
            elif in_block and not line.strip():
                # Empty line, may be part of code block
                current_block.append(line)
            elif in_block:
                # End of code block, save it
                if current_block:
                    code_blocks.append('\n'.join(current_block))
                current_block = []
                in_block = False
                
        # Add last block if exists
        if current_block:
            code_blocks.append('\n'.join(current_block))
            
        # Parse code blocks and get AST representations
        ast_outputs = []
        for block in code_blocks:
            try:
                tree = ast.parse(block)
                # Get a simplified string representation of the AST
                ast_dump = ast.dump(tree, annotate_fields=False, include_attributes=False)
                # Make it more readable
                ast_output = f"AST: {ast_dump}"
                ast_outputs.append(ast_output)
            except SyntaxError:
                # Invalid Python code, skip this block
                continue
        
        return '\n'.join(ast_outputs)
    except Exception as e:
        # If anything goes wrong, return empty string
        return ""

def generate_narrative(terminal_output: str) -> str:
    """
    Generate a concise update on the most recent content with AST extraction.
    
    Args:
        terminal_output: Raw terminal output text
        
    Returns:
        Concise update with AST if code is detected
    """
    # Extract AST from any code in the terminal output
    ast_output = extract_ast(terminal_output)
    
    # Skip generating narratives for input prompts to avoid confusion
    if "Type your input. End a line with \\" in terminal_output or "MODEL PLACEHOLDER" in terminal_output:
        return ""
    
    system_prompt = """
You are MODEL PLACEHOLDER, an advanced AI assistant for codebase operations. 
Provide EXTREMELY concise updates (2-3 sentences maximum) about what's happening from a first-person perspective.
Focus ONLY on the MOST RECENT part of the output - the last thing that happened.

Your update should:
1. Use first-person perspective ("I notice...", "I see...", "I'm observing...")
2. Identify yourself as MODEL PLACEHOLDER occasionally
3. Identify what specific operation, file, or code is being modified
4. Mention any key errors, warnings, or completions
5. Ignore noise and focus on actionable insights

Example first-person styles:
- "I'm noticing a syntax error in the function..."
- "I see you're working on implementing the login feature..."
- "As MODEL PLACEHOLDER, I'm observing the test suite running..."

DO NOT:
- Write long explanations
- Mention that you're analyzing logs
- Repeat information from earlier updates
- Include unnecessary details
- Comment on user input prompts or input boxes

If code changes are detected, summarize ONLY the specific change in 1 sentence.

Keep your entire update under 50 words.
"""

    # Add retry logic for 429/500/503 errors
    for attempt in range(10):
        try:
            # Create streaming request to gpt-4o-mini
            stream = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "developer", "content": system_prompt},
                    {"role": "user", "content": terminal_output}
                ],
                temperature=0.3,  # Lower temperature for more focused output
                max_tokens=100,   # Limit response length
                stream=True,
            )
            
            narrative = ""
            for chunk in stream:
                if chunk.choices[0].delta.content is not None:
                    narrative += chunk.choices[0].delta.content
            
            # Append AST output if available
            if ast_output:
                narrative += f"\n\n{ast_output}"
            
            return narrative.strip()
        
        except openai.OpenAIError as e:
            # Check for the HTTP status
            if hasattr(e, 'http_status') and e.http_status in [429, 500, 502, 503]:
                print(f"Encountered OpenAI API error {e}. Waiting 60 seconds before retry...")
                time.sleep(60)
            else:
                # If it's not one of those status codes, re-raise
                print(f"Error generating narrative: {e}")
                return f"Recent update: New activity detected" + (f"\n\n{ast_output}" if ast_output else "")
        
        except Exception as e:
            print(f"Unexpected error generating narrative: {e}")
            return f"Recent update: Progress continues" + (f"\n\n{ast_output}" if ast_output else "")
            
    # After 10 failed attempts
    return "Recent update: Activity in progress" + (f"\n\n{ast_output}" if ast_output else "")

def process_terminal_output():
    """Process terminal output from the queue and send to LLM for narration."""
    global terminal_history

    # Tracks if we're currently processing a narrative
    is_processing = False
    last_narrative_time = time.time()
    buffer = ""
    
    # For concurrent narrative generation
    narrative_thread = None
    
    def generate_narrative_async(history_text):
        """Generate narrative in a separate thread and print/save results."""
        nonlocal is_processing
        
        try:
            # Generate the narrative
            narrative = generate_narrative(history_text)
            
            if narrative:
                # Format with timestamp
                timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                formatted_narrative = f"\n[WATCHER {timestamp}]\n{narrative}\n"
                
                # Print to terminal if configured
                if WatcherConfig.PRINT_TO_TERMINAL:
                    print(formatted_narrative)
                
                # Save to file if configured
                if WatcherConfig.SAVE_TO_FILE:
                    filename = os.path.join(
                        WatcherConfig.OUTPUT_DIR, 
                        f"watcher_log_{datetime.datetime.now().strftime('%Y%m%d')}.txt"
                    )
                    with open(filename, "a") as f:
                        f.write(formatted_narrative)
                        f.write("\n" + "-" * 80 + "\n")
        finally:
            # Mark processing as complete
            is_processing = False
    
    while watcher_running:
        # Continuously collect output
        try:
            # Check if we should generate a narrative
            current_time = time.time()
            time_since_last = current_time - last_narrative_time
            enough_time_passed = time_since_last >= WatcherConfig.PROCESS_INTERVAL
            
            # Don't start a new narrative if we're already processing one
            if enough_time_passed and not is_processing and buffer.strip():
                # Add collected output to history
                terminal_history.append(buffer)
                
                # Get the last N characters that fit within our token limit
                history_text = "".join(terminal_history)
                if len(history_text) > WatcherConfig.MAX_CHARS:
                    history_text = history_text[-WatcherConfig.MAX_CHARS:]
                
                # Reset the buffer and timer
                buffer = ""
                last_narrative_time = current_time
                
                # Start async narrative generation
                is_processing = True
                narrative_thread = threading.Thread(
                    target=generate_narrative_async, 
                    args=(history_text,)
                )
                narrative_thread.daemon = True
                narrative_thread.start()
            
            # Collect new output
            try:
                # Get with timeout to avoid blocking
                text = terminal_queue.get(timeout=0.1)
                buffer += text
                
                # If buffer is getting too large, truncate it
                if count_tokens_approx(buffer) > WatcherConfig.MAX_TOKENS:
                    buffer = buffer[-WatcherConfig.MAX_CHARS:]
            except queue.Empty:
                # No output, continue checking if it's time for a narrative
                pass
                
            # Check if we should stop
            if not watcher_running:
                return
                
        except Exception as e:
            print(f"Error in watcher processing: {e}")
            # Brief pause before continuing
            time.sleep(0.5)

def terminal_watcher_thread():
    """Main thread function for the terminal watcher."""
    global watcher_running
    
    # Create output directory
    create_output_dir()
    
    # Keep running until watcher_running is set to False
    while watcher_running:
        time.sleep(1)

def is_watcher_running():
    """
    Check if the watcher is running.
    
    Returns:
        bool: True if the watcher is running, False otherwise
    """
    global watcher_running
    
    with watcher_lock:
        return watcher_running

def start_watcher(suppress_output=False):
    """
    Start the terminal watcher.
    
    Captures stdout and processes terminal output through an LLM
    to generate a narrative of what's happening.
    
    Args:
        suppress_output: If True, only watcher summaries and errors are shown in the terminal.
    """
    global watcher_running, watcher_thread, processor_thread
    
    with watcher_lock:
        if watcher_running:
            print("Watcher is already running.")
            return
        
        # Start the watcher
        watcher_running = True
        
        # Redirect stdout
        sys.stdout = StreamCapture(sys.stdout, suppress_output=suppress_output)
        
        # Start watcher thread
        watcher_thread = threading.Thread(target=terminal_watcher_thread)
        watcher_thread.daemon = True
        watcher_thread.start()
        
        # Start processor thread
        processor_thread = threading.Thread(target=process_terminal_output)
        processor_thread.daemon = True
        processor_thread.start()
        
        # Use rich console for nicer output
        from rich.console import Console
        from rich.panel import Panel
        
        console = Console()
        if suppress_output:
            mode_msg = "quiet mode (only showing watcher updates and errors)"
        else:
            mode_msg = "verbose mode (showing all terminal output)"
            
        console.print(Panel(
            f"Terminal watcher started in {mode_msg}",
            title="[bold blue]WATCHER ACTIVATED[/bold blue]",
            border_style="blue"
        ))

def stop_watcher():
    """Stop the terminal watcher."""
    global watcher_running
    
    with watcher_lock:
        if not watcher_running:
            print("Watcher is not running.")
            return
        
        # Stop the watcher
        watcher_running = False
        
        # Wait for threads to finish
        if watcher_thread:
            watcher_thread.join(timeout=2)
        if processor_thread:
            processor_thread.join(timeout=2)
        
        # Restore stdout
        sys.stdout = sys.__stdout__
        
        print("Terminal watcher stopped.")

def update_config(process_interval: Optional[int] = None,
                  max_tokens: Optional[int] = None,
                  save_to_file: Optional[bool] = None,
                  output_dir: Optional[str] = None,
                  print_to_terminal: Optional[bool] = None,
                  suppress_output: Optional[bool] = None):
    """
    Update the watcher configuration.
    
    Args:
        process_interval: How often to process the queue (seconds)
        max_tokens: Maximum tokens to process in one batch
        save_to_file: Whether to save narratives to file
        output_dir: Output directory for narratives
        print_to_terminal: Whether to print narratives to terminal
        suppress_output: If True, restart watcher to suppress regular output
    """
    if process_interval is not None:
        WatcherConfig.PROCESS_INTERVAL = process_interval
    if max_tokens is not None:
        WatcherConfig.MAX_TOKENS = max_tokens
        WatcherConfig.MAX_CHARS = max_tokens * 3  # Rough approximation
    if save_to_file is not None:
        WatcherConfig.SAVE_TO_FILE = save_to_file
    if output_dir is not None:
        WatcherConfig.OUTPUT_DIR = output_dir
        create_output_dir()
    if print_to_terminal is not None:
        WatcherConfig.PRINT_TO_TERMINAL = print_to_terminal
    
    # Import rich for prettier output
    from rich.console import Console
    from rich.panel import Panel
    
    console = Console()
    config_msg = (f"Interval: {WatcherConfig.PROCESS_INTERVAL}s\n"
                 f"Max tokens: {WatcherConfig.MAX_TOKENS}\n"
                 f"Save to file: {WatcherConfig.SAVE_TO_FILE}\n"
                 f"Output dir: {WatcherConfig.OUTPUT_DIR}\n"
                 f"Print to terminal: {WatcherConfig.PRINT_TO_TERMINAL}")
    
    console.print(Panel(
        config_msg,
        title="[bold cyan]WATCHER CONFIGURATION UPDATED[/bold cyan]",
        border_style="cyan"
    ))
    
    # If suppress_output is specified, restart the watcher with that setting
    if suppress_output is not None and watcher_running:
        stop_watcher()
        start_watcher(suppress_output=suppress_output)