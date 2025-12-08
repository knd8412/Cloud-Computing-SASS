"""
BitNet.cpp inference wrapper for 1-bit LLM inference.

This module provides a Python interface to BitNet.cpp's command-line inference tool.
BitNet.cpp is optimized for efficient CPU-based inference of 1.58-bit quantized models.
"""

import subprocess
import logging
import os
from pathlib import Path
from typing import Optional

logger = logging.getLogger("llm-service")

# BitNet model configuration from environment variables
BITNET_PATH = os.getenv("BITNET_PATH", "/app/BitNet")
MODEL_PATH = os.getenv(
    "BITNET_MODEL_PATH",
    "/app/BitNet/models/BitNet-b1.58-2B-4T/ggml-model-i2_s.gguf"
)
INFERENCE_SCRIPT = os.path.join(BITNET_PATH, "run_inference.py")

# Default inference parameters
DEFAULT_MAX_TOKENS = 128
DEFAULT_TEMPERATURE = 0.7
DEFAULT_CONTEXT_SIZE = 2048
DEFAULT_TIMEOUT = 120  # seconds


def run_bitnet_inference(
    prompt: str,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    temperature: float = DEFAULT_TEMPERATURE,
    conversation_mode: bool = False,
    threads: Optional[int] = None,
    context_size: int = DEFAULT_CONTEXT_SIZE,
    timeout: int = DEFAULT_TIMEOUT,
) -> str:
    """
    Run BitNet.cpp inference using the command-line interface.
    
    This function calls the BitNet.cpp Python inference script as a subprocess,
    which internally uses optimized C++ kernels for 1-bit LLM inference.
    
    Args:
        prompt: Input text prompt for generation
        max_tokens: Maximum number of tokens to generate (default: 128)
        temperature: Sampling temperature, controls randomness (0.0-2.0, default: 0.7)
        conversation_mode: Enable instruct/chat mode for instruction-tuned models
        threads: Number of CPU threads to use (None = auto-detect)
        context_size: Size of the context window (default: 2048)
        timeout: Maximum execution time in seconds (default: 120)
    
    Returns:
        str: Generated text response from the model
    
    Raises:
        RuntimeError: If BitNet inference fails or model files are missing
        subprocess.TimeoutExpired: If inference exceeds timeout duration
    """
    
    # Validate paths before running
    if not Path(MODEL_PATH).exists():
        error_msg = f"BitNet model file not found at: {MODEL_PATH}"
        logger.error(error_msg)
        raise RuntimeError(error_msg)
    
    if not Path(INFERENCE_SCRIPT).exists():
        error_msg = f"BitNet inference script not found at: {INFERENCE_SCRIPT}"
        logger.error(error_msg)
        raise RuntimeError(error_msg)
    
    # Build the inference command
    cmd = [
        "python",
        INFERENCE_SCRIPT,
        "-m", MODEL_PATH,
        "-p", prompt,
        "-n", str(max_tokens),
        "-temp", str(temperature),
        "-c", str(context_size),
    ]
    
    # Add optional flags
    if conversation_mode:
        cmd.append("-cnv")
    
    if threads is not None:
        cmd.extend(["-t", str(threads)])
    
    logger.info(
        "Running BitNet inference: prompt_len=%d, max_tokens=%d, temp=%.2f, conv=%s",
        len(prompt),
        max_tokens,
        temperature,
        conversation_mode,
    )
    
    try:
        # Execute BitNet inference
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=BITNET_PATH,
            env=os.environ.copy(),  # Pass environment variables
        )
        
        # Check for errors
        if result.returncode != 0:
            error_msg = (
                f"BitNet inference failed with exit code {result.returncode}\n"
                f"STDERR: {result.stderr}\n"
                f"STDOUT: {result.stdout}"
            )
            logger.error(error_msg)
            raise RuntimeError(error_msg)
        
        # Extract generated text from stdout
        output = result.stdout.strip()
        
        if not output:
            logger.warning("BitNet returned empty output for prompt: %s", prompt[:50])
            return "[BitNet generated no output]"
        
        logger.info(
            "BitNet inference completed successfully (output_len=%d chars)",
            len(output)
        )
        
        return output
    
    except subprocess.TimeoutExpired:
        error_msg = f"BitNet inference timed out after {timeout} seconds"
        logger.error(error_msg)
        raise RuntimeError(error_msg)
    
    except FileNotFoundError as e:
        error_msg = f"BitNet executable or Python interpreter not found: {e}"
        logger.error(error_msg)
        raise RuntimeError(error_msg)
    
    except Exception as e:
        error_msg = f"Unexpected error during BitNet inference: {type(e).__name__}: {e}"
        logger.exception(error_msg)
        raise RuntimeError(error_msg)


def test_bitnet_setup() -> dict:
    """
    Test if BitNet.cpp is properly configured and operational.
    
    Performs the following checks:
    1. BitNet directory exists
    2. Model file exists
    3. Inference script exists
    4. Simple test inference runs successfully
    """
    checks = {
        "bitnet_path_exists": Path(BITNET_PATH).exists(),
        "model_exists": Path(MODEL_PATH).exists(),
        "inference_script_exists": Path(INFERENCE_SCRIPT).exists(),
    }
    
    logger.info("Running BitNet setup test with checks: %s", checks)
    
    # Check if all required files exist
    if not all(checks.values()):
        missing = [k for k, v in checks.items() if not v]
        error_msg = f"Missing required BitNet files: {', '.join(missing)}"
        logger.error(error_msg)
        return {
            "status": "error",
            "checks": checks,
            "message": error_msg,
            "bitnet_path": BITNET_PATH,
            "model_path": MODEL_PATH,
        }
    
    # Try a simple test inference
    try:
        logger.info("Attempting test inference with BitNet...")
        response = run_bitnet_inference(
            prompt="Hello, world!",
            max_tokens=10,
            timeout=30,
        )
        
        logger.info("BitNet test inference successful")
        return {
            "status": "ok",
            "checks": checks,
            "test_response": response[:100] if len(response) > 100 else response,
            "model": "BitNet-b1.58-2B",
        }
    
    except Exception as e:
        error_msg = f"BitNet test inference failed: {type(e).__name__}: {str(e)}"
        logger.error(error_msg)
        return {
            "status": "error",
            "checks": checks,
            "message": error_msg,
        }


# Log configuration on module import
try:
    logger.info(
        "BitNet inference module loaded - BITNET_PATH=%s, MODEL_PATH=%s",
        BITNET_PATH,
        MODEL_PATH
    )
except Exception:
    pass
