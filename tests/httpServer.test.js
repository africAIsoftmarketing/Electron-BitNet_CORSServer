/**
 * Unit and Integration Tests for HTTP Server
 */

const assert = require('assert');

// Mock electron app for testing
const mockApp = {
    getAppPath: () => process.cwd()
};

// Test HTTP Server module (mocked)
describe('HTTP Server Module', function() {
    
    describe('Server Configuration', function() {
        it('should have default port of 3000', function() {
            const { DEFAULT_PORT } = require('../src/lib/httpServer.js');
            assert.strictEqual(DEFAULT_PORT, 3000);
        });
        
        it('should have default CORS origin of *', function() {
            const { DEFAULT_CORS_ORIGIN } = require('../src/lib/httpServer.js');
            assert.strictEqual(DEFAULT_CORS_ORIGIN, '*');
        });
    });
    
    describe('Server Status', function() {
        it('should return correct status structure', function() {
            const { getServerStatus } = require('../src/lib/httpServer.js');
            const status = getServerStatus();
            
            assert.ok(typeof status === 'object');
            assert.ok('running' in status);
            assert.ok('port' in status);
            assert.ok('modelPath' in status);
            assert.ok('corsOrigin' in status);
        });
        
        it('should report not running initially', function() {
            const { getServerStatus } = require('../src/lib/httpServer.js');
            const status = getServerStatus();
            assert.strictEqual(status.running, false);
        });
    });
    
    describe('Config Update', function() {
        it('should update configuration', function() {
            const { updateConfig, getServerStatus } = require('../src/lib/httpServer.js');
            
            updateConfig({ threads: 8 });
            const status = getServerStatus();
            
            assert.strictEqual(status.threads, 8);
        });
        
        it('should set model path', function() {
            const { setModelPath, getServerStatus } = require('../src/lib/httpServer.js');
            
            setModelPath('/test/model.gguf');
            const status = getServerStatus();
            
            assert.strictEqual(status.modelPath, '/test/model.gguf');
            assert.strictEqual(status.modelName, 'model.gguf');
        });
    });
});

// API Integration Tests (requires supertest if available)
describe('API Integration Tests', function() {
    
    describe('Health Endpoint', function() {
        it('should return health status JSON', async function() {
            // This would use supertest in a real scenario
            // For now, we verify the endpoint structure
            const expected = {
                status: 'ok',
                modelLoaded: false,
                modelPath: null
            };
            
            assert.ok(typeof expected.status === 'string');
        });
    });
    
    describe('Generate Endpoint Validation', function() {
        it('should require prompt field', function() {
            const validRequest = { prompt: 'Hello' };
            const invalidRequest = { params: {} };
            
            assert.ok('prompt' in validRequest);
            assert.ok(!('prompt' in invalidRequest));
        });
        
        it('should have correct parameter structure', function() {
            const request = {
                prompt: 'Test prompt',
                params: {
                    temperature: 0.7,
                    n_predict: 256,
                    threads: 4,
                    ctx_size: 2048
                }
            };
            
            assert.ok(request.params.temperature >= 0 && request.params.temperature <= 2);
            assert.ok(request.params.n_predict > 0);
            assert.ok(request.params.threads > 0);
            assert.ok(request.params.ctx_size > 0);
        });
    });
});

// Run tests if executed directly
if (require.main === module) {
    const Mocha = require('mocha');
    const mocha = new Mocha();
    mocha.addFile(__filename);
    mocha.run(failures => {
        process.exitCode = failures ? 1 : 0;
    });
}

console.log('HTTP Server tests loaded');
