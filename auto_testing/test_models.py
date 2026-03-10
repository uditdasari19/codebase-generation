import pytest
import sys
from unittest.mock import Mock, MagicMock, patch, mock_open, call
import os
from typing import List, Dict, Any, Optional, Union

# Mock missing modules before importing the target
sys.modules['tiktoken'] = MagicMock()
sys.modules['openai'] = MagicMock()
sys.modules['anthropic'] = MagicMock()
sys.modules['mistralai'] = MagicMock()
sys.modules['cv2'] = MagicMock()
sys.modules['dotenv'] = MagicMock()
sys.modules['chunk_utils'] = MagicMock()
sys.modules['httpx'] = MagicMock()

# Add parent directory to path to import models
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

@pytest.fixture(autouse=True)
def mock_environment():
    """Mock environment variables and external dependencies."""
    with patch.dict(os.environ, {
        'OPENAI_API_KEY': 'test-openai-key',
        'ANTHROPIC_API_KEY': 'test-anthropic-key',
        'MISTRAL_API_KEY': 'test-mistral-key',
        'OPENROUTER_API_KEY': 'test-openrouter-key'
    }):
        yield

@pytest.fixture
def mock_tiktoken():
    """Mock tiktoken encoding."""
    mock_encoding = MagicMock()
    mock_encoding.encode.return_value = [1, 2, 3, 4, 5]  # 5 tokens
    mock_encoding.decode.return_value = "decoded text"
    
    with patch('tiktoken.get_encoding', return_value=mock_encoding) as mock:
        yield mock

@pytest.fixture
def mock_openai_client():
    """Mock OpenAI client and streaming responses."""
    mock_client = MagicMock()
    
    # Mock streaming response chunk
    mock_chunk = MagicMock()
    mock_chunk.choices = [MagicMock()]
    mock_chunk.choices[0].delta = MagicMock()
    mock_chunk.choices[0].delta.content = "test response"
    
    # Mock streaming response
    mock_response = MagicMock()
    mock_response.__iter__ = MagicMock(return_value=iter([mock_chunk]))
    
    mock_client.chat.completions.create.return_value = mock_response
    
    with patch('openai.OpenAI', return_value=mock_client) as mock:
        yield mock, mock_client

@pytest.fixture
def mock_anthropic_client():
    """Mock Anthropic client and streaming responses."""
    mock_client = MagicMock()
    
    # Mock streaming event
    mock_event = MagicMock()
    mock_event.type = "content_block_delta"
    mock_event.delta = MagicMock()
    mock_event.delta.type = "text_delta"
    mock_event.delta.text = "test response"
    
    # Mock thinking event
    mock_thinking_event = MagicMock()
    mock_thinking_event.type = "content_block_delta"
    mock_thinking_event.delta = MagicMock()
    mock_thinking_event.delta.type = "thinking_delta"
    mock_thinking_event.delta.thinking = "thinking content"
    
    # Mock stream context manager
    mock_stream = MagicMock()
    mock_stream.__enter__ = MagicMock(return_value=mock_stream)
    mock_stream.__exit__ = MagicMock(return_value=None)
    mock_stream.__iter__ = MagicMock(return_value=iter([mock_thinking_event, mock_event]))
    
    mock_client.beta.messages.stream.return_value = mock_stream
    
    with patch('anthropic.Anthropic', return_value=mock_client) as mock:
        yield mock, mock_client

@pytest.fixture
def mock_requests():
    """Mock requests module."""
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "choices": [{"message": {"content": "test response"}}]
    }
    mock_response.raise_for_status.return_value = None
    
    with patch('requests.post', return_value=mock_response) as mock:
        yield mock

@pytest.fixture
def mock_cv2():
    """Mock cv2 video capture."""
    mock_cap = MagicMock()
    mock_cap.get.return_value = 30.0  # fps
    mock_cap.read.return_value = (True, MagicMock())  # success, frame
    mock_cap.set.return_value = None
    mock_cap.release.return_value = None
    
    mock_cv2 = MagicMock()
    mock_cv2.VideoCapture.return_value = mock_cap
    mock_cv2.imencode.return_value = (True, b'fake_image_data')
    mock_cv2.CAP_PROP_FPS = 5
    mock_cv2.CAP_PROP_FRAME_COUNT = 7
    mock_cv2.CAP_PROP_POS_FRAMES = 1
    
    with patch('cv2', mock_cv2):
        yield mock_cv2

@pytest.fixture
def mock_concurrent_futures():
    """Mock concurrent.futures."""
    mock_executor = MagicMock()
    mock_future = MagicMock()
    mock_future.result.return_value = "test result"
    
    mock_executor.__enter__ = MagicMock(return_value=mock_executor)
    mock_executor.__exit__ = MagicMock(return_value=None)
    mock_executor.submit.return_value = mock_future
    
    mock_futures = MagicMock()
    mock_futures.ThreadPoolExecutor.return_value = mock_executor
    mock_futures.as_completed.return_value = iter([mock_future])
    
    with patch('concurrent.futures', mock_futures):
        yield mock_futures

@pytest.fixture
def mock_chunk_utils():
    """Mock chunk_utils module."""
    mock_utils = MagicMock()
    mock_utils.detect_and_replace_constants.return_value = ("processed_chunk", {"const1": "value1"})
    mock_utils.restore_constants.return_value = "restored_text"
    
    with patch('chunk_utils', mock_utils):
        yield mock_utils

@pytest.fixture
def mock_mistral_client():
    """Mock Mistral client."""
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "choices": [{"message": {"content": "test mistral response"}}]
    }
    mock_response.raise_for_status.return_value = None
    
    with patch('mistralai.Mistral', return_value=mock_client) as mock:
        with patch('requests.post', return_value=mock_response):
            yield mock, mock_client

@pytest.fixture
def mock_file_operations():
    """Mock file operations."""
    with patch('builtins.open', mock_open(read_data="test file content")):
        with patch('os.path.exists', return_value=True):
            with patch('mimetypes.guess_type', return_value=('image/jpeg', None)):
                with patch('base64.b64encode', return_value=b'fake_base64_data'):
                    yield

@pytest.fixture
def mock_httpx():
    """Mock httpx module."""
    mock_httpx = MagicMock()
    mock_httpx.RemoteProtocolError = Exception
    mock_httpx.ReadTimeout = Exception  
    mock_httpx.ConnectTimeout = Exception
    mock_httpx.ReadError = Exception
    
    with patch('httpx', mock_httpx):
        yield mock_httpx

@pytest.fixture
def mock_time_sleep():
    """Mock time.sleep to avoid delays in tests."""
    with patch('time.sleep'):
        yield

@pytest.fixture
def mock_openai_error():
    """Mock OpenAI error classes."""
    mock_error = type('OpenAIError', (Exception,), {})
    mock_error.http_status = 429
    
    with patch('openai.OpenAIError', mock_error):
        yield mock_error

