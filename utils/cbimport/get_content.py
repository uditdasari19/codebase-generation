from utils.cbimport.filetyping import is_binary_or_media_file, get_file_type
from models import call_llm, count_tokens, extract_text_with_mistral_ocr, call_pixtral
import os
import concurrent.futures
from typing import Dict, Any
from vision import process_single_ocr, process_video, process_media
import mimetypes

def extract_text_content(filepath: str) -> str:
    """Extract text content from supported file types."""
    # First check if it's a binary/media file by content
    if is_binary_or_media_file(filepath):
        mime_type = get_file_type(filepath)
        file_ext = os.path.splitext(filepath)[1].lower()
        
        # Handle PDF files
        if mime_type == 'application/pdf' or file_ext == '.pdf':
            try:
                return extract_text_with_mistral_ocr(filepath)
            except Exception as e:
                print(f"Error extracting PDF text with Mistral OCR: {str(e)}")
                
                # Fallback to PyPDF2 if OCR fails
                try:
                    import PyPDF2
                    with open(filepath, 'rb') as f:
                        reader = PyPDF2.PdfReader(f)
                        text = []
                        for page in reader.pages:
                            text.append(page.extract_text())
                        return '\n'.join(text)
                except Exception as e2:
                    print(f"Error extracting PDF text with PyPDF2: {str(e2)}")
                    return ""
        
        # Handle Office documents (DOCX, PPTX, etc.)
        elif (mime_type.startswith('application/vnd.openxmlformats-officedocument') or 
              file_ext in ['.docx', '.doc', '.pptx', '.ppt', '.xlsx', '.xls']):
            try:
                return extract_text_with_mistral_ocr(filepath)
            except Exception as e:
                print(f"Error extracting Office document text with Mistral OCR: {str(e)}")
                return ""
        
        # Handle image files
        elif mime_type.startswith('image/') or file_ext in ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.tiff']:
            try:
                # First try to use Pixtral for visual analysis
                pixtral_result = call_pixtral("Analyze this image in detail. Extract any visible text, describe the content, and identify key elements.", 
                                  image_paths=[filepath])
                
                # If we get a meaningful result from Pixtral, return it
                if pixtral_result and len(pixtral_result.strip()) > 10:
                    return pixtral_result
                
                # Fall back to OCR if Pixtral didn't get much text
                return extract_text_with_mistral_ocr(filepath)
            except Exception as e:
                print(f"Error processing image {filepath}: {str(e)}")
                return ""
        
        # Handle video files
        elif mime_type.startswith('video/') or file_ext in ['.mp4', '.avi', '.mov', '.wmv', '.flv', '.mkv']:
            try:
                return call_pixtral("Analyze this video in detail. Describe what's happening, extract any visible text, and identify key elements.",
                                  video_path=filepath)
            except Exception as e:
                print(f"Error processing video {filepath}: {str(e)}")
                return ""
                
        # Return empty string for other binary files
        return ""
    
    try:
        mime_type = get_file_type(filepath)
        
        # Handle different text-based formats based on detected mime type
        if mime_type.startswith('text/') or mime_type in {'application/json', 'application/xml', 'application/x-yaml'}:
            with open(filepath, 'r', encoding='utf-8') as f:
                return f.read()
                
        elif mime_type == 'text/html' or mime_type == 'application/xhtml+xml':
            from bs4 import BeautifulSoup
            with open(filepath, 'r', encoding='utf-8') as f:
                soup = BeautifulSoup(f.read(), 'html.parser')
                # Remove script and style elements
                for script in soup(["script", "style"]):
                    script.decompose()
                return soup.get_text(separator=' ', strip=True)
                
        elif mime_type == 'application/xml':
            from bs4 import BeautifulSoup
            with open(filepath, 'r', encoding='utf-8') as f:
                soup = BeautifulSoup(f.read(), 'xml')
                return soup.get_text(separator=' ', strip=True)
                
        else:
            # Last attempt to read as text if not detected as binary
            if not is_binary_or_media_file(filepath):
                with open(filepath, 'r', encoding='utf-8') as f:
                    return f.read()
            return ""
            
    except Exception as e:
        print(f"Error extracting text from {filepath}: {str(e)}")
        return ""

