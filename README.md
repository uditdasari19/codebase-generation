# Codebase Generation and Editing

MODEL PLACEHOLDER CLI tool that integrates multiple codebase management functionalities into a unified interface.

## Features

- **Intelligent Agent Mode**: Use natural language to describe what you want, and MODEL PLACEHOLDER will decide which tools to use
- **Direct Command Mode**: Directly call specific tools using a simple @ command syntax
- **Integrated Tools**:
  - `@cbg`: Codebase generation
  - `@cbd`: Codebase debugging and complex editing
  - `@cbi`: Codebase import from the filesystem
  - `@qe`: Quick edits for simple changes
  - `@web`: Web testing for applications
  - `@mac`: macOS automation for tasks
  - `@term`: Terminal command execution
  - `@test`: Automated testing of codebases
  - `@ss`: Semantic search within codebases
  - `@qa`: Question answering about codebases
  - `@cbac`: Autocomplete Code
- **Persistent Sessions**: Maintains context across interactions
- **Automatic Features**:
  - Embeddings generation for search
  - Time machine snapshots for changes
  - Directory organization
  - Auto-imports codebases when specifying a directory

## Installation

```bash
# Clone the repository
gh repo clone gen-eral/codebase-generation
cd codebase-generation

# Create a virtual environment with Python 3.11
python3.11 -m venv venv

# Activate the virtual environment
# On macOS/Linux:
source venv/bin/activate
# On Windows:
# venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Make the tool executable
chmod +x cb_agent.py

# Copy the example environment file and add actual API keys
cp .env.example .env

# Run the tool
./cb_agent.py
```

## Usage

### Starting MODEL PLACEHOLDER

```bash
# Start in the default mode (agent)
./cb_agent.py

# Specify a codebase directory (will auto-import)
./cb_agent.py --dir /path/to/codebase

# Start in direct command mode
./cb_agent.py --mode direct

# Select light theme
./cb_agent.py --theme light

# Show version information
./cb_agent.py --version
```

### Agent Mode Commands

In agent mode, simply describe what you want to do in natural language:

```
🧠 MODEL PLACEHOLDER > Generate a simple to-do list application with Flask backend and React frontend
```

The agent will determine which tools to use and execute them for you.

### Direct Mode Commands

In direct mode, use @ commands to call specific tools:

```
⚙️ MODEL PLACEHOLDER > @cbg Create a Python CLI tool for file organization
⚙️ MODEL PLACEHOLDER > @cbi ~/projects/my-app
⚙️ MODEL PLACEHOLDER > @qe Fix the login bug in authentication.py
⚙️ MODEL PLACEHOLDER > @term npm run dev
⚙️ MODEL PLACEHOLDER > @test Run all tests in the users module
⚙️ MODEL PLACEHOLDER > @cbac def hello_world():
```

### Special Parameters

- `@up`: Use the original user prompt (useful for repeating or modifying)

Example:

```
🧠 MODEL PLACEHOLDER > @cbg @up
```

### Switching Modes

Use the `@toggle` command to switch between agent and direct modes at any time.

## Configuration

MODEL PLACEHOLDER stores configuration in `~/.go1_cb_agent.py_config.json` including:

- Current codebase directory
- Initialization status

## Directory Structure

When working with a codebase, MODEL PLACEHOLDER maintains the following structure:

```
/codebase_dir/
  ├── (your codebase files)
  ├── timemachine_logs/    # Snapshots of codebase states
  ├── watcher_logs/        # Terminal activity monitoring
  └── embeddings/          # Vector embeddings for search
```

## Technical Architecture and Implementation Details

<details>
<summary>Expand for detailed architecture and implementation</summary>

### Core Architecture

#### Main Entry Points

- **main.py**:

  - Entry point providing CLI interface for the application
  - Parses arguments using argparse for different execution modes
  - Routes commands to appropriate modules (generation, debugging, time machine)
  - Sets up environment variables and logging configurations
  - Handles different execution paths based on command-line flags

- **cb_agent.py**:
  - Implements the interactive REPL (Read-Eval-Print Loop) for the CLI interface
  - Maintains conversation history for contextual interactions
  - Routes natural language requests to the appropriate tools via prompting LLMs
  - Processes direct @-prefixed commands through explicit routing
  - Manages state transitions between agent and direct modes
  - Coordinates tool execution and result presentation

### Detailed Tool Implementations

#### 1. Codebase Generation (@cbg - cdbgen.py)

**Step-by-Step Implementation Flow:**

1. **Planning Phase**

   ```python
   def _cbplan(user_prompt: str) -> Dict[str, Any]:
       # Use LLM to generate codebase plan in JSON format
       developer_prompt = get_developer_prompt()
       model_output = call_llm(
           developer_prompt=developer_prompt,
           user_prompt=user_prompt,
           reasoning_effort="high"
       )

       # Parse the JSON structure and build FileNode objects
       files_data = json.loads(model_output)
       file_nodes = []
       empty_folders = []

       # Process file definitions
       for f in files_data:
           if f.get("is_empty_folder", False):
               empty_folders.append({...})
           else:
               file_nodes.append(FileNode(...))

       # Build DAG and folder structure
       dag = build_dag(file_nodes)
       folder_structure = build_folder_structure(file_nodes, dag, empty_folders)

       return {"dag": dag, "structure": folder_structure}
   ```

