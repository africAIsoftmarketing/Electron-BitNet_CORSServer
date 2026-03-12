/**
 * CORS-enabled HTTP Server for BitNet Model Inference
 * Exposes the BitNet model as an API endpoint for external queries
 */

const express = require('express');
const cors = require('cors');
const { spawn } = require('child_process');
const path = require('path');
const fs = require('fs');
const { app } = require('electron');

let server = null;
let inferenceQueue = [];
let isProcessing = false;
let currentInferenceProcess = null;

// Default configuration
const DEFAULT_PORT = 3000;
const DEFAULT_CORS_ORIGIN = '*';
const crypto = require('crypto');

// Server state
let serverConfig = {
    port: DEFAULT_PORT,
    corsOrigin: DEFAULT_CORS_ORIGIN,
    modelPath: null,
    threads: 4,
    ctxSize: 2048,
    nGpuLayers: 0,  // GPU layers (0 = CPU only, -1 = all layers on GPU)
    enabled: false,
    apiKeyEnabled: false,
    apiKey: null
};

// Generate a random API key
function generateApiKey() {
    return 'bitnet_' + crypto.randomBytes(24).toString('hex');
}

// Validate API key middleware
function apiKeyAuth(req, res, next) {
    // Skip auth if not enabled
    if (!serverConfig.apiKeyEnabled || !serverConfig.apiKey) {
        return next();
    }
    
    // Allow health endpoint without auth
    if (req.path === '/health') {
        return next();
    }
    
    const authHeader = req.headers.authorization;
    
    if (!authHeader) {
        return res.status(401).json({
            error: 'Unauthorized',
            message: 'API key required. Include Authorization: Bearer <api_key> header.'
        });
    }
    
    const parts = authHeader.split(' ');
    if (parts.length !== 2 || parts[0] !== 'Bearer') {
        return res.status(401).json({
            error: 'Unauthorized',
            message: 'Invalid authorization format. Use: Bearer <api_key>'
        });
    }
    
    const providedKey = parts[1];
    if (providedKey !== serverConfig.apiKey) {
        return res.status(403).json({
            error: 'Forbidden',
            message: 'Invalid API key'
        });
    }
    
    next();
}

// Create Express app
function createApp() {
    const expressApp = express();
    
    // CORS middleware
    expressApp.use(cors({
        origin: serverConfig.corsOrigin,
        methods: ['GET', 'POST', 'OPTIONS'],
        allowedHeaders: ['Content-Type', 'Authorization'],
        credentials: true
    }));
    
    // JSON body parser
    expressApp.use(express.json({ limit: '10mb' }));
    
    // API key authentication middleware
    expressApp.use(apiKeyAuth);
    
    // Health check endpoint (always accessible)
    expressApp.get('/health', (req, res) => {
        res.json({
            status: 'ok',
            modelLoaded: !!serverConfig.modelPath,
            modelPath: serverConfig.modelPath ? path.basename(serverConfig.modelPath) : null,
            port: serverConfig.port,
            authEnabled: serverConfig.apiKeyEnabled,
            timestamp: new Date().toISOString()
        });
    });
    
    // Server info endpoint
    expressApp.get('/info', (req, res) => {
        res.json({
            name: 'Electron-BitNet-CORS',
            version: '0.4.0',
            endpoints: [
                { method: 'GET', path: '/health', description: 'Health check (no auth required)' },
                { method: 'GET', path: '/info', description: 'Server information' },
                { method: 'POST', path: '/generate', description: 'Generate text from prompt' }
            ],
            config: {
                threads: serverConfig.threads,
                ctxSize: serverConfig.ctxSize,
                corsOrigin: serverConfig.corsOrigin,
                authEnabled: serverConfig.apiKeyEnabled
            }
        });
    });
    
    // Main inference endpoint
    expressApp.post('/generate', async (req, res) => {
        try {
            const { prompt, params = {} } = req.body;
            
            // Validate request
            if (!prompt || typeof prompt !== 'string') {
                return res.status(400).json({
                    error: 'Invalid request',
                    message: 'prompt is required and must be a string'
                });
            }
            
            if (!serverConfig.modelPath) {
                return res.status(503).json({
                    error: 'Model not loaded',
                    message: 'No model has been configured. Please load a model in the app first.'
                });
            }
            
            // Extract parameters with defaults
            const {
                temperature = 0.7,
                n_predict = 512,
                threads = serverConfig.threads,
                ctx_size = serverConfig.ctxSize,
                n_gpu_layers = serverConfig.nGpuLayers
            } = params;
            
            // Run inference
            const result = await runInference({
                prompt,
                temperature,
                n_predict,
                threads,
                ctx_size,
                n_gpu_layers
            });
            
            res.json({
                success: true,
                prompt: prompt,
                response: result.output,
                stats: {
                    tokens_generated: result.tokensGenerated || null,
                    time_ms: result.timeMs || null
                }
            });
            
        } catch (error) {
            console.error('Inference error:', error);
            res.status(500).json({
                error: 'Inference failed',
                message: error.message
            });
        }
    });
    
    // 404 handler
    expressApp.use((req, res) => {
        res.status(404).json({
            error: 'Not found',
            message: `Endpoint ${req.method} ${req.path} not found`
        });
    });
    
    // Error handler
    expressApp.use((err, req, res, next) => {
        console.error('Server error:', err);
        res.status(500).json({
            error: 'Internal server error',
            message: err.message
        });
    });
    
    return expressApp;
}