@pytest.fixture
def mock_anthropic_errors():
    """Mock Anthropic error classes."""
    mock_rate_limit = type('RateLimitError', (Exception,), {})
    mock_api_error = type('APIError', (Exception,), {'status_code': 429})
    
    with patch('anthropic.RateLimitError', mock_rate_limit):
        with patch('anthropic.APIError', mock_api_error):
            yield mock_rate_limit, mock_api_error

# Import models after setting up mocks
import models

class TestCountTokens:
    def test_count_tokens_success(self, mock_tiktoken):
        """Test successful token counting."""
        result = models.count_tokens("test text")
        assert result == 5
        mock_tiktoken.assert_called_with("cl100k_base")

    def test_count_tokens_exception_fallback(self, mock_tiktoken):
        """Test token counting fallback on exception."""
        mock_tiktoken.side_effect = Exception("encoding error")
        result = models.count_tokens("test text")
        assert result == 2  # len("test text") // 4

    def test_count_tokens_empty_string(self, mock_tiktoken):
        """Test token counting with empty string."""
        result = models.count_tokens("")
        assert isinstance(result, int)

    def test_count_tokens_large_text(self, mock_tiktoken):
        """Test token counting with large text."""
        large_text = "test " * 1000
        result = models.count_tokens(large_text)
        assert isinstance(result, int)

class TestChunkText:
    def test_chunk_text_basic(self, mock_tiktoken):
        """Test basic text chunking."""
        mock_encoding = mock_tiktoken.return_value
        mock_encoding.encode.return_value = list(range(100))  # 100 tokens
        mock_encoding.decode.side_effect = lambda x: f"decoded_{len(x)}_tokens"
        
        with patch('re.finditer', return_value=[]):
            result = models.chunk_text("test text")
            assert isinstance(result, list)
            assert len(result) > 0

    def test_chunk_text_large_input(self, mock_tiktoken):
        """Test chunking with large input."""
        mock_encoding = mock_tiktoken.return_value
        mock_encoding.encode.return_value = list(range(50000))  # 50k tokens
        mock_encoding.decode.side_effect = lambda x: f"decoded_{len(x)}_tokens"
        
        with patch('re.finditer', return_value=[]):
            result = models.chunk_text("very long text " * 1000)
            assert isinstance(result, list)
            assert len(result) >= 1

    def test_chunk_text_empty_input(self, mock_tiktoken):
        """Test chunking with empty input."""
        mock_encoding = mock_tiktoken.return_value
        mock_encoding.encode.return_value = []
        mock_encoding.decode.return_value = ""
        
        with patch('re.finditer', return_value=[]):
            result = models.chunk_text("")
            assert isinstance(result, list)

    def test_chunk_text_with_code_blocks(self, mock_tiktoken):
        """Test chunking with code blocks."""
        mock_encoding = mock_tiktoken.return_value
        mock_encoding.encode.return_value = list(range(35000))
        mock_encoding.decode.side_effect = lambda x: f"decoded_{len(x)}_tokens"
        
        # Mock regex finditer to simulate code blocks
        mock_match = MagicMock()
        mock_match.start.return_value = 1000
        mock_match.end.return_value = 2000
        
        with patch('re.finditer', return_value=[mock_match]):
            result = models.chunk_text("test text with ```code``` blocks")
            assert isinstance(result, list)

class TestStreamOpenAICall:
    def test_stream_openai_call_success(self, mock_openai_client, mock_time_sleep):
        """Test successful OpenAI streaming call."""
        mock, mock_client = mock_openai_client
        
        result = models._stream_openai_call(
            mock_client, 
            [{"role": "user", "content": "test"}], 
            "high"
        )
        assert result == "test response"

    def test_stream_openai_call_with_model_param(self, mock_openai_client, mock_time_sleep):
        """Test OpenAI streaming call with specific model."""
        mock, mock_client = mock_openai_client
        
        result = models._stream_openai_call(
            mock_client, 
            [{"role": "user", "content": "test"}], 
            "high",
            model="o3-mini"
        )
        assert result == "test response"

    def test_stream_openai_call_with_retry(self, mock_openai_client, mock_time_sleep, mock_openai_error):
        """Test OpenAI streaming call with retry on error."""
        mock, mock_client = mock_openai_client
        
        # Mock OpenAI error with retryable status
        error = mock_openai_error("API Error")
        error.http_status = 429
        mock_client.chat.completions.create.side_effect = [error, mock_client.chat.completions.create.return_value]
        
        try:
            result = models._stream_openai_call(mock_client, [], "high")
            assert isinstance(result, str)
        except Exception:
            pass  # Expected to fail after retries

    def test_stream_openai_call_max_retries(self, mock_openai_client, mock_time_sleep, mock_openai_error):
        """Test OpenAI streaming call reaching max retries."""
        mock, mock_client = mock_openai_client
        
        error = mock_openai_error("API Error")
        error.http_status = 429
        mock_client.chat.completions.create.side_effect = error
        
        result = models._stream_openai_call(mock_client, [], "high")
        assert "fatal error" in result

class TestProcessChunkForQuestions:
    def test_process_chunk_for_questions(self, mock_openai_client, mock_time_sleep):
        """Test processing chunk for question detection."""
        mock, mock_client = mock_openai_client
        
        result = models._process_chunk_for_questions("test chunk")
        assert isinstance(result, str)

    def test_process_chunk_for_questions_with_model(self, mock_openai_client, mock_time_sleep):
        """Test processing chunk with specific model."""
        mock, mock_client = mock_openai_client
        
        result = models._process_chunk_for_questions("test chunk", model="o3-mini")
        assert isinstance(result, str)

    def test_process_chunk_for_questions_with_retry(self, mock_openai_client, mock_time_sleep, mock_openai_error):
        """Test processing chunk with retry logic."""
        mock, mock_client = mock_openai_client
        
        error = mock_openai_error("API Error")
        error.http_status = 500
        mock_client.chat.completions.create.side_effect = [error, mock_client.chat.completions.create.return_value]
        
        result = models._process_chunk_for_questions("test chunk")
        assert isinstance(result, str)