2. **DAG Construction**

   - FileNode objects encapsulate metadata about each file in the codebase
   - DAG (Directed Acyclic Graph) represents dependencies between files
   - Nodes are files with edges representing "depends on" relationships
   - Implementation uses topological sorting to determine generation order

   ```python
   # Sample DAG structure
   {
       "src/main.py": {
           "info": FileNode(...),
           "dependencies": ["src/utils.py", "src/config.py"],
           "rawc": "# Code content goes here"
       },
       "src/utils.py": {
           "info": FileNode(...),
           "dependencies": [],
           "rawc": "# Utility functions"
       }
   }
   ```

3. **Implementation Phase**

   ```python
   # Topological sorting implementation for dependency-aware generation
   ready_queue = deque([p for p in normal_filepaths if in_degree[p] == 0])
   while ready_queue:
       current_layer = list(ready_queue)
       with concurrent.futures.ThreadPoolExecutor() as executor:
           futures = {
               executor.submit(implement_single_file, dag[p]["info"], dag): p
               for p in current_layer
           }
           for f in concurrent.futures.as_completed(futures):
               done_path = futures[f]
               for nxt in adjacency_list[done_path]:
                   in_degree[nxt] -= 1
                   if in_degree[nxt] == 0:
                       ready_queue.append(nxt)
       for p in current_layer:
           ready_queue.popleft()
   ```

4. **Special File Handling**

   - README.md gets special treatment with project overview and usage instructions
   - Configuration files (.env, package.json, etc.) are generated with dependencies
   - Special file recognition:

   ```python
   install_filetypes = {
       "requirements.txt", "package.json", "Pipfile", "pyproject.toml",
       # ... many more package management files
   }
   for node_path, data in dag.items():
       fn = data["info"].filename.lower()
       if fn in ["readme.md", ".env"] or fn in install_filetypes:
           special_filepaths.append(node_path)
   ```

5. **File Implementation**

   - Each file is implemented with context from its dependencies
   - Prompt engineering ensures consistent naming and coding style
   - Implementation uses parallelism for independent files:

   ```python
   def implement_single_file(file_node: FileNode, dag: Dict) -> None:
       # Gather context from dependencies
       dependency_context = ""
       for dep in file_node.dependencies:
           if dep in dag and "rawc" in dag[dep]:
               dependency_context += f"--- {dep} ---\n{dag[dep]['rawc']}\n\n"

       # Generate code with LLM using context
       code = call_llm(
           developer_prompt=file_implementation_prompt,
           user_prompt=f"Implement {file_node.filepath}\nFile description: {file_node.file_description}\n\nDependency context:\n{dependency_context}",
           reasoning_effort="high"
       )

       # Store in DAG
       dag[file_node.filepath]["rawc"] = code
       dag[file_node.filepath]["rawc_lines"] = code.splitlines()
   ```

6. **Result Creation and Versioning**

   - Write files to disk with proper directory structure
   - Create snapshot with Time Machine for versioning
   - Update semantic index for search functionality

   ```python
   # Create the actual code files in the output directory
   create_codebase_locally(updated_folder_structure, root_dir=output_dir)

   # Create a snapshot of the codebase with time machine
   snapshot_id = create_snapshot(
       source_dir=output_dir,
       description=f"Initial codebase generation: {stats.get('total_files', 0)} files, {stats.get('lines_of_code', 0)} lines of code",
       operation_type="generation",
       force=True
   )
   ```

**Key Structures and Algorithms:**

- **FileNode Class**: Represents a file with metadata and dependencies
- **DAG Representation**: Directed Acyclic Graph for dependency tracking
- **Topological Sort**: For dependency-aware generation order
- **Concurrent Implementation**: ThreadPoolExecutor for parallel code generation
- **Fallback Mechanism**: Cycle detection and resolution for dependencies

#### 2. Codebase Debugging (@cbd - cdbdbg.py)

**Step-by-Step Implementation Flow:**

1. **Prompt Specificity Assessment**

   ```python
   def editcb(dag, codebase_structure, user_edit_prompt, output_dir):
       # Step 1: Assess specificity of the user's prompt
       initial_assessment = assess_prompt_specificity(codebase_structure, user_edit_prompt)

       # If not specific enough, gather more information
       if initial_assessment.strip() != "Y":
           follow_up_questions = initial_assessment.strip().splitlines()
           # Gather user responses to follow-up questions
           gather_user_followup_responses(follow_up_questions, user_responses)
           # Proceed to edit flow with additional information
           edit_summary = f_flow(dag, codebase_structure, user_edit_prompt,
                                follow_up_questions, user_responses)
       else:
           # Proceed directly to edit flow
           edit_summary = f_flow(dag, codebase_structure, user_edit_prompt)
   ```

2. **F-FLOW (File-oriented-flow) Implementation**

   - Core editing pipeline in utils/cbdbg/editing.py
   - Handles all edits with dependency awareness
   - Coordinates multi-file edits in the correct order

3. **Context Gathering and Semantic Search**

   - Uses semantic search to find relevant code sections
   - Builds context for the LLM to make appropriate edits
   - Ensures edits maintain code consistency

4. **Edit Queue Processing**

   ```python
   # In complete_edit.py
   def build_concurrency_queue(dag, edit_plan):
       """Build a queue for editing files concurrently based on dependencies"""
       edits_by_file = {}
       dependencies = {}

       # Group edits by file and extract dependencies
       for edit in edit_plan:
           file_path = edit["file_path"]
           if file_path not in edits_by_file:
               edits_by_file[file_path] = []
               dependencies[file_path] = set()

           edits_by_file[file_path].append(edit)

           # Add dependencies from DAG
           if file_path in dag:
               dependencies[file_path].update(dag[file_path].get("dependencies", []))

       # Build in-degree map for topological sort
       in_degree = {file: 0 for file in edits_by_file}
       for file, deps in dependencies.items():
           for dep in deps:
               if dep in edits_by_file:
                   in_degree[file] += 1

       # Create edit queue in dependency order
       edit_queue = []
       ready_queue = [file for file, degree in in_degree.items() if degree == 0]

       while ready_queue:
           file = ready_queue.pop(0)
           edit_queue.append((file, edits_by_file[file]))

           # Update dependencies
           for dep_file in edits_by_file:
               if file in dependencies.get(dep_file, []):
                   in_degree[dep_file] -= 1
                   if in_degree[dep_file] == 0:
                       ready_queue.append(dep_file)

       return edit_queue
   ```

