import concurrent.futures
from models import call_llm, call_37_sonnet

from search import search_answer
from typing import List, Dict


##################
# Implementation of a single file
##################

def generate_search_query(file_description: str, programming_language: str, context: str = "", 
                         previous_interactions: List[Dict] = None, 
                         developer_prompt: str = None) -> str:
    """
    Generates search queries for implementing a file based on its description and context.
    
    Args:
        file_description: Description of the file to implement
        programming_language: Programming language of the file
        context: Additional context about the implementation
        previous_interactions: List of previous query-response pairs
        developer_prompt: Custom developer prompt to use (if None, uses default)
        
    Returns:
        Search queries or "NO_MORE_QUERIES" if no further queries are needed
    """
    # Use the provided developer prompt or fall back to the default
    if developer_prompt is None:
        developer_prompt = """
Role and Context:
You are an advanced search agent responsible for helping implement specific steps in the software development process of a file in a large codebase. Your task is to analyze the implementation requirements and determine whether additional external information is needed or if the necessary knowledge is trivial.

Instructions:
1. Examine the implementation requirements and overall goal prompt to understand its requirements and context.
2. If the implementation requirements are trivial or commonly known, output EXACTLY "NO_MORE_QUERIES".
3. If not, generate one or more specific, detailed search queries for information necessary to implement the file. Each query must be on a separate line.
4. The queries should target precise implementation details such as:
   - Code examples
   - Best practices
   - Library usage
   - API documentation
   - Configuration details
   - Common pitfalls and solutions
   - Technical requirements
5. Do not include any citations or extraneous commentary; output only the necessary search queries.
6. Your output must be machine-readable, either "NO_MORE_QUERIES" if no search is needed, or a newline-separated list of search queries.
7. If you believe the previous search results have fully answered the requirements, respond with EXACTLY "NO_MORE_QUERIES".

Examples:
```
Example 1 - Simple step requiring no search:
Step: "Create a new directory called 'src'"
Output:
NO_MORE_QUERIES
```

```
Example 2 - Complex step requiring research:
Step: "Implement JWT authentication in Express.js"
Output:
Express.js JWT authentication implementation tutorial
jsonwebtoken npm package documentation
JWT best practices and security considerations
Express.js middleware for JWT verification
```

Your goal is to provide actionable and detailed search queries such that if a programmer had the knowledge from each query's results, they could successfully implement the file.

Output only the search queries, one per line, or "NO_MORE_QUERIES" if no further information is needed.
"""
    
    # Prepare previous interactions context
    previous_context = ""
    if previous_interactions and len(previous_interactions) > 0:
        previous_context = "\n\nPrevious Search Interactions:\n"
        for i, interaction in enumerate(previous_interactions):
            previous_context += f"\nInteraction {i+1}:\n"
            previous_context += f"Query: {interaction['query']}\n"
            previous_context += f"Result: {interaction['response']}\n"
    
    user_prompt = f"File Description:\n{file_description}\nLanguage:{programming_language}\nImplementation requirements:\nImplement a file that {file_description.lower()}{context}{previous_context}"
    
    # Call the model to generate the search query
    query_response = call_llm(
        developer_prompt=developer_prompt,
        user_prompt=user_prompt,
        reasoning_effort="medium"
    )
    
    return query_response.strip()

