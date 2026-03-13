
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
