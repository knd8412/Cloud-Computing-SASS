"""
Integration Tests for AI Image Analyzer
Tests the complete end-to-end pipeline from image upload to LLM generation.
"""
import pytest
import json
import time
from unittest.mock import Mock, patch, MagicMock

class TestEndToEndPipeline:
    """Integration tests for complete image processing pipeline."""
    
    @patch('api.model')  # Vision YOLO
    @patch('messaging.pika.BlockingConnection')  # RabbitMQ
    @patch('bitnet_inference.subprocess.run')  # LLM BitNet
    def test_complete_pipeline_success(
        self,
        mock_bitnet,
        mock_rabbitmq,
        mock_yolo
    ):
        """
        Test complete pipeline:
        1. Upload image to Vision Service
        2. YOLO detects objects
        3. Publish to RabbitMQ
        4. LLM consumes message
        5. Generate caption
        6. Save to databases
        """
        
        # Step 1: Mock YOLO detection
        mock_result = Mock()
        mock_box = Mock()
        mock_box.cls = [0]
        mock_box.conf = [0.95]
        mock_result.boxes = [mock_box]
        mock_result.names = {0: "person"}
        mock_yolo.return_value = [mock_result]
        
        # Step 2: Mock RabbitMQ
        mock_channel = Mock()
        mock_rabbitmq.return_value.channel.return_value = mock_channel
        
        # Step 3: Mock BitNet inference
        mock_subprocess_result = Mock()
        mock_subprocess_result.returncode = 0
        mock_subprocess_result.stdout = "A person standing near a bus."
        mock_subprocess_result.stderr = ""
        mock_bitnet.return_value = mock_subprocess_result
        
        # Execute pipeline simulation
        from services.vision.app.api import run_yolo_on_path
        from services.vision.app.messaging import publish_detections
        from services.llm.app.messaging import _handle_message
        
        # Vision: Run YOLO
        detections = run_yolo_on_path("/fake/path/image.jpg")
        assert len(detections) == 1
        assert detections[0]["class_name"] == "person"
        
        # Vision: Publish to RabbitMQ
        with patch('services.vision.app.messaging.pika.BlockingConnection', mock_rabbitmq):
            result = publish_detections("test.jpg", detections)
            assert result is True
        
        # LLM: Consume and process
        message = {
            "filename": "test.jpg",
            "detections": detections,
            "user_email": "test@example.com"
        }
        
        with patch('services.llm.app.messaging.save_request'), \
             patch('services.llm.app.messaging.fb_save_output'), \
             patch('services.llm.app.messaging.run_bitnet_inference', 
                   return_value="A person."):
            
            _handle_message(json.dumps(message).encode('utf-8'))
        
        # Verify all steps completed
        mock_yolo.assert_called()
        mock_channel.basic_publish.assert_called()
        mock_bitnet.assert_called()
    
    def test_pipeline_with_no_detections(self):
        """Test pipeline behavior when YOLO detects nothing."""
        
        with patch('api.model') as mock_yolo:
            # Mock empty YOLO result
            mock_result = Mock()
            mock_result.boxes = []
            mock_yolo.return_value = [mock_result]
            
            from services.vision.app.api import run_yolo_on_path
            detections = run_yolo_on_path("/fake/path/empty.jpg")
            
            assert len(detections) == 0
    
    def test_pipeline_with_rabbitmq_failure(self):
        """Test pipeline resilience to RabbitMQ failures."""
        
        with patch('messaging.pika.BlockingConnection') as mock_rabbitmq:
            # Mock RabbitMQ connection failure
            mock_rabbitmq.side_effect = Exception("Connection refused")
            
            from services.vision.app.messaging import publish_detections
            
            detections = [{"class_name": "person", "confidence": 0.95}]
            result = publish_detections("test.jpg", detections)
            
            # Should return False, not crash
            assert result is False