5. **Intelligent Linting**

   - Post-edit automatic linting to maintain code style
   - Language-specific linting rules applied
   - LLM-powered automatic error correction

6. **File System Operations**

   - Handles adding, removing, and modifying files
   - Updates DAG and structure consistently

7. **Snapshot Creation**
   - Automatic snapshot before and after edits
   - Detailed description of changes made
   ```python
   # Create a snapshot of the codebase with time machine after editing
   snapshot_id = create_snapshot(
       source_dir=output_dir,
       description=f"Codebase edit: {file_count} files modified - {sanitized_prompt}",
       operation_type="edit"
   )
   ```

**Key Algorithms and Data Structures:**

- **Edit Plan**: JSON structure with detailed edit operations
- **Edit Queue**: Dependency-aware ordering of file modifications
- **DAG Updates**: In-place DAG modification with consistency checks
- **Concurrency Control**: Thread-safe editing of related files
- **Error Recovery**: Rollback mechanisms for failed edits

#### 3. Quick Edit Feature (@qe - quick_edit.py)

**Step-by-Step Implementation Flow:**

1. **Query Generation**

   ```python
   def generate_context_search_queries(edit_prompt: str) -> Dict[str, List[str]]:
       """Generates context search queries from the edit prompt"""
       developer_prompt = """
       You are an expert software engineer tasked with finding relevant files and code sections
       needed to understand context for implementing changes to a codebase.

       Given an edit request, your task is to generate TWO TYPES OF SEARCH QUERIES:

       1. REGEX PATTERNS: Create precise regex patterns to match specific code constructs
       2. SEMANTIC QUERIES: Create natural language queries for semantic search
       """

       query_response = call_llm(
           developer_prompt=developer_prompt,
           user_prompt=f"Edit Request: {edit_prompt}",
           reasoning_effort="high"
       )

       queries = json.loads(query_response.strip())
       return queries
   ```

2. **Semantic Search**

   - Uses `utils/index/semantic_search.py` for embedding-based code search
   - Vector similarity matching for finding relevant code

   ```python
   def perform_semantic_search(queries: Union[List[str], Dict[str, List[str]]], top_k: int = 10) -> List[Dict]:
       """Performs semantic and regex search on the codebase"""
       # Get search instance
       search = get_search_instance()

       # Process regex patterns - use direct regex matching
       regex_patterns = queries.get('regex', [])
       for pattern in regex_patterns:
           compiled_pattern = re.compile(pattern)
           matches = []

           # Search through the code chunks
           for chunk in search.code_chunks:
               if re.search(compiled_pattern, chunk.content):
                   matches.append({
                       'file_path': chunk.file_path,
                       'start_line': chunk.start_line,
                       'end_line': chunk.end_line,
                       'content': chunk.content,
                       'score': 1.0,  # Exact match gets maximum score
                       'match_type': 'regex'
                   })

           all_results.extend(matches)

       # Process semantic queries
       semantic_queries = queries.get('semantic', [])
       query_dict = {f"query_{i}": query for i, query in enumerate(semantic_queries)}

       # Perform concurrent search with all queries
       results_dict = search.search(query_dict, top_k=top_k, min_score=0.6)

       # Process and combine results
       # [details of deduplication and sorting]

       return deduplicated_results
   ```

3. **Edit Planning**

   ````python
   def plan_edits(edit_prompt: str, edit_snippets: List[Dict], context_snippets: List[Dict],
                  codebase_structure: Dict, dag: Dict) -> Dict:
       """Creates a plan for implementing the requested edits"""

       # Prepare snippets information
       edit_snippets_info = "\n\n".join([
           f"File: {snippet['file_path']} (Lines {snippet['start_line']+1}-{snippet['end_line']+1})\n```\n{snippet['content']}\n```"
           for snippet in edit_snippets
       ])

       # Developer prompt for planning edits
       developer_prompt = """
       You are an expert software engineer tasked with planning code edits to implement a requested feature or fix.

       Based on the edit request, code snippets, and codebase structure, create a DETAILED EDIT PLAN that explains:

       1. The changes needed (code edits, additions, deletions, file/folder operations)
       2. How these changes will be implemented
       3. Any potential impacts or considerations
       """

       # Call the model to generate the edit plan
       plan_response = call_llm(
           developer_prompt=developer_prompt,
           user_prompt=f"""
           Edit Request: {edit_prompt}

           Code Snippets to Edit:
           {edit_snippets_info}

           Context Code:
           {context_snippets_info}

           Codebase Structure:
           {structure_brief}
           """,
           reasoning_effort="high"
       )

       # Parse the response
       plan = json.loads(plan_response.strip())
       return plan
   ````

