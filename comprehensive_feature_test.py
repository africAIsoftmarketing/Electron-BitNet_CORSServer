#!/usr/bin/env python3
"""
Comprehensive Feature Validation Test
Tests all specific features mentioned in the review request
"""

import requests
import json
import sys
import time
import subprocess
import os
from datetime import datetime
import signal

class FeatureValidationTester:
    def __init__(self):
        self.base_url = "http://localhost:3000"
        self.server_process = None
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []
        self.failed_features = []

    def log_test(self, test_name, success, message="", details=None):
        """Log test result"""
        self.tests_run += 1
        if success:
            self.tests_passed += 1
            status = "✅ PASS"
        else:
            status = "❌ FAIL"
            self.failed_features.append(test_name)
        
        result = {
            "test": test_name,
            "status": "PASS" if success else "FAIL",
            "message": message,
            "details": details or {}
        }
        self.test_results.append(result)
        print(f"{status} - {test_name}: {message}")
        return success

    def start_test_server(self):
        """Start test server"""
        print("\n🚀 Starting comprehensive feature validation server...")
        
        try:
            self.server_process = subprocess.Popen(
                ['node', '/app/test_api_key_server.js'],
                cwd='/app',
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                preexec_fn=os.setsid
            )
            
            time.sleep(4)
            
            if self.server_process.poll() is not None:
                stdout, stderr = self.server_process.communicate()
                return self.log_test("Server Startup", False, f"Server failed to start. stderr: {stderr.decode()}")
            
            return self.log_test("Server Startup", True, "Validation server started successfully")
            
        except Exception as e:
            return self.log_test("Server Startup", False, f"Error starting server: {str(e)}")

    def stop_test_server(self):
        """Stop the test server"""
        if self.server_process:
            try:
                os.killpg(os.getpgid(self.server_process.pid), signal.SIGINT)
                self.server_process.wait(timeout=10)
                self.log_test("Server Shutdown", True, "Server stopped successfully")
            except subprocess.TimeoutExpired:
                os.killpg(os.getpgid(self.server_process.pid), signal.SIGKILL)
                self.log_test("Server Shutdown", True, "Server force-killed")
            except Exception as e:
                self.log_test("Server Shutdown", False, f"Error stopping server: {str(e)}")
            finally:
                self.server_process = None

    def control_api_call(self, endpoint, method='GET', data=None):
        """Make a call to the control API"""
        url = f"http://localhost:3001{endpoint}"
        try:
            if method == 'POST':
                response = requests.post(url, json=data or {}, timeout=5)
            else:
                response = requests.get(url, timeout=5)
            
            if response.status_code == 200:
                return response.json()
            else:
                return {"success": False, "error": f"HTTP {response.status_code}"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def validate_feature_1_generateApiKey_creates_key_starting_with_bitnet(self):
        """Feature: generateApiKey() creates key starting with 'bitnet_'"""
        print("\n🔑 Feature 1: generateApiKey() creates key starting with 'bitnet_'")
        
        result = self.control_api_call('/test/generate-api-key', 'POST')
        
        if not result['success']:
            return self.log_test("generateApiKey() function", False, f"Function call failed: {result.get('error')}")
        
        api_key = result['apiKey']
        
        if not api_key.startswith('bitnet_'):
            return self.log_test("generateApiKey() key prefix", False, f"Key doesn't start with 'bitnet_': {api_key}")
        
        return self.log_test("generateApiKey() creates key starting with 'bitnet_'", True, f"Generated: {api_key[:20]}...")

    def validate_feature_2_setApiKeyEnabled_true_enables_auth_and_generates_key(self):
        """Feature: setApiKeyEnabled(true) enables auth and generates key if none exists"""
        print("\n🔐 Feature 2: setApiKeyEnabled(true) enables auth and generates key if none exists")
        
        # First disable to ensure clean state
        self.control_api_call('/test/set-api-key-enabled', 'POST', {'enabled': False})
        
        # Clear any existing key by setting empty
        self.control_api_call('/test/set-api-key', 'POST', {'key': ''})
        
        # Now enable - should auto-generate key
        result = self.control_api_call('/test/set-api-key-enabled', 'POST', {'enabled': True})
        
        if not result['success']:
            return self.log_test("setApiKeyEnabled(true) function", False, f"Function failed: {result.get('error')}")
        
        if not result['result'].get('enabled'):
            return self.log_test("setApiKeyEnabled(true) auth enabled", False, "Auth not enabled")
        
        if not result['result'].get('apiKey'):
            return self.log_test("setApiKeyEnabled(true) key generated", False, "Key not auto-generated")
        
        if not result['result']['apiKey'].startswith('bitnet_'):
            return self.log_test("setApiKeyEnabled(true) key format", False, "Generated key doesn't start with 'bitnet_'")
        
        return self.log_test("setApiKeyEnabled(true) enables auth and generates key", True, 
                           f"Auth enabled, key generated: {result['result']['apiKey'][:20]}...")

    def validate_feature_3_regenerateApiKey_creates_new_unique_key(self):
        """Feature: regenerateApiKey() creates new unique key"""
        print("\n🔄 Feature 3: regenerateApiKey() creates new unique key")
        
        # Enable auth to ensure we have a key
        self.control_api_call('/test/set-api-key-enabled', 'POST', {'enabled': True})
        
        # Get initial key
        status_result = self.control_api_call('/test/server-status')
        if not status_result['success']:
            return self.log_test("regenerateApiKey() get initial key", False, "Could not get initial key")
        
        initial_key = status_result['status']['apiKey']
        
        # Regenerate key
        result = self.control_api_call('/test/regenerate-api-key', 'POST')
        
        if not result['success']:
            return self.log_test("regenerateApiKey() function", False, f"Function failed: {result.get('error')}")
        
        new_key = result['apiKey']
        
        if new_key == initial_key:
            return self.log_test("regenerateApiKey() uniqueness", False, "New key is same as old key")
        
        if not new_key.startswith('bitnet_'):
            return self.log_test("regenerateApiKey() format", False, "New key doesn't start with 'bitnet_'")
        
        return self.log_test("regenerateApiKey() creates new unique key", True, 
                           f"New key: {new_key[:20]}..., Old: {initial_key[:20]}...")

    def validate_feature_4_setApiKey_allows_setting_custom_key(self):
        """Feature: setApiKey() allows setting custom key"""
        print("\n🎯 Feature 4: setApiKey() allows setting custom key")
        
        custom_key = "my_custom_test_key_123456"
        
        result = self.control_api_call('/test/set-api-key', 'POST', {'key': custom_key})
        
        if not result['success']:
            return self.log_test("setApiKey() function", False, f"Function failed: {result.get('error')}")
        
        if result['apiKey'] != custom_key:
            return self.log_test("setApiKey() custom key", False, f"Expected {custom_key}, got {result['apiKey']}")
        
        # Verify it's persisted
        status_result = self.control_api_call('/test/server-status')
        if not status_result['success'] or status_result['status']['apiKey'] != custom_key:
            return self.log_test("setApiKey() persistence", False, "Custom key not persisted")
        
        return self.log_test("setApiKey() allows setting custom key", True, f"Custom key set: {custom_key}")

    def validate_feature_5_GET_health_works_without_auth_when_auth_enabled(self):
        """Feature: GET /health works without auth even when auth is enabled"""
        print("\n🏥 Feature 5: GET /health works without auth even when auth is enabled")
        
        # Enable auth
        self.control_api_call('/test/set-api-key-enabled', 'POST', {'enabled': True})
        
        try:
            response = requests.get(f"{self.base_url}/health", timeout=5)
            
            if response.status_code != 200:
                return self.log_test("GET /health without auth when auth enabled", False, 
                                   f"Expected 200, got {response.status_code}")
            
            data = response.json()
            if data.get('status') != 'ok':
                return self.log_test("GET /health response content", False, "Health should return status 'ok'")
            
            if not data.get('authEnabled'):
                return self.log_test("GET /health auth status", False, "Health should report authEnabled=true")
            
        except Exception as e:
            return self.log_test("GET /health without auth when auth enabled", False, f"Request failed: {str(e)}")
        
        return self.log_test("GET /health works without auth when auth enabled", True, "Health endpoint bypasses auth correctly")

    def validate_feature_6_GET_info_returns_401_without_auth_when_auth_enabled(self):
        """Feature: GET /info returns 401 without auth when auth enabled"""
        print("\n📋 Feature 6: GET /info returns 401 without auth when auth enabled")
        
        # Enable auth
        self.control_api_call('/test/set-api-key-enabled', 'POST', {'enabled': True})
        
        try:
            response = requests.get(f"{self.base_url}/info", timeout=5)
            
            if response.status_code != 401:
                return self.log_test("GET /info 401 without auth", False, 
                                   f"Expected 401, got {response.status_code}")
            
            data = response.json()
            if 'error' not in data or data['error'] != 'Unauthorized':
                return self.log_test("GET /info 401 error message", False, "Should return Unauthorized error")
            
        except Exception as e:
            return self.log_test("GET /info 401 without auth", False, f"Request failed: {str(e)}")
        
        return self.log_test("GET /info returns 401 without auth when auth enabled", True, "Info endpoint requires auth correctly")

    def validate_feature_7_GET_info_returns_403_with_wrong_Bearer_token(self):
        """Feature: GET /info returns 403 with wrong Bearer token"""
        print("\n🚫 Feature 7: GET /info returns 403 with wrong Bearer token")
        
        # Enable auth
        self.control_api_call('/test/set-api-key-enabled', 'POST', {'enabled': True})
        
        try:
            headers = {'Authorization': 'Bearer wrong_token_12345'}
            response = requests.get(f"{self.base_url}/info", headers=headers, timeout=5)
            
            if response.status_code != 403:
                return self.log_test("GET /info 403 with wrong token", False, 
                                   f"Expected 403, got {response.status_code}")
            
            data = response.json()
            if 'error' not in data or data['error'] != 'Forbidden':
                return self.log_test("GET /info 403 error message", False, "Should return Forbidden error")
            
        except Exception as e:
            return self.log_test("GET /info 403 with wrong token", False, f"Request failed: {str(e)}")
        
        return self.log_test("GET /info returns 403 with wrong Bearer token", True, "Info endpoint rejects invalid tokens correctly")

    def validate_feature_8_POST_generate_returns_401_without_auth_when_auth_enabled(self):
        """Feature: POST /generate returns 401 without auth when auth enabled"""
        print("\n⚡ Feature 8: POST /generate returns 401 without auth when auth enabled")
        
        # Enable auth
        self.control_api_call('/test/set-api-key-enabled', 'POST', {'enabled': True})
        
        try:
            response = requests.post(f"{self.base_url}/generate", json={"prompt": "test"}, timeout=5)
            
            if response.status_code != 401:
                return self.log_test("POST /generate 401 without auth", False, 
                                   f"Expected 401, got {response.status_code}")
            
            data = response.json()
            if 'error' not in data or data['error'] != 'Unauthorized':
                return self.log_test("POST /generate 401 error message", False, "Should return Unauthorized error")
            
        except Exception as e:
            return self.log_test("POST /generate 401 without auth", False, f"Request failed: {str(e)}")
        
        return self.log_test("POST /generate returns 401 without auth when auth enabled", True, "Generate endpoint requires auth correctly")

    def validate_feature_9_all_endpoints_work_with_valid_Bearer_token(self):
        """Feature: All endpoints work with valid Bearer token"""
        print("\n✅ Feature 9: All endpoints work with valid Bearer token")
        
        # Enable auth and get key
        self.control_api_call('/test/set-api-key-enabled', 'POST', {'enabled': True})
        status_result = self.control_api_call('/test/server-status')
        api_key = status_result['status']['apiKey']
        
        headers = {'Authorization': f'Bearer {api_key}'}
        
        # Test /health (should work)
        try:
            response = requests.get(f"{self.base_url}/health", headers=headers, timeout=5)
            if response.status_code != 200:
                return self.log_test("Valid token /health", False, f"Expected 200, got {response.status_code}")
        except Exception as e:
            return self.log_test("Valid token /health", False, f"Request failed: {str(e)}")
        
        # Test /info (should work)
        try:
            response = requests.get(f"{self.base_url}/info", headers=headers, timeout=5)
            if response.status_code != 200:
                return self.log_test("Valid token /info", False, f"Expected 200, got {response.status_code}")
        except Exception as e:
            return self.log_test("Valid token /info", False, f"Request failed: {str(e)}")
        
        # Test /generate (should work, even if returns 503 for no model)
        try:
            response = requests.post(f"{self.base_url}/generate", json={"prompt": "test"}, headers=headers, timeout=5)
            if response.status_code not in [200, 503]:  # 503 is expected when no model loaded
                return self.log_test("Valid token /generate", False, f"Expected 200 or 503, got {response.status_code}")
        except Exception as e:
            return self.log_test("Valid token /generate", False, f"Request failed: {str(e)}")
        
        return self.log_test("All endpoints work with valid Bearer token", True, "All endpoints accept valid Bearer tokens")

    def validate_feature_10_when_auth_disabled_no_token_required(self):
        """Feature: When auth disabled, no token required"""
        print("\n🔓 Feature 10: When auth disabled, no token required")
        
        # Disable auth
        self.control_api_call('/test/set-api-key-enabled', 'POST', {'enabled': False})
        
        # Test all endpoints without auth headers
        endpoints = [
            ("GET", "/health"),
            ("GET", "/info"),
            ("POST", "/generate", {"prompt": "test"})
        ]
        
        for method, endpoint, *data in endpoints:
            try:
                if method == "GET":
                    response = requests.get(f"{self.base_url}{endpoint}", timeout=5)
                else:
                    response = requests.post(f"{self.base_url}{endpoint}", json=data[0] if data else {}, timeout=5)
                
                # Should work (200) or return business logic errors (400, 503) but not auth errors (401, 403)
                if response.status_code in [401, 403]:
                    return self.log_test(f"No auth required {method} {endpoint}", False, 
                                       f"Unexpected auth error {response.status_code} when auth disabled")
                
            except Exception as e:
                return self.log_test(f"No auth required {method} {endpoint}", False, f"Request failed: {str(e)}")
        
        return self.log_test("When auth disabled, no token required", True, "All endpoints accessible without auth when disabled")

    def run_all_feature_validations(self):
        """Run all feature validation tests"""
        print("🎯 Starting Comprehensive Feature Validation")
        print("=" * 70)
        
        if not self.start_test_server():
            return 1
        
        time.sleep(2)
        
        # Test all features from the review request
        self.validate_feature_1_generateApiKey_creates_key_starting_with_bitnet()
        self.validate_feature_2_setApiKeyEnabled_true_enables_auth_and_generates_key()
        self.validate_feature_3_regenerateApiKey_creates_new_unique_key()
        self.validate_feature_4_setApiKey_allows_setting_custom_key()
        self.validate_feature_5_GET_health_works_without_auth_when_auth_enabled()
        self.validate_feature_6_GET_info_returns_401_without_auth_when_auth_enabled()
        self.validate_feature_7_GET_info_returns_403_with_wrong_Bearer_token()
        self.validate_feature_8_POST_generate_returns_401_without_auth_when_auth_enabled()
        self.validate_feature_9_all_endpoints_work_with_valid_Bearer_token()
        self.validate_feature_10_when_auth_disabled_no_token_required()
        
        self.stop_test_server()
        
        # Print comprehensive summary
        print("\n" + "=" * 70)
        print(f"📊 Feature Validation Summary: {self.tests_passed}/{self.tests_run} tests passed")
        
        if self.failed_features:
            print(f"❌ Failed Features: {', '.join(self.failed_features)}")
        
        if self.tests_passed == self.tests_run:
            print("🎉 All requested features validated successfully!")
            return 0
        else:
            print("❌ Some feature validations failed!")
            return 1

    def get_test_report(self):
        """Get detailed test report"""
        return {
            "summary": f"Comprehensive feature validation completed. {self.tests_passed}/{self.tests_run} tests passed.",
            "total_tests": self.tests_run,
            "passed_tests": self.tests_passed,
            "failed_tests": self.tests_run - self.tests_passed,
            "failed_features": self.failed_features,
            "test_results": self.test_results,
            "timestamp": datetime.now().isoformat()
        }

def main():
    """Main test runner"""
    tester = FeatureValidationTester()
    
    try:
        exit_code = tester.run_all_feature_validations()
        
        # Save detailed report
        report = tester.get_test_report()
        with open('/app/test_reports/feature_validation_results.json', 'w') as f:
            json.dump(report, f, indent=2)
        
        return exit_code
        
    except KeyboardInterrupt:
        print("\n⏹️ Tests interrupted by user")
        tester.stop_test_server()
        return 1
    except Exception as e:
        print(f"\n💥 Unexpected error: {str(e)}")
        tester.stop_test_server()
        return 1

if __name__ == "__main__":
    sys.exit(main())