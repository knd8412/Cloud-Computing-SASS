#!/bin/bash
# Test Runner for AI Image Analyzer
# Runs all unit tests and generates coverage reports

set -e

echo "======================================================================"
echo "AI IMAGE ANALYZER - TEST SUITE"
echo "======================================================================"
echo ""

# Check if pytest is installed
if ! command -v pytest &> /dev/null; then
    echo "❌ pytest not found!"
    echo ""
    echo "Please install test dependencies:"
    echo "   pip install -r tests/requirements-test.txt"
    exit 1
fi

# Run pytest with coverage
echo "📋 Running tests with coverage..."
echo ""

pytest \
    -v \
    --tb=short \
    --cov=services \
    --cov-report=term-missing \
    --cov-report=html \
    --color=yes \
    tests/test_vision_service.py \
    tests/test_llm_service.py

TEST_RESULT=$?

echo ""
echo "======================================================================"

if [ $TEST_RESULT -eq 0 ]; then
    echo "✅ ALL TESTS PASSED!"
    echo ""
    echo "📊 Coverage report generated:"
    echo "   - Terminal: See above"
    echo "   - HTML: htmlcov/index.html"
else
    echo "❌ SOME TESTS FAILED"
    echo ""
    echo "Please review the test output above for details."
fi

echo "======================================================================"

exit $TEST_RESULT