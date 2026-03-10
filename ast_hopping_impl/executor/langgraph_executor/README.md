# LangGraph Code Executor with DAG Intelligence & AST Precision

A sophisticated multi-stage planning and execution system for code modifications that combines:

- 🧠 **DAG-based codebase intelligence** using your existing `cbimport` analysis
- 🔍 **AST-precision code fragment analysis** using search and get handle tools  
- 🎯 **Claude Advanced reasoning** for intelligent planning
- 📋 **LangGraph workflow management** with proper state transitions
- ⚡ **Parallel processing** for maximum efficiency

## 🏗️ Architecture

```
📊 LangGraph Workflow
├── 🔍 Stage 1: Analyze Codebase (DAG + Code Fragments)
├── 🧠 Stage 2: Understand Request (Claude Advanced)
├── 📁 Stage 3: Identify Files (editcb intelligence)
├── 📋 Stage 4: Create Plan (Detailed implementation)
└── ✅ Stage 5: Validate Plan (Quality assurance)
```

## 🎯 Key Features

### 🧠 Intelligent Codebase Analysis
- **DAG Structure Analysis**: Uses your existing `cbimport` for high-level understanding
- **Code Fragment Analysis**: Searches actual code using AST tools for concrete examples
- **Parallel Processing**: Runs both analyses simultaneously for speed
- **Smart Query Generation**: Automatically generates relevant search queries from instructions

### 📋 Multi-Stage Planning
- **Request Understanding**: Claude Advanced breaks down complex requests
- **File Identification**: Uses `editcb`-style intelligence to select relevant files
- **Detailed Planning**: Creates step-by-step implementation plans
- **Plan Validation**: Ensures plans are complete and actionable

### 🔧 AST Tool Integration
- **search_handle_tool**: Find relevant code elements semantically
- **get_handle_tool**: Get detailed information about code elements
- **execute_patch_request_tool**: Apply precise modifications
- **analyze_change_success_tool**: Validate changes

## 🚀 Usage

### Basic Planning (Current Focus)

```python
import asyncio
from ast_hopping_impl.executor.langgraph_executor import create_implementation_plan

async def plan_code_changes():
    # With full codebase analysis
    result = await create_implementation_plan(
        user_instruction="Add error handling to all database operations",
        codebase_path="/path/to/project"
    )
    
    # Or with code fragments only
    result = await create_implementation_plan(
        user_instruction="Fix the calculate_sum function",
        codebase_path=None  # Will analyze code fragments only
    )
    
    print(f"Success: {result['success']}")
    print(f"Plan: {result['plan']['description']}")
    print(f"Steps: {len(result['plan']['steps'])}")

asyncio.run(plan_code_changes())
```

### Step-by-Step Planning

```python
from ast_hopping_impl.executor.langgraph_executor import CodePlannerGraph

async def detailed_planning():
    planner = CodePlannerGraph()
    
    state = await planner.plan(
        user_instruction="Add authentication middleware to API endpoints",
        codebase_path="/path/to/project"
    )
    
    # Access detailed state information
    print(f"Current stage: {state['current_stage']}")
    print(f"Messages: {state['messages']}")
    print(f"Plan validated: {state['plan_validated']}")
    print(f"Code fragments analyzed: {state['request_understanding'].get('code_fragments', {}).get('fragment_count', 0)}")

asyncio.run(detailed_planning())
```

## 📊 What Gets Analyzed

### 🔍 Code Fragment Analysis
The system intelligently searches for code fragments based on your instruction:

**Example instruction**: "Add error handling to database operations"

**Generated searches**:
- "Add error handling database operations" (original)
- "error handling", "exception", "database", "operations" (keywords)
- "error handling", "exception" (pattern-based)
- "database", "query" (domain-specific)

**Fragment categorization**:
- 🔧 Functions/Methods
- 🏗️ Classes  
- 📝 Variables/Attributes
- 📦 Imports
- 🔍 Other elements

### 📋 Planning Output

Each plan includes:
```json
{
  "plan_id": "unique_identifier",
  "description": "Brief plan description", 
  "estimated_complexity": "low|medium|high",
  "steps": [
    {
      "step_number": 1,
      "description": "What this step does",
      "action": "search_handles|get_handle|execute_patch|create_file|delete_file",
      "target": "file_path or search_query",
      "details": "Specific implementation details",
      "success_criteria": "How to verify success"
    }
  ],
  "risks": ["potential issues"],
  "prerequisites": ["requirements"],
  "validation_criteria": ["success measures"]
}
```

## 🔧 Advanced Features

### ⚡ Parallel Processing
- Codebase DAG analysis and code fragment analysis run simultaneously
- Multiple search queries executed in parallel
- Handle information retrieved concurrently
- Optimal performance for large codebases

### 🧠 Claude Advanced Integration
Uses `reasoning_effort="high"` for:
- Deep request understanding
- Comprehensive plan creation
- Advanced validation logic

### 🔄 Fallback Mechanisms
- LangGraph unavailable → Sequential execution
- DAG analysis fails → Code fragments only
- JSON parsing fails → Structured fallbacks
- Individual tool failures → Graceful degradation

## 📁 Module Structure

```
langgraph_executor/
├── __init__.py           # Module exports
├── states.py            # State definitions & enums
├── tools.py             # Enhanced tool registry with parallel processing
├── planner.py           # Main LangGraph planning workflow
├── example.py           # Usage examples
└── README.md            # This documentation
```

## 🛠️ Dependencies

### Required
- Your existing AST tools (`get_handle_tool`, `search_handle_tool`, etc.)
- Your codebase analysis (`cbimport`, `editcb` functions)
- `models.call_llm` for Claude Advanced reasoning

### Optional
- `langgraph` - For full workflow management (fallback available)

## 🎯 Current Status: Planning Phase

This implementation focuses on **intelligent plan creation**. The system:

✅ **Implemented**:
- Multi-stage planning workflow
- DAG + code fragment analysis
- Claude Advanced reasoning
- Parallel processing
- Plan validation

🔄 **Next Phase**: Execution
- Plan execution engine
- Real-time progress tracking
- Error recovery mechanisms
- Change validation pipeline

## 🚀 Getting Started

1. **Install dependencies**:
   ```bash
   pip install langgraph  # Optional but recommended
   ```

2. **Run examples**:
   ```bash
   python -m ast_hopping_impl.executor.langgraph_executor.example
   ```

3. **Integrate with your workflow**:
   ```python
   from ast_hopping_impl.executor.langgraph_executor import create_implementation_plan
   
   # Your code here
   ```

## 💡 Key Innovations

1. **Hybrid Intelligence**: Combines high-level DAG understanding with concrete code examples
2. **Parallel Analysis**: Multiple intelligence sources processed simultaneously  
3. **Adaptive Planning**: Plans adapt based on available context and analysis results
4. **Incremental Enhancement**: Works with or without full codebase access
5. **Claude Advanced Integration**: Leverages highest reasoning capabilities for complex planning

## 🔮 Future Enhancements

- **Execution Engine**: Implement the actual code modification pipeline
- **Real-time Monitoring**: Track progress and success metrics
- **Learning System**: Improve planning based on execution outcomes
- **Interactive Mode**: Allow user feedback during planning
- **Custom Validators**: Pluggable validation for different project types

---

**Built for incremental development and maximum intelligence** 🧠⚡ 