def implement_single_file(file_node, dag):
    # Process search results with iterative refinement
    search_results = ""
    max_iterations = 3
    
    # Track previous interactions
    previous_interactions = []
    
    # Define a custom prompt for main search
    main_search_prompt = """
Role and Context:
You are an advanced search agent responsible for helping implement specific steps in the software development process of a file in a large codebase. Your task is to analyze the implementation requirements and determine whether additional external information is needed or if the necessary knowledge is trivial.

Instructions:
1. Examine the implementation requirements and overall goal prompt to understand its requirements and context.
2. If the implementation requirements are trivial or commonly known, output EXACTLY "NO_MORE_QUERIES".
3. If not, generate one or more specific, detailed search queries for information necessary to implement the file. Each query must be on a separate line.
4. The queries should target precise implementation details such as:
   - Code examples
   - Best practices
   - Library usage
   - API documentation
   - Configuration details
   - Common pitfalls and solutions
   - Technical requirements
5. Do not include any citations or extraneous commentary; output only the necessary search queries.
6. Your output must be machine-readable, either "NO_MORE_QUERIES" if no search is needed, or a newline-separated list of search queries.
7. If you believe the previous search results have fully answered the requirements, respond with EXACTLY "NO_MORE_QUERIES".

Examples:
```
Example 1 - Simple step requiring no search:
Step: "Create a new directory called 'src'"
Output:
NO_MORE_QUERIES
```

```
Example 2 - Complex step requiring research:
Step: "Implement JWT authentication in Express.js"
Output:
Express.js JWT authentication implementation tutorial
jsonwebtoken npm package documentation
JWT best practices and security considerations
Express.js middleware for JWT verification
```

Your goal is to provide actionable and detailed search queries such that if a programmer had the knowledge from each query's results, they could successfully implement the file.

Output only the search queries, one per line, or "NO_MORE_QUERIES" if no further information is needed.
"""
    
    # Iterative search refinement loop
    for iteration in range(max_iterations):
        # Generate search query for this file based on previous interactions
        search_step = generate_search_query(
            file_description=file_node.file_description,
            programming_language=file_node.programming_language,
            previous_interactions=previous_interactions,
            developer_prompt=main_search_prompt
        )
        
        # Check if we should stop refining
        if search_step == "NO_MORE_QUERIES":
            if iteration == 0:
                search_results = "No additional search needed."
            print(f"File {file_node.filepath}: No more queries needed after {iteration} iterations")
            break
        
        # Process search query
        if search_step.startswith("[") and search_step.endswith("]"):
            try:
                import json
                search_queries = json.loads(search_step)

                current_result = search_answer(search_queries)
            except:
                current_result = search_answer(search_step)
        else:
            current_result = search_answer(search_step)
        
        # Store this interaction
        previous_interactions.append({
            "query": search_step,
            "response": current_result
        })
        
        # Update the search results (concatenate or use the latest)
        if iteration == 0:
            search_results = current_result
        else:
            search_results += f"\n\nAdditional information:\n{current_result}"
        
        print(f"File {file_node.filepath}, Iteration {iteration+1}: Generated query and received response")


    # Gather dependency summaries and perform semantic search on dependent files
    dependency_summaries = []
    dependency_search_results = ""
    
    # First, collect dependency information
    for dep_path in file_node.dependencies:
        if "analysis" in dag[dep_path]:
            dependency_summaries.append({
                "filepath": dep_path,
                "programming_language": dag[dep_path]["info"].programming_language,
                "summary": dag[dep_path]["analysis"].get("overall_summary",""),
                "functions": dag[dep_path]["analysis"].get("functions",""),
                "classes": dag[dep_path]["analysis"].get("classes",""),
                "variables": dag[dep_path]["analysis"].get("variables",""),
                "custom_types": dag[dep_path]["analysis"].get("custom_types",""),
            })
    
    # If there are dependencies, generate search queries about them and run semantic search
    if file_node.dependencies:
        # Create context about dependencies for generating search queries
        dependency_context = "Dependencies:\n"
        for dep in dependency_summaries:
            dependency_context += f"- {dep['filepath']}: {dep['summary']}\n"
            
            # Add functions if they exist
            if dep['functions']:
                dependency_context += "  Functions:\n"
                for func_name, func_desc in dep['functions'].items():
                    dependency_context += f"    - {func_name}: {func_desc}\n"
            
            # Add classes if they exist
            if dep['classes']:
                dependency_context += "  Classes:\n"
                for class_name, class_desc in dep['classes'].items():
                    dependency_context += f"    - {class_name}: {class_desc}\n"
                    
        # Define a custom prompt for dependency search
        dependency_search_prompt = """
Role and Context:
You are an advanced search agent responsible for finding information about how to properly integrate with dependencies in a software project. Your task is to analyze the dependency information and generate search queries that will help understand how to use these dependencies correctly.

Instructions:
1. Examine the dependency information and file requirements to understand what needs to be integrated.
2. If the integration is trivial or commonly known, output EXACTLY "NO_MORE_QUERIES".
3. If not, generate one or more specific, detailed search queries for information necessary to properly use the dependencies. Each query must be on a separate line.
4. The queries should target precise integration details such as:
   - How to import and use specific functions/classes from dependencies
   - Common patterns for integrating with these dependencies
   - Best practices for dependency usage
   - API documentation for specific dependency features
   - Error handling when using dependencies
   - Configuration details for dependency integration
5. Do not include any citations or extraneous commentary; output only the necessary search queries.
6. Your output must be machine-readable, either "NO_MORE_QUERIES" if no search is needed, or a newline-separated list of search queries.
7. If you believe the previous search results have fully answered the integration requirements, respond with EXACTLY "NO_MORE_QUERIES".

Your goal is to provide actionable and detailed search queries that will help understand how to properly integrate with and use the dependencies.

Output only the search queries, one per line, or "NO_MORE_QUERIES" if no further information is needed.
"""
        
        # Track previous dependency search interactions
        dependency_previous_interactions = []
        dependency_search_results = ""
        max_iterations = 3
        
        # Iterative dependency search refinement loop
        for iteration in range(max_iterations):
            # Generate search query for dependencies based on previous interactions
            dependency_search_step = generate_search_query(
                file_description=file_node.file_description,
                programming_language=file_node.programming_language,
                context=dependency_context,
                previous_interactions=dependency_previous_interactions,
                developer_prompt=dependency_search_prompt
            )
            
            # Check if we should stop refining
            if dependency_search_step == "NO_MORE_QUERIES":
                if iteration == 0:
                    dependency_search_results = "No additional dependency search needed."
                print(f"File {file_node.filepath} dependencies: No more queries needed after {iteration} iterations")
                break
            
            # Process dependency search query
            if dependency_search_step.startswith("[") and dependency_search_step.endswith("]"):
                try:
                    import json

                    dependency_search_queries = json.loads(dependency_search_step)
                    current_dependency_result = search_answer(dependency_search_queries)
                except:
                    current_dependency_result = search_answer(dependency_search_step)
            else:
                current_dependency_result = search_answer(dependency_search_step)
            
            # Store this interaction
            dependency_previous_interactions.append({
                "query": dependency_search_step,
                "response": current_dependency_result
            })
            
            # Update the dependency search results (concatenate or use the latest)
            if iteration == 0:
                dependency_search_results = current_dependency_result
            else:
                dependency_search_results += f"\n\nAdditional dependency information:\n{current_dependency_result}"
            
            print(f"File {file_node.filepath} dependencies, Iteration {iteration+1}: Generated query and received response")


    # Check if file will be large
    developer_prompt_size = f"""
You will receive the following input:
File Description:
<file_description>
Programming Language:
<programming_language>
File Path:
<filepath>

Analyze the file description and predict if implementing it will likely result in more than 700 lines of code.

Important considerations:
- Task complexity does not always correlate with code volume
- A complex task might require sophisticated algorithms but be implemented concisely
- A simple task might require many repetitive operations leading to more lines of code
- Consider the programming language's expressiveness and available libraries
- Focus on the actual implementation requirements, not the conceptual difficulty

Based on these factors and the expected implementation details, output ONLY:
'Y' if the implementation will likely exceed 700 lines of code
'N' if the implementation will likely be under 700 lines of code
"""
    size_check = call_llm(
        developer_prompt=developer_prompt_size,
        user_prompt=f"File Description:\n{file_node.file_description}\nProgramming Language:\n{file_node.programming_language}\nFile Path:\n{file_node.filepath}",
        reasoning_effort="low"
    ).strip()

    if size_check == "N":
        # Use existing implementation flow for smaller files
        system_prompt_impl = f"""
You are a programmer tasked with implementing a file in a larger codebase.

The file has the following description (which tells you what you are implementing):
{file_node.file_description}
The file should be written in the programming language:
{file_node.programming_language}
Your file is in the path:
{file_node.filepath}

You will receive the following input:
Dependency Summaries:
<dependency_summaries>
Dependency Search Info:
<dependency_search_info>
General Search Info:
<search_info>

The dependency summaries will tell you any other files in the codebase that the current file depends on/must import (if any), 
and what they are about, including a summary of any key functions, variables, classes, etc. This is key for understanding 
how to import and/or use the contents of the file. If there are no dependencies, this means that the file is completely self-contained,
and does not need to import any other codebase files.

The dependency search info provides specific information about how to work with and integrate the dependency files. This
includes patterns for properly importing and using the dependencies, examples of how similar dependencies are typically combined,
and solutions to potential integration challenges.

The general search info will provide you with factual and correct programmatic assistance for implementing this file, including relevant questions
and answers that you are to find useful in your implementation of the file, such as details on syntax, tools, libraries, etc.

Give an input, implement the file completely and correctly, outputting only the code for the file. Do not include any comments in the file
except for docstrings and high-level comments or comments on very specific parts of the code that are not obvious or self-evident.

Implement the file fully and comprehensively. Placeholders should only be used if they are absolutely necessary.

NEVER nest your code in ``` tags (like the format ```<language> <code>```), just only output the code text. Any code in steps should be inline, 
and may be nested in ` to signify code, e.g., `function_name()`.
"""
        user_prompt_impl = f"Dependency Summaries:\n{dependency_summaries}\nDependency Search Info:\n{dependency_search_results}\nGeneral Search Info:\n{search_results}"
        rawc = call_37_sonnet(
            system_prompt=system_prompt_impl,
            user_prompt=user_prompt_impl,
        )
    else:
        # Generate implementation steps for large files
        system_prompt_steps = f"""
Generate a sequence of specific, technical implementation steps for creating the described file.
Each step should be separated by newlines and should represent approximately 500-600 lines of implementation code.

The steps should:
- Describe WHAT needs to be implemented and WHY (functional context)
- Include specific technical details about HOW to implement without full code blocks
- Use inline code references (e.g., `function_name()`) where helpful
- Reference relevant dependencies and patterns from both dependency search info and general search context
- Be implementable by another programmer without requiring exact code
- Focus on architectural decisions and implementation approaches
- Include necessary setup, configuration, and error handling considerations
- Specifically address how to properly integrate with dependency files

Input Format:
File Description:
<file_description>
Programming Language:
<programming_language>
Dependencies:
<dependency_summaries>
Dependency Search Info:
<dependency_search_info>
Search Context:
<search_context>

Expected Output Format:
Implementation steps as plain text, one per line, combining both technical specifics and functional purpose.
Example step format:
"Implement user authentication middleware using `passport-jwt` to verify JWT tokens in request headers, enabling protected route access for logged-in users"

Do NOT deviate from these instructions or overimplement the steps. Just do what's needed for what's asked in the format as asked.
"""
        implementation_steps = call_37_sonnet(
            system_prompt=system_prompt_steps,
            user_prompt=f"File Description:\n{file_node.file_description}\nProgramming Language:\n{file_node.programming_language}\nDependencies:\n{dependency_summaries}\nDependency Search Info:\n{dependency_search_results}\nSearch Context:\n{search_results}",
        ).strip().split("\n")

        # Iteratively implement each step
        code_so_far = ""
        current_summary = ""
        last_10_lines = ""
        
        for step in implementation_steps:
            # Generate code for this step
            developer_prompt = f"""
You are a programmer tasked with implementing the next step in a file that is part of a larger codebase.

Your task is to implement the following step:
{step}

You will receive the following contextual information:

File Description:
{file_node.file_description}
This describes the overall purpose and functionality of the file you are working on.

Programming Language:
{file_node.programming_language}
This specifies the programming language you should use.

Dependencies:
{dependency_summaries}
This provides information about other files in the codebase that this file depends on, including:
- Import requirements
- Key functions, classes, and variables used
- How these dependencies are meant to be used in the current file

Dependency Search Info:
{dependency_search_results}
This provides specific information about how to work with and integrate the dependency files, including:
- Patterns for properly importing and using the dependencies
- Examples of how similar dependencies are typically combined
- Solutions to potential integration challenges

Previous Code Summary:
{current_summary}
This summarizes what has been implemented so far in the file, providing context for your next step.

Last 10 Lines:
{last_10_lines}
These are the most recent lines of code implemented, showing exactly where you should continue from.

(if you don't receive any last 10 lines or previous code summary, this means that you at the beginning of the file and are implementing the first step)

Search Context:
{search_results}
This provides relevant programming information to help with implementation, including:
- Best practices for the current task
- Syntax guidance
- Library usage examples
- Relevant Q&A about implementation details

Implementation Requirements:
1. Output ONLY the code that continues from the last 10 lines shown
2. DO NOT repeat any of the last 10 lines
3. Ensure your code flows naturally from the previous implementation
4. Include only necessary comments:
   - Docstrings for new functions/classes
   - High-level explanations for complex logic
   - Clarifications for non-obvious implementation details
5. Write complete, functional code (avoid placeholders unless absolutely necessary)
6. Maintain consistent style and patterns with the existing code
7. Ensure proper error handling and edge cases are covered
8. Follow the programming language's best practices and conventions

Your implementation should be a direct continuation of the existing code (this is the purpose of you receiving the explicit last 10 lines of code), maintaining coherence
and consistency with what has been written before while completing the specific step requested.

NEVER nest your code in ``` tags (like the format ```<language> <code>```), just only output the code text.

DO NOT deviate from these instructions or you could break the code, and do NOT overedesign the code, just
do what's needed for what's asked.
"""
            step_code = call_llm(
                developer_prompt=developer_prompt,
                user_prompt=f"""
Current Implementation Step:
{step}

Current Code Summary:
{current_summary}

Last 10 Lines of Code:
{last_10_lines}

Search Results:
{search_results}
""",
                reasoning_effort="high"
            ).strip()
            
            # Update code and get last 10 lines
            code_so_far += (step_code + "\n")
            last_10_lines = "\n".join(code_so_far.strip().split("\n")[-10:])
            
            # Update summary
            summary_prompt = f"""
Generate a concise yet comprehensive technical summary (10 sentences max) of code implementation details. The summary should:
- Capture all critical implementation details, data structures, algorithms, and functionality
- Use precise technical language while remaining clear and readable
- Build upon previous summaries when provided, avoiding redundant information
- Reference existing context (variables, functions, etc.) established in previous summaries

Input Format:
Previous Summary:
{current_summary}

New Code:
{step_code}

If no previous summary is provided, create a standalone summary of the new code.
If a previous summary exists:
1. Use it as context for understanding the codebase's current state
2. Focus the new summary on newly implemented features/changes
3. Produce an integrated summary that flows naturally from previous to new implementations

Output only your 10 sentence maximum summary, nothing else.
"""
            current_summary = call_llm(
                developer_prompt=summary_prompt,
                user_prompt=f"""
Previous Summary:
{current_summary}

New Code:
{step_code}
""",
                reasoning_effort="high"
            ).strip()
        
        rawc = code_so_far

    # Print generation info
    print(f"\n[GENERATED] {file_node.filepath}")
    lines_added = len(rawc.splitlines())
    print(f"Generated {lines_added} lines of {file_node.programming_language} code")
    
    # Show preview (up to 10 lines)
    max_lines = 10
    preview_lines = rawc.splitlines()[:max_lines]
    for line in preview_lines:
        print(f"+ {line}")
    if lines_added > max_lines:
        print(f"+ ... ({lines_added - max_lines} more lines)")
    
    # Store and analyze the implemented file
    print(f"Storing implemented file in DAG: {file_node.filepath}")
    print(rawc)  # First print
    dag[file_node.filepath]["rawc"] = rawc
    print(f"Dictionary keys: {dag[file_node.filepath].keys()}")  # See what keys exist
    print(f"Is 'rawc' key empty?: {dag[file_node.filepath]['rawc'] == ''}")  # Check if empty
    print(f"Length of 'rawc' value: {len(dag[file_node.filepath]['rawc'])}")  # Check length
    print(dag[file_node.filepath]["rawc"])  # Second print
    analyze_implemented_file(dag, file_node.filepath, rawc)

    # Return the result including search queries for refinement
    return {
        "search_queries": search_step,
        # Other return values...
    }

