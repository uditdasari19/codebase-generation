import asyncio
import json
import logging
from typing import List, Dict, Any, Optional, Set, Tuple
from dataclasses import dataclass, field
from enum import Enum
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
import os

# Import the models for LLM calls
from models import call_mistral, call_37_sonnet

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TaskStatus(Enum):
    """Enumeration for task status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CONFLICT_DETECTED = "conflict_detected"


@dataclass
class BackgroundAgent:
    """Represents a background agent with its capabilities and current task."""
    agent_id: str
    name: str
    tags: List[str] = field(default_factory=list)
    current_task: Optional[str] = None
    task_status: TaskStatus = TaskStatus.PENDING
    task_start_time: Optional[float] = None
    task_description: Optional[str] = None
    capabilities: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert agent to dictionary for serialization."""
        return {
            "agent_id": self.agent_id,
            "name": self.name,
            "tags": self.tags,
            "current_task": self.current_task,
            "task_status": self.task_status.value,
            "task_start_time": self.task_start_time,
            "task_description": self.task_description,
            "capabilities": self.capabilities
        }


@dataclass
class TaskConflict:
    """Represents a detected task conflict."""
    new_task: str
    conflicting_agent: BackgroundAgent
    similarity_score: float
    conflict_reason: str
    suggested_resolution: str