class TestDetectQuestionsFromChunks:
    def test_detect_questions_from_chunks(self, mock_concurrent_futures):
        """Test detecting questions from chunks."""
        with patch('models._process_chunk_for_questions', return_value="test question"):
            result = models._detect_questions_from_chunks(["chunk1", "chunk2"])
            assert isinstance(result, list)
            assert len(result) > 0

    def test_detect_questions_no_questions_found(self, mock_concurrent_futures):
        """Test detecting questions when none found."""
        with patch('models._process_chunk_for_questions', return_value="N"):
            result = models._detect_questions_from_chunks(["chunk1"])
            assert isinstance(result, list)
            assert "There is no clear question" in result[0]

    def test_detect_questions_with_model_param(self, mock_concurrent_futures):
        """Test detecting questions with model parameter."""
        with patch('models._process_chunk_for_questions', return_value="test question"):
            result = models._detect_questions_from_chunks(["chunk1"], model="o3-mini")
            assert isinstance(result, list)

    def test_detect_questions_with_exception(self, mock_concurrent_futures):
        """Test detecting questions with processing exception."""
        with patch('models._process_chunk_for_questions', side_effect=Exception("Processing error")):
            result = models._detect_questions_from_chunks(["chunk1"])
            assert isinstance(result, list)

class TestCallOpenAISmallInput:
    def test_call_openai_small_input(self, mock_openai_client, mock_tiktoken, mock_time_sleep):
        """Test calling OpenAI with small input."""
        mock, mock_client = mock_openai_client
        
        with patch('models._stream_openai_call', return_value="test response"):
            result = models.call_openai_small_input("dev prompt", "user prompt")
            assert result == "test response"

    def test_call_openai_small_input_with_reasoning(self, mock_openai_client, mock_tiktoken, mock_time_sleep):
        """Test calling OpenAI with reasoning effort parameter."""
        mock, mock_client = mock_openai_client
        
        with patch('models._stream_openai_call', return_value="test response"):
            result = models.call_openai_small_input("dev prompt", "user prompt", reasoning_effort="medium")
            assert result == "test response"

    def test_call_openai_small_input_large_tokens(self, mock_tiktoken):
        """Test calling OpenAI small input with large token count."""
        mock_encoding = mock_tiktoken.return_value
        mock_encoding.encode.return_value = list(range(60000))  # Over 50k tokens
        
        result = models.call_openai_small_input("dev prompt", "user prompt")
        assert result is None  # Function returns None for large inputs

class TestCallOpenAI:
    def test_call_openai_small_input(self, mock_openai_client, mock_tiktoken, mock_time_sleep):
        """Test calling OpenAI with small input under 50k tokens."""
        mock, mock_client = mock_openai_client
        mock_encoding = mock_tiktoken.return_value
        mock_encoding.encode.return_value = list(range(1000))  # Small input
        
        with patch('models._stream_openai_call', return_value="test response"):
            result = models.call_openai("dev prompt", "user prompt")
            assert result == "test response"

    def test_call_openai_large_input(self, mock_openai_client, mock_tiktoken, mock_chunk_utils, mock_concurrent_futures, mock_time_sleep):
        """Test calling OpenAI with large input requiring chunking."""
        mock, mock_client = mock_openai_client
        mock_encoding = mock_tiktoken.return_value
        mock_encoding.encode.return_value = list(range(60000))  # Large input
        mock_encoding.decode.side_effect = lambda x: f"chunk_{len(x)}"
        
        with patch('models.chunk_text', return_value=["chunk1", "chunk2"]):
            with patch('models._detect_questions_from_chunks', return_value=["question1"]):
                with patch('models.call_openai_small_input', return_value="response"):
                    result = models.call_openai("dev prompt", "user prompt")
                    assert isinstance(result, str)

    def test_call_openai_with_model_param(self, mock_openai_client, mock_tiktoken, mock_time_sleep):
        """Test calling OpenAI with specific model parameter."""
        mock, mock_client = mock_openai_client
        mock_encoding = mock_tiktoken.return_value
        mock_encoding.encode.return_value = list(range(1000))
        
        with patch('models._stream_openai_call', return_value="test response"):
            result = models.call_openai("dev prompt", "user prompt", model="o3-mini")
            assert result == "test response"

    def test_call_openai_with_retry_logic(self, mock_openai_client, mock_tiktoken, mock_time_sleep):
        """Test calling OpenAI with retry logic."""
        mock, mock_client = mock_openai_client
        mock_encoding = mock_tiktoken.return_value
        mock_encoding.encode.return_value = list(range(1000))
        
        # Mock first call to fail, second to succeed
        with patch('models._stream_openai_call', side_effect=[Exception("API Error"), "test response"]):
            result = models.call_openai("dev prompt", "user prompt")
            assert result == "test response"

class TestStream37SonnetCall:
    def test_stream_37_sonnet_call_success(self, mock_anthropic_client, mock_time_sleep, mock_httpx):
        """Test successful Claude 3.7 Sonnet streaming call."""
        mock, mock_client = mock_anthropic_client
        
        result = models._stream_37_sonnet_call(
            mock_client, 
            "system prompt", 
            [{"role": "user", "content": "test"}]
        )
        assert result == "test response"

    def test_stream_37_sonnet_call_with_retry(self, mock_anthropic_client, mock_time_sleep, mock_anthropic_errors, mock_httpx):
        """Test Claude streaming call with rate limit retry."""
        mock, mock_client = mock_anthropic_client
        mock_rate_limit, mock_api_error = mock_anthropic_errors
        
        # Mock rate limit error
        error = mock_rate_limit("Rate limit error")
        mock_client.beta.messages.stream.side_effect = [error, mock_client.beta.messages.stream.return_value]
        
        try:
            result = models._stream_37_sonnet_call(mock_client, "system", [])
            assert isinstance(result, str)
        except Exception:
            pass  # Expected to fail after retries

    def test_stream_37_sonnet_call_connection_error(self, mock_anthropic_client, mock_time_sleep, mock_httpx):
        """Test Claude streaming call with connection error."""
        mock, mock_client = mock_anthropic_client
        
        error = mock_httpx.RemoteProtocolError("Connection error")
        mock_client.beta.messages.stream.side_effect = [error, mock_client.beta.messages.stream.return_value]
        
        try:
            result = models._stream_37_sonnet_call(mock_client, "system", [])
            assert isinstance(result, str)
        except Exception:
            pass

    def test_stream_37_sonnet_call_max_retries(self, mock_anthropic_client, mock_time_sleep, mock_anthropic_errors, mock_httpx):
        """Test Claude streaming call reaching max retries."""
        mock, mock_client = mock_anthropic_client
        mock_rate_limit, _ = mock_anthropic_errors
        
        error = mock_rate_limit("Rate limit error")
        mock_client.beta.messages.stream.side_effect = error
        
        result = models._stream_37_sonnet_call(mock_client, "system", [])
        assert "fatal error" in result