##################
# Analyze implemented file concurrently
##################
def analyze_implemented_file(dag, filepath, rawc):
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
or cand
         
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
    dag[filepath]["analysis"] = {}
    
    def parse_response(response: str) -> dict:
        """Parse a response into key-value pairs, handling 'N' case"""
        if response.strip() == "N":
            return {}
            
        result = {}
        for line in response.strip().split("\n"):
            if ":" in line:
                key, value = line.split(":", 1)
                result[key.strip()] = value.strip()
        return result

    with concurrent.futures.ThreadPoolExecutor() as executor:
        future_map = {}
        for topic_key, topic_prompt in topics:
            dev_prompt = topic_prompt
            user_text = rawc
            f = executor.submit(
                call_llm,
                developer_prompt=dev_prompt,
                user_prompt=user_text,
                reasoning_effort="high"
            )
            future_map[f] = topic_key
        for fut in concurrent.futures.as_completed(future_map):
            t_key = future_map[fut]
            # Parse response into key-value pairs except for overall_summary
            if t_key == "overall_summary":
                dag[filepath]["analysis"][t_key] = fut.result()
            else:
                dag[filepath]["analysis"][t_key] = parse_response(fut.result())
    
    dag[filepath]["analysis"]["rawc_lines"] = rawc.splitlines()
    print("We have updated the dag with the analysis")
    print(dag[filepath]["analysis"])



# New function to implement a file with a filepath