4. **Edit Execution**

   ```python
   def execute_code_edits(dag: Dict, codebase_structure: Dict, edit_plan: Dict) -> List[Dict]:
       """Executes the code edits specified in the edit plan"""
       edit_summaries = []

       for edit in edit_plan["code_edits"]:
           file_path = edit["file_path"]
           edit_type = edit["edit_type"]
           new_code = edit["new_code"]

           # Get the current file content
           original_rawc, original_lines = get_code_from_dag_or_structure(
               dag, codebase_structure, file_path
           )

           if edit_type == "modify":
               # Replace specific section of code
               start_line = edit["start_line"]
               end_line = edit["end_line"]
               original_code = edit["original_code"]

               # Verify original code matches what we expect
               current_section = "\n".join(original_lines[start_line:end_line+1])

               # [code matching logic with fallback for slightly different code]

               # Update the code
               updated_lines = original_lines.copy()
               updated_lines[start_line:end_line+1] = new_code.split('\n')
               updated_code = "\n".join(updated_lines)

               # Update the code in both structures
               update_code_in_dag_and_structure(dag, codebase_structure, file_path, updated_code, updated_lines)

           elif edit_type == "add":
               # Add new code to the end of the file or create new file
               # [implementation details]

           # Create summary
           edit_summaries.append({...})

       return edit_summaries
   ```

5. **Interactive Questioning**

   - When needed, generates questions to clarify edit details
   - Uses search through the Exa API

   ```python
   # Extract questions from response
   questions = extract_questions(edit_response)

   # If there are questions, get answers and continue editing
   if questions:
       search_answers = answer_search_questions(questions, edit_context)

       # Prepare updated context with answers
       updated_context = edit_context + "\n\nANSWERS TO QUESTIONS:\n"
       for q, a in search_answers.items():
           updated_context += f"\nQuestion: {q}\nAnswer: {a}\n"

       # Continue editing with the answers
       edit_response = call_37_sonnet(improved_system_prompt, updated_context)
   ```

**Key Techniques and Data Structures:**

- **Dual Search Strategy**: Combining regex and semantic search for precise code location
- **Edit Plan**: Structured JSON representation of planned changes
- **Intelligent Code Matching**: Fuzzy matching to handle minor code discrepancies
- **Auto-question System**: Self-questioning and answering for ambiguity resolution
- **Model Switching**: Using different LLM models optimized for different subtasks

#### 4. Codebase Import (@cbi - cbimport.py)

**Step-by-Step Implementation Flow:**

1. **Repository Ingestion**

   ```python
   def importcb(source: str, output_path: str = None) -> Dict[str, Any]:
       """Main function to import and analyze a repository"""

       # Import and analyze the repository
       dag, structure = import_repo(source)

       # Generate a brief summary of the imported structure
       print(generate_codebase_structure_brief(structure))

       # Save results if output_path is provided
       if output_path:
           # [serialization code]

       return {"dag": dag, "structure": structure}
   ```

2. **File Analysis and Classification**

   - Analyzes file types, languages, and structure
   - Detects dependencies between files
   - Extracts semantics and purpose of code

3. **DAG Construction**

   - Builds dependency graph from import statements
   - Creates FileNode objects for each file
   - Maps relationships between files

4. **Serialization and Storage**

   ```python
   # Convert FileNode objects to dictionaries for JSON serialization
   serializable_dag = {}
   for key, value in dag.items():
       try:
           if 'info' in value and value['info'] is not None:
               serializable_dag[key] = {
                   'info': {
                       'filename': value['info'].filename,
                       'filepath': value['info'].filepath,
                       'file_description': value['info'].file_description,
                       'programming_language': value['info'].programming_language,
                       'dependencies': value['info'].dependencies
                   },
                   'dependencies': value.get('dependencies', []),
                   'analysis': value.get('analysis', {})
               }
               if 'rawc' in value:
                   serializable_dag[key]['rawc'] = value['rawc']
       except Exception as e:
           # [error handling]
   ```

5. **Semantic Indexing**
   - Creates embeddings for imported files
   - Builds search index for the codebase
   - Enables semantic search for quick edit and debugging

**Key Algorithms and Data Structures:**

- **Import Detection**: Language-specific import statement parsing
- **Dependency Resolution**: Resolution of file dependencies
- **Concurrent Processing**: Parallel file analysis for performance
- **Error Handling**: Graceful handling of import failures

#### 5. Semantic Search Engine (utils/index/semantic_search.py)

**Step-by-Step Implementation Flow:**

1. **Code Chunking**

   ```python
   def _chunk_file(self, file_path: str) -> List[CodeChunk]:
       """Split a file into overlapping chunks of code"""
       if not self._filter_file(file_path):
           return []

       try:
           with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
               lines = f.readlines()

           # If file is empty or couldn't be read as text
           if not lines:
               return []

           chunks = []
           for i in range(0, len(lines), self.chunk_size - self.overlap):
               end_idx = min(i + self.chunk_size, len(lines))
               content = ''.join(lines[i:end_idx]).strip()

               # Skip empty chunks
               if not content:
                   continue

               # Using 0-indexed line numbers internally for consistency
               chunks.append(CodeChunk(
                   file_path=file_path,
                   start_line=i,
                   end_line=end_idx - 1,
                   content=content,
                   embedding=None
               ))

               if end_idx == len(lines):
                   break

           return chunks

       except Exception as e:
           print(f"Error processing file {file_path}: {str(e)}")
           return []
   ```

2. **Embedding Generation**

   ```python
   def _compute_embeddings(self, chunks: List[CodeChunk]) -> None:
       """Compute embeddings for a list of code chunks"""
       if not chunks:
           return

       contents = [chunk.content for chunk in chunks]

       # Create embeddings in batches to avoid OOM issues
       batch_size = 32
       all_embeddings = []

       for i in range(0, len(contents), batch_size):
           batch = contents[i:i+batch_size]
           batch_embeddings = self.model.encode(batch, convert_to_numpy=True)
           all_embeddings.extend(batch_embeddings)

       # Assign embeddings back to chunks
       for i, embedding in enumerate(all_embeddings):
           chunks[i].embedding = embedding
   ```

