#!/bin/bash

# Authentication System Test Runner
# This script runs all tests for the authentication system with proper configuration

set -e  # Exit on any error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Default values
COVERAGE_MIN=80
VERBOSE=false
COVERAGE=true
UNIT_TESTS=true
INTEGRATION_TESTS=true
SECURITY_TESTS=true
PERFORMANCE_TESTS=false
CLEAN=false

# Function to print colored output
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Function to display help
show_help() {
    echo "Authentication System Test Runner"
    echo ""
    echo "Usage: $0 [OPTIONS]"
    echo ""
    echo "Options:"
    echo "  -h, --help              Show this help message"
    echo "  -v, --verbose           Enable verbose output"
    echo "  --no-coverage           Disable coverage reporting"
    echo "  --unit-only             Run only unit tests"
    echo "  --integration-only      Run only integration tests"
    echo "  --security-only         Run only security tests"
    echo "  --performance           Run performance tests"
    echo "  --clean                 Clean previous test artifacts"
    echo "  --coverage-min N        Set minimum coverage percentage (default: 80)"
    echo ""
    echo "Examples:"
    echo "  $0                      Run all tests with coverage"
    echo "  $0 --unit-only         Run only unit tests"
    echo "  $0 --verbose --clean   Run all tests with verbose output and clean artifacts"
    echo "  $0 --performance       Run performance tests"
}

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        -h|--help)
            show_help
            exit 0
            ;;
        -v|--verbose)
            VERBOSE=true
            shift
            ;;
        --no-coverage)
            COVERAGE=false
            shift
            ;;
        --unit-only)
            UNIT_TESTS=true
            INTEGRATION_TESTS=false
            SECURITY_TESTS=false
            shift
            ;;
        --integration-only)
            UNIT_TESTS=false
            INTEGRATION_TESTS=true
            SECURITY_TESTS=false
            shift
            ;;
        --security-only)
            UNIT_TESTS=false
            INTEGRATION_TESTS=false
            SECURITY_TESTS=true
            shift
            ;;
        --performance)
            PERFORMANCE_TESTS=true
            shift
            ;;
        --clean)
            CLEAN=true
            shift
            ;;
        --coverage-min)
            COVERAGE_MIN="$2"
            shift 2
            ;;
        *)
            print_error "Unknown option: $1"
            show_help
            exit 1
            ;;
    esac
done

# Clean previous artifacts
if [ "$CLEAN" = true ]; then
    print_status "Cleaning previous test artifacts..."
    rm -rf htmlcov/
    rm -rf .pytest_cache/
    rm -rf .coverage
    rm -rf coverage.xml
    rm -rf __pycache__/
    find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
    find . -name "*.pyc" -delete 2>/dev/null || true
    print_success "Cleanup completed"
fi

# Check if we're in the correct directory
if [ ! -f "pytest.ini" ]; then
    print_error "pytest.ini not found. Make sure you're in the backend directory."
    exit 1
fi

# Check if virtual environment is activated (optional but recommended)
if [ -z "$VIRTUAL_ENV" ] && [ -z "$CONDA_DEFAULT_ENV" ]; then
    print_warning "No virtual environment detected. It's recommended to run tests in a virtual environment."
fi

# Install test dependencies if requirements-test.txt exists
if [ -f "requirements-test.txt" ]; then
    print_status "Installing test dependencies..."
    pip install -r requirements-test.txt
fi

# Prepare pytest arguments
PYTEST_ARGS=""

if [ "$VERBOSE" = true ]; then
    PYTEST_ARGS="$PYTEST_ARGS -v"
fi

if [ "$COVERAGE" = true ]; then
    PYTEST_ARGS="$PYTEST_ARGS --cov=app --cov-report=html --cov-report=xml --cov-report=term-missing --cov-fail-under=$COVERAGE_MIN"
fi

# Run the tests based on selection
EXIT_CODE=0

print_status "Starting authentication system tests..."

# Unit Tests
if [ "$UNIT_TESTS" = true ]; then
    print_status "Running unit tests..."
    if ! pytest tests/unit/ $PYTEST_ARGS; then
        print_error "Unit tests failed"
        EXIT_CODE=1
    else
        print_success "Unit tests passed"
    fi
fi

# Integration Tests
if [ "$INTEGRATION_TESTS" = true ]; then
    print_status "Running integration tests..."
    if ! pytest tests/integration/ $PYTEST_ARGS --cov-append; then
        print_error "Integration tests failed"
        EXIT_CODE=1
    else
        print_success "Integration tests passed"
    fi
fi

# Security Tests
if [ "$SECURITY_TESTS" = true ]; then
    print_status "Running security tests..."
    if ! pytest tests/security/ $PYTEST_ARGS --cov-append; then
        print_error "Security tests failed"
        EXIT_CODE=1
    else
        print_success "Security tests passed"
    fi
fi

# Performance Tests
if [ "$PERFORMANCE_TESTS" = true ]; then
    print_status "Running performance tests..."
    if ! pytest tests/ -m performance $PYTEST_ARGS --cov-append; then
        print_error "Performance tests failed"
        EXIT_CODE=1
    else
        print_success "Performance tests passed"
    fi
fi

# Generate final coverage report
if [ "$COVERAGE" = true ] && [ $EXIT_CODE -eq 0 ]; then
    print_status "Generating coverage report..."
    
    if [ -f "coverage.xml" ]; then
        coverage report --show-missing
        
        # Check if HTML coverage report was generated
        if [ -d "htmlcov" ]; then
            print_success "HTML coverage report generated in htmlcov/"
            print_status "Open htmlcov/index.html in your browser to view the detailed report"
        fi
        
        print_success "XML coverage report generated: coverage.xml"
    fi
fi

# Final status
echo ""
echo "========================================="
if [ $EXIT_CODE -eq 0 ]; then
    print_success "All authentication tests completed successfully!"
    
    if [ "$COVERAGE" = true ]; then
        echo ""
        print_status "Coverage reports generated:"
        echo "  - HTML: htmlcov/index.html"
        echo "  - XML: coverage.xml"
        echo "  - Terminal output above"
        echo ""
        print_status "Coverage threshold: $COVERAGE_MIN%"
    fi
    
    echo ""
    print_status "Test Summary:"
    [ "$UNIT_TESTS" = true ] && echo "  ✅ Unit tests"
    [ "$INTEGRATION_TESTS" = true ] && echo "  ✅ Integration tests"
    [ "$SECURITY_TESTS" = true ] && echo "  ✅ Security tests"
    [ "$PERFORMANCE_TESTS" = true ] && echo "  ✅ Performance tests"
else
    print_error "Some tests failed. Please check the output above."
    echo ""
    print_status "To run specific test types:"
    echo "  $0 --unit-only         # Run only unit tests"
    echo "  $0 --integration-only  # Run only integration tests"
    echo "  $0 --security-only     # Run only security tests"
    echo "  $0 --verbose           # Get more detailed output"
fi
echo "========================================="

exit $EXIT_CODE