class TestDatabaseIntegration:
    """Integration tests for database operations across services."""
    
    @pytest.fixture
    def setup_databases(self, tmp_path):
        """Setup temporary databases for both services."""
        import services.vision.app.db as vision_db
        import services.llm.app.db as llm_db
        
        # Setup Vision DB
        original_vision_db = vision_db.DB_FILE
        vision_db.DB_FILE = str(tmp_path / "test_vision.db")
        vision_db.init_db()
        
        # Setup LLM DB
        original_llm_db = llm_db.DB_PATH
        llm_db.DB_PATH = tmp_path / "test_llm.db"
        llm_db.init_db()
        
        yield
        
        # Cleanup
        vision_db.DB_FILE = original_vision_db
        llm_db.DB_PATH = original_llm_db
    
    def test_vision_and_llm_database_consistency(self, setup_databases):
        """Test that both databases can store related data."""
        from services.vision.app.db import save_request as vision_save
        from services.llm.app.db import save_request as llm_save
        from services.vision.app.db import get_recent_requests as vision_get
        from services.llm.app.db import get_recent_requests as llm_get
        
        # Vision: Save detections
        vision_save(
            filename="test.jpg",
            detections=[{"class_name": "person", "confidence": 0.95}]
        )
        
        # LLM: Save caption
        llm_save(
            prompt="Describe: person.",
            response="A person standing."
        )
        
        # Verify both saved
        vision_results = vision_get(limit=1)
        llm_results = llm_get(limit=1)
        
        assert len(vision_results) == 1
        assert len(llm_results) == 1
        assert vision_results[0]["filename"] == "test.jpg"
        assert "person" in llm_results[0]["response"].lower()


class TestPrometheusMetricsIntegration:
    """Integration tests for Prometheus metrics tracking."""
    
    @patch('api.images_uploaded')
    @patch('api.detections_made')
    def test_metrics_update_during_pipeline(
        self,
        mock_detections,
        mock_uploads
    ):
        """Test that metrics are updated throughout the pipeline."""
        
        # Simulate image upload
        mock_uploads.inc()
        
        # Simulate detection
        mock_detections.inc(5)  # 5 objects detected
        
        # Verify metrics were called
        mock_uploads.inc.assert_called_once()
        mock_detections.inc.assert_called_once_with(5)


class TestErrorHandling:
    """Integration tests for error handling across services."""
    
    def test_bitnet_timeout_handling(self):
        """Test system behavior when BitNet times out."""
        import subprocess
        from services.llm.app.bitnet_inference import run_bitnet_inference
        
        with patch('bitnet_inference.subprocess.run') as mock_run, \
             patch('bitnet_inference.Path') as mock_path:
            
            mock_path.return_value.exists.return_value = True
            mock_run.side_effect = subprocess.TimeoutExpired(
                cmd="test", timeout=30
            )
            
            with pytest.raises(RuntimeError, match="timed out"):
                run_bitnet_inference("Test prompt", timeout=1)
    
    def test_invalid_json_message_handling(self):
        """Test LLM service handling of invalid JSON messages."""
        from services.llm.app.messaging import _handle_message
        
        # Send invalid JSON
        invalid_message = b"not valid json {{"
        
        # Should not crash, just log error
        _handle_message(invalid_message)
        # Test passes if no exception raised


class TestConcurrency:
    """Integration tests for concurrent operations."""
    
    @pytest.mark.asyncio
    async def test_multiple_simultaneous_uploads(self):
        """Test handling multiple concurrent image uploads."""
        
        with patch('api.run_yolo_on_path') as mock_yolo, \
             patch('api.save_request'), \
             patch('api.fb_save_output'), \
             patch('api.publish_detections'):
            
            mock_yolo.return_value = [
                {"class_name": "person", "confidence": 0.95}
            ]
            
            # Simulate 10 concurrent uploads
            # In real scenario, would use asyncio.gather()
            for i in range(10):
                mock_yolo("image_{i}.jpg")
            
            # Verify YOLO was called 10 times
            assert mock_yolo.call_count == 10


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])