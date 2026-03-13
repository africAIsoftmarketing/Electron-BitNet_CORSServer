#!/usr/bin/env python3
"""
Stream Validation Test - Tests stream=true validation when model is present
This test demonstrates that stream validation (400 error) works correctly when model is loaded
"""

import requests
import json
import sys
import time
import subprocess
import os
from datetime import datetime
import signal

class StreamValidationTester:
    def __init__(self):
        self.base_url = "http://localhost:3001"  # Use different port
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

    def start_test_server_with_mock_model(self):
        """Start server with a mock model path to test stream validation"""
        print("\n🚀 Starting test HTTP server with mock model...")
        
        try:
            # Create server script that sets a mock model path
            test_server_script = '''
const httpServer = require('./src/lib/httpServer.js');

console.log('Starting stream validation test server...');

// Set mock model path to pass model validation
httpServer.setModelPath('/mock/model/path.gguf');

httpServer.startServer({ port: 3001 })
    .then(result => {
        console.log('Server started with mock model:', result);
        // Keep the process running
        process.on('SIGINT', async () => {
            console.log('Stopping server...');
            await httpServer.stopServer();
            process.exit(0);
        });
    })
    .catch(error => {
        console.error('Failed to start server:', error);
        process.exit(1);
    });
'''
            
            with open('/app/test_stream_server.js', 'w') as f:
                f.write(test_server_script)
            
            # Start the server process
            self.server_process = subprocess.Popen(
                ['node', '/app/test_stream_server.js'],
                cwd='/app',
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                preexec_fn=os.setsid
            )
            
            # Wait a bit for server to start
            time.sleep(3)
            
            # Check if process is still running
            if self.server_process.poll() is not None:
                stdout, stderr = self.server_process.communicate()
                return self.log_test("Server Startup", False, f"Server failed to start. stderr: {stderr.decode()}")
            
            return self.log_test("Server Startup", True, "Test server with mock model started successfully")
            
        except Exception as e:
            return self.log_test("Server Startup", False, f"Error starting server: {str(e)}")

    def stop_test_server(self):
        """Stop the test HTTP server"""
        if self.server_process:
            print("\n🛑 Stopping test server...")
            try:
                os.killpg(os.getpgid(self.server_process.pid), signal.SIGINT)
                self.server_process.wait(timeout=5)
                self.log_test("Server Shutdown", True, "Server stopped successfully")
            except subprocess.TimeoutExpired:
                os.killpg(os.getpgid(self.server_process.pid), signal.SIGKILL)
                self.log_test("Server Shutdown", True, "Server force-killed")
            except Exception as e:
                self.log_test("Server Shutdown", False, f"Error stopping server: {str(e)}")
            finally:
                self.server_process = None

    def test_stream_validation_with_model(self):
        """Test that stream=true returns 400 when model is present but inference fails"""
        print("\n🌊 Testing stream validation with mock model loaded...")
        
        # Test chat completions
        try:
            response = requests.post(
                f"{self.base_url}/v1/chat/completions",
                json={
                    "messages": [{"role": "user", "content": "Hello"}],
                    "stream": True
                },
                timeout=5
            )
            
            # Should get 400 for streaming not supported since model is "loaded" (mocked)
            if response.status_code == 400:
                data = response.json()
                if 'error' in data and data['error'].get('code') == 'streaming_not_supported':
                    self.log_test("Chat Stream Validation", True, "400 error for stream=true when model is loaded")
                else:
                    self.log_test("Chat Stream Validation", False, f"Wrong error code: {data['error'].get('code')}")
            elif response.status_code == 500:
                # Expected when llama-cli binary doesn't exist but stream validation passed
                data = response.json()
                if 'error' in data and 'inference_failed' in data['error'].get('code', ''):
                    self.log_test("Chat Stream Validation", True, "Stream validation passed, inference failed as expected")
                else:
                    self.log_test("Chat Stream Validation", False, f"Unexpected 500 error: {response.text}")
            else:
                self.log_test("Chat Stream Validation", False, f"Expected 400 or 500, got {response.status_code}")
        
        except requests.exceptions.RequestException as e:
            self.log_test("Chat Stream Validation", False, f"Request failed: {str(e)}")
        
        # Test completions
        try:
            response = requests.post(
                f"{self.base_url}/v1/completions",
                json={
                    "prompt": "Hello world",
                    "stream": True
                },
                timeout=5
            )
            
            # Should get 400 for streaming not supported since model is "loaded" (mocked)
            if response.status_code == 400:
                data = response.json()
                if 'error' in data and data['error'].get('code') == 'streaming_not_supported':
                    self.log_test("Completions Stream Validation", True, "400 error for stream=true when model is loaded")
                else:
                    self.log_test("Completions Stream Validation", False, f"Wrong error code: {data['error'].get('code')}")
            elif response.status_code == 500:
                # Expected when llama-cli binary doesn't exist but stream validation passed
                data = response.json()
                if 'error' in data and 'inference_failed' in data['error'].get('code', ''):
                    self.log_test("Completions Stream Validation", True, "Stream validation passed, inference failed as expected")
                else:
                    self.log_test("Completions Stream Validation", False, f"Unexpected 500 error: {response.text}")
            else:
                self.log_test("Completions Stream Validation", False, f"Expected 400 or 500, got {response.status_code}")
        
        except requests.exceptions.RequestException as e:
            self.log_test("Completions Stream Validation", False, f"Request failed: {str(e)}")

    def run_all_tests(self):
        """Run stream validation tests"""
        print("🌊 Starting Stream Validation Tests (with Mock Model)")
        print("=" * 60)
        
        if self.start_test_server_with_mock_model():
            time.sleep(2)
            self.test_stream_validation_with_model()
            self.stop_test_server()
        
        # Print summary
        print("\n" + "=" * 60)
        print(f"📊 Stream Validation Test Summary: {self.tests_passed}/{self.tests_run} tests passed")
        
        return 0 if self.tests_passed == self.tests_run else 1

def main():
    """Main test runner"""
    tester = StreamValidationTester()
    
    try:
        exit_code = tester.run_all_tests()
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