class ModelManager:
    """Model manager pseudo-agent for task deduplication and conflict detection."""
    
    def __init__(self, 
                 small_model: str = "mistral-large-latest",
                 similarity_threshold: float = 0.7,
                 max_concurrent_checks: int = 5):
        """
        Initialize the model manager.
        
        Args:
            small_model: The small model to use for similarity checking (GPT-4.1 nano or Mistral Large)
            similarity_threshold: Threshold for considering tasks similar (0.0 to 1.0)
            max_concurrent_checks: Maximum number of concurrent similarity checks
        """
        self.small_model = small_model
        self.similarity_threshold = similarity_threshold
        self.max_concurrent_checks = max_concurrent_checks
        self.background_agents: Dict[str, BackgroundAgent] = {}
        self.task_history: List[Dict[str, Any]] = []
        self.executor = ThreadPoolExecutor(max_workers=max_concurrent_checks)
        
    def register_agent(self, agent: BackgroundAgent) -> None:
        """Register a background agent with the model manager."""
        self.background_agents[agent.agent_id] = agent
        logger.info(f"Registered agent: {agent.name} (ID: {agent.agent_id}) with tags: {agent.tags}")
    
    def unregister_agent(self, agent_id: str) -> None:
        """Unregister a background agent."""
        if agent_id in self.background_agents:
            agent_name = self.background_agents[agent_id].name
            del self.background_agents[agent_id]
            logger.info(f"Unregistered agent: {agent_name} (ID: {agent_id})")
    
    def get_active_agents(self) -> List[BackgroundAgent]:
        """Get all active background agents."""
        return [agent for agent in self.background_agents.values() 
                if agent.task_status in [TaskStatus.RUNNING, TaskStatus.PENDING]]
    
    def get_agent_tags(self) -> Dict[str, List[str]]:
        """Get all agent tags for quick lookup."""
        return {agent_id: agent.tags for agent_id, agent in self.background_agents.items()}
    
    async def check_task_similarity(self, new_task: str, agent_tags: List[str]) -> Tuple[bool, float, str]:
        """
        Check if a new task is similar to an agent's current task using the small model.
        
        Args:
            new_task: The new task description
            agent_tags: The tags of the agent to check against
            
        Returns:
            Tuple of (is_similar, similarity_score, reasoning)
        """
        system_prompt = """You are a task similarity checker. Your job is to determine if two tasks are essentially the same or very similar.

Given a new task and an agent's current task (described by tags), respond with ONLY a JSON object in this exact format:

{
  "is_similar": true/false,
  "similarity_score": 0.0-1.0,
  "reasoning": "Brief explanation of why they are or aren't similar"
}

Guidelines:
- Consider the core intent and goal of the tasks
- Look for overlapping functionality, files, or components
- Consider if they would modify the same parts of the codebase
- A similarity score of 0.7 or higher indicates significant overlap
- Be conservative - if in doubt, mark as similar

Respond with ONLY the JSON object, no additional text."""

        # Create a description of the agent's current task from tags
        agent_task_description = f"Agent is working on tasks related to: {', '.join(agent_tags)}"
        
        user_prompt = f"""New Task: {new_task}

Agent's Current Task: {agent_task_description}

Are these tasks similar enough to cause conflicts?"""

        try:
            if self.small_model.startswith("mistral"):
                response = call_mistral(
                    prompt=user_prompt,
                    system_prompt=system_prompt,
                    model=self.small_model
                )
            else:
                # Fallback to Claude for other models
                response = call_37_sonnet(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt
                )
            
            # Parse the JSON response
            try:
                result = json.loads(response.strip())
                return (
                    result.get("is_similar", False),
                    result.get("similarity_score", 0.0),
                    result.get("reasoning", "No reasoning provided")
                )
            except json.JSONDecodeError:
                logger.error(f"Failed to parse similarity check response: {response}")
                return False, 0.0, "Failed to parse response"
                
        except Exception as e:
            logger.error(f"Error in similarity check: {e}")
            return False, 0.0, f"Error: {str(e)}"
    
    async def check_all_agents_for_conflicts(self, new_task: str) -> List[TaskConflict]:
        """
        Check all active agents for potential task conflicts.
        
        Args:
            new_task: The new task description
            
        Returns:
            List of detected conflicts
        """
        active_agents = self.get_active_agents()
        if not active_agents:
            return []
        
        logger.info(f"Checking {len(active_agents)} active agents for conflicts with new task")
        
        # Create tasks for concurrent similarity checking
        tasks = []
        for agent in active_agents:
            if agent.task_description:  # Only check agents with active tasks
                task = self.check_task_similarity(new_task, agent.tags)
                tasks.append((agent, task))
        
        # Execute similarity checks concurrently
        conflicts = []
        if tasks:
            # Run all similarity checks concurrently
            results = await asyncio.gather(*[task for _, task in tasks], return_exceptions=True)
            
            for i, (agent, _) in enumerate(tasks):
                if isinstance(results[i], Exception):
                    logger.error(f"Error checking agent {agent.name}: {results[i]}")
                    continue
                
                is_similar, similarity_score, reasoning = results[i]
                
                if is_similar and similarity_score >= self.similarity_threshold:
                    conflict = TaskConflict(
                        new_task=new_task,
                        conflicting_agent=agent,
                        similarity_score=similarity_score,
                        conflict_reason=reasoning,
                        suggested_resolution=self._generate_resolution_suggestion(new_task, agent)
                    )
                    conflicts.append(conflict)
                    logger.warning(f"Conflict detected with agent {agent.name}: {reasoning}")
        
        return conflicts
    
    def _generate_resolution_suggestion(self, new_task: str, conflicting_agent: BackgroundAgent) -> str:
        """Generate a suggested resolution for a task conflict."""
        return f"Consider waiting for agent '{conflicting_agent.name}' to complete their current task, or provide a more specific description of how your task differs from their work on: {conflicting_agent.task_description}"
    
    async def assign_task_to_agent(self, agent_id: str, task_description: str) -> Dict[str, Any]:
        """
        Assign a task to a specific agent after conflict checking.
        
        Args:
            agent_id: The ID of the agent to assign the task to
            task_description: The task description
            
        Returns:
            Dictionary with assignment result
        """
        if agent_id not in self.background_agents:
            return {
                "success": False,
                "error": f"Agent {agent_id} not found"
            }
        
        agent = self.background_agents[agent_id]
        
        # Check for conflicts with other agents
        conflicts = await self.check_all_agents_for_conflicts(task_description)
        
        if conflicts:
            # Filter out conflicts with the target agent itself
            external_conflicts = [c for c in conflicts if c.conflicting_agent.agent_id != agent_id]
            
            if external_conflicts:
                return {
                    "success": False,
                    "conflicts": external_conflicts,
                    "message": f"Task conflicts detected with {len(external_conflicts)} other agents"
                }
        
        # Assign the task
        agent.current_task = str(uuid.uuid4())
        agent.task_status = TaskStatus.RUNNING
        agent.task_start_time = time.time()
        agent.task_description = task_description
        
        # Log the assignment
        self.task_history.append({
            "timestamp": time.time(),
            "agent_id": agent_id,
            "task_id": agent.current_task,
            "task_description": task_description,
            "status": "assigned"
        })
        
        logger.info(f"Assigned task to agent {agent.name}: {task_description}")
        
        return {
            "success": True,
            "task_id": agent.current_task,
            "message": f"Task assigned to {agent.name}"
        }
    
    async def complete_task(self, agent_id: str, task_id: str, result: Dict[str, Any]) -> Dict[str, Any]:
        """
        Mark a task as completed and update the agent status.
        
        Args:
            agent_id: The ID of the agent
            task_id: The task ID
            result: The result of the task execution
            
        Returns:
            Dictionary with completion result
        """
        if agent_id not in self.background_agents:
            return {
                "success": False,
                "error": f"Agent {agent_id} not found"
            }
        
        agent = self.background_agents[agent_id]
        
        if agent.current_task != task_id:
            return {
                "success": False,
                "error": f"Task {task_id} not found for agent {agent_id}"
            }
        
        # Update agent status
        agent.task_status = TaskStatus.COMPLETED
        agent.current_task = None
        agent.task_description = None
        agent.task_start_time = None
        
        # Update task history
        self.task_history.append({
            "timestamp": time.time(),
            "agent_id": agent_id,
            "task_id": task_id,
            "result": result,
            "status": "completed"
        })
        
        logger.info(f"Task completed for agent {agent.name}")
        
        return {
            "success": True,
            "message": f"Task completed for {agent.name}"
        }
    
    def get_system_status(self) -> Dict[str, Any]:
        """Get the current status of the model manager and all agents."""
        active_agents = self.get_active_agents()
        
        return {
            "total_agents": len(self.background_agents),
            "active_agents": len(active_agents),
            "agents": [agent.to_dict() for agent in self.background_agents.values()],
            "recent_tasks": self.task_history[-10:] if self.task_history else [],
            "similarity_threshold": self.similarity_threshold,
            "small_model": self.small_model
        }
    
    def save_state(self, filepath: str) -> None:
        """Save the current state to a file."""
        state = {
            "agents": [agent.to_dict() for agent in self.background_agents.values()],
            "task_history": self.task_history,
            "similarity_threshold": self.similarity_threshold,
            "small_model": self.small_model
        }
        
        with open(filepath, 'w') as f:
            json.dump(state, f, indent=2)
        
        logger.info(f"State saved to {filepath}")
    
    def load_state(self, filepath: str) -> None:
        """Load state from a file."""
        if not os.path.exists(filepath):
            logger.warning(f"State file {filepath} not found")
            return
        
        with open(filepath, 'r') as f:
            state = json.load(f)
        
        # Reconstruct agents
        self.background_agents.clear()
        for agent_data in state.get("agents", []):
            agent = BackgroundAgent(
                agent_id=agent_data["agent_id"],
                name=agent_data["name"],
                tags=agent_data["tags"],
                current_task=agent_data["current_task"],
                task_status=TaskStatus(agent_data["task_status"]),
                task_start_time=agent_data["task_start_time"],
                task_description=agent_data["task_description"],
                capabilities=agent_data["capabilities"]
            )
            self.background_agents[agent.agent_id] = agent
        
        self.task_history = state.get("task_history", [])
        self.similarity_threshold = state.get("similarity_threshold", 0.7)
        self.small_model = state.get("small_model", "mistral-large-latest")
        
        logger.info(f"State loaded from {filepath}")