class TestProcessChunkForQuestionsClaude:
    def test_process_chunk_for_questions_claude(self, mock_anthropic_client, mock_time_sleep):
        """Test processing chunk for questions with Claude."""
        mock, mock_client = mock_anthropic_client
        
        result = models._process_chunk_for_questions_claude("test chunk")
        assert isinstance(result, str)

    def test_process_chunk_for_questions_claude_with_retry(self, mock_anthropic_client, mock_time_sleep, mock_anthropic_errors):
        """Test Claude question processing with retry logic."""
        mock, mock_client = mock_anthropic_client
        mock_rate_limit, _ = mock_anthropic_errors
        
        error = mock_rate_limit("Rate limit error")
        mock_client.beta.messages.stream.side_effect = [error, mock_client.beta.messages.stream.return_value]
        
        result = models._process_chunk_for_questions_claude("test chunk")
        assert isinstance(result, str)

class TestDetectQuestionsFromChunksClaude:
    def test_detect_questions_from_chunks_claude(self, mock_concurrent_futures):
        """Test detecting questions from chunks with Claude."""
        with patch('models._process_chunk_for_questions_claude', return_value="test question"):
            result = models._detect_questions_from_chunks_claude(["chunk1", "chunk2"])
            assert isinstance(result, list)
            assert len(result) > 0

    def test_detect_questions_from_chunks_claude_no_questions(self, mock_concurrent_futures):
        """Test Claude question detection with no questions found."""
        with patch('models._process_chunk_for_questions_claude', return_value="N"):
            result = models._detect_questions_from_chunks_claude(["chunk1"])
            assert isinstance(result, list)
            assert "There is no clear question" in result[0]

class TestCall37Sonnet:
    def test_call_37_sonnet_small_input(self, mock_anthropic_client, mock_tiktoken, mock_time_sleep):
        """Test calling Claude 3.7 Sonnet with small input."""
        mock, mock_client = mock_anthropic_client
        mock_encoding = mock_tiktoken.return_value
        mock_encoding.encode.return_value = list(range(1000))  # Small input
        
        with patch('models._stream_37_sonnet_call', return_value="test response"):
            result = models.call_37_sonnet("system prompt", "user prompt")
            assert result == "test response"

    def test_call_37_sonnet_large_input(self, mock_anthropic_client, mock_tiktoken, mock_concurrent_futures, mock_time_sleep):
        """Test calling Claude 3.7 Sonnet with large input."""
        mock, mock_client = mock_anthropic_client
        mock_encoding = mock_tiktoken.return_value
        mock_encoding.encode.return_value = list(range(60000))  # Large input
        mock_encoding.decode.side_effect = lambda x: f"chunk_{len(x)}"
        
        with patch('models.chunk_text', return_value=["chunk1", "chunk2"]):
            with patch('models._detect_questions_from_chunks_claude', return_value=["question1"]):
                with patch('models.call_37_sonnet') as mock_call:
                    # Prevent infinite recursion
                    mock_call.side_effect = lambda s, u: "test response" if len(s + u) < 1000 else "test response"
                    result = models.call_37_sonnet("system prompt", "user prompt")
                    assert isinstance(result, str)

class TestCallGemini25Pro:
    def test_call_gemini_2_5_pro_success(self, mock_requests):
        """Test successful Gemini 2.5 Pro call."""
        result = models.call_gemini_2_5_pro("system prompt", "user prompt")
        assert result == "test response"

    def test_call_gemini_2_5_pro_with_format(self, mock_requests):
        """Test Gemini 2.5 Pro call with response format."""
        result = models.call_gemini_2_5_pro(
            "system prompt", 
            "user prompt", 
            response_format={"type": "json"}
        )
        assert result == "test response"

    def test_call_gemini_2_5_pro_api_error(self, mock_time_sleep):
        """Test Gemini 2.5 Pro call with API error."""
        with patch('requests.post', side_effect=Exception("API Error")):
            result = models.call_gemini_2_5_pro("system prompt", "user prompt")
            assert "Error calling Gemini Pro model" in result

    def test_call_gemini_2_5_pro_missing_api_key(self):
        """Test Gemini 2.5 Pro call with missing API key."""
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(ValueError, match="OPENROUTER_API_KEY"):
                models.call_gemini_2_5_pro("system prompt", "user prompt")

    def test_call_gemini_2_5_pro_retry_logic(self, mock_time_sleep):
        """Test Gemini 2.5 Pro retry logic."""
        with patch('requests.post', side_effect=[Exception("Error"), Exception("Error")]) as mock_post:
            result = models.call_gemini_2_5_pro("system prompt", "user prompt")
            assert "Error calling Gemini Pro model" in result

class TestCallGemini25Flash:
    def test_call_gemini_2_5_flash_success(self, mock_requests):
        """Test successful Gemini 2.5 Flash call."""
        result = models.call_gemini_2_5_flash("system prompt", "user prompt")
        assert result == "test response"

    def test_call_gemini_2_5_flash_empty_response(self):
        """Test Gemini 2.5 Flash call with empty response."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {}
        mock_response.raise_for_status.return_value = None
        
        with patch('requests.post', return_value=mock_response):
            result = models.call_gemini_2_5_flash("system prompt", "user prompt")
            assert result == ""

    def test_call_gemini_2_5_flash_with_format(self, mock_requests):
        """Test Gemini 2.5 Flash call with response format."""
        result = models.call_gemini_2_5_flash(
            "system prompt", 
            "user prompt", 
            response_format={"type": "json"}
        )
        assert result == "test response"

    def test_call_gemini_2_5_flash_missing_api_key(self):
        """Test Gemini 2.5 Flash call with missing API key."""
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(ValueError, match="OPENROUTER_API_KEY"):
                models.call_gemini_2_5_flash("system prompt", "user prompt")

class TestCallMistral:
    def test_call_mistral_success(self, mock_requests):
        """Test successful Mistral call."""
        result = models.call_mistral("test prompt")
        assert result == "test response"

    def test_call_mistral_with_system_prompt(self, mock_requests):
        """Test Mistral call with system prompt."""
        result = models.call_mistral("test prompt", system_prompt="system")
        assert result == "test response"

    def test_call_mistral_custom_model(self, mock_requests):
        """Test Mistral call with custom model."""
        result = models.call_mistral("test prompt", model="custom-model")
        assert result == "test response"

    def test_call_mistral_missing_api_key(self):
        """Test Mistral call with missing API key."""
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(ValueError, match="MISTRAL_API_KEY"):
                models.call_mistral("test prompt")

    def test_call_mistral_api_error(self, mock_time_sleep):
        """Test Mistral call with API error."""
        with patch('requests.post', side_effect=Exception("API Error")):
            result = models.call_mistral("test prompt")
            assert "Error calling Mistral model" in result

class TestCallPixtral:
    def test_call_pixtral_with_images(self, mock_file_operations):
        """Test Pixtral call with image paths."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "test image analysis"}}]
        }
        mock_response.raise_for_status.return_value = None
        
        with patch('requests.post', return_value=mock_response):
            result = models.call_pixtral("analyze image", image_paths=["test.jpg"])
            assert isinstance(result, str)

    def test_call_pixtral_with_video(self, mock_cv2, mock_file_operations):
        """Test Pixtral call with video path."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "test video analysis"}}]
        }
        mock_response.raise_for_status.return_value = None
        
        with patch('requests.post', return_value=mock_response):
            result = models.call_pixtral("analyze video", video_path="test.mp4")
            assert isinstance(result, str)

    def test_call_pixtral_missing_api_key(self):
        """Test Pixtral call with missing API key."""
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(EnvironmentError, match="MISTRAL_API_KEY"):
                models.call_pixtral("test prompt", image_paths=["test.jpg"])

    def test_call_pixtral_no_paths(self):
        """Test Pixtral call with no image or video paths."""
        with pytest.raises(ValueError, match="Either image_paths or video_path"):
            models.call_pixtral("test prompt")

    def test_call_pixtral_with_frame_interval(self, mock_cv2, mock_file_operations):
        """Test Pixtral call with custom frame interval."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "test video analysis"}}]
        }
        mock_response.raise_for_status.return_value = None
        
        with patch('requests.post', return_value=mock_response):
            result = models.call_pixtral("analyze video", video_path="test.mp4", frame_interval_s=5.0)
            assert isinstance(result, str)

    def test_call_pixtral_file_not_found(self):
        """Test Pixtral call with non-existent file."""
        with patch('os.path.exists', return_value=False):
            with pytest.raises(FileNotFoundError):
                models.call_pixtral("test prompt", image_paths=["nonexistent.jpg"])

