#!/usr/bin/env python3
"""
Backend Test Suite for Electron-BitNet-CORS HTTP Server
Tests the HTTP server module functionality and API endpoints
"""

import requests
import json
import sys
import time
import subprocess
import os
from datetime import datetime
import signal

class ElectronBitNetTester:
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

    def test_module_imports(self):
        """Test that the httpServer module can be imported and has required exports"""
        print("\n🔍 Testing HTTP Server Module Imports...")
        
        try:
            # Change to the src directory to import the module
            sys.path.insert(0, '/app/src/lib')
            
            # Test if the module exists and can be read
            module_path = '/app/src/lib/httpServer.js'
            if not os.path.exists(module_path):
                return self.log_test("Module File Exists", False, "httpServer.js not found")
            
            # Read the module content and check for required exports
            with open(module_path, 'r') as f:
                content = f.read()
            
            required_exports = [
                'DEFAULT_PORT',
                'DEFAULT_CORS_ORIGIN', 
                'startServer',
                'stopServer',
                'getServerStatus',
                'updateConfig',
                'setModelPath'
            ]
            
            missing_exports = []
            for export in required_exports:
                if export not in content:
                    missing_exports.append(export)
            
            if missing_exports:
                return self.log_test("Module Exports", False, f"Missing exports: {missing_exports}")
            
            # Check for specific default values
            if 'DEFAULT_PORT = 3000' not in content:
                return self.log_test("DEFAULT_PORT Value", False, "DEFAULT_PORT should be 3000")
            
            if "DEFAULT_CORS_ORIGIN = '*'" not in content:
                return self.log_test("DEFAULT_CORS_ORIGIN Value", False, "DEFAULT_CORS_ORIGIN should be '*'")
                
            self.log_test("Module Exports", True, "All required exports found")
            self.log_test("Default Values", True, "DEFAULT_PORT=3000, DEFAULT_CORS_ORIGIN='*'")
            
            return True
            
        except Exception as e:
            return self.log_test("Module Import", False, f"Error importing module: {str(e)}")

    def start_test_server(self):
        """Start a test HTTP server using Node.js"""
        print("\n🚀 Starting test HTTP server...")
        
        try:
            # Create a simple test script that starts the server
            test_server_script = '''
const httpServer = require('./src/lib/httpServer.js');

console.log('Starting test server...');
httpServer.startServer({ port: 3000 })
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
            
            with open('/app/test_server.js', 'w') as f:
                f.write(test_server_script)
            
            # Start the server process
            self.server_process = subprocess.Popen(
                ['node', '/app/test_server.js'],
                cwd='/app',
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                preexec_fn=os.setsid  # Create new process group
            )
            
            # Wait a bit for server to start
            time.sleep(3)
            
            # Check if process is still running
            if self.server_process.poll() is not None:
                stdout, stderr = self.server_process.communicate()
                return self.log_test("Server Startup", False, f"Server failed to start. stderr: {stderr.decode()}")
            
            return self.log_test("Server Startup", True, "Test server started successfully")
            
        except Exception as e:
            return self.log_test("Server Startup", False, f"Error starting server: {str(e)}")

    def stop_test_server(self):
        """Stop the test HTTP server"""
        if self.server_process:
            print("\n🛑 Stopping test server...")
            try:
                # Send SIGINT to the process group
                os.killpg(os.getpgid(self.server_process.pid), signal.SIGINT)
                self.server_process.wait(timeout=5)
                self.log_test("Server Shutdown", True, "Server stopped successfully")
            except subprocess.TimeoutExpired:
                # Force kill if it doesn't stop gracefully
                os.killpg(os.getpgid(self.server_process.pid), signal.SIGKILL)
                self.log_test("Server Shutdown", True, "Server force-killed")
            except Exception as e:
                self.log_test("Server Shutdown", False, f"Error stopping server: {str(e)}")
            finally:
                self.server_process = None

    def test_health_endpoint(self):
        """Test GET /health endpoint"""
        print("\n🏥 Testing /health endpoint...")
        
        try:
            response = requests.get(f"{self.base_url}/health", timeout=5)
            
            if response.status_code != 200:
                return self.log_test("Health Endpoint Status", False, f"Expected 200, got {response.status_code}")
            
            try:
                data = response.json()
            except json.JSONDecodeError:
                return self.log_test("Health Endpoint JSON", False, "Response is not valid JSON")
            
            # Check required fields
            required_fields = ['status', 'modelLoaded', 'port', 'timestamp']
            missing_fields = [field for field in required_fields if field not in data]
            
            if missing_fields:
                return self.log_test("Health Endpoint Fields", False, f"Missing fields: {missing_fields}")
            
            # Check field values
            if data['status'] != 'ok':
                return self.log_test("Health Status Value", False, f"Expected status 'ok', got '{data['status']}'")
            
            if data['port'] != 3000:
                return self.log_test("Health Port Value", False, f"Expected port 3000, got {data['port']}")
            
            # Check CORS headers
            cors_header = response.headers.get('Access-Control-Allow-Origin')
            if cors_header != '*':
                return self.log_test("Health CORS Headers", False, f"Expected CORS origin '*', got '{cors_header}'")
            
            self.log_test("Health Endpoint", True, "All health checks passed", data)
            return True
            
        except requests.exceptions.RequestException as e:
            return self.log_test("Health Endpoint", False, f"Request failed: {str(e)}")

    def test_info_endpoint(self):
        """Test GET /info endpoint"""
        print("\n📋 Testing /info endpoint...")
        
        try:
            response = requests.get(f"{self.base_url}/info", timeout=5)
            
            if response.status_code != 200:
                return self.log_test("Info Endpoint Status", False, f"Expected 200, got {response.status_code}")
            
            try:
                data = response.json()
            except json.JSONDecodeError:
                return self.log_test("Info Endpoint JSON", False, "Response is not valid JSON")
            
            # Check required fields
            required_fields = ['name', 'version', 'endpoints', 'config']
            missing_fields = [field for field in required_fields if field not in data]
            
            if missing_fields:
                return self.log_test("Info Endpoint Fields", False, f"Missing fields: {missing_fields}")
            
            # Check specific values
            if data['name'] != 'Electron-BitNet-CORS':
                return self.log_test("Info App Name", False, f"Expected 'Electron-BitNet-CORS', got '{data['name']}'")
            
            if data['version'] != '0.4.0':
                return self.log_test("Info App Version", False, f"Expected '0.4.0', got '{data['version']}'")
            
            # Check endpoints list
            if not isinstance(data['endpoints'], list) or len(data['endpoints']) < 3:
                return self.log_test("Info Endpoints List", False, "Expected at least 3 endpoints")
            
            # Check CORS headers
            cors_header = response.headers.get('Access-Control-Allow-Origin')
            if cors_header != '*':
                return self.log_test("Info CORS Headers", False, f"Expected CORS origin '*', got '{cors_header}'")
            
            self.log_test("Info Endpoint", True, "All info checks passed", data)
            return True
            
        except requests.exceptions.RequestException as e:
            return self.log_test("Info Endpoint", False, f"Request failed: {str(e)}")

    def test_generate_endpoint_errors(self):
        """Test POST /generate endpoint error conditions"""
        print("\n🚫 Testing /generate endpoint error conditions...")
        
        # Test missing prompt (400 error)
        try:
            response = requests.post(
                f"{self.base_url}/generate",
                json={},
                timeout=5
            )
            
            if response.status_code != 400:
                self.log_test("Generate Missing Prompt", False, f"Expected 400, got {response.status_code}")
            else:
                data = response.json()
                if 'error' not in data or 'prompt' not in data['message'].lower():
                    self.log_test("Generate Missing Prompt", False, "Error message should mention prompt")
                else:
                    self.log_test("Generate Missing Prompt", True, "400 error for missing prompt")
        
        except requests.exceptions.RequestException as e:
            self.log_test("Generate Missing Prompt", False, f"Request failed: {str(e)}")
        
        # Test empty prompt (400 error)
        try:
            response = requests.post(
                f"{self.base_url}/generate",
                json={"prompt": ""},
                timeout=5
            )
            
            if response.status_code != 400:
                self.log_test("Generate Empty Prompt", False, f"Expected 400, got {response.status_code}")
            else:
                self.log_test("Generate Empty Prompt", True, "400 error for empty prompt")
        
        except requests.exceptions.RequestException as e:
            self.log_test("Generate Empty Prompt", False, f"Request failed: {str(e)}")
        
        # Test model not loaded (503 error)
        try:
            response = requests.post(
                f"{self.base_url}/generate",
                json={"prompt": "Hello world"},
                timeout=5
            )
            
            if response.status_code != 503:
                self.log_test("Generate No Model", False, f"Expected 503, got {response.status_code}")
            else:
                data = response.json()
                if 'error' not in data or 'model' not in data['message'].lower():
                    self.log_test("Generate No Model", False, "Error message should mention model")
                else:
                    self.log_test("Generate No Model", True, "503 error when model not loaded")
        
        except requests.exceptions.RequestException as e:
            self.log_test("Generate No Model", False, f"Request failed: {str(e)}")

        # Check CORS headers on error responses
        try:
            response = requests.post(f"{self.base_url}/generate", json={})
            cors_header = response.headers.get('Access-Control-Allow-Origin')
            if cors_header != '*':
                self.log_test("Generate CORS on Error", False, f"Expected CORS '*', got '{cors_header}'")
            else:
                self.log_test("Generate CORS on Error", True, "CORS headers present on error responses")
        except:
            self.log_test("Generate CORS on Error", False, "Could not test CORS on error")

    def test_cors_preflight(self):
        """Test CORS preflight OPTIONS request"""
        print("\n🌐 Testing CORS preflight...")
        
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
            
            # Check CORS headers
            cors_origin = response.headers.get('Access-Control-Allow-Origin')
            cors_methods = response.headers.get('Access-Control-Allow-Methods')
            cors_headers = response.headers.get('Access-Control-Allow-Headers')
            
            if cors_origin != '*':
                return self.log_test("CORS Preflight Origin", False, f"Expected '*', got '{cors_origin}'")
            
            if 'POST' not in str(cors_methods):
                return self.log_test("CORS Preflight Methods", False, f"POST not in allowed methods: {cors_methods}")
            
            if 'Content-Type' not in str(cors_headers):
                return self.log_test("CORS Preflight Headers", False, f"Content-Type not in allowed headers: {cors_headers}")
            
            self.log_test("CORS Preflight", True, "CORS preflight working correctly")
            return True
            
        except requests.exceptions.RequestException as e:
            return self.log_test("CORS Preflight", False, f"Request failed: {str(e)}")

    def test_build_verification(self):
        """Test build processes (Astro and Webpack)"""
        print("\n🔨 Testing build verification...")
        
        # Check if Astro build files exist
        astro_dist_path = '/app/astroDist'
        if not os.path.exists(astro_dist_path):
            self.log_test("Astro Build", False, "astroDist directory not found")
        else:
            # Check for api-server page
            api_server_path = os.path.join(astro_dist_path, 'api-server', 'index.html')
            if os.path.exists(api_server_path):
                self.log_test("Astro API Server Page", True, "API server page built successfully")
            else:
                self.log_test("Astro API Server Page", False, "API server page not found in build")
            
            # Check for main index
            main_index_path = os.path.join(astro_dist_path, 'index.html')
            if os.path.exists(main_index_path):
                self.log_test("Astro Main Page", True, "Main page built successfully")
            else:
                self.log_test("Astro Main Page", False, "Main index.html not found")
        
        # Check compiled Electron files
        app_path = '/app/app'
        if os.path.exists(app_path):
            bg_path = os.path.join(app_path, 'background.js')
            preload_path = os.path.join(app_path, 'preload.js')
            
            if os.path.exists(bg_path):
                self.log_test("Webpack Background", True, "background.js compiled")
            else:
                self.log_test("Webpack Background", False, "background.js not found")
            
            if os.path.exists(preload_path):
                self.log_test("Webpack Preload", True, "preload.js compiled")
            else:
                self.log_test("Webpack Preload", False, "preload.js not found")
        else:
            self.log_test("Webpack Compilation", False, "app directory not found")

    def run_all_tests(self):
        """Run all tests in sequence"""
        print("🧪 Starting Electron-BitNet-CORS Backend Tests")
        print("=" * 60)
        
        # Test 1: Module imports and exports
        self.test_module_imports()
        
        # Test 2: Build verification
        self.test_build_verification()
        
        # Test 3: Start server and test endpoints
        if self.start_test_server():
            time.sleep(2)  # Give server time to fully start
            
            self.test_health_endpoint()
            self.test_info_endpoint()
            self.test_generate_endpoint_errors()
            self.test_cors_preflight()
            
            self.stop_test_server()
        
        # Print summary
        print("\n" + "=" * 60)
        print(f"📊 Test Summary: {self.tests_passed}/{self.tests_run} tests passed")
        
        if self.tests_passed == self.tests_run:
            print("🎉 All tests passed!")
            return 0
        else:
            print("❌ Some tests failed!")
            return 1

    def get_test_report(self):
        """Get detailed test report"""
        return {
            "summary": f"Completed testing of Electron-BitNet-CORS HTTP server. {self.tests_passed}/{self.tests_run} tests passed.",
            "total_tests": self.tests_run,
            "passed_tests": self.tests_passed,
            "failed_tests": self.tests_run - self.tests_passed,
            "test_results": self.test_results,
            "timestamp": datetime.now().isoformat()
        }

def main():
    """Main test runner"""
    tester = ElectronBitNetTester()
    
    try:
        exit_code = tester.run_all_tests()
        
        # Save detailed report
        report = tester.get_test_report()
        with open('/app/test_reports/backend_test_results.json', 'w') as f:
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