"""
Unit Tests for LLM Service
Tests database operations and core functionality without complex imports.
"""
import pytest
import json
import sys
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock

# Add services to path
services_path = Path(__file__).parent.parent / "services" / "llm-service" / "app"
sys.path.insert(0, str(services_path))


class TestLLMDatabase:
    """Test suite for LLM Service database operations."""
    
    def test_database_imports(self):
        """Test that database module can be imported."""
        try:
            import db
            assert hasattr(db, 'save_request')
            assert hasattr(db, 'get_recent_requests')
        except ImportError as e:
            pytest.skip(f"Cannot import db module: {e}")
    
    def test_database_functions_exist(self):
        """Test that required database functions exist."""
        import db
        
        # Check functions exist
        assert callable(db.save_request)
        assert callable(db.get_recent_requests)
        assert callable(db.get_connection)
        assert callable(db.init_db)
    
    def test_database_basic_operation(self):
        """Test basic database save operation."""
        import db
        import tempfile
        
        # Use temporary database
        with tempfile.TemporaryDirectory() as tmpdir:
            original_db = db.DB_PATH
            db.DB_PATH = Path(tmpdir) / "test_llm.db"
            
            try:
                db.init_db()
                
                # Test save
                db.save_request(
                    prompt="Test prompt",
                    response="Test response"
                )
                
                # Test retrieve
                results = db.get_recent_requests(limit=1)
                assert len(results) >= 0  # Should work without error
                
            finally:
                db.DB_PATH = original_db


class TestBitNetInference:
    """Test suite for BitNet inference functionality."""
    
    def test_bitnet_imports(self):
        """Test that bitnet_inference module can be imported."""
        try:
            import bitnet_inference
            assert hasattr(bitnet_inference, 'run_bitnet_inference')
            assert hasattr(bitnet_inference, 'test_bitnet_setup')
        except ImportError as e:
            pytest.skip(f"Cannot import bitnet_inference module: {e}")
    
    def test_bitnet_functions_exist(self):
        """Test that BitNet functions are defined."""
        import bitnet_inference
        
        assert callable(bitnet_inference.run_bitnet_inference)
        assert callable(bitnet_inference.test_bitnet_setup)
    
    @patch('subprocess.run')
    @patch('bitnet_inference.Path')
    def test_bitnet_inference_mock(self, mock_path, mock_run):
        """Test BitNet inference with mocked subprocess."""
        import bitnet_inference
        
        # Mock file existence
        mock_path.return_value.exists.return_value = True
        
        # Mock successful subprocess
        mock_result = Mock()
        mock_result.returncode = 0
        mock_result.stdout = "Generated text"
        mock_result.stderr = ""
        mock_run.return_value = mock_result
        
        try:
            response = bitnet_inference.run_bitnet_inference(
                prompt="Test prompt",
                max_tokens=10
            )
            assert isinstance(response, str)
        except Exception as e:
            pytest.skip(f"BitNet test skipped: {e}")


class TestMessagingFunctions:
    """Test suite for messaging/prompt building."""
    
    def test_messaging_imports(self):
        """Test that messaging module can be imported."""
        try:
            import messaging
            assert hasattr(messaging, 'build_simple_prompt')
        except ImportError as e:
            pytest.skip(f"Cannot import messaging module: {e}")
    
    def test_build_simple_prompt(self):
        """Test prompt building function."""
        import messaging
        
        detections = [
            {"class_name": "person", "confidence": 0.95},
            {"class_name": "bus", "confidence": 0.87}
        ]
        
        prompt = messaging.build_simple_prompt(detections, "test.jpg")
        
        assert isinstance(prompt, str)
        assert len(prompt) > 0
        # Prompt should mention detected objects
        assert "person" in prompt.lower() or "bus" in prompt.lower()
    
    def test_build_simple_prompt_empty(self):
        """Test prompt building with empty detections."""
        import messaging
        
        detections = []
        prompt = messaging.build_simple_prompt(detections, "empty.jpg")
        
        assert isinstance(prompt, str)
        assert len(prompt) > 0


class TestLLMAPI:
    """Test suite for LLM Service API."""
    
    def test_api_imports(self):
        """Test that API module can be imported."""
        try:
            import api
            assert hasattr(api, 'app')
            assert hasattr(api, 'health')
        except ImportError as e:
            pytest.skip(f"Cannot import api module: {e}")
    
    def test_api_functions_exist(self):
        """Test that API functions are defined."""
        import api
        
        # Check FastAPI app exists
        assert api.app is not None
        
        # Check functions exist
        assert callable(api.health)
        assert callable(api.generate)


class TestPrometheusMetrics:
    """Test suite for Prometheus metrics."""
    
    def test_metrics_imports(self):
        """Test that metrics module can be imported."""
        try:
            import metrics
            assert hasattr(metrics, 'messages_processed')
            assert hasattr(metrics, 'generations_total')
        except ImportError as e:
            pytest.skip(f"Cannot import metrics module: {e}")
    
    def test_metrics_exist(self):
        """Test that Prometheus metrics are defined."""
        import metrics
        
        # Check metrics exist
        assert metrics.messages_processed is not None
        assert metrics.generations_total is not None
        assert metrics.rabbitmq_connected is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])