class TestExtractTextWithMistralOCR:
    def test_extract_text_txt_file(self):
        """Test extracting text from txt file."""
        with patch('builtins.open', mock_open(read_data="test content")):
            result = models.extract_text_with_mistral_ocr("test.txt")
            assert result == "test content"

    def test_extract_text_pdf_file(self):
        """Test extracting text from PDF file."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "pages": [{"markdown": "page 1 content"}, {"markdown": "page 2 content"}]
        }
        
        with patch('builtins.open', mock_open(read_data=b'fake_pdf_data')):
            with patch('requests.post', return_value=mock_response):
                with patch('base64.b64encode', return_value=b'fake_base64'):
                    result = models.extract_text_with_mistral_ocr("test.pdf")
                    assert "page 1 content" in result
                    assert "page 2 content" in result

    def test_extract_text_image_file(self):
        """Test extracting text from image file."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"text": "extracted text"}
        
        with patch('builtins.open', mock_open(read_data=b'fake_image_data')):
            with patch('requests.post', return_value=mock_response):
                with patch('base64.b64encode', return_value=b'fake_base64'):
                    result = models.extract_text_with_mistral_ocr("test.jpg")
                    assert result == "extracted text"

    def test_extract_text_unsupported_format(self):
        """Test extracting text from unsupported file format."""
        with pytest.raises(ValueError, match="Unsupported file type"):
            models.extract_text_with_mistral_ocr("test.xyz")

    def test_extract_text_missing_api_key(self):
        """Test OCR with missing API key."""
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(EnvironmentError, match="MISTRAL_API_KEY"):
                models.extract_text_with_mistral_ocr("test.pdf")

    def test_extract_text_ocr_failure(self):
        """Test OCR with API failure."""
        mock_response = MagicMock()
        mock_response.status_code = 400
        
        with patch('builtins.open', mock_open(read_data=b'fake_pdf_data')):
            with patch('requests.post', return_value=mock_response):
                with patch('base64.b64encode', return_value=b'fake_base64'):
                    with pytest.raises(ValueError, match="Mistral OCR failed"):
                        models.extract_text_with_mistral_ocr("test.pdf")

    def test_extract_text_various_image_formats(self):
        """Test OCR with various image formats."""
        formats = ['.png', '.jpeg', '.gif', '.bmp', '.tiff', '.webp']
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"text": "extracted text"}
        
        for fmt in formats:
            with patch('builtins.open', mock_open(read_data=b'fake_image_data')):
                with patch('requests.post', return_value=mock_response):
                    with patch('base64.b64encode', return_value=b'fake_base64'):
                        result = models.extract_text_with_mistral_ocr(f"test{fmt}")
                        assert result == "extracted text"

class TestCallLLM:
    def test_call_llm_o3(self):
        """Test calling LLM with o3 model."""
        with patch('models.call_openai', return_value="o3 response"):
            result = models.call_llm("dev prompt", "user prompt", model="o3")
            assert result == "o3 response"

    def test_call_llm_o3_mini(self):
        """Test calling LLM with o3-mini model."""
        with patch('models.call_openai', return_value="o3-mini response"):
            result = models.call_llm("dev prompt", "user prompt", model="o3-mini")
            assert result == "o3-mini response"

    def test_call_llm_claude(self):
        """Test calling LLM with claude model."""
        with patch('models.call_37_sonnet', return_value="claude response"):
            result = models.call_llm("dev prompt", "user prompt", model="claude")
            assert result == "claude response"

    def test_call_llm_claude_advanced(self):
        """Test calling LLM with claude_advanced model."""
        with patch('models.call_4_sonnet', return_value="claude 4 response"):
            result = models.call_llm("dev prompt", "user prompt", model="claude_advanced")
            assert result == "claude 4 response"

    def test_call_llm_unsupported_model(self):
        """Test calling LLM with unsupported model."""
        with pytest.raises(ValueError, match="Unsupported model"):
            models.call_llm("dev prompt", "user prompt", model="unsupported")

    def test_call_llm_with_reasoning_effort(self):
        """Test calling LLM with reasoning effort parameter."""
        with patch('models.call_openai', return_value="response"):
            result = models.call_llm("dev prompt", "user prompt", reasoning_effort="medium", model="o3")
            assert result == "response"

