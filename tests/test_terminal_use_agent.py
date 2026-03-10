"""
Tests for the Terminal Use Agent module.
"""

import os
import sys
import pytest
from unittest.mock import Mock, patch, MagicMock
import json

# Add the project root to the Python path
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, project_root)

from utils.terminal_use.terminal_use_agent import TerminalUseAgent, execute_nl_command
from utils.terminal_runner import CommandResult, TerminalManager, get_terminal_manager

# Create a simple test class that isolates the testing
class TestTerminalUseAgent:
    """Test class for TerminalUseAgent."""
    
    def test_isolated_command_execution(self):
        """Test command execution in isolation with clear setup and teardown."""
        print("\n==== Starting isolated test ====")
        
        # Create mock result
        mock_result = CommandResult(
            command="test command",
            output="Command output",
            return_code=0,
            execution_time=0.1,
            terminal_id="default",
            multimodal_outputs=[]
        )
        
        # Create and configure a mock manager
        mock_manager = MagicMock(spec=TerminalManager)
        mock_manager.execute_command.return_value = mock_result
        
        # Import the module specifically to patch
        import utils.terminal_use.terminal_use_agent as agent_module
        
        # Patch the get_terminal_manager function BEFORE creating the agent
        print("Setting up patch for get_terminal_manager")
        original_get_manager = agent_module.get_terminal_manager
        get_terminal_manager_patcher = patch('utils.terminal_use.terminal_use_agent.get_terminal_manager',
                                          return_value=mock_manager)
        patched_get_manager = get_terminal_manager_patcher.start()
        
        try:
            # Verify our patch is working
            test_manager = agent_module.get_terminal_manager()
            print(f"Manager before agent creation: {test_manager}")
            print(f"Is mock? {isinstance(test_manager, MagicMock)}")
            
            # Create the agent
            print("Creating agent")
            agent = TerminalUseAgent()
            
            # Verify agent has our mocked manager
            print(f"Agent's manager: {agent.terminal_manager}")
            print(f"Is mock? {isinstance(agent.terminal_manager, MagicMock)}")
            print(f"Same as our mock? {agent.terminal_manager is mock_manager}")
            
            # Test the command
            print("Executing command")
            result = agent.handle_command("test command")
            
            # Check if mock was called
            print(f"Mock manager execute_command call count: {mock_manager.execute_command.call_count}")
            print(f"Mock manager execute_command call args: {mock_manager.execute_command.call_args}")
            
            # Assertions
            assert result["execution_successful"] is True
            assert "Command output" in result["output"]
            assert mock_manager.execute_command.call_count == 1
            
        finally:
            # Always clean up patch
            get_terminal_manager_patcher.stop()
            print(f"Original get_terminal_manager restored: {agent_module.get_terminal_manager is original_get_manager}")
            print("==== Ending isolated test ====")


# Standalone test to help us debug the issue
def test_standalone_mock():
    """A standalone test that helps debug the mocking issue."""
    print("\n---- Starting standalone test ----")
    
    # Create mock
    mock_result = CommandResult(
        command="test command",
        output="Mock output content",
        return_code=0,
        execution_time=0.1,
        terminal_id="default",
        multimodal_outputs=[]
    )
    
    mock_manager = MagicMock(spec=TerminalManager)
    mock_manager.execute_command.return_value = mock_result
    
    # Access where get_terminal_manager is imported in the TerminalUseAgent module
    import utils.terminal_use.terminal_use_agent as agent_module
    print(f"Original get_terminal_manager in module: {id(agent_module.get_terminal_manager)}")
    print(f"Original get_terminal_manager imported directly: {id(get_terminal_manager)}")
    
    # Apply patch to the specific module where it's imported
    with patch('utils.terminal_use.terminal_use_agent.get_terminal_manager', return_value=mock_manager):
        # Now verify if our patch worked
        print(f"Patched? {id(agent_module.get_terminal_manager)}")
        
        # Create agent - now it should get our mock
        agent = TerminalUseAgent()
        
        # Execute command
        result = agent.handle_command("test command")
        
        # Check mock was called
        print(f"Mock execute_command called? {mock_manager.execute_command.called}")
        print(f"Call count: {mock_manager.execute_command.call_count}")
        
        # Check result
        print(f"Result success: {result['execution_successful']}")
        print(f"Result contains mock output? {'Mock output content' in result.get('output', '')}")
        
        # Assert mock was called
        assert mock_manager.execute_command.call_count > 0
        assert result["execution_successful"] is True
    
    print("---- Ending standalone test ----")