class TestingAgent:
    """Testing agent for validating final merges and ensuring all changes are preserved."""
    
    def __init__(self, model_manager: ModelManager):
        """
        Initialize the testing agent.
        
        Args:
            model_manager: The model manager instance
        """
        self.model_manager = model_manager
        self.test_results: List[Dict[str, Any]] = []
    
    async def test_final_merge(self, 
                              original_codebase: str,
                              merged_codebase: str,
                              expected_changes: List[str],
                              worktree_id: str = "") -> Dict[str, Any]:
        """
        Test the final merge to ensure all changes are preserved and functional.
        
        Args:
            original_codebase: Path to the original codebase
            merged_codebase: Path to the merged codebase
            expected_changes: List of expected changes that should be present
            worktree_id: Worktree ID for the merge
            
        Returns:
            Dictionary with test results
        """
        logger.info(f"Starting final merge testing for worktree {worktree_id}")
        
        test_results = {
            "worktree_id": worktree_id,
            "timestamp": time.time(),
            "tests": [],
            "overall_success": True,
            "issues": []
        }
        
        # Test 1: Check if all expected changes are present
        changes_test = await self._test_expected_changes_present(
            original_codebase, merged_codebase, expected_changes
        )
        test_results["tests"].append(changes_test)
        
        if not changes_test["success"]:
            test_results["overall_success"] = False
            test_results["issues"].extend(changes_test["issues"])
        
        # Test 2: Check for syntax errors
        syntax_test = await self._test_syntax_validity(merged_codebase)
        test_results["tests"].append(syntax_test)
        
        if not syntax_test["success"]:
            test_results["overall_success"] = False
            test_results["issues"].extend(syntax_test["issues"])
        
        # Test 3: Check for functional integrity
        functional_test = await self._test_functional_integrity(merged_codebase)
        test_results["tests"].append(functional_test)
        
        if not functional_test["success"]:
            test_results["overall_success"] = False
            test_results["issues"].extend(functional_test["issues"])
        
        # Test 4: Check for conflicts between agent changes
        conflict_test = await self._test_agent_conflicts(worktree_id)
        test_results["tests"].append(conflict_test)
        
        if not conflict_test["success"]:
            test_results["overall_success"] = False
            test_results["issues"].extend(conflict_test["issues"])
        
        # Store test results
        self.test_results.append(test_results)
        
        logger.info(f"Final merge testing completed. Success: {test_results['overall_success']}")
        
        return test_results
    
    async def _test_expected_changes_present(self, 
                                           original_codebase: str,
                                           merged_codebase: str,
                                           expected_changes: List[str]) -> Dict[str, Any]:
        """Test that all expected changes are present in the merged codebase."""
        system_prompt = """You are a code change verification expert. Your task is to check if specific expected changes are present in a codebase.

Given a list of expected changes and access to the codebase, verify each change is present.

Respond with ONLY a JSON object in this format:
{
  "success": true/false,
  "verified_changes": ["list of changes that were found"],
  "missing_changes": ["list of changes that were not found"],
  "issues": ["list of any issues found"]
}"""

        user_prompt = f"""Expected Changes:
{chr(10).join(f"- {change}" for change in expected_changes)}

Please verify these changes are present in the codebase at: {merged_codebase}

Check the codebase thoroughly and report which changes are present and which are missing."""

        try:
            response = call_37_sonnet(system_prompt=system_prompt, user_prompt=user_prompt)
            result = json.loads(response.strip())
            
            return {
                "test_name": "expected_changes_present",
                "success": result.get("success", False),
                "verified_changes": result.get("verified_changes", []),
                "missing_changes": result.get("missing_changes", []),
                "issues": result.get("issues", [])
            }
        except Exception as e:
            return {
                "test_name": "expected_changes_present",
                "success": False,
                "issues": [f"Error during change verification: {str(e)}"]
            }
    
    async def _test_syntax_validity(self, codebase_path: str) -> Dict[str, Any]:
        """Test that the merged codebase has valid syntax."""
        system_prompt = """You are a syntax validation expert. Check if the codebase has valid syntax.

Respond with ONLY a JSON object in this format:
{
  "success": true/false,
  "syntax_errors": ["list of syntax errors found"],
  "issues": ["list of any other issues"]
}"""

        user_prompt = f"""Please check the syntax validity of the codebase at: {codebase_path}

Look for:
- Syntax errors in any programming language files
- Missing imports or dependencies
- Malformed code structures
- Any other syntax-related issues"""

        try:
            response = call_37_sonnet(system_prompt=system_prompt, user_prompt=user_prompt)
            result = json.loads(response.strip())
            
            return {
                "test_name": "syntax_validity",
                "success": result.get("success", False),
                "syntax_errors": result.get("syntax_errors", []),
                "issues": result.get("issues", [])
            }
        except Exception as e:
            return {
                "test_name": "syntax_validity",
                "success": False,
                "issues": [f"Error during syntax validation: {str(e)}"]
            }
    
    async def _test_functional_integrity(self, codebase_path: str) -> Dict[str, Any]:
        """Test that the merged codebase maintains functional integrity."""
        system_prompt = """You are a functional integrity expert. Check if the codebase maintains its functional integrity after merging.

Respond with ONLY a JSON object in this format:
{
  "success": true/false,
  "broken_functions": ["list of functions that appear broken"],
  "missing_dependencies": ["list of missing dependencies"],
  "issues": ["list of any other functional issues"]
}"""

        user_prompt = f"""Please check the functional integrity of the codebase at: {codebase_path}

Look for:
- Broken function calls or references
- Missing dependencies or imports
- Inconsistent interfaces
- Any other functional issues that would prevent the code from working"""

        try:
            response = call_37_sonnet(system_prompt=system_prompt, user_prompt=user_prompt)
            result = json.loads(response.strip())
            
            return {
                "test_name": "functional_integrity",
                "success": result.get("success", False),
                "broken_functions": result.get("broken_functions", []),
                "missing_dependencies": result.get("missing_dependencies", []),
                "issues": result.get("issues", [])
            }
        except Exception as e:
            return {
                "test_name": "functional_integrity",
                "success": False,
                "issues": [f"Error during functional integrity check: {str(e)}"]
            }
    
    async def _test_agent_conflicts(self, worktree_id: str) -> Dict[str, Any]:
        """Test for conflicts between different agent changes."""
        system_prompt = """You are a code conflict detection expert. Check for conflicts between different agent changes.

Respond with ONLY a JSON object in this format:
{
  "success": true/false,
  "conflicts": ["list of detected conflicts"],
  "overlapping_changes": ["list of overlapping changes"],
  "issues": ["list of any other issues"]
}"""

        user_prompt = f"""Please check for conflicts in the worktree: {worktree_id}

Look for:
- Conflicting changes to the same files
- Overlapping modifications
- Inconsistent changes between agents
- Any other conflicts that could cause issues"""

        try:
            response = call_37_sonnet(system_prompt=system_prompt, user_prompt=user_prompt)
            result = json.loads(response.strip())
            
            return {
                "test_name": "agent_conflicts",
                "success": result.get("success", False),
                "conflicts": result.get("conflicts", []),
                "overlapping_changes": result.get("overlapping_changes", []),
                "issues": result.get("issues", [])
            }
        except Exception as e:
            return {
                "test_name": "agent_conflicts",
                "success": False,
                "issues": [f"Error during conflict detection: {str(e)}"]
            }
    
    def get_test_summary(self) -> Dict[str, Any]:
        """Get a summary of all test results."""
        if not self.test_results:
            return {"message": "No tests have been run yet"}
        
        total_tests = len(self.test_results)
        successful_tests = sum(1 for result in self.test_results if result["overall_success"])
        
        return {
            "total_tests": total_tests,
            "successful_tests": successful_tests,
            "success_rate": successful_tests / total_tests if total_tests > 0 else 0,
            "recent_results": self.test_results[-5:] if len(self.test_results) > 5 else self.test_results
        }


