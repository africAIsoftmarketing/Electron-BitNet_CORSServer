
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