3. **Codebase Indexing**

   ```python
   def index_codebase(self, base_dir: str, force_reindex: bool = False, verbose: bool = True) -> None:
       """Index all code files in the given directory"""
       start_time = time.time()

       # Try to load from cache first
       if not force_reindex and self._load_cache():
           # [check for modified files logic]

       # Collect all text files in the directory
       all_files = []
       for root, _, files in os.walk(base_dir):
           for file in files:
               file_path = os.path.join(root, file)
               if self._filter_file(file_path):
                   if force_reindex or file_path not in self.files_indexed:
                       all_files.append(file_path)

       # Process files in parallel
       all_chunks = []
       with concurrent.futures.ThreadPoolExecutor() as executor:
           chunk_results = list(executor.map(self._chunk_file, all_files))
           for chunks in chunk_results:
               all_chunks.extend(chunks)

       # Compute embeddings for new chunks
       self._compute_embeddings(all_chunks)

       # Add new chunks to the index
       self.code_chunks.extend(all_chunks)

       # Save cache
       self._save_cache()
   ```

4. **Search Execution**

   ```python
   def _search_single(self, query: str, top_k: int = DEFAULT_TOP_K,
                    min_score: float = DEFAULT_MIN_SCORE,
                    top_p: Optional[float] = None,
                    max_per_file: Optional[int] = None) -> List[Dict]:
       """Handles a single query search"""
       # Get embedding for the query
       query_embedding = self.model.encode(query, convert_to_numpy=True)

       # Calculate similarity scores
       all_embeddings = np.vstack([chunk.embedding for chunk in self.code_chunks])
       similarity_scores = np.dot(all_embeddings, query_embedding) / (
           np.linalg.norm(all_embeddings, axis=1) * np.linalg.norm(query_embedding)
       )

       # Get indices of top results
       if top_p is not None and top_p < 1.0:
           # [top-p sampling logic]
       else:
           # Just use top_k
           top_indices = np.argsort(-similarity_scores)[:top_k]

           # Filter by min_score
           top_indices = [i for i in top_indices if similarity_scores[i] >= min_score]

       # Prepare results
       results = []
       files_seen = {}  # Track results per file

       for idx in top_indices:
           chunk = self.code_chunks[idx]
           score = similarity_scores[idx]

           # Handle max_per_file constraint
           if max_per_file is not None:
               # [max_per_file logic]

           results.append({
               'file_path': chunk.file_path,
               'start_line': chunk.start_line,
               'end_line': chunk.end_line,
               'content': chunk.content,
               'score': float(score)
           })

       return results
   ```

5. **Concurrent Multi-Query Support**

   ```python
   def _search_multiple(self, queries: Dict[str, str], top_k: int = DEFAULT_TOP_K,
                       min_score: float = DEFAULT_MIN_SCORE,
                       top_p: Optional[float] = None,
                       max_per_file: Optional[int] = None) -> Dict[str, List[Dict]]:
       """Process multiple queries concurrently"""
       results = {}

       # Process queries in batches with concurrent execution
       with concurrent.futures.ThreadPoolExecutor() as executor:
           # Map queries to future results
           future_to_query_id = {}
           for query_id, query_text in queries.items():
               future = executor.submit(
                   self._search_single,
                   query_text,
                   top_k,
                   min_score,
                   top_p,
                   max_per_file
               )
               future_to_query_id[future] = query_id

           # Process completed queries
           for future in concurrent.futures.as_completed(future_to_query_id):
               query_id = future_to_query_id[future]
               try:
                   results[query_id] = future.result()
               except Exception as e:
                   print(f"Error processing query '{query_id}': {str(e)}")
                   results[query_id] = []

       return results
   ```

6. **Caching and Persistence**

   ```python
   def _save_cache(self) -> None:
       """Save the current index to cache"""
       cache_path = self._get_cache_path()

       # Create a lightweight copy with just the essential data
       cache_data = {
           'code_chunks': self.code_chunks,
           'files_indexed': self.files_indexed,
           'last_indexed_time': self.last_indexed_time,
           'model_name': self.model_name,
           'chunk_size': self.chunk_size,
           'overlap': self.overlap
       }

       with open(cache_path, 'wb') as f:
           pickle.dump(cache_data, f)
   ```

**Key Algorithms and Data Structures:**

- **CodeChunk Class**: Contains code snippet, location, and embeddings
- **Vector Similarity**: Cosine similarity for embedding comparison
- **Top-P Sampling**: Probability-based result selection
- **Concurrent Query Processing**: ThreadPoolExecutor for parallel queries
- **Batched Embedding Generation**: Memory-efficient embedding computation
- **Index Persistence**: Pickle-based caching of computed embeddings

#### 6. Time Machine (utils/timemachine/snapshot.py)

**Step-by-Step Implementation Flow:**