# Example usage and demonstration
async def demonstrate_model_manager():
    """Demonstrate the model manager functionality."""
    
    # Create model manager
    model_manager = ModelManager(
        small_model="mistral-large-latest",
        similarity_threshold=0.7
    )
    
    # Register some background agents
    agents = [
        BackgroundAgent(
            agent_id="agent_1",
            name="Code Generator",
            tags=["code-generation", "python", "backend"],
            capabilities=["generate code", "create APIs", "database operations"]
        ),
        BackgroundAgent(
            agent_id="agent_2", 
            name="UI Designer",
            tags=["ui-design", "frontend", "react"],
            capabilities=["create UI components", "styling", "user experience"]
        ),
        BackgroundAgent(
            agent_id="agent_3",
            name="Testing Specialist", 
            tags=["testing", "quality-assurance", "automation"],
            capabilities=["write tests", "test automation", "quality checks"]
        )
    ]
    
    for agent in agents:
        model_manager.register_agent(agent)
    
    # Simulate task assignment with conflict detection
    new_task = "Create a new user authentication system with login and registration"
    
    print(f"Checking for conflicts with task: {new_task}")
    conflicts = await model_manager.check_all_agents_for_conflicts(new_task)
    
    if conflicts:
        print(f"Found {len(conflicts)} conflicts:")
        for conflict in conflicts:
            print(f"- Conflict with {conflict.conflicting_agent.name}: {conflict.conflict_reason}")
            print(f"  Suggested resolution: {conflict.suggested_resolution}")
    else:
        print("No conflicts detected. Task can proceed.")
    
    # Assign task to an agent
    result = await model_manager.assign_task_to_agent("agent_1", new_task)
    print(f"Task assignment result: {result}")
    
    # Get system status
    status = model_manager.get_system_status()
    print(f"System status: {json.dumps(status, indent=2)}")
    
    # Create testing agent
    testing_agent = TestingAgent(model_manager)
    
    # Simulate testing a merge
    test_result = await testing_agent.test_final_merge(
        original_codebase="/path/to/original",
        merged_codebase="/path/to/merged", 
        expected_changes=["Add user authentication", "Create login form", "Add registration API"],
        worktree_id="test_worktree_123"
    )
    
    print(f"Test result: {json.dumps(test_result, indent=2)}")


if __name__ == "__main__":
    # Run the demonstration
    asyncio.run(demonstrate_model_manager())
