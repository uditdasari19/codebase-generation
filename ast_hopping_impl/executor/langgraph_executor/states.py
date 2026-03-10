"""
State definitions for the LangGraph-based code executor.

This module defines the state structures used throughout the planning and execution phases.
"""

from typing import List, Dict, Any, Optional, TypedDict
from dataclasses import dataclass, field
from enum import Enum

class PlanStage(Enum):
    """Stages in the planning process"""
    ANALYZE_CODEBASE = "analyze_codebase"
    UNDERSTAND_REQUEST = "understand_request"
    IDENTIFY_FILES = "identify_files"
    CREATE_PLAN = "create_plan"
    VALIDATE_PLAN = "validate_plan"
    COMPLETE = "complete"

class ExecutionStage(Enum):
    """Stages in the execution process"""
    SEARCH_HANDLES = "search_handles"
    GET_HANDLE_INFO = "get_handle_info"
    EXECUTE_PATCHES = "execute_patches"
    VALIDATE_CHANGES = "validate_changes"
    COMPLETE = "complete"

@dataclass
class CodebaseAnalysis:
    """Results from DAG-based codebase analysis"""
    dag: Dict[str, Any] = field(default_factory=dict)
    structure: Dict[str, Any] = field(default_factory=dict)
    file_count: int = 0
    analysis_complete: bool = False
    error: Optional[str] = None

@dataclass
class FileSelection:
    """Results from intelligent file selection"""
    files_to_modify: List[str] = field(default_factory=list)
    dependencies: Dict[str, List[str]] = field(default_factory=dict)
    selection_reasoning: str = ""
    confidence: float = 0.0

@dataclass
class CodePlan:
    """Detailed plan for code modifications"""
    plan_id: str = ""
    description: str = ""
    steps: List[Dict[str, Any]] = field(default_factory=list)
    estimated_complexity: str = "medium"
    risks: List[str] = field(default_factory=list)
    prerequisites: List[str] = field(default_factory=list)
    validation_criteria: List[str] = field(default_factory=list)

class PlannerState(TypedDict):
    """State for the planning phase of code modifications"""
    
    # Input
    user_instruction: str
    codebase_path: Optional[str]
    
    # Current stage
    current_stage: PlanStage
    
    # Analysis results
    codebase_analysis: CodebaseAnalysis
    
    # Understanding
    request_understanding: Dict[str, Any]
    
    # File selection
    file_selection: FileSelection
    
    # Plan
    plan: CodePlan
    
    # Validation
    plan_validated: bool
    validation_feedback: str
    
    # Metadata
    messages: List[str]
    errors: List[str]
    completed: bool

@dataclass
class ValidationResult:
    """Result of validating a step execution"""
    step_number: int
    validated: bool
    actual_changes: List[str]
    expected_changes: List[str]
    validation_message: str
    needs_replan: bool = False

@dataclass
class StepResult:
    """Result of executing a single plan step"""
    step_number: int
    success: bool
    action_taken: str
    target_file: str
    changes_made: List[str]
    error_message: Optional[str] = None
    execution_time: float = 0.0

class ExecutionStage(Enum):
    """Stages of plan execution"""
    PREPARE = "prepare"
    EXECUTE_STEP = "execute_step"
    VALIDATE_STEP = "validate_step"
    REPLAN = "replan"
    COMPLETE = "complete"

@dataclass
class ExecutionState(TypedDict):
    """State for plan execution workflow"""
    # Plan to execute
    plan: CodePlan
    
    # Current execution state
    current_stage: ExecutionStage
    current_step: int
    total_steps: int
    
    # Execution results
    step_results: List[StepResult]
    validation_results: List[ValidationResult]
    
    # Context
    codebase_path: Optional[str]
    user_instruction: str
    
    # Status tracking
    execution_complete: bool
    execution_success: bool
    needs_replan: bool
    replan_count: int
    
    # Messages and errors
    messages: List[str]
    errors: List[str]
    
    # Tool access
    available_tools: List[str]

def create_initial_planner_state(
    user_instruction: str, 
    codebase_path: Optional[str] = None
) -> PlannerState:
    """Create initial state for the planner phase"""
    return PlannerState(
        user_instruction=user_instruction,
        codebase_path=codebase_path,
        current_stage=PlanStage.ANALYZE_CODEBASE,
        codebase_analysis=CodebaseAnalysis(),
        request_understanding={},
        file_selection=FileSelection(),
        plan=CodePlan(),
        plan_validated=False,
        validation_feedback="",
        messages=[],
        errors=[],
        completed=False
    )

def create_initial_execution_state(
    plan: CodePlan, 
    user_instruction: str, 
    codebase_path: Optional[str] = None
) -> ExecutionState:
    """Create initial execution state"""
    return ExecutionState(
        plan=plan,
        current_stage=ExecutionStage.PREPARE,
        current_step=0,
        total_steps=len(plan.steps),
        step_results=[],
        validation_results=[],
        codebase_path=codebase_path,
        user_instruction=user_instruction,
        execution_complete=False,
        execution_success=False,
        needs_replan=False,
        replan_count=0,
        messages=[],
        errors=[],
        available_tools=["search_handles", "get_handle", "execute_patch", "create_file", "delete_file"]
    ) 