1. **Snapshot Creation**

   ```python
   def create_snapshot(self,
                     source_dir: str,
                     description: str = "",
                     operation_type: str = "edit",
                     force: bool = False,
                     index_snapshot: bool = True,
                     auto_description: bool = True) -> Optional[str]:
       """Create a snapshot of the source directory"""

       # Calculate content hash to detect changes
       content_hash = self._calculate_dir_hash(source_dir)

       # Check if this is identical to the last snapshot
       if not force and self.metadata["snapshots"]:
           last_snapshot = self.metadata["snapshots"][-1]
           if last_snapshot.get("content_hash") == content_hash:
               logger.info("No changes detected since last snapshot, skipping")
               return None

       # Generate snapshot ID based on timestamp
       timestamp = int(time.time())
       snapshot_id = f"snapshot_{timestamp}"
       snapshot_dir = self._get_snapshot_dir(snapshot_id)

       # Create snapshot directory and copy files
       os.makedirs(snapshot_dir, exist_ok=True)

       # [file copying logic]

       # If we need an auto-generated description
       generated_description = ""
       if auto_description and not description and self.api_key_available and self.metadata["snapshots"]:
           # Get the previous snapshot to compare with
           prev_snapshot = self.metadata["snapshots"][-1]
           prev_snapshot_id = prev_snapshot["id"]

           # Generate a diff between the two snapshots
           diff_summary = self.get_diff_summary(prev_snapshot_id, snapshot_id)

           # Generate an AI description based on the diff
           generated_description = self.generate_ai_description(diff_summary)

           # Use the generated description if available
           if generated_description:
               description = generated_description

       # Create snapshot metadata
       snapshot_metadata = {
           "id": snapshot_id,
           "timestamp": timestamp,
           "datetime": datetime.datetime.fromtimestamp(timestamp).isoformat(),
           "description": description,
           "operation_type": operation_type,
           "source_dir": os.path.abspath(source_dir),
           "content_hash": content_hash,
           "file_count": sum(1 for _ in self._list_files(snapshot_dir)),
           "indexed": False,  # Initially not indexed
           "auto_described": generated_description != ""  # Flag if we used AI description
       }

       # Add to metadata and save
       self.metadata["snapshots"].append(snapshot_metadata)
       self._save_metadata()

       # Index the snapshot for semantic search if requested
       if index_snapshot:
           self.index_snapshot(snapshot_id)

       return snapshot_id
   ```

2. **Diff Generation**

   ```python
   def get_diff_summary(self, snapshot_id1: str, snapshot_id2: str) -> Dict[str, Any]:
       """Get a summary of differences between two snapshots"""

       # Get snapshot directories
       dir1 = self._get_snapshot_dir(snapshot_id1)
       dir2 = self._get_snapshot_dir(snapshot_id2)

       # Get file paths relative to snapshot directories
       files1 = {os.path.relpath(f, dir1) for f in self._list_files(dir1)}
       files2 = {os.path.relpath(f, dir2) for f in self._list_files(dir2)}

       # Find added, removed, and common files
       added = files2 - files1
       removed = files1 - files2
       common = files1 & files2

       # Check for modified files
       modified = set()
       modified_content = []  # Store diff content for modified files

       for file in common:
           file1 = os.path.join(dir1, file)
           file2 = os.path.join(dir2, file)

           # Compare file sizes and modification times as a quick check
           # [comparison logic]

           # For same-size files, check content
           # [content comparison logic]

       # Create summary
       diff_summary = {
           "snapshot1": snapshot1,
           "snapshot2": snapshot2,
           "added_count": len(added),
           "removed_count": len(removed),
           "modified_count": len(modified),
           "unchanged_count": len(common) - len(modified),
           "added_files": sorted(list(added))[:100],  # Limit to 100 files
           "removed_files": sorted(list(removed))[:100],
           "modified_files": sorted(list(modified))[:100],
           "diff_content": modified_content  # Add content for AI description
       }

       return diff_summary
   ```

3. **AI Description Generation**

   ```python
   def generate_ai_description(self, diff_content: Dict[str, Any]) -> str:
       """Generate an AI description for a snapshot based on diff content"""

       # Prepare diff content as a string
       diff_text = ""

       # Add information about added/removed/modified files
       # [diff text preparation logic]

       # Count tokens and truncate if necessary
       tokens = count_tokens(diff_text)
       if tokens > 25000:
           # [truncation logic]

       # Create developer prompt for o3-mini
       developer_prompt = """
       You are a skilled developer analyzing changes made to a codebase.

       Your task is to write a concise 1-3 sentence description that explains WHAT changed
       and WHY it might have changed (interpret the developer's intent).
       """

       # Call o3-mini with retry logic
       description = call_llm(
           developer_prompt=developer_prompt,
           user_prompt=f"DIFF INFORMATION:\n{diff_text}",
           reasoning_effort="medium"
       )

       return description
   ```

4. **Snapshot Restoration**

   ```python
   def restore_snapshot(self, snapshot_id: str, target_dir: str, create_new_snapshot: bool = True) -> bool:
       """Restore a snapshot to the target directory"""

       # Create a snapshot of the current state before restoring if requested
       if create_new_snapshot and os.path.isdir(target_dir):
           # [snapshot creation logic]

       # Clear target directory
       # [directory clearing logic]

       # Copy snapshot to target directory
       # [file copying logic]

       # Create a snapshot of the restored state
       if create_new_snapshot:
           # [snapshot creation logic]

       return True
   ```

5. **Semantic Search Integration**

   ```python
   def search_snapshot(self, snapshot_id: str, query: str, top_k: int = 10) -> Dict[str, Any]:
       """Search a specific snapshot using semantic search"""

       # Get the snapshot metadata
       snapshot = self.get_snapshot(snapshot_id)
       if not snapshot:
           return {"error": f"Snapshot {snapshot_id} not found"}

       # Check if snapshot is indexed
       if not snapshot.get("indexed", False):
           # Try to index it now
           if not self.index_snapshot(snapshot_id):
               return {"error": f"Failed to index snapshot {snapshot_id}"}

       # Import semantic search
       from utils.index.semantic_search import get_search_instance

       # Get search instance for this snapshot
       searcher = get_search_instance(snapshot_id=snapshot_id)

       # Perform search
       results = searcher.search(query, top_k=top_k)

       # Format results
       formatted_results = searcher.format_results(results)

       return {
           "snapshot": snapshot,
           "query": query,
           "raw_results": results,
           "formatted_results": formatted_results
       }
   ```