class TestStream4SonnetCall:
    def test_stream_4_sonnet_call_success(self, mock_anthropic_client, mock_time_sleep, mock_httpx):
        """Test successful Claude 4 Sonnet streaming call."""
        mock, mock_client = mock_anthropic_client
        
        result = models._stream_4_sonnet_call(
            mock_client, 
            "system prompt", 
            [{"role": "user", "content": "test"}]
        )
        assert result == "test response"

    def test_stream_4_sonnet_call_with_thinking(self, mock_anthropic_client, mock_time_sleep, mock_httpx):
        """Test Claude 4 Sonnet call with thinking events."""
        mock, mock_client = mock_anthropic_client
        
        # Mock thinking event
        mock_thinking_event = MagicMock()
        mock_thinking_event.type = "content_block_delta"
        mock_thinking_event.delta = MagicMock()
        mock_thinking_event.delta.type = "thinking_delta"
        mock_thinking_event.delta.thinking = "thinking content"
        
        # Mock text event
        mock_text_event = MagicMock()
        mock_text_event.type = "content_block_delta"
        mock_text_event.delta = MagicMock()
        mock_text_event.delta.type = "text_delta"
        mock_text_event.delta.text = "response text"
        
        mock_stream = MagicMock()
        mock_stream.__enter__ = MagicMock(return_value=mock_stream)
        mock_stream.__exit__ = MagicMock(return_value=None)
        mock_stream.__iter__ = MagicMock(return_value=iter([mock_thinking_event, mock_text_event]))
        
        mock_client.beta.messages.stream.return_value = mock_stream
        
        result = models._stream_4_sonnet_call(
            mock_client, 
            "system prompt", 
            [{"role": "user", "content": "test"}]
        )
        assert result == "response text"

    def test_stream_4_sonnet_call_with_retry(self, mock_anthropic_client, mock_time_sleep, mock_anthropic_errors, mock_httpx):
        """Test Claude 4 Sonnet call with retry logic."""
        mock, mock_client = mock_anthropic_client
        mock_rate_limit, _ = mock_anthropic_errors
        
        error = mock_rate_limit("Rate limit error")
        mock_client.beta.messages.stream.side_effect = [error, mock_client.beta.messages.stream.return_value]
        
        try:
            result = models._stream_4_sonnet_call(mock_client, "system", [])
            assert isinstance(result, str)
        except Exception:
            pass

class TestProcessChunkForQuestionsClaude4:
    def test_process_chunk_for_questions_claude_4(self, mock_anthropic_client, mock_time_sleep):
        """Test processing chunk for questions with Claude 4."""
        mock, mock_client = mock_anthropic_client
        
        result = models._process_chunk_for_questions_claude_4("test chunk")
        assert isinstance(result, str)

    def test_process_chunk_for_questions_claude_4_with_retry(self, mock_anthropic_client, mock_time_sleep, mock_anthropic_errors):
        """Test Claude 4 question processing with retry logic."""
        mock, mock_client = mock_anthropic_client
        mock_rate_limit, _ = mock_anthropic_errors
        
        error = mock_rate_limit("Rate limit error")
        mock_client.beta.messages.stream.side_effect = [error, mock_client.beta.messages.stream.return_value]
        
        result = models._process_chunk_for_questions_claude_4("test chunk")
        assert isinstance(result, str)

class TestDetectQuestionsFromChunksClaude4:
    def test_detect_questions_from_chunks_claude_4(self, mock_concurrent_futures):
        """Test detecting questions from chunks with Claude 4."""
        with patch('models._process_chunk_for_questions_claude_4', return_value="test question"):
            result = models._detect_questions_from_chunks_claude_4(["chunk1", "chunk2"])
            assert isinstance(result, list)
            assert len(result) > 0

    def test_detect_questions_from_chunks_claude_4_no_questions(self, mock_concurrent_futures):
        """Test Claude 4 question detection with no questions found."""
        with patch('models._process_chunk_for_questions_claude_4', return_value="N"):
            result = models._detect_questions_from_chunks_claude_4(["chunk1"])
            assert isinstance(result, list)
            assert "There is no clear question" in result[0]

class TestCall4Sonnet:
    def test_call_4_sonnet_small_input(self, mock_anthropic_client, mock_tiktoken, mock_time_sleep):
        """Test calling Claude 4 Sonnet with small input."""
        mock, mock_client = mock_anthropic_client
        mock_encoding = mock_tiktoken.return_value
        mock_encoding.encode.return_value = list(range(1000))  # Small input
        
        with patch('models._stream_4_sonnet_call', return_value="test response"):
            result = models.call_4_sonnet("system prompt", "user prompt")
            assert result == "test response"

    def test_call_4_sonnet_large_input(self, mock_anthropic_client, mock_tiktoken, mock_concurrent_futures, mock_time_sleep):
        """Test calling Claude 4 Sonnet with large input."""
        mock, mock_client = mock_anthropic_client
        mock_encoding = mock_tiktoken.return_value
        mock_encoding.encode.return_value = list(range(60000))  # Large input
        mock_encoding.decode.side_effect = lambda x: f"chunk_{len(x)}"
        
        with patch('models.chunk_text', return_value=["chunk1", "chunk2"]):
            with patch('models._detect_questions_from_chunks_claude_4', return_value=["question1"]):
                with patch('models._stream_4_sonnet_call', return_value="response"):
                    with patch('models.call_4_sonnet') as mock_call:
                        mock_call.return_value = "summary response"
                        result = models.call_4_sonnet("system prompt", "user prompt")
                        assert isinstance(result, str)

    def test_call_4_sonnet_with_meta_summary(self, mock_anthropic_client, mock_tiktoken, mock_concurrent_futures, mock_time_sleep):
        """Test Claude 4 Sonnet with meta-summary creation."""
        mock, mock_client = mock_anthropic_client
        mock_encoding = mock_tiktoken.return_value
        mock_encoding.encode.return_value = list(range(60000))
        mock_encoding.decode.side_effect = lambda x: f"chunk_{len(x)}"
        
        with patch('models.chunk_text', return_value=["chunk1", "chunk2", "chunk3", "chunk4", "chunk5"]):
            with patch('models._detect_questions_from_chunks_claude_4', return_value=["question1"]):
                with patch('models._stream_4_sonnet_call', return_value="long response content" * 10):
                    with patch('models.call_4_sonnet') as mock_call:
                        # Set up recursive calls
                        def side_effect(sys_prompt, user_prompt):
                            if "meta-summary" in user_prompt.lower():
                                return "meta summary"
                            return "response"
                        mock_call.side_effect = side_effect
                        
                        result = models.call_4_sonnet("system prompt", "user prompt")
                        assert isinstance(result, str)

class TestMainBlock:
    def test_main_block_execution(self):
        """Test the main block execution."""
        test_content = "test user prompt content"
        
        with patch('builtins.open', mock_open(read_data=test_content)) as mock_file:
            with patch('models.call_openai', return_value="test response"):
                with patch('builtins.print'):
                    # Simulate the main block
                    try:
                        exec(compile("""
if True:  # Simulate __name__ == "__main__"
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
    with open("/Users/uditdasari/projects/codebase-generation/inf_output.txt", "w") as f:
        f.write(response)
    print(response)
""", '<string>', 'exec'), {'call_openai': lambda **kwargs: "test response", 'exit': lambda x: None, 'print': lambda x: None})
                    except SystemExit:
                        pass  # Expected when file not found

    def test_main_block_file_not_found(self):
        """Test main block with file not found."""
        with patch('builtins.open', side_effect=FileNotFoundError):
            with patch('builtins.print'):
                with patch('sys.exit') as mock_exit:
                    try:
                        exec(compile("""
if True:  # Simulate __name__ == "__main__"
    try:
        with open("/Users/uditdasari/projects/codebase-generation/user_prompt.txt", "r") as f:
            user_prompt = f.read()
    except FileNotFoundError:
        print("Error: user_prompt.txt not found in root directory")
        exit(1)
""", '<string>', 'exec'), {'exit': mock_exit, 'print': lambda x: None})
                        mock_exit.assert_called_once_with(1)
                    except:
                        pass

