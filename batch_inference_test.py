#!/usr/bin/env python3
"""
Batch Inference Test Suite for Electron-BitNet-CORS HTTP Server
Tests the new batch processing and async job management endpoints
"""

import requests
import json
import sys
import time
import subprocess
import os
from datetime import datetime
import signal

class BatchInferenceTester:
    def __init__(self):
        self.base_url = "http://localhost:3000"
        self.server_process = None
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []
        self.created_jobs = []  # Track jobs for cleanup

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
        """Start a test HTTP server using Node.js"""
        print("\n🚀 Starting test HTTP server for batch inference testing...")
        
        try:
            # Create a simple test script that starts the server
            test_server_script = '''
const httpServer = require('./src/lib/httpServer.js');

console.log('Starting batch inference test server...');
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
            
            with open('/app/test_batch_server.js', 'w') as f:
                f.write(test_server_script)
            
            # Start the server process
            self.server_process = subprocess.Popen(
                ['node', '/app/test_batch_server.js'],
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

    def test_batch_generate_validation(self):
        """Test POST /generate/batch validation"""
        print("\n📦 Testing /generate/batch validation...")
        
        # Test empty prompts array (400 error)
        try:
            response = requests.post(
                f"{self.base_url}/generate/batch",
                json={"prompts": []},
                timeout=5
            )
            
            if response.status_code != 400:
                self.log_test("Batch Empty Array", False, f"Expected 400, got {response.status_code}")
            else:
                data = response.json()
                if 'error' not in data or 'prompts must be a non-empty array' not in data['message']:
                    self.log_test("Batch Empty Array", False, "Error message should mention non-empty array requirement")
                else:
                    self.log_test("Batch Empty Array", True, "400 error for empty prompts array")
        except requests.exceptions.RequestException as e:
            self.log_test("Batch Empty Array", False, f"Request failed: {str(e)}")

        # Test missing prompts field (400 error)
        try:
            response = requests.post(
                f"{self.base_url}/generate/batch",
                json={},
                timeout=5
            )
            
            if response.status_code != 400:
                self.log_test("Batch Missing Prompts", False, f"Expected 400, got {response.status_code}")
            else:
                self.log_test("Batch Missing Prompts", True, "400 error for missing prompts field")
        except requests.exceptions.RequestException as e:
            self.log_test("Batch Missing Prompts", False, f"Request failed: {str(e)}")

        # Test prompts limit (100 max)
        try:
            large_prompts = [f"Test prompt {i}" for i in range(101)]
            response = requests.post(
                f"{self.base_url}/generate/batch",
                json={"prompts": large_prompts},
                timeout=5
            )
            
            if response.status_code != 400:
                self.log_test("Batch Prompts Limit", False, f"Expected 400, got {response.status_code}")
            else:
                data = response.json()
                if 'Maximum 100 prompts' not in data['message']:
                    self.log_test("Batch Prompts Limit", False, "Error message should mention 100 prompt limit")
                else:
                    self.log_test("Batch Prompts Limit", True, "400 error for >100 prompts")
        except requests.exceptions.RequestException as e:
            self.log_test("Batch Prompts Limit", False, f"Request failed: {str(e)}")

    def test_batch_generate_model_not_loaded(self):
        """Test POST /generate/batch with no model loaded (503 error expected)"""
        print("\n🚫 Testing /generate/batch with no model loaded...")
        
        try:
            response = requests.post(
                f"{self.base_url}/generate/batch",
                json={"prompts": ["Hello world", "Test prompt"]},
                timeout=5
            )
            
            if response.status_code != 503:
                self.log_test("Batch No Model Sequential", False, f"Expected 503, got {response.status_code}")
            else:
                data = response.json()
                if 'Model not loaded' not in data['error']:
                    self.log_test("Batch No Model Sequential", False, "Error message should mention model not loaded")
                else:
                    self.log_test("Batch No Model Sequential", True, "503 error when model not loaded (sequential)")
        except requests.exceptions.RequestException as e:
            self.log_test("Batch No Model Sequential", False, f"Request failed: {str(e)}")

        # Test parallel mode
        try:
            response = requests.post(
                f"{self.base_url}/generate/batch",
                json={"prompts": ["Hello world", "Test prompt"], "parallel": True},
                timeout=5
            )
            
            if response.status_code != 503:
                self.log_test("Batch No Model Parallel", False, f"Expected 503, got {response.status_code}")
            else:
                self.log_test("Batch No Model Parallel", True, "503 error when model not loaded (parallel)")
        except requests.exceptions.RequestException as e:
            self.log_test("Batch No Model Parallel", False, f"Request failed: {str(e)}")

    def test_async_generate_validation(self):
        """Test POST /generate/async validation"""
        print("\n⚡ Testing /generate/async validation...")
        
        # Test missing prompt/prompts (400 error)
        try:
            response = requests.post(
                f"{self.base_url}/generate/async",
                json={},
                timeout=5
            )
            
            if response.status_code != 400:
                self.log_test("Async Missing Prompts", False, f"Expected 400, got {response.status_code}")
            else:
                data = response.json()
                if 'prompt (string) or prompts (array) is required' not in data['message']:
                    self.log_test("Async Missing Prompts", False, "Error message should mention prompt/prompts requirement")
                else:
                    self.log_test("Async Missing Prompts", True, "400 error for missing prompt/prompts")
        except requests.exceptions.RequestException as e:
            self.log_test("Async Missing Prompts", False, f"Request failed: {str(e)}")

        # Test model not loaded (503 error)
        try:
            response = requests.post(
                f"{self.base_url}/generate/async",
                json={"prompt": "Test prompt"},
                timeout=5
            )
            
            if response.status_code != 503:
                self.log_test("Async No Model", False, f"Expected 503, got {response.status_code}")
            else:
                self.log_test("Async No Model", True, "503 error when model not loaded")
        except requests.exceptions.RequestException as e:
            self.log_test("Async No Model", False, f"Request failed: {str(e)}")

    def test_async_job_creation_structure(self):
        """Test async job creation structure (without model)"""
        print("\n🏗️ Testing async job creation structure...")
        
        # This test focuses on the API structure, not actual processing
        try:
            response = requests.post(
                f"{self.base_url}/generate/async",
                json={"prompt": "Test prompt"},
                timeout=5
            )
            
            # We expect 503 due to no model, but the structure should still be correct
            if response.status_code == 503:
                self.log_test("Async Job Structure", True, "Expected 503 response for no model loaded")
            else:
                # If somehow it works (shouldn't without model), check the structure
                if response.status_code == 202:
                    data = response.json()
                    required_fields = ['success', 'job_id', 'status', 'prompts_count']
                    missing_fields = [field for field in required_fields if field not in data]
                    
                    if missing_fields:
                        self.log_test("Async Job Structure", False, f"Missing fields: {missing_fields}")
                    else:
                        job_id = data['job_id']
                        self.created_jobs.append(job_id)
                        self.log_test("Async Job Structure", True, f"Job created with ID: {job_id}", data)
                else:
                    self.log_test("Async Job Structure", False, f"Unexpected status code: {response.status_code}")
        except requests.exceptions.RequestException as e:
            self.log_test("Async Job Structure", False, f"Request failed: {str(e)}")

    def test_jobs_list_endpoint(self):
        """Test GET /jobs endpoint"""
        print("\n📋 Testing GET /jobs endpoint...")
        
        try:
            response = requests.get(f"{self.base_url}/jobs", timeout=5)
            
            if response.status_code != 200:
                self.log_test("Jobs List Status", False, f"Expected 200, got {response.status_code}")
                return
            
            try:
                data = response.json()
            except json.JSONDecodeError:
                self.log_test("Jobs List JSON", False, "Response is not valid JSON")
                return
            
            # Check required fields
            required_fields = ['total', 'queued', 'processing', 'completed', 'failed', 'jobs']
            missing_fields = [field for field in required_fields if field not in data]
            
            if missing_fields:
                self.log_test("Jobs List Fields", False, f"Missing fields: {missing_fields}")
                return
            
            # Check that all counts are integers
            for field in ['total', 'queued', 'processing', 'completed', 'failed']:
                if not isinstance(data[field], int):
                    self.log_test("Jobs List Types", False, f"{field} should be integer, got {type(data[field])}")
                    return
            
            # Check that jobs is an array
            if not isinstance(data['jobs'], list):
                self.log_test("Jobs List Array", False, "jobs should be an array")
                return
            
            # Check CORS headers
            cors_header = response.headers.get('Access-Control-Allow-Origin')
            if cors_header != '*':
                self.log_test("Jobs List CORS", False, f"Expected CORS '*', got '{cors_header}'")
                return
            
            self.log_test("Jobs List Endpoint", True, f"Jobs list working correctly. Total: {data['total']}", data)
            
        except requests.exceptions.RequestException as e:
            self.log_test("Jobs List Endpoint", False, f"Request failed: {str(e)}")

    def test_job_details_endpoint(self):
        """Test GET /jobs/:jobId endpoint"""
        print("\n🔍 Testing GET /jobs/:jobId endpoint...")
        
        # Test non-existent job (404 error)
        try:
            fake_job_id = "job_fake_12345"
            response = requests.get(f"{self.base_url}/jobs/{fake_job_id}", timeout=5)
            
            if response.status_code != 404:
                self.log_test("Job Details 404", False, f"Expected 404, got {response.status_code}")
            else:
                data = response.json()
                if 'Job not found' not in data['error']:
                    self.log_test("Job Details 404", False, "Error message should mention job not found")
                else:
                    self.log_test("Job Details 404", True, "404 error for non-existent job")
        except requests.exceptions.RequestException as e:
            self.log_test("Job Details 404", False, f"Request failed: {str(e)}")

    def test_job_deletion_endpoint(self):
        """Test DELETE /jobs/:jobId endpoint"""
        print("\n🗑️ Testing DELETE /jobs/:jobId endpoint...")
        
        # Test non-existent job deletion (404 error)
        try:
            fake_job_id = "job_fake_12345"
            response = requests.delete(f"{self.base_url}/jobs/{fake_job_id}", timeout=5)
            
            if response.status_code != 404:
                self.log_test("Job Delete 404", False, f"Expected 404, got {response.status_code}")
            else:
                data = response.json()
                if 'Job not found' not in data['error']:
                    self.log_test("Job Delete 404", False, "Error message should mention job not found")
                else:
                    self.log_test("Job Delete 404", True, "404 error for deleting non-existent job")
        except requests.exceptions.RequestException as e:
            self.log_test("Job Delete 404", False, f"Request failed: {str(e)}")

    def test_info_endpoint_batch_features(self):
        """Test GET /info endpoint includes batch processing endpoints"""
        print("\n📋 Testing /info endpoint for batch features...")
        
        try:
            response = requests.get(f"{self.base_url}/info", timeout=5)
            
            if response.status_code != 200:
                self.log_test("Info Batch Features", False, f"Expected 200, got {response.status_code}")
                return
            
            data = response.json()
            
            # Check for batch endpoints in the endpoints list
            if 'endpoints' not in data or not isinstance(data['endpoints'], list):
                self.log_test("Info Batch Features", False, "endpoints field missing or not array")
                return
            
            endpoint_paths = [ep.get('path', '') for ep in data['endpoints']]
            
            expected_batch_endpoints = [
                '/generate/batch',
                '/generate/async',
                '/jobs/:jobId',
                '/jobs'
            ]
            
            missing_endpoints = []
            for endpoint in expected_batch_endpoints:
                if endpoint not in endpoint_paths:
                    missing_endpoints.append(endpoint)
            
            if missing_endpoints:
                self.log_test("Info Batch Endpoints", False, f"Missing batch endpoints: {missing_endpoints}")
            else:
                self.log_test("Info Batch Endpoints", True, "All batch endpoints listed in /info")
            
            # Check for stats section
            if 'stats' in data:
                stats = data['stats']
                expected_stats = ['activeJobs', 'queuedJobs', 'totalJobsTracked']
                missing_stats = [stat for stat in expected_stats if stat not in stats]
                
                if missing_stats:
                    self.log_test("Info Queue Stats", False, f"Missing queue stats: {missing_stats}")
                else:
                    self.log_test("Info Queue Stats", True, f"Queue stats present: {stats}")
            else:
                self.log_test("Info Queue Stats", False, "stats field missing from /info response")
            
            # Check for maxConcurrent in config
            if 'config' in data and 'maxConcurrent' in data['config']:
                max_concurrent = data['config']['maxConcurrent']
                if isinstance(max_concurrent, int) and max_concurrent > 0:
                    self.log_test("Info Max Concurrent", True, f"maxConcurrent configured: {max_concurrent}")
                else:
                    self.log_test("Info Max Concurrent", False, f"maxConcurrent should be positive integer, got: {max_concurrent}")
            else:
                self.log_test("Info Max Concurrent", False, "maxConcurrent not found in config")
            
        except requests.exceptions.RequestException as e:
            self.log_test("Info Batch Features", False, f"Request failed: {str(e)}")

    def test_cors_on_new_endpoints(self):
        """Test CORS headers on new batch endpoints"""
        print("\n🌐 Testing CORS on new batch endpoints...")
        
        endpoints_to_test = [
            ('POST', '/generate/batch'),
            ('POST', '/generate/async'),
            ('GET', '/jobs'),
            ('DELETE', '/jobs/fake_id')
        ]
        
        for method, endpoint in endpoints_to_test:
            try:
                response = requests.options(
                    f"{self.base_url}{endpoint}",
                    headers={
                        'Access-Control-Request-Method': method,
                        'Access-Control-Request-Headers': 'Content-Type',
                        'Origin': 'http://example.com'
                    },
                    timeout=5
                )
                
                cors_origin = response.headers.get('Access-Control-Allow-Origin')
                if cors_origin != '*':
                    self.log_test(f"CORS {method} {endpoint}", False, f"Expected '*', got '{cors_origin}'")
                else:
                    self.log_test(f"CORS {method} {endpoint}", True, "CORS headers correct")
                    
            except requests.exceptions.RequestException as e:
                self.log_test(f"CORS {method} {endpoint}", False, f"Request failed: {str(e)}")

    def cleanup_test_jobs(self):
        """Clean up any jobs created during testing"""
        print("\n🧹 Cleaning up test jobs...")
        
        for job_id in self.created_jobs:
            try:
                requests.delete(f"{self.base_url}/jobs/{job_id}", timeout=2)
            except:
                pass  # Ignore errors during cleanup

    def run_all_tests(self):
        """Run all batch inference tests in sequence"""
        print("🧪 Starting Batch Inference Feature Tests")
        print("=" * 60)
        
        # Start server and test endpoints
        if self.start_test_server():
            time.sleep(2)  # Give server time to fully start
            
            # Test batch endpoint validation
            self.test_batch_generate_validation()
            
            # Test batch endpoint with no model (expected 503)
            self.test_batch_generate_model_not_loaded()
            
            # Test async endpoint validation
            self.test_async_generate_validation()
            
            # Test async job structure
            self.test_async_job_creation_structure()
            
            # Test jobs list endpoint
            self.test_jobs_list_endpoint()
            
            # Test job details endpoint
            self.test_job_details_endpoint()
            
            # Test job deletion endpoint
            self.test_job_deletion_endpoint()
            
            # Test info endpoint for batch features
            self.test_info_endpoint_batch_features()
            
            # Test CORS on new endpoints
            self.test_cors_on_new_endpoints()
            
            # Clean up any created jobs
            self.cleanup_test_jobs()
            
            self.stop_test_server()
        
        # Print summary
        print("\n" + "=" * 60)
        print(f"📊 Batch Inference Test Summary: {self.tests_passed}/{self.tests_run} tests passed")
        
        if self.tests_passed == self.tests_run:
            print("🎉 All batch inference tests passed!")
            return 0
        else:
            print("❌ Some batch inference tests failed!")
            return 1

    def get_test_report(self):
        """Get detailed test report"""
        return {
            "summary": f"Completed testing of batch inference and async job management features. {self.tests_passed}/{self.tests_run} tests passed.",
            "total_tests": self.tests_run,
            "passed_tests": self.tests_passed,
            "failed_tests": self.tests_run - self.tests_passed,
            "test_results": self.test_results,
            "timestamp": datetime.now().isoformat()
        }

def main():
    """Main test runner"""
    tester = BatchInferenceTester()
    
    try:
        exit_code = tester.run_all_tests()
        
        # Save detailed report
        report = tester.get_test_report()
        with open('/app/test_reports/batch_inference_results.json', 'w') as f:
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