**Key Features and Algorithms:**

- **Content Hashing**: Efficient change detection using file hashing
- **Directory Diffing**: File-by-file comparison for detailed change detection
- **AI-Powered Descriptions**: Uses LLM to describe changes in natural language
- **Snapshot Management**: Creation, deletion, restoration of snapshots
- **Semantic Indexing**: Each snapshot can be searched independently

### Testing System Architecture

The codebase uses a comprehensive testing framework with the following key components:

1. **Test Runner (tests/run_tests.py)**

   ```python
   def run_tests(pattern=None, skip_integration=True, skip_api=True, skip_persistent_indexer=True,
              run_quick_edit=False, mock_model=False, run_real_tests=False):
       """Run the tests with the given pattern."""

       # Set environment variables for tests
       if skip_integration:
           os.environ['SKIP_INTEGRATION_TESTS'] = '1'

       if skip_api:
           os.environ['SKIP_API_TESTS'] = '1'

       # Set mock model environment variable
       if mock_model:
           os.environ['MOCK_MODEL'] = '1'
           os.environ['MOCK_MODEL_CALLS'] = '1'

       # Set environment variable to mock semantic search
       if run_quick_edit and not run_real_tests:
           os.environ['MOCK_SEARCH'] = '1'

       # Discover and run tests
       if run_quick_edit:
           # Import test modules for quick edit feature
           from tests.test_quick_edit import TestQuickEdit
           from tests.integration_test_quick_edit import TestQuickEditIntegration, TestQuickEditRealFunctions

           # Create test suite specifically for quick edit tests
           test_suite = unittest.TestSuite()
           test_suite.addTest(unittest.makeSuite(TestQuickEdit))
           test_suite.addTest(unittest.makeSuite(TestQuickEditIntegration))

           # Add real function tests if specified
           if run_real_tests:
               test_suite.addTest(unittest.makeSuite(TestQuickEditRealFunctions))
       else:
           # Discover and run all tests based on pattern
           test_loader = unittest.TestLoader()
           if pattern:
               test_suite = test_loader.discover('tests', pattern=pattern)
           else:
               test_suite = test_loader.discover('tests')

       test_runner = unittest.TextTestRunner(verbosity=2)
       result = test_runner.run(test_suite)

       return 0 if result.wasSuccessful() else 1
   ```

2. **Test Categories and Environment Variables**

   - Unit tests test individual components
   - Integration tests test interactions between components
   - Functional tests test complete workflows
   - Environment variable controls:
     - `SKIP_INTEGRATION_TESTS`: Skip slower integration tests
     - `SKIP_API_TESTS`: Skip tests that make actual API calls
     - `MOCK_MODEL`: Mock LLM model calls to avoid API costs
     - `SKIP_REAL_TESTS`: Skip tests with real function calls

3. **Model Mocking System**

   - Simulates AI model responses for reliable testing
   - Template-based response generation
   - Deterministic behavior for test consistency

4. **Test Fixtures and Utilities**

   - Temporary file creation and management
   - Mock DAG and structure generation
   - LLM response simulation

5. **Test Running Variations**

   ```bash
   # Run all tests with mocked models
   python tests/run_tests.py --mock-model

   # Run only quick edit tests
   python tests/run_tests.py --quick-edit

   # Run tests with real API calls (not mocked)
   python tests/run_tests.py --api --real-tests
   ```

### Advanced Technical Features

1. **Dependency-Aware Processing**

   - DAG-based topological sorting ensures files are processed in dependency order
   - Cycle detection and resolution for complex dependency graphs
   - Concurrent processing of independent files for performance

2. **AI-Enhanced Operations**

   - LLM-powered code editing with contextual awareness
   - Search-augmented generation and editing
   - Self-improving error correction and linting

3. **Vector Search and Embeddings**

   - Code-optimized embedding models (e5-large-v2)
   - Efficient nearest neighbor search for code fragments
   - Context window optimization for code understanding

4. **Graceful Error Handling**

   - Fallback mechanisms for failed operations
   - Transaction-like boundaries for related operations
   - Automatic recovery from common failure cases

5. **Concurrency and Performance**

   - ThreadPoolExecutor for parallel processing
   - Batched operations for memory efficiency
   - Caching of expensive computations (embeddings)

6. **Extensible Plugin Architecture**
   - Tool-based design allows easy addition of new capabilities
   - Command routing system for flexible user interactions
   - Shared data structures ensure consistent state

</details>

# Development Changes

## CLI tool

As mentioned, this will be an electron application, but it starts as a CLI tool. Currently the CLI tool isn't working at all and is incredibly glitching, so even when the user manually calls tools, nothing works properly. In the CLI tool, the user should be able to manually call tools, or go into agent mode, where the agent calls the tools itself. With the agent, we should actually the agent into two processes: one agent to call the tools, and another to put in the parameters). You can use Langchain (as for .env key if you'd like), though since we want to use this dual-structure that's not native to Langchain, it might be easier to just implement a model with function calling (o3-mini or Claude 3.7 as the base agent model)/implement the agent from scratch.

Once this is really working well, we should be able to have multiple agents working on different codebases concurrently with the CLI tool. Agent should also be able to run multiple tools concurrently and even use the independent dependent structure, similar to the codebase generation, to figure out how to organize tool calls and which are separate/safe to be run independently.