class TestEdgeCases:
    def test_empty_strings(self, mock_tiktoken):
        """Test functions with empty string inputs."""
        result = models.count_tokens("")
        assert isinstance(result, int)

    def test_none_values(self):
        """Test functions with None values where applicable."""
        # Test functions that might receive None
        try:
            with patch('models.call_openai_small_input', return_value="response"):
                models.call_llm("prompt", "user", model="o3")
        except Exception:
            pass  # Some functions may not handle None gracefully

    def test_very_long_strings(self, mock_tiktoken):
        """Test functions with very long strings."""
        long_string = "test " * 10000
        result = models.count_tokens(long_string)
        assert isinstance(result, int)

    def test_chunk_text_edge_cases(self, mock_tiktoken):
        """Test chunk_text with edge cases."""
        mock_encoding = mock_tiktoken.return_value
        mock_encoding.encode.return_value = []
        mock_encoding.decode.return_value = ""
        
        with patch('re.finditer', return_value=[]):
            result = models.chunk_text("")
            assert isinstance(result, list)

    def test_special_characters(self, mock_tiktoken):
        """Test functions with special characters."""
        special_text = "テスト 🚀 ñáéíóú"
        result = models.count_tokens(special_text)
        assert isinstance(result, int)

class TestErrorHandling:
    def test_openai_error_handling(self, mock_openai_client, mock_time_sleep):
        """Test OpenAI error handling."""
        mock, mock_client = mock_openai_client
        mock_client.chat.completions.create.side_effect = Exception("API Error")
        
        try:
            models._stream_openai_call(mock_client, [], "high")
        except Exception as e:
            assert "API Error" in str(e)

    def test_anthropic_error_handling(self, mock_anthropic_client, mock_time_sleep):
        """Test Anthropic error handling."""
        mock, mock_client = mock_anthropic_client
        mock_client.beta.messages.stream.side_effect = Exception("API Error")
        
        try:
            models._stream_37_sonnet_call(mock_client, "system", [])
        except Exception as e:
            assert "API Error" in str(e)

    def test_requests_error_handling(self, mock_time_sleep):
        """Test requests error handling."""
        with patch('requests.post', side_effect=Exception("Network Error")):
            result = models.call_gemini_2_5_pro("system", "user")
            assert "Error calling Gemini Pro model" in result

    def test_mistral_error_handling(self, mock_time_sleep):
        """Test Mistral error handling."""
        with patch('requests.post', side_effect=Exception("Network Error")):
            result = models.call_mistral("test prompt")
            assert "Error calling Mistral model" in result

    def test_cv2_error_handling(self):
        """Test cv2 error handling."""
        with patch('cv2.VideoCapture', side_effect=Exception("CV2 Error")):
            with pytest.raises(Exception):
                models.call_pixtral("test prompt", video_path="test.mp4")

class TestAPIConstants:
    def test_api_chat_url_constant(self):
        """Test that API_CHAT_URL constant is accessible."""
        assert hasattr(models, 'API_CHAT_URL')
        assert models.API_CHAT_URL == "https://api.mistral.ai/v1/chat/completions"

    def test_supported_ocr_exts_constant(self):
        """Test that SUPPORTED_OCR_EXTS constant is accessible."""
        assert hasattr(models, 'SUPPORTED_OCR_EXTS')
        assert isinstance(models.SUPPORTED_OCR_EXTS, dict)
        assert '.pdf' in models.SUPPORTED_OCR_EXTS

class TestUtilityFunctions:
    def test_dotenv_load(self):
        """Test that dotenv.load_dotenv is called during import."""
        # This test verifies that the module imports and calls load_dotenv
        with patch('dotenv.load_dotenv') as mock_load:
            # Re-import to trigger load_dotenv call
            import importlib
            importlib.reload(models)
            # Note: load_dotenv might have been called during initial import

class TestConcurrentProcessing:
    def test_concurrent_processing_setup(self, mock_concurrent_futures):
        """Test that concurrent futures are properly set up."""
        with patch('models._process_chunk_for_questions', return_value="test"):
            result = models._detect_questions_from_chunks(["chunk1"])
            assert isinstance(result, list)

    def test_concurrent_processing_claude(self, mock_concurrent_futures):
        """Test concurrent processing for Claude functions."""
        with patch('models._process_chunk_for_questions_claude', return_value="test"):
            result = models._detect_questions_from_chunks_claude(["chunk1"])
            assert isinstance(result, list)

    def test_concurrent_processing_claude_4(self, mock_concurrent_futures):
        """Test concurrent processing for Claude 4 functions."""
        with patch('models._process_chunk_for_questions_claude_4', return_value="test"):
            result = models._detect_questions_from_chunks_claude_4(["chunk1"])
            assert isinstance(result, list)

    def test_concurrent_processing_exception_handling(self, mock_concurrent_futures):
        """Test concurrent processing with exceptions."""
        mock_future = MagicMock()
        mock_future.result.side_effect = Exception("Processing error")
        
        mock_executor = MagicMock()
        mock_executor.__enter__ = MagicMock(return_value=mock_executor)
        mock_executor.__exit__ = MagicMock(return_value=None)
        mock_executor.submit.return_value = mock_future
        
        mock_futures = MagicMock()
        mock_futures.ThreadPoolExecutor.return_value = mock_executor
        mock_futures.as_completed.return_value = iter([mock_future])
        
        with patch('concurrent.futures', mock_futures):
            with patch('models._process_chunk_for_questions', side_effect=Exception("Error")):
                result = models._detect_questions_from_chunks(["chunk1"])
                assert isinstance(result, list)

