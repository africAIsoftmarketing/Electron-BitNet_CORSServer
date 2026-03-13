/**
 * CORS-enabled HTTP Server for BitNet Model Inference
 * Exposes the BitNet model as an API endpoint for external queries
 * Supports batch inference and parallel processing
 */

const express = require('express');
const cors = require('cors');
const { spawn } = require('child_process');
const path = require('path');
const fs = require('fs');
const { app } = require('electron');

let server = null;
let currentInferenceProcess = null;

// Job queue for parallel processing
let jobQueue = [];
let activeJobs = new Map(); // jobId -> { status, result, error }
let processingCount = 0;
let jobIdCounter = 0;

// Default configuration
const DEFAULT_PORT = 3000;
const DEFAULT_CORS_ORIGIN = '*';
const DEFAULT_MAX_CONCURRENT = 2;
const crypto = require('crypto');

// Server state
let serverConfig = {
    port: DEFAULT_PORT,
    corsOrigin: DEFAULT_CORS_ORIGIN,
    modelPath: null,
    threads: 4,
    ctxSize: 2048,
    nGpuLayers: 0,  // GPU layers (0 = CPU only, -1 = all layers on GPU)
    maxConcurrent: DEFAULT_MAX_CONCURRENT, // Max parallel inference jobs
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

// Process job queue
async function processJobQueue() {
    // Check if we can process more jobs
    while (jobQueue.length > 0 && processingCount < serverConfig.maxConcurrent) {
        const jobId = jobQueue.shift();
        const job = activeJobs.get(jobId);
        
        if (!job || job.status !== 'queued') continue;
        
        processingCount++;
        job.status = 'processing';
        job.startedAt = new Date().toISOString();
        
        // Process job asynchronously
        processJob(job).finally(() => {
            processingCount--;
            // Continue processing queue
            processJobQueue();
        });
    }
}

// Process a single job
async function processJob(job) {
    const {
        temperature = 0.7,
        n_predict = 512,
        threads = serverConfig.threads,
        ctx_size = serverConfig.ctxSize,
        n_gpu_layers = serverConfig.nGpuLayers
    } = job.params;
    
    try {
        for (const prompt of job.prompts) {
            try {
                const result = await runInference({
                    prompt,
                    temperature,
                    n_predict,
                    threads,
                    ctx_size,
                    n_gpu_layers
                });
                job.results.push({
                    success: true,
                    prompt,
                    response: result.output,
                    time_ms: result.timeMs
                });
            } catch (err) {
                job.results.push({
                    success: false,
                    prompt,
                    error: err.message
                });
            }
        }
        
        job.status = 'completed';
        job.completedAt = new Date().toISOString();
    } catch (error) {
        job.status = 'failed';
        job.error = error.message;
        job.completedAt = new Date().toISOString();
    }
}

// Generate unique ID for OpenAI responses
function generateOpenAIId(prefix = 'chatcmpl') {
    return `${prefix}-${crypto.randomBytes(12).toString('hex')}`;
}

// Convert messages array to prompt string
function messagesToPrompt(messages) {
    if (!messages || !Array.isArray(messages)) return '';
    
    let prompt = '';
    for (const msg of messages) {
        const role = msg.role || 'user';
        const content = msg.content || '';
        
        if (role === 'system') {
            prompt += `System: ${content}\n\n`;
        } else if (role === 'user') {
            prompt += `User: ${content}\n\n`;
        } else if (role === 'assistant') {
            prompt += `Assistant: ${content}\n\n`;
        }
    }
    prompt += 'Assistant: ';
    return prompt;
}

// Estimate token count (rough approximation)
function estimateTokens(text) {
    if (!text) return 0;
    // Rough estimate: ~4 characters per token for English
    return Math.ceil(text.length / 4);
}

// Get model info for OpenAI format
function getModelInfo() {
    const modelName = serverConfig.modelPath 
        ? path.basename(serverConfig.modelPath, '.gguf')
        : 'bitnet-b1.58-2B-4T';
    
    return {
        id: modelName,
        object: 'model',
        created: Math.floor(Date.now() / 1000),
        owned_by: 'local',
        permission: [],
        root: modelName,
        parent: null
    };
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
            openai_compatible: true,
            endpoints: [
                { method: 'GET', path: '/health', description: 'Health check (no auth required)' },
                { method: 'GET', path: '/info', description: 'Server information' },
                { method: 'POST', path: '/generate', description: 'Generate text from single prompt' },
                { method: 'POST', path: '/generate/batch', description: 'Batch inference for multiple prompts' },
                { method: 'POST', path: '/generate/async', description: 'Submit async job, returns job ID' },
                { method: 'GET', path: '/jobs/:jobId', description: 'Get async job status/result' },
                { method: 'GET', path: '/jobs', description: 'List all jobs' },
                { method: 'DELETE', path: '/jobs/:jobId', description: 'Cancel/delete a job' },
                { method: 'GET', path: '/v1/models', description: 'OpenAI: List models' },
                { method: 'POST', path: '/v1/chat/completions', description: 'OpenAI: Chat completions' },
                { method: 'POST', path: '/v1/completions', description: 'OpenAI: Text completions' }
            ],
            config: {
                threads: serverConfig.threads,
                ctxSize: serverConfig.ctxSize,
                nGpuLayers: serverConfig.nGpuLayers,
                maxConcurrent: serverConfig.maxConcurrent,
                corsOrigin: serverConfig.corsOrigin,
                authEnabled: serverConfig.apiKeyEnabled
            },
            stats: {
                activeJobs: processingCount,
                queuedJobs: jobQueue.length,
                totalJobsTracked: activeJobs.size
            }
        });
    });
    
    // ============================================
    // OpenAI-Compatible API Endpoints
    // ============================================
    
    // GET /v1/models - List available models
    expressApp.get('/v1/models', (req, res) => {
        const model = getModelInfo();
        res.json({
            object: 'list',
            data: serverConfig.modelPath ? [model] : []
        });
    });
    
    // POST /v1/chat/completions - Chat completions (OpenAI format)
    expressApp.post('/v1/chat/completions', async (req, res) => {
        try {
            const {
                model,
                messages,
                temperature = 0.7,
                max_tokens = 512,
                top_p = 1,
                n = 1,
                stream = false,
                stop = null,
                presence_penalty = 0,
                frequency_penalty = 0,
                user
            } = req.body;
            
            // Validate messages
            if (!messages || !Array.isArray(messages) || messages.length === 0) {
                return res.status(400).json({
                    error: {
                        message: 'messages is required and must be a non-empty array',
                        type: 'invalid_request_error',
                        param: 'messages',
                        code: 'invalid_messages'
                    }
                });
            }
            
            if (!serverConfig.modelPath) {
                return res.status(503).json({
                    error: {
                        message: 'No model loaded. Please load a model in the app first.',
                        type: 'server_error',
                        code: 'model_not_loaded'
                    }
                });
            }
            
            // Streaming not supported yet
            if (stream) {
                return res.status(400).json({
                    error: {
                        message: 'Streaming is not yet supported',
                        type: 'invalid_request_error',
                        param: 'stream',
                        code: 'streaming_not_supported'
                    }
                });
            }
            
            // Convert messages to prompt
            const prompt = messagesToPrompt(messages);
            const promptTokens = estimateTokens(prompt);
            
            // Run inference
            const result = await runInference({
                prompt,
                temperature,
                n_predict: max_tokens,
                threads: serverConfig.threads,
                ctx_size: serverConfig.ctxSize,
                n_gpu_layers: serverConfig.nGpuLayers
            });
            
            const completionTokens = estimateTokens(result.output);
            const modelName = serverConfig.modelPath 
                ? path.basename(serverConfig.modelPath, '.gguf')
                : 'bitnet-b1.58-2B-4T';
            
            // OpenAI format response
            res.json({
                id: generateOpenAIId('chatcmpl'),
                object: 'chat.completion',
                created: Math.floor(Date.now() / 1000),
                model: modelName,
                choices: [{
                    index: 0,
                    message: {
                        role: 'assistant',
                        content: result.output.trim()
                    },
                    finish_reason: 'stop'
                }],
                usage: {
                    prompt_tokens: promptTokens,
                    completion_tokens: completionTokens,
                    total_tokens: promptTokens + completionTokens
                }
            });
            
        } catch (error) {
            console.error('Chat completion error:', error);
            res.status(500).json({
                error: {
                    message: error.message,
                    type: 'server_error',
                    code: 'inference_failed'
                }
            });
        }
    });
    
    // POST /v1/completions - Text completions (OpenAI format)
    expressApp.post('/v1/completions', async (req, res) => {
        try {
            const {
                model,
                prompt,
                suffix = null,
                max_tokens = 512,
                temperature = 0.7,
                top_p = 1,
                n = 1,
                stream = false,
                logprobs = null,
                echo = false,
                stop = null,
                presence_penalty = 0,
                frequency_penalty = 0,
                best_of = 1,
                user
            } = req.body;
            
            // Validate prompt
            if (!prompt) {
                return res.status(400).json({
                    error: {
                        message: 'prompt is required',
                        type: 'invalid_request_error',
                        param: 'prompt',
                        code: 'invalid_prompt'
                    }
                });
            }
            
            if (!serverConfig.modelPath) {
                return res.status(503).json({
                    error: {
                        message: 'No model loaded. Please load a model in the app first.',
                        type: 'server_error',
                        code: 'model_not_loaded'
                    }
                });
            }
            
            // Streaming not supported yet
            if (stream) {
                return res.status(400).json({
                    error: {
                        message: 'Streaming is not yet supported',
                        type: 'invalid_request_error',
                        param: 'stream',
                        code: 'streaming_not_supported'
                    }
                });
            }
            
            // Handle array of prompts
            const prompts = Array.isArray(prompt) ? prompt : [prompt];
            const choices = [];
            let totalPromptTokens = 0;
            let totalCompletionTokens = 0;
            
            for (let i = 0; i < prompts.length; i++) {
                const p = prompts[i];
                const promptTokens = estimateTokens(p);
                totalPromptTokens += promptTokens;
                
                const result = await runInference({
                    prompt: p,
                    temperature,
                    n_predict: max_tokens,
                    threads: serverConfig.threads,
                    ctx_size: serverConfig.ctxSize,
                    n_gpu_layers: serverConfig.nGpuLayers
                });
                
                const completionTokens = estimateTokens(result.output);
                totalCompletionTokens += completionTokens;
                
                choices.push({
                    text: result.output.trim(),
                    index: i,
                    logprobs: null,
                    finish_reason: 'stop'
                });
            }
            
            const modelName = serverConfig.modelPath 
                ? path.basename(serverConfig.modelPath, '.gguf')
                : 'bitnet-b1.58-2B-4T';
            
            // OpenAI format response
            res.json({
                id: generateOpenAIId('cmpl'),
                object: 'text_completion',
                created: Math.floor(Date.now() / 1000),
                model: modelName,
                choices: choices,
                usage: {
                    prompt_tokens: totalPromptTokens,
                    completion_tokens: totalCompletionTokens,
                    total_tokens: totalPromptTokens + totalCompletionTokens
                }
            });
            
        } catch (error) {
            console.error('Completion error:', error);
            res.status(500).json({
                error: {
                    message: error.message,
                    type: 'server_error',
                    code: 'inference_failed'
                }
            });
        }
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
    
    // Batch inference endpoint - process multiple prompts
    expressApp.post('/generate/batch', async (req, res) => {
        try {
            const { prompts, params = {}, parallel = false } = req.body;
            
            // Validate request
            if (!prompts || !Array.isArray(prompts) || prompts.length === 0) {
                return res.status(400).json({
                    error: 'Invalid request',
                    message: 'prompts must be a non-empty array of strings'
                });
            }
            
            if (prompts.length > 100) {
                return res.status(400).json({
                    error: 'Too many prompts',
                    message: 'Maximum 100 prompts per batch request'
                });
            }
            
            if (!serverConfig.modelPath) {
                return res.status(503).json({
                    error: 'Model not loaded',
                    message: 'No model has been configured. Please load a model in the app first.'
                });
            }
            
            // Extract shared parameters
            const {
                temperature = 0.7,
                n_predict = 512,
                threads = serverConfig.threads,
                ctx_size = serverConfig.ctxSize,
                n_gpu_layers = serverConfig.nGpuLayers
            } = params;
            
            const startTime = Date.now();
            const results = [];
            
            if (parallel) {
                // Process prompts in parallel (up to maxConcurrent)
                const batchSize = Math.min(serverConfig.maxConcurrent, prompts.length);
                for (let i = 0; i < prompts.length; i += batchSize) {
                    const batch = prompts.slice(i, i + batchSize);
                    const batchPromises = batch.map(async (prompt, idx) => {
                        try {
                            const result = await runInference({
                                prompt,
                                temperature,
                                n_predict,
                                threads: Math.max(1, Math.floor(threads / batchSize)),
                                ctx_size,
                                n_gpu_layers
                            });
                            return {
                                index: i + idx,
                                success: true,
                                prompt,
                                response: result.output,
                                time_ms: result.timeMs
                            };
                        } catch (err) {
                            return {
                                index: i + idx,
                                success: false,
                                prompt,
                                error: err.message
                            };
                        }
                    });
                    const batchResults = await Promise.all(batchPromises);
                    results.push(...batchResults);
                }
            } else {
                // Process prompts sequentially
                for (let i = 0; i < prompts.length; i++) {
                    const prompt = prompts[i];
                    try {
                        const result = await runInference({
                            prompt,
                            temperature,
                            n_predict,
                            threads,
                            ctx_size,
                            n_gpu_layers
                        });
                        results.push({
                            index: i,
                            success: true,
                            prompt,
                            response: result.output,
                            time_ms: result.timeMs
                        });
                    } catch (err) {
                        results.push({
                            index: i,
                            success: false,
                            prompt,
                            error: err.message
                        });
                    }
                }
            }
            
            const totalTime = Date.now() - startTime;
            const successCount = results.filter(r => r.success).length;
            
            res.json({
                success: true,
                batch_size: prompts.length,
                successful: successCount,
                failed: prompts.length - successCount,
                parallel: parallel,
                total_time_ms: totalTime,
                results: results.sort((a, b) => a.index - b.index)
            });
            
        } catch (error) {
            console.error('Batch inference error:', error);
            res.status(500).json({
                error: 'Batch inference failed',
                message: error.message
            });
        }
    });
    
    // Async job submission endpoint
    expressApp.post('/generate/async', async (req, res) => {
        try {
            const { prompt, prompts, params = {} } = req.body;
            
            // Support single prompt or array
            const promptList = prompts || (prompt ? [prompt] : null);
            
            if (!promptList || !Array.isArray(promptList) || promptList.length === 0) {
                return res.status(400).json({
                    error: 'Invalid request',
                    message: 'prompt (string) or prompts (array) is required'
                });
            }
            
            if (!serverConfig.modelPath) {
                return res.status(503).json({
                    error: 'Model not loaded',
                    message: 'No model has been configured. Please load a model in the app first.'
                });
            }
            
            // Create job
            const jobId = `job_${++jobIdCounter}_${Date.now()}`;
            const job = {
                id: jobId,
                status: 'queued',
                prompts: promptList,
                params: params,
                results: [],
                createdAt: new Date().toISOString(),
                startedAt: null,
                completedAt: null,
                error: null
            };
            
            activeJobs.set(jobId, job);
            jobQueue.push(jobId);
            
            // Start processing queue
            processJobQueue();
            
            res.status(202).json({
                success: true,
                job_id: jobId,
                status: 'queued',
                prompts_count: promptList.length,
                message: 'Job submitted successfully. Poll /jobs/:jobId for status.'
            });
            
        } catch (error) {
            console.error('Async job submission error:', error);
            res.status(500).json({
                error: 'Job submission failed',
                message: error.message
            });
        }
    });
    
    // Get job status
    expressApp.get('/jobs/:jobId', (req, res) => {
        const { jobId } = req.params;
        const job = activeJobs.get(jobId);
        
        if (!job) {
            return res.status(404).json({
                error: 'Job not found',
                message: `Job ${jobId} does not exist or has been deleted`
            });
        }
        
        res.json({
            job_id: job.id,
            status: job.status,
            prompts_count: job.prompts.length,
            completed_count: job.results.length,
            created_at: job.createdAt,
            started_at: job.startedAt,
            completed_at: job.completedAt,
            error: job.error,
            results: job.status === 'completed' ? job.results : undefined
        });
    });
    
    // List all jobs
    expressApp.get('/jobs', (req, res) => {
        const jobs = Array.from(activeJobs.values()).map(job => ({
            job_id: job.id,
            status: job.status,
            prompts_count: job.prompts.length,
            completed_count: job.results.length,
            created_at: job.createdAt
        }));
        
        res.json({
            total: jobs.length,
            queued: jobs.filter(j => j.status === 'queued').length,
            processing: jobs.filter(j => j.status === 'processing').length,
            completed: jobs.filter(j => j.status === 'completed').length,
            failed: jobs.filter(j => j.status === 'failed').length,
            jobs: jobs
        });
    });
    
    // Delete/cancel job
    expressApp.delete('/jobs/:jobId', (req, res) => {
        const { jobId } = req.params;
        const job = activeJobs.get(jobId);
        
        if (!job) {
            return res.status(404).json({
                error: 'Job not found',
                message: `Job ${jobId} does not exist`
            });
        }
        
        // Remove from queue if queued
        const queueIdx = jobQueue.indexOf(jobId);
        if (queueIdx > -1) {
            jobQueue.splice(queueIdx, 1);
        }
        
        activeJobs.delete(jobId);
        
        res.json({
            success: true,
            message: `Job ${jobId} deleted`
        });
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
        maxConcurrent: serverConfig.maxConcurrent,
        apiKeyEnabled: serverConfig.apiKeyEnabled,
        apiKey: serverConfig.apiKey,
        queueStats: {
            activeJobs: processingCount,
            queuedJobs: jobQueue.length,
            totalTracked: activeJobs.size
        }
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

// Set max concurrent jobs
function setMaxConcurrent(max) {
    serverConfig.maxConcurrent = Math.max(1, Math.min(10, max));
    return serverConfig.maxConcurrent;
}

// Clear all jobs
function clearJobs() {
    jobQueue = [];
    activeJobs.clear();
    processingCount = 0;
    return { success: true, message: 'All jobs cleared' };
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
    setMaxConcurrent,
    clearJobs,
    setApiKeyEnabled,
    regenerateApiKey,
    setApiKey,
    generateApiKey,
    DEFAULT_PORT,
    DEFAULT_CORS_ORIGIN,
    DEFAULT_MAX_CONCURRENT
};
