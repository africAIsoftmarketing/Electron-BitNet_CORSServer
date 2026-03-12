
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
