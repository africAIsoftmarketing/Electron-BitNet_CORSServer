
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
