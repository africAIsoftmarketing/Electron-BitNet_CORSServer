#!/usr/bin/env python3
"""
API Key Authentication Tests for Electron-BitNet-CORS HTTP Server
Tests the new API key authentication functionality
"""

import requests
import json
import sys
import time
import subprocess
import os
from datetime import datetime
import signal
import re

class ApiKeyAuthTester:
    def __init__(self):
        self.base_url = "http://localhost:3000"
        self.server_process = None
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []
        self.test_api_key = None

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
        """Start a test HTTP server for API key testing"""
        print("\n🚀 Starting test HTTP server for API key tests...")
        
        try:
            # Create test server script that exposes API key functions
            test_server_script = '''
const httpServer = require('./src/lib/httpServer.js');
const express = require('express');

// Create a control API for testing API key functions
const controlApp = express();
controlApp.use(express.json());

// Test endpoints for API key functions
controlApp.post('/test/generate-api-key', (req, res) => {
    try {
        const key = httpServer.generateApiKey();
        res.json({ success: true, apiKey: key });
    } catch (error) {
        res.json({ success: false, error: error.message });
    }
});

controlApp.post('/test/set-api-key-enabled', (req, res) => {
    try {
        const { enabled } = req.body;
        const result = httpServer.setApiKeyEnabled(enabled);
        res.json({ success: true, result });
    } catch (error) {
        res.json({ success: false, error: error.message });
    }
});

controlApp.post('/test/regenerate-api-key', (req, res) => {
    try {
        const newKey = httpServer.regenerateApiKey();
        res.json({ success: true, apiKey: newKey });
    } catch (error) {
        res.json({ success: false, error: error.message });
    }
});

controlApp.post('/test/set-api-key', (req, res) => {
    try {
        const { key } = req.body;
        const result = httpServer.setApiKey(key);
        res.json({ success: true, apiKey: result });
    } catch (error) {
        res.json({ success: false, error: error.message });
    }
});

controlApp.get('/test/server-status', (req, res) => {
    try {
        const status = httpServer.getServerStatus();
        res.json({ success: true, status });
    } catch (error) {
        res.json({ success: false, error: error.message });
    }
});

// Start control server on port 3001
const controlServer = controlApp.listen(3001, () => {
    console.log('Control API started on port 3001');
});

// Start main HTTP server on port 3000
console.log('Starting main HTTP server...');
httpServer.startServer({ port: 3000 })
    .then(result => {
        console.log('Main server started:', result);
        
        // Handle shutdown
        process.on('SIGINT', async () => {
            console.log('Stopping servers...');
            controlServer.close();
            await httpServer.stopServer();
            process.exit(0);
        });
    })
    .catch(error => {
        console.error('Failed to start main server:', error);
        process.exit(1);
    });
'''
            
            with open('/app/test_api_key_server.js', 'w') as f:
                f.write(test_server_script)
            
            # Start the server process
            self.server_process = subprocess.Popen(
                ['node', '/app/test_api_key_server.js'],
                cwd='/app',
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                preexec_fn=os.setsid  # Create new process group
            )
            
            # Wait for servers to start
            time.sleep(4)
            
            # Check if process is still running
            if self.server_process.poll() is not None:
                stdout, stderr = self.server_process.communicate()
                return self.log_test("Server Startup", False, f"Server failed to start. stderr: {stderr.decode()}")
            
            return self.log_test("Server Startup", True, "Test servers started successfully")
            
        except Exception as e:
            return self.log_test("Server Startup", False, f"Error starting server: {str(e)}")

    def stop_test_server(self):
        """Stop the test HTTP server"""
        if self.server_process:
            print("\n🛑 Stopping test servers...")
            try:
                # Send SIGINT to the process group
                os.killpg(os.getpgid(self.server_process.pid), signal.SIGINT)
                self.server_process.wait(timeout=10)
                self.log_test("Server Shutdown", True, "Servers stopped successfully")
            except subprocess.TimeoutExpired:
                # Force kill if it doesn't stop gracefully
                os.killpg(os.getpgid(self.server_process.pid), signal.SIGKILL)
                self.log_test("Server Shutdown", True, "Servers force-killed")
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

    def test_generate_api_key(self):
        """Test generateApiKey() function"""
        print("\n🔑 Testing generateApiKey() function...")
        
        result = self.control_api_call('/test/generate-api-key', 'POST')
        
        if not result['success']:
            return self.log_test("Generate API Key", False, f"Function call failed: {result.get('error', 'Unknown error')}")
        
        api_key = result['apiKey']
        
        # Test key format - should start with 'bitnet_'
        if not api_key.startswith('bitnet_'):
            return self.log_test("API Key Format", False, f"Key should start with 'bitnet_', got: {api_key[:10]}...")
        
        # Test key length - should have hex string after prefix
        if len(api_key) != len('bitnet_') + 48:  # 24 bytes = 48 hex chars
            return self.log_test("API Key Length", False, f"Expected length {len('bitnet_') + 48}, got {len(api_key)}")
        
        # Test key uniqueness - generate another and compare
        result2 = self.control_api_call('/test/generate-api-key', 'POST')
        if result2['success'] and result2['apiKey'] == api_key:
            return self.log_test("API Key Uniqueness", False, "Generated keys should be unique")
        
        self.test_api_key = api_key  # Save for later tests
        self.log_test("Generate API Key", True, f"Generated valid key: {api_key[:15]}...")
        return True

    def test_set_api_key_enabled(self):
        """Test setApiKeyEnabled() function"""
        print("\n🔐 Testing setApiKeyEnabled() function...")
        
        # Test enabling API key authentication
        result = self.control_api_call('/test/set-api-key-enabled', 'POST', {'enabled': True})
        
        if not result['success']:
            return self.log_test("Set API Key Enabled", False, f"Function call failed: {result.get('error')}")
        
        # Check that it returns enabled status and apiKey
        if 'enabled' not in result['result'] or 'apiKey' not in result['result']:
            return self.log_test("Set API Key Enabled Response", False, "Should return enabled and apiKey fields")
        
        if not result['result']['enabled']:
            return self.log_test("Set API Key Enabled Value", False, "enabled should be True")
        
        # Check that API key was generated
        if not result['result']['apiKey']:
            return self.log_test("Set API Key Auto-Generate", False, "Should auto-generate API key when enabling")
        
        if not result['result']['apiKey'].startswith('bitnet_'):
            return self.log_test("Set API Key Format", False, "Auto-generated key should start with 'bitnet_'")
        
        # Test disabling API key authentication
        result = self.control_api_call('/test/set-api-key-enabled', 'POST', {'enabled': False})
        
        if not result['success']:
            return self.log_test("Set API Key Disabled", False, f"Function call failed: {result.get('error')}")
        
        if result['result']['enabled']:
            return self.log_test("Set API Key Disabled Value", False, "enabled should be False")
        
        self.log_test("Set API Key Enabled", True, "Function works correctly for enable/disable")
        return True

    def test_regenerate_api_key(self):
        """Test regenerateApiKey() function"""
        print("\n🔄 Testing regenerateApiKey() function...")
        
        # First enable API key and get current key
        self.control_api_call('/test/set-api-key-enabled', 'POST', {'enabled': True})
        status_result = self.control_api_call('/test/server-status')
        
        if not status_result['success']:
            return self.log_test("Get Initial Key", False, "Could not get initial API key")
        
        initial_key = status_result['status']['apiKey']
        
        # Regenerate API key
        result = self.control_api_call('/test/regenerate-api-key', 'POST')
        
        if not result['success']:
            return self.log_test("Regenerate API Key", False, f"Function call failed: {result.get('error')}")
        
        new_key = result['apiKey']
        
        # Check new key format
        if not new_key.startswith('bitnet_'):
            return self.log_test("Regenerated Key Format", False, "New key should start with 'bitnet_'")
        
        # Check key is different
        if new_key == initial_key:
            return self.log_test("Regenerated Key Uniqueness", False, "New key should be different from old key")
        
        self.log_test("Regenerate API Key", True, f"Successfully regenerated key: {new_key[:15]}...")
        return True

    def test_set_custom_api_key(self):
        """Test setApiKey() function"""
        print("\n🎯 Testing setApiKey() function...")
        
        custom_key = "custom_test_key_12345"
        
        result = self.control_api_call('/test/set-api-key', 'POST', {'key': custom_key})
        
        if not result['success']:
            return self.log_test("Set Custom API Key", False, f"Function call failed: {result.get('error')}")
        
        if result['apiKey'] != custom_key:
            return self.log_test("Set Custom API Key Value", False, f"Expected {custom_key}, got {result['apiKey']}")
        
        # Verify it's actually set in server status
        status_result = self.control_api_call('/test/server-status')
        if status_result['success'] and status_result['status']['apiKey'] == custom_key:
            self.log_test("Set Custom API Key", True, "Custom API key set successfully")
            return True
        else:
            return self.log_test("Set Custom API Key Persistence", False, "Custom key not persisted in server status")

    def test_health_endpoint_bypass(self):
        """Test that /health endpoint works without auth even when auth is enabled"""
        print("\n🏥 Testing /health endpoint bypass...")
        
        # Enable API key authentication
        self.control_api_call('/test/set-api-key-enabled', 'POST', {'enabled': True})
        
        # Test /health without auth header
        try:
            response = requests.get(f"{self.base_url}/health", timeout=5)
            
            if response.status_code != 200:
                return self.log_test("Health Bypass Status", False, f"Expected 200, got {response.status_code}")
            
            data = response.json()
            if data.get('status') != 'ok':
                return self.log_test("Health Bypass Content", False, "Health endpoint should return status 'ok'")
            
            # Check that authEnabled is reported correctly
            if not data.get('authEnabled'):
                return self.log_test("Health Auth Status", False, "Health should report authEnabled=true when auth is enabled")
            
            self.log_test("Health Endpoint Bypass", True, "Health endpoint accessible without auth when auth enabled")
            return True
            
        except Exception as e:
            return self.log_test("Health Endpoint Bypass", False, f"Request failed: {str(e)}")

    def test_info_endpoint_auth_required(self):
        """Test that /info endpoint requires auth when auth is enabled"""
        print("\n📋 Testing /info endpoint auth requirement...")
        
        # Enable API key authentication and get key
        self.control_api_call('/test/set-api-key-enabled', 'POST', {'enabled': True})
        status_result = self.control_api_call('/test/server-status')
        
        if not status_result['success']:
            return self.log_test("Get API Key for Info Test", False, "Could not get API key")
        
        api_key = status_result['status']['apiKey']
        
        # Test /info without auth header (should return 401)
        try:
            response = requests.get(f"{self.base_url}/info", timeout=5)
            
            if response.status_code != 401:
                return self.log_test("Info No Auth Status", False, f"Expected 401, got {response.status_code}")
            
            data = response.json()
            if 'error' not in data or data['error'] != 'Unauthorized':
                return self.log_test("Info No Auth Message", False, "Should return Unauthorized error")
            
        except Exception as e:
            return self.log_test("Info No Auth Test", False, f"Request failed: {str(e)}")
        
        # Test /info with wrong Bearer token (should return 403)
        try:
            headers = {'Authorization': 'Bearer wrong_token'}
            response = requests.get(f"{self.base_url}/info", headers=headers, timeout=5)
            
            if response.status_code != 403:
                return self.log_test("Info Wrong Token Status", False, f"Expected 403, got {response.status_code}")
            
            data = response.json()
            if 'error' not in data or data['error'] != 'Forbidden':
                return self.log_test("Info Wrong Token Message", False, "Should return Forbidden error")
            
        except Exception as e:
            return self.log_test("Info Wrong Token Test", False, f"Request failed: {str(e)}")
        
        # Test /info with correct Bearer token (should return 200)
        try:
            headers = {'Authorization': f'Bearer {api_key}'}
            response = requests.get(f"{self.base_url}/info", headers=headers, timeout=5)
            
            if response.status_code != 200:
                return self.log_test("Info Valid Token Status", False, f"Expected 200, got {response.status_code}")
            
            data = response.json()
            if data.get('name') != 'Electron-BitNet-CORS':
                return self.log_test("Info Valid Token Content", False, "Should return correct app info")
            
        except Exception as e:
            return self.log_test("Info Valid Token Test", False, f"Request failed: {str(e)}")
        
        self.log_test("Info Endpoint Auth", True, "Info endpoint auth working: 401 without auth, 403 with wrong token, 200 with valid token")
        return True

    def test_generate_endpoint_auth(self):
        """Test that /generate endpoint requires auth when auth is enabled"""
        print("\n⚡ Testing /generate endpoint auth requirement...")
        
        # Enable API key authentication and get key
        self.control_api_call('/test/set-api-key-enabled', 'POST', {'enabled': True})
        status_result = self.control_api_call('/test/server-status')
        
        if not status_result['success']:
            return self.log_test("Get API Key for Generate Test", False, "Could not get API key")
        
        api_key = status_result['status']['apiKey']
        
        # Test /generate without auth header (should return 401)
        try:
            response = requests.post(
                f"{self.base_url}/generate",
                json={"prompt": "Hello world"},
                timeout=5
            )
            
            if response.status_code != 401:
                return self.log_test("Generate No Auth Status", False, f"Expected 401, got {response.status_code}")
            
        except Exception as e:
            return self.log_test("Generate No Auth Test", False, f"Request failed: {str(e)}")
        
        # Test /generate with valid Bearer token (should work, even if returns 503 for no model)
        try:
            headers = {'Authorization': f'Bearer {api_key}'}
            response = requests.post(
                f"{self.base_url}/generate",
                json={"prompt": "Hello world"},
                headers=headers,
                timeout=5
            )
            
            # Should pass auth but return 503 for no model loaded
            if response.status_code not in [200, 503]:
                return self.log_test("Generate Valid Token Status", False, f"Expected 200 or 503, got {response.status_code}")
            
        except Exception as e:
            return self.log_test("Generate Valid Token Test", False, f"Request failed: {str(e)}")
        
        self.log_test("Generate Endpoint Auth", True, "Generate endpoint auth working correctly")
        return True

    def test_auth_disabled_behavior(self):
        """Test that when auth is disabled, no token is required"""
        print("\n🔓 Testing auth disabled behavior...")
        
        # Disable API key authentication
        result = self.control_api_call('/test/set-api-key-enabled', 'POST', {'enabled': False})
        
        if not result['success']:
            return self.log_test("Disable Auth", False, "Could not disable auth")
        
        # Test /info without auth header (should return 200)
        try:
            response = requests.get(f"{self.base_url}/info", timeout=5)
            
            if response.status_code != 200:
                return self.log_test("Info No Auth When Disabled", False, f"Expected 200, got {response.status_code}")
            
            data = response.json()
            if data.get('name') != 'Electron-BitNet-CORS':
                return self.log_test("Info Content When Disabled", False, "Should return correct app info")
            
        except Exception as e:
            return self.log_test("Info No Auth When Disabled", False, f"Request failed: {str(e)}")
        
        # Test /generate without auth header (should work, even if returns 503)
        try:
            response = requests.post(
                f"{self.base_url}/generate",
                json={"prompt": "Hello world"},
                timeout=5
            )
            
            # Should pass (no auth required) but return 503 for no model loaded
            if response.status_code not in [200, 503]:
                return self.log_test("Generate No Auth When Disabled", False, f"Expected 200 or 503, got {response.status_code}")
            
        except Exception as e:
            return self.log_test("Generate No Auth When Disabled", False, f"Request failed: {str(e)}")
        
        self.log_test("Auth Disabled Behavior", True, "All endpoints accessible without auth when disabled")
        return True

    def run_all_tests(self):
        """Run all API key authentication tests"""
        print("🔐 Starting API Key Authentication Tests")
        print("=" * 60)
        
        # Start server with API key functionality
        if not self.start_test_server():
            return 1
        
        time.sleep(2)  # Give server time to fully start
        
        # Run API key function tests
        self.test_generate_api_key()
        self.test_set_api_key_enabled()
        self.test_regenerate_api_key()
        self.test_set_custom_api_key()
        
        # Run authentication behavior tests
        self.test_health_endpoint_bypass()
        self.test_info_endpoint_auth_required()
        self.test_generate_endpoint_auth()
        self.test_auth_disabled_behavior()
        
        self.stop_test_server()
        
        # Print summary
        print("\n" + "=" * 60)
        print(f"📊 Test Summary: {self.tests_passed}/{self.tests_run} tests passed")
        
        if self.tests_passed == self.tests_run:
            print("🎉 All API key authentication tests passed!")
            return 0
        else:
            print("❌ Some tests failed!")
            return 1

    def get_test_report(self):
        """Get detailed test report"""
        return {
            "summary": f"Completed API key authentication testing. {self.tests_passed}/{self.tests_run} tests passed.",
            "total_tests": self.tests_run,
            "passed_tests": self.tests_passed,
            "failed_tests": self.tests_run - self.tests_passed,
            "test_results": self.test_results,
            "timestamp": datetime.now().isoformat()
        }

def main():
    """Main test runner"""
    tester = ApiKeyAuthTester()
    
    try:
        exit_code = tester.run_all_tests()
        
        # Save detailed report
        report = tester.get_test_report()
        with open('/app/test_reports/api_key_test_results.json', 'w') as f:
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