def detect_programming_language(file_path: str, content: str) -> str:
    """Detect programming language or file type by analyzing file content and extension."""
    ext = os.path.splitext(file_path)[1].lower()
    # Take first 500 tokens of content
    content_preview = content
    if count_tokens(content) > 500:
        # Find a good breaking point (newline) near 500 tokens
        lines = content.splitlines()
        preview_lines = []
        total_tokens = 0
        for line in lines:
            line_tokens = count_tokens(line)
            if total_tokens + line_tokens > 500:
                break
            preview_lines.append(line)
            total_tokens += line_tokens
        content_preview = '\n'.join(preview_lines)

    dev_prompt = f"""Given a file with extension '{ext}' and its content preview, determine the programming language or file type.
For programming files, specify the language (e.g., "Python", "JavaScript", "C++", "TypeScript", etc.).
For non-programming files, specify the file type (e.g., "Microsoft Word Document").
Base your decision on both the file extension and content analysis.
If the content appears to be in a different language than what the extension suggests, trust the content over the extension.
If it is impossible to determine the type, respond with "Unknown".
The output given should just be the language or file type, nothing else. Use abbreviations for filetypes (e.g., "PDF" for Portable Document Format), unless they are extremely uncommon.

Output ONLY the language or file type as a single line response, nothing else."""

    detected_type = call_llm(
        developer_prompt=dev_prompt,
        user_prompt=content_preview,
        reasoning_effort="high"
    )
    return detected_type.strip()

def read_file_content(file_path: str) -> str:
    """Read and return the content of a file."""
    # First check if it's a binary/media file by content
    if is_binary_or_media_file(file_path):
        return ""
    
    # List of encodings to try
    encodings = ['utf-8', 'latin-1', 'cp1252', 'iso-8859-1']
    
    for encoding in encodings:
        try:
            with open(file_path, 'r', encoding=encoding) as f:
                content = f.read()
                return content
        except UnicodeDecodeError:
            continue
        except Exception as e:
            print(f"Error reading file {file_path} with {encoding} encoding: {str(e)}")
            continue
    
    # If all encodings fail, try binary mode and decode manually
    try:
        with open(file_path, 'rb') as f:
            content = f.read()
            # Try to decode as UTF-8 with error handling
            return content.decode('utf-8', errors='replace')
    except Exception as e:
        print(f"Failed to read file {file_path} in binary mode: {str(e)}")
        return ""