# Fixtures
@pytest.fixture
def terminal_agent():
    """Create a TerminalUseAgent instance for testing."""
    # Patch the get_terminal_manager in the terminal_use_agent module
    with patch('utils.terminal_use.terminal_use_agent.get_terminal_manager') as mock_get_manager:
        # Create a mock terminal manager
        mock_manager = MagicMock(spec=TerminalManager)
        mock_get_manager.return_value = mock_manager
        
        # Configure the mock manager
        mock_result = CommandResult(
            command="test command",
            output="Command output",
            return_code=0,
            execution_time=0.1,
            terminal_id="default",
            multimodal_outputs=[]
        )
        mock_manager.execute_command.return_value = mock_result
        
        config = {
            "output_format": "detailed",
            "max_output_size": 1000,
            "error_types": ["type1", "type2"],
            "error_detail_level": "comprehensive",
            "llm_comparison_enabled": True,
            "semantic_matching_threshold": 0.85,
            "max_execution_time": 30,
        }
        agent = TerminalUseAgent(config)
        yield agent, mock_manager  # Return both agent and mock manager

# Updated Test Cases
def test_terminal_agent_initialization(terminal_agent):
    """Test TerminalUseAgent initialization with config."""
    agent, _ = terminal_agent
    assert agent.config["output_format"] == "detailed"
    assert agent.config["max_output_size"] == 1000
    assert isinstance(agent.command_translator, object)
    assert isinstance(agent.output_processor, object)
    assert isinstance(agent.error_classifier, object)
    assert isinstance(agent.llm_comparator, object)
    assert hasattr(agent, 'terminal_manager')

def test_handle_command_successful(terminal_agent):
    """Test successful command execution."""
    agent, mock_manager = terminal_agent
    
    # Execute command
    result = agent.handle_command("list files")
    
    # Assertions
    assert result["execution_successful"] is True
    assert "output" in result
    assert result["return_code"] == 0
    assert isinstance(result["execution_time"], float)
    
    # Verify terminal_manager was called properly
    mock_manager.execute_command.assert_called_once()

@patch('utils.terminal_use.terminal_use_agent.CommandTranslator')
def test_command_translation_error(mock_translator):
    """Test handling of command translation errors."""
    # Setup the translator mock to raise an exception
    mock_translator.return_value.translate.side_effect = Exception("Translation error")
    
    # Patch get_terminal_manager in the agent module
    with patch('utils.terminal_use.terminal_use_agent.get_terminal_manager'):
        # Create agent with mocked translator
        agent = TerminalUseAgent()
        agent.command_translator = mock_translator.return_value
        
        result = agent.handle_command("invalid command")
        
        assert result["execution_successful"] is False
        assert "Command translation error" in result["error"]
        assert result["translated_command"] == ""

def test_handle_command_execution_error():
    """Test handling of command execution errors."""
    # Create a mock manager that raises an exception
    mock_manager = MagicMock(spec=TerminalManager)
    mock_manager.execute_command.side_effect = Exception("Execution error")
    
    # Patch get_terminal_manager
    with patch('utils.terminal_use.terminal_use_agent.get_terminal_manager', return_value=mock_manager):
        agent = TerminalUseAgent()
        result = agent.handle_command("failing command")
        
        assert result["execution_successful"] is False
        assert "Command execution error" in result.get("error", "")

def test_execute_nl_command_verbose(capsys):
    """Test execute_nl_command with verbose output."""
    with patch('utils.terminal_use.terminal_use_agent.TerminalUseAgent') as mock_agent_class:
        mock_agent = Mock()
        mock_agent_class.return_value = mock_agent
        mock_agent.handle_command.return_value = {
            "execution_successful": True,
            "output": "test output",
            "translated_command": "ls",
            "execution_time": 0.1
        }
        
        result = execute_nl_command("list files", verbose=True)
        captured = capsys.readouterr()
        
        assert result["execution_successful"] is True
        assert "Processing query: list files" in captured.out
        assert "test output" in captured.out