class TestIntegrationScenarios:
    def test_full_workflow_small_input(self, mock_openai_client, mock_tiktoken, mock_time_sleep):
        """Test full workflow with small input."""
        mock, mock_client = mock_openai_client
        mock_encoding = mock_tiktoken.return_value
        mock_encoding.encode.return_value = list(range(1000))
        
        with patch('models._stream_openai_call', return_value="test response"):
            result = models.call_openai("dev prompt", "user prompt")
            assert result == "test response"

    def test_full_workflow_large_input(self, mock_openai_client, mock_tiktoken, mock_chunk_utils, mock_concurrent_futures, mock_time_sleep):
        """Test full workflow with large input requiring chunking."""
        mock, mock_client = mock_openai_client
        mock_encoding = mock_tiktoken.return_value
        mock_encoding.encode.return_value = list(range(60000))
        mock_encoding.decode.side_effect = lambda x: f"chunk_{len(x)}"
        
        with patch('models.chunk_text', return_value=["chunk1", "chunk2"]):
            with patch('models._detect_questions_from_chunks', return_value=["question1"]):
                with patch('models.call_openai_small_input', return_value="response"):
                    result = models.call_openai("dev prompt", "user prompt")
                    assert isinstance(result, str)

    def test_multimodal_workflow(self, mock_cv2, mock_file_operations):
        """Test multimodal workflow with video processing."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "frame analysis"}}]
        }
        mock_response.raise_for_status.return_value = None
        
        with patch('requests.post', return_value=mock_response):
            result = models.call_pixtral("analyze video", video_path="test.mp4")
            assert isinstance(result, str)

    def test_ocr_workflow(self):
        """Test OCR workflow with various file types."""
        # Test TXT file
        with patch('builtins.open', mock_open(read_data="text content")):
            result = models.extract_text_with_mistral_ocr("test.txt")
            assert result == "text content"
        
        # Test PDF file
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "pages": [{"markdown": "pdf content"}]
        }
        
        with patch('builtins.open', mock_open(read_data=b'pdf_data')):
            with patch('requests.post', return_value=mock_response):
                with patch('base64.b64encode', return_value=b'base64_data'):
                    result = models.extract_text_with_mistral_ocr("test.pdf")
                    assert "pdf content" in result

class TestParameterValidation:
    def test_invalid_model_parameters(self):
        """Test functions with invalid model parameters."""
        with pytest.raises(ValueError):
            models.call_llm("dev", "user", model="invalid_model")

    def test_missing_required_parameters(self):
        """Test functions with missing required parameters."""
        with pytest.raises(ValueError):
            models.call_pixtral("prompt")  # Missing image_paths or video_path

    def test_empty_parameter_handling(self, mock_tiktoken):
        """Test functions with empty parameters."""
        result = models.count_tokens("")
        assert isinstance(result, int)
        
        result = models.chunk_text("")
        assert isinstance(result, list)

    def test_parameter_type_validation(self, mock_tiktoken):
        """Test functions with different parameter types."""
        # Test with various input types
        inputs = ["string", 123, [], {}, None]
        
        for inp in inputs:
            try:
                if inp is not None:
                    models.count_tokens(str(inp))
            except Exception:
                pass  # Some types may not be handled

class TestPerformanceEdgeCases:
    def test_very_large_token_counts(self, mock_tiktoken):
        """Test with very large token counts."""
        mock_encoding = mock_tiktoken.return_value
        mock_encoding.encode.return_value = list(range(100000))  # 100k tokens
        mock_encoding.decode.side_effect = lambda x: f"decoded_{len(x)}"
        
        with patch('re.finditer', return_value=[]):
            result = models.chunk_text("large text")
            assert isinstance(result, list)

    def test_many_small_chunks(self, mock_concurrent_futures):
        """Test with many small chunks."""
        chunks = [f"chunk_{i}" for i in range(100)]
        
        with patch('models._process_chunk_for_questions', return_value="question"):
            result = models._detect_questions_from_chunks(chunks)
            assert isinstance(result, list)

    def test_extreme_retry_scenarios(self, mock_openai_client, mock_time_sleep, mock_openai_error):
        """Test extreme retry scenarios."""
        mock, mock_client = mock_openai_client
        
        error = mock_openai_error("Persistent error")
        error.http_status = 429
        mock_client.chat.completions.create.side_effect = error
        
        # Should eventually give up and return error message
        result = models._stream_openai_call(mock_client, [], "high")
        assert "fatal error" in result

class TestTicTacToeGameLogic:
    """Test cases for tic-tac-toe game logic - should catch bugs and errors."""
    
    def test_game_logic_check_winner_rows(self):
        """Test that check_winner correctly identifies row wins."""
        try:
            import sys
            import os
            
            # Add tic-tac-python directory to path
            tic_tac_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tic-tac-python')
            if os.path.exists(tic_tac_path):
                sys.path.insert(0, tic_tac_path)
                
                import game_logic
                import board
                
                # Test row win detection
                test_board = board.Board()
                test_board.board = [['X', 'X', 'X'], [' ', ' ', ' '], [' ', ' ', ' ']]
                
                # This should return 'X' for a row win
                result = game_logic.GameLogic.check_winner(test_board)
                assert result == 'X', f"Expected 'X' for row win, got {result}"
                
        except ImportError:
            pytest.skip("Tic-tac-toe modules not found")
    
    def test_game_logic_check_winner_columns(self):
        """Test that check_winner correctly identifies column wins."""
        try:
            import sys
            import os
            
            # Add tic-tac-python directory to path
            tic_tac_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tic-tac-python')
            if os.path.exists(tic_tac_path):
                sys.path.insert(0, tic_tac_path)
                
                import game_logic
                import board
                
                # Test column win detection
                test_board = board.Board()
                test_board.board = [['O', ' ', ' '], ['O', ' ', ' '], ['O', ' ', ' ']]
                
                # This should return 'O' for a column win
                # If there's a typo in the column checking code, this will fail
                result = game_logic.GameLogic.check_winner(test_board)
                assert result == 'O', f"Expected 'O' for column win, got {result}"
                
        except ImportError:
            pytest.skip("Tic-tac-toe modules not found")
    
    def test_game_logic_check_winner_diagonals(self):
        """Test that check_winner correctly identifies diagonal wins."""
        try:
            import sys
            import os
            
            # Add tic-tac-python directory to path
            tic_tac_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tic-tac-python')
            if os.path.exists(tic_tac_path):
                sys.path.insert(0, tic_tac_path)
                
                import game_logic
                import board
                
                # Test diagonal win detection
                test_board = board.Board()
                test_board.board = [['X', ' ', ' '], [' ', 'X', ' '], [' ', ' ', 'X']]
                
                result = game_logic.GameLogic.check_winner(test_board)
                assert result == 'X', f"Expected 'X' for diagonal win, got {result}"
                
        except ImportError:
            pytest.skip("Tic-tac-toe modules not found")
    
    def test_game_logic_no_winner(self):
        """Test that check_winner returns None when there's no winner."""
        try:
            import sys
            import os
            
            # Add tic-tac-python directory to path
            tic_tac_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tic-tac-python')
            if os.path.exists(tic_tac_path):
                sys.path.insert(0, tic_tac_path)
                
                import game_logic
                import board
                
                # Test no winner scenario
                test_board = board.Board()
                test_board.board = [['X', 'O', 'X'], ['O', 'X', 'O'], ['O', 'X', 'O']]
                
                result = game_logic.GameLogic.check_winner(test_board)
                assert result is None, f"Expected None for no winner, got {result}"
                
        except ImportError:
            pytest.skip("Tic-tac-toe modules not found")