def analyze_file(filepath: str, rawc: str) -> Dict[str, Any]:
    """Analyze a single file using the same analysis as in analyze.py."""
    analysis = {}
    
    try:
        # First detect the programming language
        language = detect_programming_language(filepath, rawc)
        
        # Ensure we always have a programming language value
        if not language or language.strip() == "":
            ext = os.path.splitext(filepath)[1].lower()
            basename = os.path.basename(filepath).lower()
            
            # Handle common file types that might be detected incorrectly
            if ext == '.md' or basename == 'readme.md' or basename == 'readme':
                language = "Markdown"
            elif ext == '.txt':
                language = "Text"
            else:
                language = "Unknown"
                
        # For binary/media files, handle them specially
        if is_binary_or_media_file(filepath):
            mime_type = get_file_type(filepath)
            
            # Extract content with our vision processing
            content = extract_text_content(filepath)
            
            # If content was extracted, create description and summary
            description = ""
            summary = ""
            
            if content:
                # Use first 5000 characters to form a description and summary
                content_for_summary = content[:5000]
                
                # Generate description
                file_ext = os.path.splitext(filepath)[1].lower()
                
                # Create different prompts based on file type
                if mime_type.startswith('image/') or any(ext in file_ext for ext in ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.tiff']):
                    media_type = "image"
                elif mime_type.startswith('video/') or any(ext in file_ext for ext in ['.mp4', '.avi', '.mov', '.wmv', '.flv', '.mkv']):
                    media_type = "video"
                elif mime_type == 'application/pdf' or file_ext == '.pdf':
                    media_type = "PDF document"
                else:
                    media_type = "media file"
                
                dev_prompt = f"""
                Create a detailed but concise description of this {media_type} based on the extracted content. 
                The description should capture the key elements of the {media_type} in a factual and objective manner.
                Keep the description concise but informative, focusing on the most important aspects.
                The output should be only the description, nothing else.
                """
                
                try:
                    description = call_llm(
                        developer_prompt=dev_prompt,
                        user_prompt=content_for_summary,
                        reasoning_effort="medium"
                    )
                    
                    # Generate summary
                    summary_prompt = f"""
                    Create a brief summary of this {media_type} based on the extracted content.
                    The summary should be shorter than the description but still capture the essence.
                    Focus on the most important points only.
                    The output should be only the summary, nothing else.
                    """
                    
                    summary = call_llm(
                        developer_prompt=summary_prompt,
                        user_prompt=content_for_summary,
                        reasoning_effort="medium"
                    )
                except Exception as e:
                    print(f"Error generating description/summary for {filepath}: {str(e)}")
                    description = f"Extracted content from {media_type}"
                    summary = f"Binary/media file of type: {language}"
            
            # If we couldn't extract content or generate description
            if not description:
                description = f"Binary/media file of type: {language}"
            if not summary:
                summary = f"Binary/media file of type: {language}"
            
            return {
                "programming_language": language,
                "overall_summary": summary,
                "description": description,
                "rawc": content,  # Store the extracted content as rawc
                "rawc_lines": []  # No rawc_lines as requested
            }
            
        # For non-analyzable text files (like large data files, logs, etc.), provide basic info
        mime_type = get_file_type(filepath)
        if mime_type in {'text/csv', 'text/plain'} and len(rawc.splitlines()) > 1000:
            summary = f"Large text file of type: {language} ({len(rawc.splitlines())} lines)"
            return {
                "programming_language": language,
                "overall_summary": summary,
                "rawc_lines": []  # Don't store large text files
            }

        # For all other text-based files, proceed with analysis
        topics = [
            ("custom_types","""
Given the contents of a file, please extract all custom types defined in the file. Custom types include:
         - Enums
         - Structs
         - Interfaces
         - Type Aliases
         - Records
         - Any other named types that are not variables or functions
Please output them in an non-enumerated, newline-separated list with a very short description of each in the format:
        <type_name>: <description>
        <type_name 2>: <description 2>
        <type_name 3>: <description 3>
         ...
If no custom types are defined, please output "N".
         
Output the types and their description or "N", nothing else.
"""),
            ("variables","""
Given the contents of a file, please extract all non-intermediary variables defined in the file that are viable to be used in another file that shares a codebase with this one. 
             
Please output them in an non-enumerated, newline-separated list with a very short description of each in the format:
<variable_name>: <description>
<variable_name 2>: <description 2>
<variable_name 3>: <description 3>
...
    
If no externally accessible variables are defined, please output "N".
             
Output the variables and their description or "N", nothing else.
"""),
            ("classes","""
Given the contents of a file, please extract all classes defined in the file. Please output them in an non-enumerated, newline-separated list with a very short description of each in the format:
<class_name>: <description>
<class_name 2>: <description 2>
<class_name 3>: <description 3>
...

If no classes are defined or the file is clearly not code (in a programming language or HTML/CSS/JS/etc., so LaTeX, txt, Markdown, etc. does not count), please output "N".

Output the classes and their description or "N", nothing else.
"""),
            ("functions","""
Given the contents of a file, please extract all non-intermediary functions defined in the file (e.g., ones that can and perhaps would be acccessed by a file that shared a codebase with this one). Please output them in an non-enumerated, newline-separated list with a very short description of each in the format:
<function_name>: <description>
<function_name 2>: <description 2>
<function_name 3>: <description 3>
...

In the descriptions, please state what the function does, what it takes as input, and what it returns.
         
If no functions are defined or the file is clearly not code (in a programming language or HTML/CSS/JS/etc., so LaTeX, txt, Markdown, does not count), please output "N".

Output the functions and their description or "N", nothing else.
"""),
            ("config_code","""
Given the contents of a file, please extract and outline all configuration code in the file. Please output it in an non-enumerated, newline-separated list with a very short description of each in the format:
<config_name>: <description>
<config_name 2>: <description 2>
<config_name 3>: <description 3>
...

If no configuration code is defined or the file is clearly not code (in a programming language or HTML/CSS/JS/etc., so LaTeX, txt, Markdown, does not count), please output "N".

Output the configuration code and its description or "N", nothing else.
"""),
            ("testing","""
Given the contents of a file, please extract and outline all unit tests/testing in the file. Please output them in an non-enumerated, newline-separated list with a very short description of each in the format:
<test_name>: <description>
<test_name 2>: <description 2>
<test_name 3>: <description 3>
...

If no testing code is defined or the file is clearly not code (in a programming language or HTML/CSS/JS/etc., so LaTeX, txt, Markdown, does not count), please output "N".

Output the testing code and its description or "N", nothing else. 
"""),
            ("external_imports","""
Given the contents of a file, please extract and outline all non-standard external imports in the file. Non-standard external imports are those that are NOT part of the standard library of the programming language, or 
standard libraries that can be installed simply, and look like/are imports from unique sources or from a codebase.
         
Please output them in an non-enumerated, newline-separated list with a very short description of each in the format:
<import_name>: <description>
<import_name 2>: <description 2>
<import_name 3>: <description 3>
...
         
If no external imports are defined or the file is clearly not code (in a programming language or HTML/CSS/JS/etc., so LaTeX, txt, Markdown, does not count), please output "N".

Output the external imports and their description or "N", nothing else.
"""),
            ("general_imports","""
Given the contents of a file, please extract and outline all standard library modules used. Standard library modules are those that are part of the standard library of the programming language, 
or standard libraries that can be installed simply.
         
Please output them in an non-enumerated, newline-separated list with a very short description of each in the format:
<library_name>: <description>
<library_name 2>: <description 2>
<library_name 3>: <description 3>
...
         
If no standard library modules are used or the file is clearly not code (in a programming language or HTML/CSS/JS/etc., so LaTeX, txt, Markdown, does not count), please output "N".
Standard libraries include ANY libraries that are required to or can be installed for the programming language. For Python, for example, this would be any library used that
could be pip installed.

Output the standard library modules and their description or "N", nothing else.
"""),
            ("env_keys","""
Given the contents of a file, please extract and outline all environment variables used (e.g., "SERVICE_API_KEY"). Please output them in an non-enumerated, newline-separated list with a very short description of each in the format:
<env_key>: <description>
<env_key 2>: <description 2>
<env_key 3>: <description 3>
...

If no environment variables are used or the file is clearly not code (in a programming language or HTML/CSS/JS/etc., so LaTeX, txt, Markdown, does not count), please output "N".

Output the environment variables and their description or "N", nothing else.
"""),
            ("overall_summary","""
Analyze the provided file contents and create a clear, information-dense summary in 1-5 sentences. Focus exclusively on factual description of the file's structure, purpose, and key components, as well as any file imports (non-standard library or installable module imports). Identify the language or format, main functionality, core structures/classes/functions, and implementation patterns. Do not include opinions, evaluations, or subjective assessments. Avoid introductory phrases like "This file contains" or "This is a" unless absolutely necessary. Use technical, precise language appropriate to the file type. Prioritize completeness of information over readability but maintain grammatical correctness and interpretability. The summary should enable recreation of the file's general purpose and architecture from the description alone.
""")
        ]
        
        def parse_response(response: str) -> dict:
            """Parse a response into key-value pairs, handling 'N' case"""
            if response and response.strip() == "N":
                return {}
            result = {}
            if response:
                for line in response.strip().split("\n"):
                    if ":" in line:
                        key, value = line.split(":", 1)
                        result[key.strip()] = value.strip()
            return result

        with concurrent.futures.ThreadPoolExecutor() as executor:
            future_map = {}
            for topic_key, topic_prompt in topics:
                f = executor.submit(
                    call_llm,
                    developer_prompt=topic_prompt,
                    user_prompt=rawc,
                    reasoning_effort="high"
                )
                future_map[f] = topic_key
                
            for fut in concurrent.futures.as_completed(future_map):
                try:
                    t_key = future_map[fut]
                    if t_key == "overall_summary":
                        summary_result = fut.result()
                        if summary_result:
                            analysis[t_key] = summary_result
                        else:
                            analysis[t_key] = f"File of type: {language}"
                    else:
                        analysis[t_key] = parse_response(fut.result())
                except Exception as e:
                    print(f"Error processing {t_key} for file {filepath}: {str(e)}")
                    # Ensure we have a default value
                    if t_key == "overall_summary":
                        analysis[t_key] = f"File of type: {language}"
                    else:
                        analysis[t_key] = {}
        
        # Always ensure programming_language is set
        analysis["programming_language"] = language
        
        # Add raw content lines
        analysis["rawc_lines"] = rawc.splitlines()
        
        return analysis
        
    except Exception as e:
        print(f"Error in analyze_file for {filepath}: {str(e)}")
        # Return a minimal analysis
        return {
            "programming_language": "Unknown",
            "overall_summary": f"Error during analysis: {str(e)}",
            "rawc_lines": rawc.splitlines() if rawc else []
        }