The CLI tool should still be app-like, such that you import a codebase, it converts it to the DAG (make sure `cbimport` works perfectly; here multimodal is needed, despite what I say later), and then you can manually run the functions, or run agent with the prompts.

## Debugger Fix

The debug feature is designed to do codebase-wide changes that are large in scale and retain the full context of the entire codebase. However, right now the debugging feature seems to have issues selecting the correct code and issues implementing the changes correctly, especially when it's inserting or replacing code. It seems to struggle with the line numbers in particular. It has an independent-dependent structure that's design to allow it to make edits concurrent, and the interatively accessed the code at increased levels of granularity, which is what allows it to have full codebase context by accessing the DAG without ever having full code in its input window (which would override the context window). We need to keep the structure of allowing near-infinite context. You need to also add good chunking/handling for when the rawc is too big when accessed. We try to do chunking already, including making chunking responsive so classes, functions, special types, etc. never get split into chunks. This overall should just be fixed so that it always implementss edits properly, gets line numbers right, etc. and we can do debugging with this heuristic at scale with contents of any length.

## Quick Edit

Quick edit is a more Cursor-style and faster editing for precise, specific edits that uses semanttic search and embeddings to find the right area of code and fix it. It's implemented conceptually but really isn't working at all and still only overwrites code when it should be able to just insert code in the right places without always having to replace and even rewrite code in cases where nothing in several lines of the semantically retrieved chunk is relevant.

## Terminal

The terminal tool isn't really working. It's not really running the terminal output. It should also be able to test code snippets and accept concurrent inputs/set up multiple terminal instances to run commands. It should be able to do this without opening the terminal app on the device. Remember...all of these capabilities are being integrated into an [`Electron`](https://www.electronjs.org/), so we don't want to be visually opening other apps for these specific capabilities.

## Time Machine

The time machine/snapshot saves the DAGs/file_structure of previous content so that it can properly revert any AI/tool-made changes. It doesn't properly work, though it should. We should be able to redo/undo any changes made by the AI at any point with a tool/command, and it should be able to index, so that if you want to undo the past 3 edits, you can call the tool with the value 3. You should also be able to revert back to snapshots from sessions (e.g., what the code looked like BEFORE an agentic run, not just the last edit that was made, since agentic runs make many, many edits and users may want to completely revert).

## Integrations and Removals

No need to worry about browser use or mutlimodal understanding and you can delete the "watcher" model that generates the watcher logs, too. The idea would be that the watcher would look at the terminal outputs and then generate a clearner chain of thought, and that would be what the user would see, but we can attempt that some other time. Right now, it's not working as we'd like and frankly can just be deleted from your editing branch until everything else is done (specifically for @SamOpawale).

For the browser use/multimodal, the idea was that when the system was doing auto-testing, it would be able to also see multimodal outputs to verify, and call browser use to test and verify sites. The agent should be able to detect and remediate errors but also bugs in successfully compiled code, which is the point of this. We **shouldn't** remove any browser/multimodal stuff, just save it for later (@SamOpawale), as we'll get this working at the end after Type I & II automatic detection and correction is working for text-only.

We want to have a math tool that writes and solves proofs and then verifies them in Lean. Basically, one model writes the proof, and then verifies the step in Lean, and then it writes the next step verifies in Lean and so on and so forth. For Lean we should auto-detect and patch errors in the Lean code that produces syntax, not proof errors (i.e., the Lean code itself is written wrong), by having the model that writes the Lean be able to do search to make sure its written properly, and catch any errors and fix the code before the proof-writing model is made aware of the Lean formalization of its output.

We also want a "safety mode," where if turned on, vulnerabilities are assessed in code after every agentic run. You can use a framework like `Semgrep`, `CodeQL`, and/or `OWASP ZAP` and their API or, better yet, a local image of the tool(s) to do this (if they are open-source, which we should try to get), or you can use a different vulnerability assessment framework if you'd like. Since Semgrep points out the type of error and line, we can just pass this back to the debug or quick edit tool to FIX the issue. Issues can be fixed concurrently if they're not in the same file. We can do an indpeendent-dependent structure again, where a model call gets the full vulnerability assessment and then triages/produces a concurrency hierarchy for them, and then the fixes are implemented in that order with concurrency. And this should loop until the present version of the code is completely vulnerability-less, both at runtime and static. **I think a combination of `Semgrep` and `OWASP ZAP` would work well, especially since they're open-source**. In runtime cases, it points to vulnerable URLs, parameters, and request details that would need user patching and that the model could just comment with a note on the issue if there's no obvious code-level remidation. Both typically return resolution recommendations too, which the model doing the fixing during debug should obviously receive to inform changes that are made.

The interpreters should overall also be integrated so that when the user asks the agent a general question, it can answer questions about the codebase with the relevant tools (likely semantic search/quick edit + dag context), and it can also run codesnippets from any relevant language effectively.

As implied in the previous paragraph, the agent doesn't always have to 'do' things in the codebase. Constant DAG/filebase structure + tools that allow it to acceess varying degrees of information through the DAG (e.g., not just the semantic search tool, but also you should add more targeted search tools where you can search for explicit code, enums, classes, and also allow the model to do find and replace across different scopes programmatically but through natural language (e.g., @toolname x -> y in filename)). Finally, the semantic search isn't working properly. It should be Cursor like, using Regex patterns + meaning to actually discover relevant or affected code in an edit.

## Linting

Make sure the auto linter works for all languages. Lint should just be corrected automatically.

## Prompting

Make sure prompting models is effective and accurate in new calls that you make by monitoring the outputs of the models, which you can improve with Claude/Anthropic Console.

This work is incredibly critical to get done. Thanks.
