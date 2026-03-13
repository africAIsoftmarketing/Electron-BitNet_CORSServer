# Electron-BitNet-CORS PRD

## Original Problem Statement
Add a CORS-enabled HTTP server feature to Electron-BitNet that exposes the BitNet model inference as an API endpoint for external queries. Create Windows installer using Inno Setup.

## Architecture
- **Platform**: Electron desktop app with Astro + React frontend
- **Backend**: Node.js with Express.js HTTP server
- **Inference Engine**: llama.cpp (bitnet.cpp fork)
- **Build Tools**: Webpack, electron-builder, Inno Setup

## User Personas
1. **Local Developer**: Wants to query BitNet models from scripts/apps
2. **Browser App Developer**: Needs CORS-enabled API for web apps
3. **AI Researcher**: Uses benchmarking and perplexity features

## Core Requirements (Static)
- [x] Run on configurable port (default: 3000)
- [x] CORS middleware for cross-origin requests (allow all origins `*`)
- [x] POST /generate endpoint for inference
- [x] GET /health and /info endpoints
- [x] Toggle server on/off from UI
- [x] Async inference without blocking main app
- [x] Error handling for model not loaded / invalid requests
- [x] Windows installer with Inno Setup

## What's Been Implemented (March 12, 2026)

### HTTP Server Module (`/app/src/lib/httpServer.js`)
- Express.js server with CORS middleware
- **OpenAI-Compatible API**: `/v1/models`, `/v1/chat/completions`, `/v1/completions`
- Native endpoints: `/health`, `/info`, `/generate`, `/generate/batch`, `/generate/async`, `/jobs`
- Async inference wrapper around llama-cli.exe
- Configurable port, threads, context size
- **API Key Authentication** with Bearer token support
- **GPU Acceleration** via configurable `-ngl` parameter
- **Batch Inference** for processing multiple prompts
- **Async Job Queue** with parallel processing support

### OpenAI-Compatible API
- `GET /v1/models` - List available models
- `POST /v1/chat/completions` - Chat completions with messages array
- `POST /v1/completions` - Text completions with prompt
- Full OpenAI response format (id, object, created, model, choices, usage)
- OpenAI error format (error.message, error.type, error.code)
- Works with OpenAI Python/Node.js SDKs

### Batch & Parallel Processing
- `POST /generate/batch` - Process up to 100 prompts (sequential or parallel)
- `POST /generate/async` - Submit jobs to queue, poll for results
- `GET /jobs` - List all jobs with status counts
- `GET /jobs/:jobId` - Get job status and results
- `DELETE /jobs/:jobId` - Cancel/delete jobs
- Configurable max concurrent jobs (default: 2)

### GPU Acceleration
- Configurable GPU layers: 0 (CPU), -1 (all GPU), or specific layer count
- UI dropdown in Chat and HTTP Server settings
- Passed to llama-cli via `-ngl` parameter
- Supports CUDA, Vulkan, Metal backends

### API Key Authentication
- Enable/disable toggle in UI
- Auto-generated keys with `bitnet_` prefix + 48 hex chars
- Regenerate key functionality
- `/health` endpoint always accessible without auth
- 401/403 proper error responses

### IPC Integration (`background.js`, `preload.js`)
- Server start/stop/status IPC handlers
- Model path synchronization
- Auto-start settings persistence
- API key enable/disable/regenerate handlers
- GPU layers configuration

### UI Component (`HttpServerSettings.jsx`)
- Server toggle with status indicator
- Port configuration
- Auto-start toggle
- API documentation display when running

### New Page (`/api-server/index.astro`)
- Dedicated settings page for HTTP server
- Menu entry in PageHeader

### Installer Files (`/app/installer/`)
- `electron-bitnet-cors.iss` - Inno Setup script
- `license.txt` - MIT license
- `README.md` - Build instructions

### Version & Branding
- Version: 0.4.0
- App Name: Electron-BitNet-CORS
- Updated package.json and electron-builder config

## Test Status
- All 107+ backend tests passed (iterations 1-5)
- Module exports verified
- API endpoints tested (single, batch, async, OpenAI)
- CORS headers confirmed
- API Key authentication tested
- GPU acceleration tested
- Batch inference tested
- Job queue management tested
- OpenAI API compatibility tested
- Build verification complete

## Prioritized Backlog

### P0 (Done)
- [x] HTTP server implementation
- [x] UI toggle component
- [x] IPC integration
- [x] Inno Setup script
- [x] API Key authentication
- [x] GPU acceleration support
- [x] Batch inference support
- [x] Async job queue with parallel processing
- [x] OpenAI-compatible API endpoints

### P1 (Future)
- [ ] Auto-start server on app launch (settings persist, implementation pending)
- [ ] CORS origin whitelist configuration UI
- [ ] Rate limiting for API endpoints
- [ ] WebSocket/SSE streaming for real-time responses

### P2 (Nice-to-have)
- [ ] Streaming responses via SSE
- [ ] WebSocket support
- [ ] OpenAPI/Swagger documentation
- [ ] Linux/macOS installer support

## Next Tasks
1. User can test by running `npm run dist:windows-latest` to build
2. Compile Inno Setup script to create installer
3. Push changes to GitHub via "Save to Github" feature
