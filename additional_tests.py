#!/usr/bin/env python3
"""
Additional HTTP Server Integration Tests
Tests server status, configuration, and model path functionality
"""

import subprocess
import os
import time
import json
import sys

class ServerStatusTester:
    def __init__(self):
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

    def test_server_status_functions(self):
        """Test server status and configuration functions"""
        print("\n📊 Testing Server Status Functions...")
        
        try:
            # Create a test script to test server status functions
            test_script = '''
const httpServer = require('./src/lib/httpServer.js');

console.log('Testing server functions...');

// Test 1: Initial status (should be stopped)
let status = httpServer.getServerStatus();
console.log('Initial Status:', JSON.stringify(status));

// Test 2: Update configuration
const newConfig = { port: 3001, threads: 8, ctxSize: 4096 };
const updatedConfig = httpServer.updateConfig(newConfig);
console.log('Updated Config:', JSON.stringify(updatedConfig));

// Test 3: Set model path
httpServer.setModelPath('/test/model.gguf');
status = httpServer.getServerStatus();
console.log('Status with Model:', JSON.stringify(status));

// Test 4: Start server with custom config
httpServer.startServer({ port: 3001 })
    .then(result => {
        console.log('Start Result:', JSON.stringify(result));
        
        // Test 5: Status when running
        const runningStatus = httpServer.getServerStatus();
        console.log('Running Status:', JSON.stringify(runningStatus));
        
        // Test 6: Try to start again (should indicate already running)
        return httpServer.startServer({ port: 3001 });
    })
    .then(result => {
        console.log('Second Start Result:', JSON.stringify(result));
        
        // Test 7: Stop server
        return httpServer.stopServer();
    })
    .then(result => {
        console.log('Stop Result:', JSON.stringify(result));
        
        // Test 8: Final status (should be stopped)
        const finalStatus = httpServer.getServerStatus();
        console.log('Final Status:', JSON.stringify(finalStatus));
        
        console.log('All server function tests completed successfully');
        process.exit(0);
    })
    .catch(error => {
        console.error('Error in server function tests:', error);
        process.exit(1);
    });
'''
            
            with open('/app/test_server_functions.js', 'w') as f:
                f.write(test_script)
            
            # Run the test script
            result = subprocess.run(
                ['node', '/app/test_server_functions.js'],
                cwd='/app',
                capture_output=True,
                text=True,
                timeout=15
            )
            
            if result.returncode != 0:
                return self.log_test("Server Functions", False, f"Script failed: {result.stderr}")
            
            output = result.stdout
            lines = output.strip().split('\n')
            
            # Parse and verify the outputs
            status_checks = []
            
            for line in lines:
                if 'Initial Status:' in line:
                    try:
                        status_json = line.split('Initial Status:')[1].strip()
                        status = json.loads(status_json)
                        if not status['running']:
                            status_checks.append("Initial status correctly shows not running")
                        else:
                            status_checks.append("ERROR: Initial status should show not running")
                    except:
                        status_checks.append("ERROR: Could not parse initial status")
                
                elif 'Updated Config:' in line:
                    try:
                        config_json = line.split('Updated Config:')[1].strip()
                        config = json.loads(config_json)
                        if config['port'] == 3001 and config['threads'] == 8:
                            status_checks.append("Configuration update working correctly")
                        else:
                            status_checks.append("ERROR: Configuration not updated properly")
                    except:
                        status_checks.append("ERROR: Could not parse updated config")
                
                elif 'Status with Model:' in line:
                    try:
                        status_json = line.split('Status with Model:')[1].strip()
                        status = json.loads(status_json)
                        if status['modelPath'] == '/test/model.gguf':
                            status_checks.append("Model path setting working correctly")
                        else:
                            status_checks.append("ERROR: Model path not set properly")
                    except:
                        status_checks.append("ERROR: Could not parse model status")
                
                elif 'Start Result:' in line:
                    try:
                        result_json = line.split('Start Result:')[1].strip()
                        start_result = json.loads(result_json)
                        if start_result.get('success'):
                            status_checks.append("Server start function working correctly")
                        else:
                            status_checks.append("ERROR: Server start failed")
                    except:
                        status_checks.append("ERROR: Could not parse start result")
                
                elif 'Running Status:' in line:
                    try:
                        status_json = line.split('Running Status:')[1].strip()
                        status = json.loads(status_json)
                        if status['running'] and status['port'] == 3001:
                            status_checks.append("Running status correctly shows server active")
                        else:
                            status_checks.append("ERROR: Running status not correct")
                    except:
                        status_checks.append("ERROR: Could not parse running status")
                
                elif 'Second Start Result:' in line:
                    try:
                        result_json = line.split('Second Start Result:')[1].strip()
                        start_result = json.loads(result_json)
                        if start_result.get('success'):
                            status_checks.append("Duplicate start handling working correctly")
                        else:
                            status_checks.append("ERROR: Duplicate start should succeed with message")
                    except:
                        status_checks.append("ERROR: Could not parse second start result")
                
                elif 'Stop Result:' in line:
                    try:
                        result_json = line.split('Stop Result:')[1].strip()
                        stop_result = json.loads(result_json)
                        if stop_result.get('success'):
                            status_checks.append("Server stop function working correctly")
                        else:
                            status_checks.append("ERROR: Server stop failed")
                    except:
                        status_checks.append("ERROR: Could not parse stop result")
                
                elif 'Final Status:' in line:
                    try:
                        status_json = line.split('Final Status:')[1].strip()
                        status = json.loads(status_json)
                        if not status['running']:
                            status_checks.append("Final status correctly shows server stopped")
                        else:
                            status_checks.append("ERROR: Final status should show server stopped")
                    except:
                        status_checks.append("ERROR: Could not parse final status")
            
            # Evaluate results
            errors = [check for check in status_checks if check.startswith("ERROR:")]
            if errors:
                return self.log_test("Server Functions", False, f"Issues found: {errors}")
            else:
                return self.log_test("Server Functions", True, f"All {len(status_checks)} status checks passed", {"checks": status_checks})
            
        except subprocess.TimeoutExpired:
            return self.log_test("Server Functions", False, "Test timed out")
        except Exception as e:
            return self.log_test("Server Functions", False, f"Error running test: {str(e)}")

    def test_module_dependencies(self):
        """Test that all required Node.js modules are available"""
        print("\n📦 Testing Node.js Dependencies...")
        
        required_modules = ['express', 'cors', 'child_process', 'path', 'fs', 'electron']
        
        for module in required_modules:
            try:
                test_script = f'''
try {{
    require('{module}');
    console.log('MODULE_OK:{module}');
}} catch (error) {{
    console.log('MODULE_ERROR:{module}:' + error.message);
}}
'''
                
                result = subprocess.run(
                    ['node', '-e', test_script],
                    cwd='/app',
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                
                if 'MODULE_OK:' in result.stdout:
                    self.log_test(f"Module {module}", True, f"Module {module} available")
                else:
                    self.log_test(f"Module {module}", False, f"Module {module} not available: {result.stdout}")
                    
            except Exception as e:
                self.log_test(f"Module {module}", False, f"Error testing module: {str(e)}")

    def run_additional_tests(self):
        """Run additional integration tests"""
        print("🔧 Starting Additional Server Integration Tests")
        print("=" * 60)
        
        self.test_module_dependencies()
        self.test_server_status_functions()
        
        # Print summary
        print("\n" + "=" * 60)
        print(f"📊 Additional Test Summary: {self.tests_passed}/{self.tests_run} tests passed")
        
        return {
            "summary": f"Additional server integration tests completed. {self.tests_passed}/{self.tests_run} tests passed.",
            "total_tests": self.tests_run,
            "passed_tests": self.tests_passed,
            "failed_tests": self.tests_run - self.tests_passed,
            "test_results": self.test_results
        }

def main():
    """Main test runner for additional tests"""
    tester = ServerStatusTester()
    
    try:
        report = tester.run_additional_tests()
        
        # Save results
        with open('/app/test_reports/additional_test_results.json', 'w') as f:
            json.dump(report, f, indent=2)
        
        return 0 if report['passed_tests'] == report['total_tests'] else 1
        
    except Exception as e:
        print(f"\n💥 Unexpected error: {str(e)}")
        return 1

if __name__ == "__main__":
    sys.exit(main())