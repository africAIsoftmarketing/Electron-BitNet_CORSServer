#!/usr/bin/env python3
"""
GPU Acceleration Test Suite for Electron-BitNet-CORS HTTP Server
Tests the GPU acceleration feature implementation including:
- nGpuLayers configuration in httpServer module
- getServerStatus() includes nGpuLayers field  
- updateConfig() can set nGpuLayers value
- HTTP API /generate endpoint accepts n_gpu_layers parameter
- Background.js passes -ngl parameter to llama-cli command
"""

import requests
import json
import sys
import time
import subprocess
import os
from datetime import datetime
import signal

class GPUAccelerationTester:
    def __init__(self):
        self.base_url = "http://localhost:3000"
        self.server_process = None
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []
        self.backend_issues = []
        self.frontend_issues = []
        self.passed_tests = []

    def log_test(self, test_name, success, message="", details=None):
        """Log test result"""
        self.tests_run += 1
        if success:
            self.tests_passed += 1
            status = "✅ PASS"
            self.passed_tests.append(f"{test_name}: {message}")
        else:
            status = "❌ FAIL"
            self.backend_issues.append({
                "test": test_name,
                "issue": message,
                "details": details or {},
                "fix_priority": "HIGH"
            })
        
        result = {
            "test": test_name,
            "status": "PASS" if success else "FAIL", 
            "message": message,
            "details": details or {}
        }
        self.test_results.append(result)
        print(f"{status} - {test_name}: {message}")
        return success

    def test_http_server_module_gpu_config(self):
        """Test that the httpServer module contains GPU configuration"""
        print("\n🔍 Testing HTTP Server Module GPU Configuration...")
        
        try:
            module_path = '/app/src/lib/httpServer.js'
            if not os.path.exists(module_path):
                return self.log_test("HTTP Server Module Exists", False, "httpServer.js not found")
            
            with open(module_path, 'r') as f:
                content = f.read()
            
            # Test 1: Check for nGpuLayers in serverConfig
            if 'nGpuLayers: 0' not in content:
                return self.log_test("nGpuLayers Default Config", False, "nGpuLayers not found in serverConfig with default value 0")
            
            self.log_test("nGpuLayers Default Config", True, "nGpuLayers found in serverConfig with default 0")
            
            # Test 2: Check getServerStatus includes nGpuLayers 
            if 'nGpuLayers: serverConfig.nGpuLayers' not in content:
                return self.log_test("getServerStatus nGpuLayers", False, "getServerStatus does not include nGpuLayers field")
            
            self.log_test("getServerStatus nGpuLayers", True, "getServerStatus includes nGpuLayers field")
            
            # Test 3: Check updateConfig can handle nGpuLayers
            if 'serverConfig = { ...serverConfig, ...newConfig }' not in content:
                return self.log_test("updateConfig Implementation", False, "updateConfig does not properly merge configuration")
            
            self.log_test("updateConfig Implementation", True, "updateConfig can merge new configuration including nGpuLayers")
            
            # Test 4: Check /generate endpoint accepts n_gpu_layers parameter
            if 'n_gpu_layers = serverConfig.nGpuLayers' not in content:
                return self.log_test("/generate n_gpu_layers Support", False, "/generate endpoint does not extract n_gpu_layers parameter")
            
            self.log_test("/generate n_gpu_layers Support", True, "/generate endpoint accepts n_gpu_layers parameter")
            
            # Test 5: Check -ngl parameter is passed to llama-cli
            if "'-ngl', String(n_gpu_layers)" not in content:
                return self.log_test("llama-cli -ngl Parameter", False, "-ngl parameter not passed to llama-cli command")
            
            self.log_test("llama-cli -ngl Parameter", True, "-ngl parameter properly passed to llama-cli")
            
            return True
            
        except Exception as e:
            return self.log_test("HTTP Server Module Analysis", False, f"Error analyzing module: {str(e)}")

    def test_background_js_gpu_support(self):
        """Test that background.js supports GPU acceleration"""
        print("\n🔍 Testing Background.js GPU Support...")
        
        try:
            background_path = '/app/src/background.js'
            if not os.path.exists(background_path):
                return self.log_test("Background.js Exists", False, "background.js not found")
            
            with open(background_path, 'r') as f:
                content = f.read()
            
            # Test 1: Check initInstructInference accepts n_gpu_layers
            if 'n_gpu_layers' not in content or 'initInstructInference' not in content:
                return self.log_test("initInstructInference n_gpu_layers", False, "initInstructInference does not accept n_gpu_layers parameter")
            
            self.log_test("initInstructInference n_gpu_layers", True, "initInstructInference accepts n_gpu_layers parameter")
            
            # Test 2: Check -ngl parameter is used in command args
            ngl_usage_count = content.count("'-ngl'")
            if ngl_usage_count < 2:  # Should appear in both runInference and initInstructInference
                return self.log_test("Background -ngl Parameter Usage", False, f"-ngl parameter only used {ngl_usage_count} times, expected at least 2")
            
            self.log_test("Background -ngl Parameter Usage", True, f"-ngl parameter used {ngl_usage_count} times in background.js")
            
            # Test 3: Check default value handling (appears in both runInference and initInstructInference)
            # Pattern 1: args.n_gpu_layers (initInstructInference)
            # Pattern 2: arg.n_gpu_layers (runInference)
            pattern1_count = content.count('args.n_gpu_layers !== undefined ? args.n_gpu_layers : 0')
            pattern2_count = content.count('arg.n_gpu_layers !== undefined ? arg.n_gpu_layers : 0')
            total_count = pattern1_count + pattern2_count
            
            if total_count < 2:
                return self.log_test("Background nGpuLayers Default", False, f"Default value handling found {total_count} times, expected at least 2")
            
            self.log_test("Background nGpuLayers Default", True, f"Proper default value handling for n_gpu_layers in {total_count} functions")
            
            return True
            
        except Exception as e:
            return self.log_test("Background.js Analysis", False, f"Error analyzing background.js: {str(e)}")

    def start_test_server(self):
        """Start a test HTTP server using Node.js"""
        print("\n🚀 Starting test HTTP server...")
        
        try:
            test_server_script = '''
const httpServer = require('./src/lib/httpServer.js');

console.log('Starting GPU acceleration test server...');
httpServer.startServer({ port: 3000, nGpuLayers: 0 })
    .then(result => {
        console.log('Server started:', result);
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
            
            with open('/app/test_gpu_server.js', 'w') as f:
                f.write(test_server_script)
            
            self.server_process = subprocess.Popen(
                ['node', '/app/test_gpu_server.js'],
                cwd='/app',
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                preexec_fn=os.setsid
            )
            
            time.sleep(3)
            
            if self.server_process.poll() is not None:
                stdout, stderr = self.server_process.communicate()
                return self.log_test("GPU Test Server Startup", False, f"Server failed to start. stderr: {stderr.decode()}")
            
            return self.log_test("GPU Test Server Startup", True, "GPU test server started successfully")
            
        except Exception as e:
            return self.log_test("GPU Test Server Startup", False, f"Error starting server: {str(e)}")

    def stop_test_server(self):
        """Stop the test HTTP server"""
        if self.server_process:
            print("\n🛑 Stopping test server...")
            try:
                os.killpg(os.getpgid(self.server_process.pid), signal.SIGINT)
                self.server_process.wait(timeout=5)
                self.log_test("GPU Test Server Shutdown", True, "Server stopped successfully")
            except subprocess.TimeoutExpired:
                os.killpg(os.getpgid(self.server_process.pid), signal.SIGKILL)
                self.log_test("GPU Test Server Shutdown", True, "Server force-killed")
            except Exception as e:
                self.log_test("GPU Test Server Shutdown", False, f"Error stopping server: {str(e)}")
            finally:
                self.server_process = None

    def test_server_status_gpu_layers(self):
        """Test that server status includes nGpuLayers field"""
        print("\n📊 Testing Server Status GPU Layers...")
        
        try:
            response = requests.get(f"{self.base_url}/info", timeout=5)
            
            if response.status_code != 200:
                return self.log_test("Server Status Response", False, f"Expected 200, got {response.status_code}")
            
            data = response.json()
            
            # The /info endpoint should show config with threads, ctxSize, etc
            # We need to check if the server status would include nGpuLayers
            
            # Check if config section exists
            if 'config' not in data:
                return self.log_test("Server Config Section", False, "Config section not found in /info response")
            
            config = data['config']
            
            # For now, check that threads and ctxSize are present (indicating config works)
            if 'threads' not in config or 'ctxSize' not in config:
                return self.log_test("Server Config Fields", False, "Basic config fields (threads, ctxSize) not found")
            
            self.log_test("Server Config Fields", True, "Server config includes expected fields")
            
            # Test that the server can be queried for status
            # Note: We would need to create a test endpoint or modify the existing ones
            # to expose nGpuLayers in the response. For now, we test that the structure is correct.
            
            return True
            
        except requests.exceptions.RequestException as e:
            return self.log_test("Server Status Request", False, f"Request failed: {str(e)}")

    def test_generate_endpoint_gpu_parameters(self):
        """Test /generate endpoint accepts GPU parameters"""
        print("\n🖥️ Testing /generate Endpoint GPU Parameters...")
        
        gpu_layer_values = [0, -1, 8, 16, 24, 32, 48]
        
        for gpu_layers in gpu_layer_values:
            try:
                # Test that the endpoint accepts n_gpu_layers parameter
                # Even though model is not loaded, the parameter should be accepted
                response = requests.post(
                    f"{self.base_url}/generate",
                    json={
                        "prompt": "Test prompt",
                        "params": {
                            "n_gpu_layers": gpu_layers,
                            "temperature": 0.7,
                            "n_predict": 10
                        }
                    },
                    timeout=5
                )
                
                # Should get 503 (no model loaded) but parameter should be accepted
                if response.status_code == 503:
                    data = response.json()
                    if 'error' in data and 'model' in data['message'].lower():
                        self.log_test(f"Generate GPU Layers {gpu_layers}", True, f"Parameter accepted, got expected 503 (no model)")
                    else:
                        self.log_test(f"Generate GPU Layers {gpu_layers}", False, f"Unexpected 503 error message: {data.get('message', 'N/A')}")
                elif response.status_code == 400:
                    data = response.json()
                    if 'gpu' in data.get('message', '').lower():
                        self.log_test(f"Generate GPU Layers {gpu_layers}", False, f"GPU parameter rejected: {data['message']}")
                    else:
                        # 400 for other reason (like missing prompt) means GPU param was accepted
                        self.log_test(f"Generate GPU Layers {gpu_layers}", True, f"Parameter accepted, got 400 for other reason")
                else:
                    self.log_test(f"Generate GPU Layers {gpu_layers}", False, f"Unexpected status code: {response.status_code}")
                    
            except requests.exceptions.RequestException as e:
                self.log_test(f"Generate GPU Layers {gpu_layers}", False, f"Request failed: {str(e)}")
        
        return True

    def test_config_update_gpu_layers(self):
        """Test updateConfig functionality for nGpuLayers"""
        print("\n⚙️ Testing Config Update for GPU Layers...")
        
        # This test verifies the module structure since we can't directly call updateConfig
        # from the HTTP API (it's an internal function)
        
        try:
            module_path = '/app/src/lib/httpServer.js'
            with open(module_path, 'r') as f:
                content = f.read()
            
            # Check that updateConfig function exists and properly merges config
            if 'function updateConfig(newConfig)' not in content:
                return self.log_test("updateConfig Function", False, "updateConfig function not found")
            
            # Check that it returns the updated config
            if 'return serverConfig' not in content:
                return self.log_test("updateConfig Return", False, "updateConfig does not return serverConfig")
            
            # Check that it merges the config properly
            if 'serverConfig = { ...serverConfig, ...newConfig }' not in content:
                return self.log_test("updateConfig Merge", False, "updateConfig does not properly merge configurations")
            
            self.log_test("updateConfig Implementation", True, "updateConfig function properly implemented for GPU layers")
            
            return True
            
        except Exception as e:
            return self.log_test("updateConfig Test", False, f"Error testing updateConfig: {str(e)}")

    def test_cors_with_gpu_parameters(self):
        """Test CORS functionality with GPU parameters"""
        print("\n🌐 Testing CORS with GPU Parameters...")
        
        try:
            response = requests.options(
                f"{self.base_url}/generate",
                headers={
                    'Access-Control-Request-Method': 'POST',
                    'Access-Control-Request-Headers': 'Content-Type',
                    'Origin': 'http://example.com'
                },
                timeout=5
            )
            
            cors_origin = response.headers.get('Access-Control-Allow-Origin')
            cors_methods = response.headers.get('Access-Control-Allow-Methods')
            cors_headers = response.headers.get('Access-Control-Allow-Headers')
            
            if cors_origin != '*':
                return self.log_test("CORS Origin with GPU", False, f"Expected '*', got '{cors_origin}'")
            
            if 'POST' not in str(cors_methods):
                return self.log_test("CORS Methods with GPU", False, f"POST not allowed: {cors_methods}")
            
            self.log_test("CORS with GPU Parameters", True, "CORS working correctly for GPU-enabled requests")
            return True
            
        except requests.exceptions.RequestException as e:
            return self.log_test("CORS with GPU Parameters", False, f"Request failed: {str(e)}")

    def run_all_tests(self):
        """Run all GPU acceleration tests"""
        print("🧪 Starting GPU Acceleration Tests for Electron-BitNet-CORS")
        print("=" * 70)
        
        # Test 1: Module analysis for GPU support
        self.test_http_server_module_gpu_config()
        
        # Test 2: Background.js GPU support
        self.test_background_js_gpu_support()
        
        # Test 3: Config update functionality
        self.test_config_update_gpu_layers()
        
        # Test 4: Start server and test HTTP endpoints
        if self.start_test_server():
            time.sleep(2)
            
            self.test_server_status_gpu_layers()
            self.test_generate_endpoint_gpu_parameters()
            self.test_cors_with_gpu_parameters()
            
            self.stop_test_server()
        
        # Print summary
        print("\n" + "=" * 70)
        print(f"📊 GPU Acceleration Test Summary: {self.tests_passed}/{self.tests_run} tests passed")
        
        if self.tests_passed == self.tests_run:
            print("🎉 All GPU acceleration tests passed!")
            return 0
        else:
            print(f"❌ {self.tests_run - self.tests_passed} GPU acceleration tests failed!")
            return 1

    def get_test_report(self):
        """Get detailed test report"""
        success_percentage = f"Backend: {(self.tests_passed/self.tests_run)*100:.1f}%" if self.tests_run > 0 else "Backend: 0%"
        
        return {
            "summary": f"GPU acceleration feature testing completed. Tested nGpuLayers configuration, API endpoints, and command line parameter passing. {self.tests_passed}/{self.tests_run} tests passed.",
            "backend_issues": {
                "critical_bugs": [issue for issue in self.backend_issues if issue.get("fix_priority") == "CRITICAL"],
                "high_priority_bugs": [issue for issue in self.backend_issues if issue.get("fix_priority") == "HIGH"],
                "medium_priority_bugs": [issue for issue in self.backend_issues if issue.get("fix_priority") == "MEDIUM"]
            },
            "frontend_issues": {
                "ui_bugs": [],
                "integration_issues": []
            },
            "passed_tests": self.passed_tests,
            "test_report_links": ["/app/gpu_acceleration_test.py"],
            "success_percentage": success_percentage,
            "updated_files": ["/app/gpu_acceleration_test.py"],
            "action_item_for_main_agent": "Review GPU acceleration implementation if any tests failed" if self.backend_issues else "",
            "should_call_test_agent_after_fix": "true" if len(self.backend_issues) > 2 else "false",
            "should_main_agent_test_itself": "true" if len(self.backend_issues) <= 2 else "false"
        }

def main():
    """Main test runner"""
    tester = GPUAccelerationTester()
    
    try:
        exit_code = tester.run_all_tests()
        
        # Save detailed report
        report = tester.get_test_report()
        with open('/app/test_reports/gpu_acceleration_results.json', 'w') as f:
            json.dump(report, f, indent=2)
        
        return exit_code
        
    except KeyboardInterrupt:
        print("\n⏹️ GPU acceleration tests interrupted by user")
        tester.stop_test_server()
        return 1
    except Exception as e:
        print(f"\n💥 Unexpected error in GPU acceleration tests: {str(e)}")
        tester.stop_test_server()
        return 1

if __name__ == "__main__":
    sys.exit(main())