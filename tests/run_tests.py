#!/usr/bin/env python3
"""
Test Runner for AI Image Analyzer
Runs all unit tests and generates coverage reports.
"""
import subprocess
import sys
from pathlib import Path

def run_tests():
    """Run all tests with pytest and generate coverage report."""
    
    print("=" * 70)
    print("AI IMAGE ANALYZER - TEST SUITE")
    print("=" * 70)
    print()
    
    # Define test files
    test_files = [
        "tests/test_vision_service.py",
        "tests/test_llm_service.py"
    ]
    
    # Check if test files exist
    missing_files = []
    for test_file in test_files:
        if not Path(test_file).exists():
            missing_files.append(test_file)
    
    if missing_files:
        print("❌ Missing test files:")
        for file in missing_files:
            print(f"   - {file}")
        print()
        print("Please ensure all test files are in the 'tests/' directory.")
        return 1
    
    # Run pytest with coverage
    print("📋 Running tests with coverage...")
    print()
    
    cmd = [
        "pytest",
        "-v",                          # Verbose output
        "--tb=short",                  # Short traceback format
        "--cov=services",              # Coverage for services directory
        "--cov-report=term-missing",   # Show missing lines in terminal
        "--cov-report=html",           # Generate HTML report
        "--color=yes",                 # Colored output
    ] + test_files
    
    try:
        result = subprocess.run(cmd, check=False)
        
        print()
        print("=" * 70)
        
        if result.returncode == 0:
            print("✅ ALL TESTS PASSED!")
            print()
            print("📊 Coverage report generated:")
            print("   - Terminal: See above")
            print("   - HTML: htmlcov/index.html")
        else:
            print("❌ SOME TESTS FAILED")
            print()
            print("Please review the test output above for details.")
        
        print("=" * 70)
        
        return result.returncode
        
    except FileNotFoundError:
        print("❌ pytest not found!")
        print()
        print("Please install test dependencies:")
        print("   pip install -r tests/requirements-test.txt")
        return 1
    except Exception as e:
        print(f"❌ Error running tests: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(run_tests())