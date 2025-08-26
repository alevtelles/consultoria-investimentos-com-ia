#!/usr/bin/env python3
"""
Integration Test Validation Script
Validates the complete system integration before running comprehensive tests.
"""

import sys
import os
import requests
import json
import time
import subprocess
from typing import Dict, List, Tuple, Optional
from datetime import datetime
import psutil


class IntegrationValidator:
    """Validates system integration components"""
    
    def __init__(self):
        self.backend_url = "http://localhost:8000"
        self.frontend_url = "http://localhost:3001"
        self.results = {
            "backend_health": False,
            "database_connection": False,
            "api_endpoints": [],
            "authentication_flow": False,
            "frontend_backend_integration": False,
            "error_handling": False,
            "performance_baseline": {}
        }
        self.test_user_email = "validation@test.com"
        self.test_user_password = "ValidationTest123!"
    
    def print_status(self, message: str, status: str = "info"):
        """Print colored status messages"""
        colors = {
            "info": "\033[0;34m",     # Blue
            "success": "\033[0;32m",   # Green
            "warning": "\033[1;33m",   # Yellow
            "error": "\033[0;31m",     # Red
            "reset": "\033[0m"         # Reset
        }
        
        symbols = {
            "info": "▶",
            "success": "✅",
            "warning": "⚠️",
            "error": "❌"
        }
        
        color = colors.get(status, colors["info"])
        symbol = symbols.get(status, symbols["info"])
        reset = colors["reset"]
        
        print(f"{color}{symbol} {message}{reset}")
    
    def check_backend_health(self) -> bool:
        """Check if backend API is running and healthy"""
        self.print_status("Checking backend health...")
        
        try:
            response = requests.get(f"{self.backend_url}/health", timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if data.get("api") == "OK" and data.get("database") == "OK":
                    self.print_status("Backend is healthy", "success")
                    self.results["backend_health"] = True
                    self.results["database_connection"] = True
                    return True
                else:
                    self.print_status("Backend health check failed", "error")
                    return False
            else:
                self.print_status(f"Backend health check returned {response.status_code}", "error")
                return False
                
        except requests.exceptions.ConnectionError:
            self.print_status("Cannot connect to backend API", "error")
            self.print_status("Make sure the backend is running on http://localhost:8000", "warning")
            return False
        except Exception as e:
            self.print_status(f"Backend health check error: {str(e)}", "error")
            return False
    
    def check_api_endpoints(self) -> bool:
        """Check availability of critical API endpoints"""
        self.print_status("Checking API endpoints...")
        
        endpoints_to_check = [
            ("GET", "/", "Root endpoint"),
            ("GET", "/health", "Health check"),
            ("GET", "/docs", "API documentation"),
            ("GET", "/openapi.json", "OpenAPI schema"),
        ]
        
        all_endpoints_ok = True
        
        for method, endpoint, description in endpoints_to_check:
            try:
                if method == "GET":
                    response = requests.get(f"{self.backend_url}{endpoint}", timeout=5)
                
                if response.status_code == 200:
                    self.results["api_endpoints"].append({
                        "endpoint": endpoint,
                        "status": "OK",
                        "response_time": response.elapsed.total_seconds()
                    })
                    self.print_status(f"{description}: OK", "success")
                else:
                    self.results["api_endpoints"].append({
                        "endpoint": endpoint,
                        "status": f"Error {response.status_code}",
                        "response_time": response.elapsed.total_seconds()
                    })
                    self.print_status(f"{description}: Error {response.status_code}", "error")
                    all_endpoints_ok = False
                    
            except Exception as e:
                self.results["api_endpoints"].append({
                    "endpoint": endpoint,
                    "status": f"Exception: {str(e)}",
                    "response_time": None
                })
                self.print_status(f"{description}: Exception - {str(e)}", "error")
                all_endpoints_ok = False
        
        return all_endpoints_ok
    
    def test_authentication_flow(self) -> bool:
        """Test complete authentication flow"""
        self.print_status("Testing authentication flow...")
        
        try:
            # Step 1: Register a test user
            self.print_status("1. Testing user registration...")
            register_data = {
                "nome": "Validation Test User",
                "email": self.test_user_email,
                "password": self.test_user_password,
                "telefone": "(11) 99999-9999",
                "renda_mensal": 5000.0,
                "perfil_risco": "moderado"
            }
            
            # Clean up any existing test user first
            try:
                self._cleanup_test_user()
            except:
                pass  # Ignore cleanup errors
            
            register_response = requests.post(
                f"{self.backend_url}/auth/register",
                json=register_data,
                timeout=10
            )
            
            if register_response.status_code != 201:
                self.print_status(f"Registration failed: {register_response.status_code}", "error")
                if register_response.status_code == 400:
                    detail = register_response.json().get("detail", "")
                    if "email" in detail.lower():
                        self.print_status("Test user already exists, attempting login", "warning")
                        # Try to login with existing user
                        return self._test_existing_user_login()
                return False
            
            auth_data = register_response.json()
            access_token = auth_data["access_token"]
            refresh_token = auth_data["refresh_token"]
            
            self.print_status("Registration successful", "success")
            
            # Step 2: Test protected endpoint access
            self.print_status("2. Testing protected endpoint access...")
            headers = {"Authorization": f"Bearer {access_token}"}
            
            me_response = requests.get(
                f"{self.backend_url}/auth/me",
                headers=headers,
                timeout=10
            )
            
            if me_response.status_code != 200:
                self.print_status(f"Protected endpoint failed: {me_response.status_code}", "error")
                return False
            
            user_info = me_response.json()
            if user_info["email"] != self.test_user_email:
                self.print_status("User info mismatch", "error")
                return False
            
            self.print_status("Protected endpoint access successful", "success")
            
            # Step 3: Test token refresh
            self.print_status("3. Testing token refresh...")
            refresh_data = {"refresh_token": refresh_token}
            
            refresh_response = requests.post(
                f"{self.backend_url}/auth/refresh",
                json=refresh_data,
                timeout=10
            )
            
            if refresh_response.status_code != 200:
                self.print_status(f"Token refresh failed: {refresh_response.status_code}", "error")
                return False
            
            new_tokens = refresh_response.json()
            if "access_token" not in new_tokens:
                self.print_status("New access token not received", "error")
                return False
            
            self.print_status("Token refresh successful", "success")
            
            # Step 4: Test login with credentials
            self.print_status("4. Testing login with credentials...")
            login_data = {
                "username": self.test_user_email,
                "password": self.test_user_password
            }
            
            login_response = requests.post(
                f"{self.backend_url}/auth/login",
                data=login_data,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                timeout=10
            )
            
            if login_response.status_code != 200:
                self.print_status(f"Login failed: {login_response.status_code}", "error")
                return False
            
            login_result = login_response.json()
            if "access_token" not in login_result:
                self.print_status("Access token not received from login", "error")
                return False
            
            self.print_status("Login successful", "success")
            
            # Step 5: Test logout
            self.print_status("5. Testing logout...")
            logout_response = requests.post(
                f"{self.backend_url}/auth/logout",
                headers={"Authorization": f"Bearer {login_result['access_token']}"},
                timeout=10
            )
            
            if logout_response.status_code != 200:
                self.print_status(f"Logout failed: {logout_response.status_code}", "error")
                return False
            
            self.print_status("Logout successful", "success")
            
            self.results["authentication_flow"] = True
            return True
            
        except Exception as e:
            self.print_status(f"Authentication flow error: {str(e)}", "error")
            return False
        
        finally:
            # Clean up test user
            try:
                self._cleanup_test_user()
            except:
                pass
    
    def _test_existing_user_login(self) -> bool:
        """Test login with existing user"""
        try:
            login_data = {
                "username": self.test_user_email,
                "password": self.test_user_password
            }
            
            login_response = requests.post(
                f"{self.backend_url}/auth/login",
                data=login_data,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                timeout=10
            )
            
            if login_response.status_code == 200:
                self.print_status("Login with existing user successful", "success")
                self.results["authentication_flow"] = True
                return True
            else:
                self.print_status(f"Login with existing user failed: {login_response.status_code}", "error")
                return False
                
        except Exception as e:
            self.print_status(f"Existing user login error: {str(e)}", "error")
            return False
    
    def _cleanup_test_user(self):
        """Clean up test user"""
        # This would require admin access or direct database manipulation
        # For now, we'll just ignore cleanup errors
        pass
    
    def test_error_handling(self) -> bool:
        """Test error handling scenarios"""
        self.print_status("Testing error handling...")
        
        test_cases = [
            {
                "name": "Invalid login credentials",
                "method": "POST",
                "url": "/auth/login",
                "data": {"username": "invalid@test.com", "password": "wrongpassword"},
                "headers": {"Content-Type": "application/x-www-form-urlencoded"},
                "expected_status": 401
            },
            {
                "name": "Invalid JWT token",
                "method": "GET",
                "url": "/auth/me",
                "headers": {"Authorization": "Bearer invalid_token"},
                "expected_status": 401
            },
            {
                "name": "Missing required fields",
                "method": "POST",
                "url": "/auth/register",
                "json": {"nome": "Test"},  # Missing email and password
                "expected_status": 422
            },
            {
                "name": "Malformed JSON",
                "method": "POST",
                "url": "/auth/register",
                "data": '{"invalid": json}',
                "headers": {"Content-Type": "application/json"},
                "expected_status": 422
            }
        ]
        
        all_tests_passed = True
        
        for test_case in test_cases:
            try:
                self.print_status(f"Testing: {test_case['name']}")
                
                kwargs = {"timeout": 5}
                if "headers" in test_case:
                    kwargs["headers"] = test_case["headers"]
                if "json" in test_case:
                    kwargs["json"] = test_case["json"]
                elif "data" in test_case:
                    kwargs["data"] = test_case["data"]
                
                if test_case["method"] == "GET":
                    response = requests.get(f"{self.backend_url}{test_case['url']}", **kwargs)
                elif test_case["method"] == "POST":
                    response = requests.post(f"{self.backend_url}{test_case['url']}", **kwargs)
                
                if response.status_code == test_case["expected_status"]:
                    self.print_status(f"✓ {test_case['name']}", "success")
                else:
                    self.print_status(f"✗ {test_case['name']}: Expected {test_case['expected_status']}, got {response.status_code}", "error")
                    all_tests_passed = False
                    
            except Exception as e:
                self.print_status(f"✗ {test_case['name']}: Exception - {str(e)}", "error")
                all_tests_passed = False
        
        self.results["error_handling"] = all_tests_passed
        return all_tests_passed
    
    def measure_performance_baseline(self) -> Dict:
        """Measure basic performance metrics"""
        self.print_status("Measuring performance baseline...")
        
        performance_data = {}
        
        # Test endpoint response times
        endpoints = ["/", "/health", "/docs"]
        
        for endpoint in endpoints:
            try:
                times = []
                for _ in range(5):  # 5 requests per endpoint
                    start_time = time.time()
                    response = requests.get(f"{self.backend_url}{endpoint}", timeout=10)
                    end_time = time.time()
                    
                    if response.status_code == 200:
                        times.append(end_time - start_time)
                
                if times:
                    performance_data[endpoint] = {
                        "avg_response_time": sum(times) / len(times),
                        "min_response_time": min(times),
                        "max_response_time": max(times),
                        "requests_tested": len(times)
                    }
                    
                    avg_time = performance_data[endpoint]["avg_response_time"]
                    self.print_status(f"{endpoint}: {avg_time:.3f}s avg", "success" if avg_time < 1.0 else "warning")
                
            except Exception as e:
                self.print_status(f"Performance test failed for {endpoint}: {str(e)}", "error")
        
        self.results["performance_baseline"] = performance_data
        return performance_data
    
    def check_frontend_availability(self) -> bool:
        """Check if frontend is available (optional)"""
        self.print_status("Checking frontend availability...")
        
        try:
            response = requests.get(self.frontend_url, timeout=5)
            if response.status_code == 200:
                self.print_status("Frontend is available", "success")
                return True
            else:
                self.print_status(f"Frontend returned {response.status_code}", "warning")
                return False
        except requests.exceptions.ConnectionError:
            self.print_status("Frontend not available (this is optional)", "warning")
            return False
        except Exception as e:
            self.print_status(f"Frontend check error: {str(e)}", "warning")
            return False
    
    def check_system_resources(self) -> Dict:
        """Check system resource usage"""
        self.print_status("Checking system resources...")
        
        try:
            cpu_percent = psutil.cpu_percent(interval=1)
            memory = psutil.virtual_memory()
            disk = psutil.disk_usage('/')
            
            resources = {
                "cpu_percent": cpu_percent,
                "memory_percent": memory.percent,
                "memory_available_gb": memory.available / (1024**3),
                "disk_free_gb": disk.free / (1024**3),
                "disk_percent": (disk.used / disk.total) * 100
            }
            
            self.print_status(f"CPU: {cpu_percent:.1f}%", "success" if cpu_percent < 80 else "warning")
            self.print_status(f"Memory: {memory.percent:.1f}%", "success" if memory.percent < 80 else "warning")
            self.print_status(f"Disk: {resources['disk_percent']:.1f}%", "success" if resources['disk_percent'] < 90 else "warning")
            
            return resources
            
        except Exception as e:
            self.print_status(f"Resource check error: {str(e)}", "error")
            return {}
    
    def run_validation(self) -> bool:
        """Run complete validation suite"""
        self.print_status("=" * 50)
        self.print_status("STARTING INTEGRATION VALIDATION", "info")
        self.print_status("=" * 50)
        
        validation_start_time = time.time()
        
        # System resource check
        system_resources = self.check_system_resources()
        
        # Backend health check (critical)
        if not self.check_backend_health():
            self.print_status("Backend health check failed - stopping validation", "error")
            return False
        
        # API endpoints check
        api_endpoints_ok = self.check_api_endpoints()
        
        # Authentication flow test
        auth_flow_ok = self.test_authentication_flow()
        
        # Error handling test
        error_handling_ok = self.test_error_handling()
        
        # Performance baseline
        performance_data = self.measure_performance_baseline()
        
        # Frontend check (optional)
        frontend_available = self.check_frontend_availability()
        
        validation_end_time = time.time()
        validation_duration = validation_end_time - validation_start_time
        
        # Results summary
        self.print_status("=" * 50)
        self.print_status("VALIDATION RESULTS", "info")
        self.print_status("=" * 50)
        
        self.print_status(f"Backend Health: {'✓' if self.results['backend_health'] else '✗'}")
        self.print_status(f"Database Connection: {'✓' if self.results['database_connection'] else '✗'}")
        self.print_status(f"API Endpoints: {'✓' if api_endpoints_ok else '✗'}")
        self.print_status(f"Authentication Flow: {'✓' if auth_flow_ok else '✗'}")
        self.print_status(f"Error Handling: {'✓' if error_handling_ok else '✗'}")
        self.print_status(f"Frontend Available: {'✓' if frontend_available else '○'} (optional)")
        
        self.print_status(f"Validation completed in {validation_duration:.2f} seconds")
        
        # Overall success criteria
        critical_tests_passed = (
            self.results['backend_health'] and
            self.results['database_connection'] and
            api_endpoints_ok and
            auth_flow_ok
        )
        
        if critical_tests_passed:
            self.print_status("🎉 INTEGRATION VALIDATION PASSED", "success")
            self.print_status("System is ready for comprehensive testing!", "success")
            return True
        else:
            self.print_status("❌ INTEGRATION VALIDATION FAILED", "error")
            self.print_status("Please fix the issues above before running tests", "error")
            return False
    
    def generate_report(self) -> str:
        """Generate validation report"""
        report = {
            "validation_timestamp": datetime.now().isoformat(),
            "results": self.results,
            "summary": {
                "backend_healthy": self.results["backend_health"],
                "database_connected": self.results["database_connection"],
                "authentication_working": self.results["authentication_flow"],
                "error_handling_working": self.results["error_handling"],
                "total_api_endpoints_tested": len(self.results["api_endpoints"]),
                "performance_baseline_collected": bool(self.results["performance_baseline"])
            }
        }
        
        return json.dumps(report, indent=2)


def main():
    """Main validation function"""
    print("🔧 Integration Test Validation")
    print("This script validates system integration before running comprehensive tests.\n")
    
    validator = IntegrationValidator()
    
    try:
        success = validator.run_validation()
        
        # Generate report
        report = validator.generate_report()
        
        # Save report to file
        with open("integration_validation_report.json", "w") as f:
            f.write(report)
        
        print(f"\nValidation report saved to: integration_validation_report.json")
        
        if success:
            print("\n🚀 You can now run the comprehensive test suite:")
            print("   ./scripts/run-tests.sh")
            print("   or")
            print("   make test")
            sys.exit(0)
        else:
            print("\n💡 Next steps:")
            print("1. Make sure the backend is running: python -m uvicorn main:app --reload")
            print("2. Check database connection")
            print("3. Re-run this validation script")
            sys.exit(1)
    
    except KeyboardInterrupt:
        print("\n\nValidation interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\nUnexpected error during validation: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()