@patch('utils.terminal_use.terminal_use_agent.client')
def test_error_explanation_generation(mock_client):
    """Test error explanation generation."""
    # Setup OpenAI mock
    mock_response = Mock()
    mock_response.choices = [
        Mock(message=Mock(content=json.dumps({
            "explanation": "Test explanation",
            "root_cause": "Test cause",
            "fix_steps": ["step1", "step2"],
            "alternatives": ["alt1"],
            "additional_context": "test context"
        })))
    ]
    mock_client.chat.completions.create.return_value = mock_response
    
    # Create mock terminal manager
    mock_manager = MagicMock(spec=TerminalManager)
    
    # Patch get_terminal_manager
    with patch('utils.terminal_use.terminal_use_agent.get_terminal_manager', return_value=mock_manager):
        agent = TerminalUseAgent()
        with patch.object(agent, '_generate_error_explanation', wraps=agent._generate_error_explanation) as wrapped_generate:
            result = agent._generate_error_explanation(
                "test command",
                "ls",
                {"error_type": "test_error", "processed_output": "error output"},
                {"error_summary": "test summary"}
            )
            
            assert "explanation" in result
            assert "root_cause" in result
            assert isinstance(result["fix_steps"], list)

def test_handle_command_with_error_output():
    """Test command execution with error output."""
    # Create mock terminal manager with error result
    mock_manager = MagicMock(spec=TerminalManager)
    error_result = CommandResult(
        command="failing command",
        output="Error occurred",
        return_code=1,
        execution_time=0.1,
        terminal_id="default",
        multimodal_outputs=[]
    )
    mock_manager.execute_command.return_value = error_result
    
    # Patch get_terminal_manager and _generate_error_explanation
    with patch('utils.terminal_use.terminal_use_agent.get_terminal_manager', return_value=mock_manager):
        agent = TerminalUseAgent()
        with patch.object(agent, '_generate_error_explanation') as mock_generate:
            mock_generate.return_value = {
                "explanation": "Test explanation",
                "root_cause": "Test cause",
                "fix_steps": ["step1", "step2"]
            }
            
            result = agent.handle_command("failing command")
            
            assert result["execution_successful"] is False
            assert result["return_code"] == 1
            assert "Error occurred" in result["output"]

def test_handle_command_with_multimodal_output():
    """Test command execution with multimodal output."""
    # Create mock terminal manager with multimodal result
    mock_manager = MagicMock(spec=TerminalManager)
    multimodal_result = CommandResult(
        command="image command",
        output="Command output with image",
        return_code=0,
        execution_time=0.1,
        terminal_id="default",
        multimodal_outputs=[
            {
                "file_path": "/path/to/image.jpg",
                "file_type": "image",
                "output": "Image description"
            }
        ]
    )
    mock_manager.execute_command.return_value = multimodal_result
    
    # Patch get_terminal_manager
    with patch('utils.terminal_use.terminal_use_agent.get_terminal_manager', return_value=mock_manager):
        agent = TerminalUseAgent()
        result = agent.handle_command("show image")
        
        assert result["execution_successful"] is True
        assert result["output"] == "Command output with image"
        assert len(result["multimodal_outputs"]) == 1
        assert result["multimodal_outputs"][0]["file_type"] == "image"

def test_execute_nl_command_system_error():
    """Test execute_nl_command handling of system errors."""
    with patch('utils.terminal_use.terminal_use_agent.TerminalUseAgent') as mock_agent_class:
        mock_agent = Mock()
        mock_agent_class.return_value = mock_agent
        mock_agent.handle_command.side_effect = Exception("System error")
        
        result = execute_nl_command("test command")
        
        assert result["execution_successful"] is False
        assert "System error" in result["error"]
        assert "error_explanation" in result

if __name__ == "__main__":
    pytest.main(["-v", __file__]) 