// Run inference using llama-cli
function runInference(options) {
    return new Promise((resolve, reject) => {
        const { prompt, temperature, n_predict, threads, ctx_size, n_gpu_layers = 0 } = options;
        
        // Get the path to llama-cli
        let mainPath;
        if (process.env.NODE_ENV === 'development') {
            mainPath = path.join(process.cwd(), 'bin', 'Release', 'llama-cli.exe');
        } else {
            mainPath = path.join(process.resourcesPath, 'bin', 'llama-cli.exe');
        }
        
        // Fallback paths
        if (!fs.existsSync(mainPath)) {
            mainPath = path.join(app.getAppPath(), 'bin', 'Release', 'llama-cli.exe');
        }
        
        if (!fs.existsSync(mainPath)) {
            return reject(new Error('llama-cli.exe not found'));
        }
        
        const commandArgs = [
            '-m', serverConfig.modelPath,
            '-n', String(n_predict),
            '-t', String(threads),
            '-p', prompt,
            '-ngl', String(n_gpu_layers),  // GPU layers parameter
            '-c', String(ctx_size),
            '--temp', String(temperature),
            '-b', '1'
        ];
        
        let output = '';
        let stderr = '';
        const startTime = Date.now();
        
        currentInferenceProcess = spawn(mainPath, commandArgs);
        
        currentInferenceProcess.stdout.on('data', (data) => {
            output += data.toString();
        });
        
        currentInferenceProcess.stderr.on('data', (data) => {
            stderr += data.toString();
        });
        
        currentInferenceProcess.on('error', (error) => {
            currentInferenceProcess = null;
            reject(error);
        });
        
        currentInferenceProcess.on('close', (code) => {
            const endTime = Date.now();
            currentInferenceProcess = null;
            
            if (code !== 0 && code !== null) {
                reject(new Error(`Inference process exited with code ${code}: ${stderr}`));
            } else {
                resolve({
                    output: output.trim(),
                    timeMs: endTime - startTime
                });
            }
        });
    });
}

// Start the HTTP server
function startServer(config = {}) {
    return new Promise((resolve, reject) => {
        if (server) {
            return resolve({ success: true, message: 'Server already running', port: serverConfig.port });
        }
        
        // Update config
        serverConfig = { ...serverConfig, ...config };
        
        const expressApp = createApp();
        
        server = expressApp.listen(serverConfig.port, '0.0.0.0', (err) => {
            if (err) {
                server = null;
                reject(err);
            } else {
                serverConfig.enabled = true;
                console.log(`HTTP Server started on port ${serverConfig.port}`);
                resolve({ 
                    success: true, 
                    message: `Server started on port ${serverConfig.port}`,
                    port: serverConfig.port
                });
            }
        });
        
        server.on('error', (err) => {
            server = null;
            serverConfig.enabled = false;
            reject(err);
        });
    });
}

// Stop the HTTP server
function stopServer() {
    return new Promise((resolve) => {
        if (!server) {
            return resolve({ success: true, message: 'Server not running' });
        }
        
        // Kill any running inference
        if (currentInferenceProcess) {
            try {
                currentInferenceProcess.kill('SIGKILL');
            } catch (e) {
                console.error('Error killing inference process:', e);
            }
            currentInferenceProcess = null;
        }
        
        server.close(() => {
            server = null;
            serverConfig.enabled = false;
            console.log('HTTP Server stopped');
            resolve({ success: true, message: 'Server stopped' });
        });
    });
}

// Get server status
function getServerStatus() {
    return {
        running: !!server,
        port: serverConfig.port,
        modelPath: serverConfig.modelPath,
        modelName: serverConfig.modelPath ? path.basename(serverConfig.modelPath) : null,
        corsOrigin: serverConfig.corsOrigin,
        threads: serverConfig.threads,
        ctxSize: serverConfig.ctxSize,
        nGpuLayers: serverConfig.nGpuLayers,
        apiKeyEnabled: serverConfig.apiKeyEnabled,
        apiKey: serverConfig.apiKey
    };
}

// Update server configuration
function updateConfig(newConfig) {
    serverConfig = { ...serverConfig, ...newConfig };
    return serverConfig;
}

// Set the model path
function setModelPath(modelPath) {
    serverConfig.modelPath = modelPath;
}

// Enable/disable API key authentication
function setApiKeyEnabled(enabled) {
    serverConfig.apiKeyEnabled = enabled;
    if (enabled && !serverConfig.apiKey) {
        serverConfig.apiKey = generateApiKey();
    }
    return {
        enabled: serverConfig.apiKeyEnabled,
        apiKey: serverConfig.apiKey
    };
}

// Regenerate API key
function regenerateApiKey() {
    serverConfig.apiKey = generateApiKey();
    return serverConfig.apiKey;
}

// Set custom API key
function setApiKey(key) {
    serverConfig.apiKey = key;
    return serverConfig.apiKey;
}

module.exports = {
    startServer,
    stopServer,
    getServerStatus,
    updateConfig,
    setModelPath,
    setApiKeyEnabled,
    regenerateApiKey,
    setApiKey,
    generateApiKey,
    DEFAULT_PORT,
    DEFAULT_CORS_ORIGIN
};
