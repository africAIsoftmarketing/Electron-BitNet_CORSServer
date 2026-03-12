#!/usr/bin/env python3
"""
Edge Case Tests for API Key Authentication
Additional comprehensive tests for authentication edge cases
"""

import requests
import json
import sys
import time
import subprocess
import os
from datetime import datetime
import signal

class ApiKeyEdgeCaseTester:
    def __init__(self):
        self.base_url = "http://localhost:3000"
        self.server_process = None
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []

    def log_test(self, test_name, success, message="", details=None):
        """Log test result"""
        self.tests_run += 1
        if success:
            self.tests_passed += 1
            status = "✅ PASS"
        else:
            status = "❌ FAIL"
        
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
        """Start test server using the existing test script"""
        print("\n🚀 Starting test HTTP server for edge case tests...")
        
        try:
            # Use the existing test server script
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
            
            return self.log_test("Server Startup", True, "Test server started successfully")
            
        except Exception as e:
            return self.log_test("Server Startup", False, f"Error starting server: {str(e)}")

    def stop_test_server(self):
        """Stop the test HTTP server"""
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

    def test_invalid_auth_formats(self):
        """Test various invalid Authorization header formats"""
        print("\n🔍 Testing invalid Authorization header formats...")
        
        # Enable auth first
        self.control_api_call('/test/set-api-key-enabled', 'POST', {'enabled': True})
        
        invalid_headers = [
            {"Authorization": "InvalidFormat"},  # No Bearer prefix
            {"Authorization": "bearer validkey"},  # lowercase bearer
            {"Authorization": "Bearer"},  # Missing token
            {"Authorization": "Bearer "},  # Empty token
            {"Authorization": "Basic dGVzdDp0ZXN0"},  # Basic auth instead of Bearer
            {"Authorization": "Bearer token with spaces"},  # Token with spaces
            {"Authorization": "Bearer token1 token2"},  # Multiple tokens
        ]
        
        for i, headers in enumerate(invalid_headers):
            try:
                response = requests.get(f"{self.base_url}/info", headers=headers, timeout=5)
                
                if response.status_code != 401:
                    return self.log_test(f"Invalid Auth Format {i+1}", False, 
                                       f"Expected 401 for {headers['Authorization']}, got {response.status_code}")
                
                data = response.json()
                if 'error' not in data or data['error'] != 'Unauthorized':
                    return self.log_test(f"Invalid Auth Format {i+1} Message", False, 
                                       "Should return Unauthorized error")
                
            except Exception as e:
                return self.log_test(f"Invalid Auth Format {i+1}", False, f"Request failed: {str(e)}")
        
        self.log_test("Invalid Auth Formats", True, "All invalid auth formats properly rejected with 401")
        return True

    def test_case_sensitivity(self):
        """Test case sensitivity of Bearer token"""
        print("\n🔤 Testing Bearer token case sensitivity...")
        
        # Enable auth and get key
        self.control_api_call('/test/set-api-key-enabled', 'POST', {'enabled': True})
        status_result = self.control_api_call('/test/server-status')
        api_key = status_result['status']['apiKey']
        
        # Test with correct case (should work)
        try:
            headers = {'Authorization': f'Bearer {api_key}'}
            response = requests.get(f"{self.base_url}/info", headers=headers, timeout=5)
            
            if response.status_code != 200:
                return self.log_test("Correct Case Token", False, f"Expected 200, got {response.status_code}")
            
        except Exception as e:
            return self.log_test("Correct Case Token", False, f"Request failed: {str(e)}")
        
        # Test with uppercase key (should fail if implementation is case-sensitive)
        try:
            headers = {'Authorization': f'Bearer {api_key.upper()}'}
            response = requests.get(f"{self.base_url}/info", headers=headers, timeout=5)
            
            if response.status_code != 403:
                return self.log_test("Uppercase Token", False, f"Expected 403 for uppercase key, got {response.status_code}")
            
        except Exception as e:
            return self.log_test("Uppercase Token", False, f"Request failed: {str(e)}")
        
        self.log_test("Case Sensitivity", True, "Bearer token is case-sensitive as expected")
        return True

    def test_empty_and_null_keys(self):
        """Test behavior with empty and null API keys"""
        print("\n🫙 Testing empty and null API keys...")
        
        # Test setting empty string as API key
        result = self.control_api_call('/test/set-api-key', 'POST', {'key': ''})
        
        if not result['success']:
            return self.log_test("Set Empty Key", False, "Failed to set empty key")
        
        # Enable auth with empty key
        self.control_api_call('/test/set-api-key-enabled', 'POST', {'enabled': True})
        
        # Test access with empty key (should behave like no auth)
        try:
            response = requests.get(f"{self.base_url}/info", timeout=5)
            
            # With empty key, auth should be effectively disabled
            if response.status_code not in [200, 401]:
                return self.log_test("Empty Key Behavior", False, 
                                   f"Unexpected status with empty key: {response.status_code}")
            
        except Exception as e:
            return self.log_test("Empty Key Behavior", False, f"Request failed: {str(e)}")
        
        self.log_test("Empty Key Handling", True, "Empty key handled appropriately")
        return True

    def test_extremely_long_keys(self):
        """Test behavior with extremely long API keys"""
        print("\n📏 Testing extremely long API keys...")
        
        # Create a very long key (1000 characters)
        long_key = "a" * 1000
        
        result = self.control_api_call('/test/set-api-key', 'POST', {'key': long_key})
        
        if not result['success']:
            return self.log_test("Set Long Key", False, "Failed to set long key")
        
        # Enable auth and test with long key
        self.control_api_call('/test/set-api-key-enabled', 'POST', {'enabled': True})
        
        try:
            headers = {'Authorization': f'Bearer {long_key}'}
            response = requests.get(f"{self.base_url}/info", headers=headers, timeout=5)
            
            if response.status_code != 200:
                return self.log_test("Long Key Usage", False, f"Expected 200 with long key, got {response.status_code}")
            
        except Exception as e:
            return self.log_test("Long Key Usage", False, f"Request failed: {str(e)}")
        
        self.log_test("Long Key Handling", True, "Long API keys handled correctly")
        return True

    def test_special_characters_in_keys(self):
        """Test API keys with special characters"""
        print("\n🎭 Testing API keys with special characters...")
        
        special_keys = [
            "key-with-dashes",
            "key_with_underscores", 
            "key.with.dots",
            "key+with+plus",
            "key=with=equals",
            "key@with#symbols$",
        ]
        
        for key in special_keys:
            result = self.control_api_call('/test/set-api-key', 'POST', {'key': key})
            
            if not result['success']:
                return self.log_test(f"Set Special Key ({key})", False, "Failed to set special character key")
            
            # Enable auth and test
            self.control_api_call('/test/set-api-key-enabled', 'POST', {'enabled': True})
            
            try:
                headers = {'Authorization': f'Bearer {key}'}
                response = requests.get(f"{self.base_url}/info", headers=headers, timeout=5)
                
                if response.status_code != 200:
                    return self.log_test(f"Special Key Usage ({key})", False, 
                                       f"Expected 200 with special key {key}, got {response.status_code}")
                
            except Exception as e:
                return self.log_test(f"Special Key Usage ({key})", False, 
                                   f"Request failed with key {key}: {str(e)}")
        
        self.log_test("Special Characters in Keys", True, "Keys with special characters work correctly")
        return True

    def test_concurrent_key_operations(self):
        """Test concurrent API key operations"""
        print("\n⚡ Testing concurrent API key operations...")
        
        import threading
        import time
        
        results = []
        
        def generate_keys():
            """Thread function to generate keys"""
            for i in range(5):
                result = self.control_api_call('/test/generate-api-key', 'POST')
                results.append(result)
                time.sleep(0.1)
        
        # Start multiple threads generating keys
        threads = []
        for i in range(3):
            thread = threading.Thread(target=generate_keys)
            threads.append(thread)
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # Check that all keys are unique
        keys = [r['apiKey'] for r in results if r.get('success') and r.get('apiKey')]
        
        if len(keys) != len(set(keys)):
            return self.log_test("Concurrent Key Uniqueness", False, "Generated keys are not unique")
        
        if len(keys) < 10:  # Should have generated at least 10 keys
            return self.log_test("Concurrent Key Generation", False, f"Only generated {len(keys)} keys")
        
        self.log_test("Concurrent Operations", True, f"Generated {len(keys)} unique keys concurrently")
        return True

    def test_key_format_validation(self):
        """Test API key format validation in different scenarios"""
        print("\n🔍 Testing API key format validation...")
        
        # Generate multiple keys and verify they all follow the correct format
        keys = []
        for i in range(10):
            result = self.control_api_call('/test/generate-api-key', 'POST')
            if result['success']:
                keys.append(result['apiKey'])
        
        # Check format consistency
        for i, key in enumerate(keys):
            if not key.startswith('bitnet_'):
                return self.log_test(f"Key Format {i+1}", False, f"Key {i+1} doesn't start with 'bitnet_'")
            
            if len(key) != 55:  # 'bitnet_' (7) + 48 hex chars = 55 total
                return self.log_test(f"Key Length {i+1}", False, f"Key {i+1} has wrong length: {len(key)}")
            
            # Check that the hex part is valid hex
            hex_part = key[7:]  # Remove 'bitnet_' prefix
            try:
                int(hex_part, 16)  # Should be valid hex
            except ValueError:
                return self.log_test(f"Key Hex Format {i+1}", False, f"Key {i+1} has invalid hex part")
        
        self.log_test("Key Format Validation", True, f"All {len(keys)} generated keys have correct format")
        return True

    def run_all_tests(self):
        """Run all edge case tests"""
        print("🔬 Starting API Key Edge Case Tests")
        print("=" * 60)
        
        if not self.start_test_server():
            return 1
        
        time.sleep(2)
        
        # Run edge case tests
        self.test_invalid_auth_formats()
        self.test_case_sensitivity()
        self.test_empty_and_null_keys()
        self.test_extremely_long_keys()
        self.test_special_characters_in_keys()
        self.test_concurrent_key_operations()
        self.test_key_format_validation()
        
        self.stop_test_server()
        
        # Print summary
        print("\n" + "=" * 60)
        print(f"📊 Edge Case Test Summary: {self.tests_passed}/{self.tests_run} tests passed")
        
        if self.tests_passed == self.tests_run:
            print("🎉 All edge case tests passed!")
            return 0
        else:
            print("❌ Some tests failed!")
            return 1

    def get_test_report(self):
        """Get detailed test report"""
        return {
            "summary": f"Completed API key edge case testing. {self.tests_passed}/{self.tests_run} tests passed.",
            "total_tests": self.tests_run,
            "passed_tests": self.tests_passed,
            "failed_tests": self.tests_run - self.tests_passed,
            "test_results": self.test_results,
            "timestamp": datetime.now().isoformat()
        }

def main():
    """Main test runner"""
    tester = ApiKeyEdgeCaseTester()
    
    try:
        exit_code = tester.run_all_tests()
        
        # Save detailed report
        report = tester.get_test_report()
        with open('/app/test_reports/api_key_edge_case_results.json', 'w') as f:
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