"""
Pytest configuration file - sets up mocks before any tests run.
This prevents Firebase initialization errors during testing.
"""
import pytest
import os
import sys
from pathlib import Path
from unittest.mock import Mock, MagicMock, patch

# Set test Firebase key path to mock file
test_firebase_key = Path(__file__).parent / "firebase-key-test.json"
os.environ["FIREBASE_KEY_PATH"] = str(test_firebase_key)


@pytest.fixture(scope="session", autouse=True)
def clear_prometheus_registry():
    """Clear Prometheus registry before tests to avoid duplicate metrics."""
    from prometheus_client import REGISTRY
    
    # Clear all collectors
    collectors = list(REGISTRY._collector_to_names.keys())
    for collector in collectors:
        try:
            REGISTRY.unregister(collector)
        except Exception:
            pass
    
    yield
    
    # Clear again after tests
    collectors = list(REGISTRY._collector_to_names.keys())
    for collector in collectors:
        try:
            REGISTRY.unregister(collector)
        except Exception:
            pass


@pytest.fixture(autouse=True)
def reset_sys_modules():
    """Reset imported modules between tests to avoid state pollution."""
    # Clear Prometheus registry before each test
    from prometheus_client import REGISTRY
    collectors = list(REGISTRY._collector_to_names.keys())
    for collector in collectors:
        try:
            REGISTRY.unregister(collector)
        except Exception:
            pass
    
    # Store current modules
    original_modules = sys.modules.copy()
    
    yield
    
    # Remove test-related modules to force reimport
    modules_to_remove = [
        key for key in sys.modules.keys() 
        if any(x in key for x in ['api', 'db', 'messaging', 'firebase_store', 'auth', 'metrics', 'bitnet_inference'])
    ]
    for module in modules_to_remove:
        if module in sys.modules:
            del sys.modules[module]


@pytest.fixture
def mock_rabbitmq():
    """Mock RabbitMQ connection for tests."""
    with patch('pika.BlockingConnection') as mock_conn:
        mock_channel = Mock()
        mock_conn.return_value.channel.return_value = mock_channel
        yield mock_conn, mock_channel


@pytest.fixture
def mock_yolo():
    """Mock YOLO model for tests."""
    with patch('ultralytics.YOLO') as mock_model:
        mock_result = Mock()
        mock_box = Mock()
        mock_box.cls = [0]
        mock_box.conf = [0.95]
        mock_result.boxes = [mock_box]
        mock_result.names = {0: "person"}
        mock_model.return_value.return_value = [mock_result]
        yield mock_model


@pytest.fixture
def mock_bitnet():
    """Mock BitNet subprocess for tests."""
    with patch('subprocess.run') as mock_run:
        mock_result = Mock()
        mock_result.returncode = 0
        mock_result.stdout = "Generated text response"
        mock_result.stderr = ""
        mock_run.return_value = mock_result
        yield mock_run


# Configure pytest
def pytest_configure(config):
    """Configure pytest before test collection."""
    # Suppress specific warnings
    config.addinivalue_line(
        "markers", "unit: mark test as a unit test"
    )
    config.addinivalue_line(
        "markers", "integration: mark test as an integration test"
    )