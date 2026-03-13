# Electron-BitNet-CORS

Running [Microsoft's BitNet](https://github.com/microsoft/BitNet) via [Astro](https://astro.build/), [React](https://react.dev/) & [Electron](https://www.electronjs.org/) with **CORS-enabled HTTP API** for external access!

![image](https://github.com/user-attachments/assets/d8af4105-7ca6-49b6-9b6c-5ead7f332b11)

## Functionality

* Run Microsoft's official BitNet model in chat mode
* Benchmark BitNet models
* Calculate BitNet model perplexity
* Switch between multiple languages
* **NEW: HTTP API Server** - Expose model inference to external applications via REST API

## HTTP API Server (v0.4.0+)

The app includes a built-in CORS-enabled HTTP server that allows external applications, scripts, or browsers to query the BitNet model.

### Enabling the API Server

1. Load a model in the Chat tab
2. Navigate to "HTTP API Server" from the menu
3. Configure the port (default: 3000)
4. Click "Start Server"

### API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check and server status |
| `/info` | GET | Server information and available endpoints |
| `/generate` | POST | Generate text from single prompt |
| `/generate/batch` | POST | Batch inference for multiple prompts |
| `/generate/async` | POST | Submit async job, returns job ID |
| `/jobs` | GET | List all jobs |
| `/jobs/:jobId` | GET | Get async job status/result |
| `/jobs/:jobId` | DELETE | Cancel/delete a job |
| `/v1/models` | GET | OpenAI: List available models |
| `/v1/chat/completions` | POST | OpenAI: Chat completions |
| `/v1/completions` | POST | OpenAI: Text completions |

## OpenAI-Compatible API (v0.4.0+)

The server provides OpenAI-compatible endpoints, allowing you to use any OpenAI client library with your local BitNet model.

### Chat Completions

```bash
curl http://localhost:3000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer your-api-key" \
  -d '{
    "model": "bitnet-b1.58-2B-4T",
    "messages": [
      {"role": "system", "content": "You are a helpful assistant."},
      {"role": "user", "content": "Hello!"}
    ],
    "temperature": 0.7,
    "max_tokens": 256
  }'
```

### Response Format

```json
{
  "id": "chatcmpl-abc123",
  "object": "chat.completion",
  "created": 1677652288,
  "model": "bitnet-b1.58-2B-4T",
  "choices": [{
    "index": 0,
    "message": {
      "role": "assistant",
      "content": "Hello! How can I help you today?"
    },
    "finish_reason": "stop"
  }],
  "usage": {
    "prompt_tokens": 20,
    "completion_tokens": 10,
    "total_tokens": 30
  }
}
```

### Text Completions

```bash
curl http://localhost:3000/v1/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "bitnet-b1.58-2B-4T",
    "prompt": "Once upon a time",
    "max_tokens": 100,
    "temperature": 0.8
  }'
```

### Using with OpenAI Python SDK

```python
from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:3000/v1",
    api_key="your-api-key"  # Or any string if auth disabled
)

response = client.chat.completions.create(
    model="bitnet-b1.58-2B-4T",
    messages=[
        {"role": "user", "content": "What is 2+2?"}
    ]
)
print(response.choices[0].message.content)
```

### Using with OpenAI Node.js SDK

```javascript
import OpenAI from 'openai';

const openai = new OpenAI({
    baseURL: 'http://localhost:3000/v1',
    apiKey: 'your-api-key'
});

const completion = await openai.chat.completions.create({
    model: 'bitnet-b1.58-2B-4T',
    messages: [{ role: 'user', content: 'Hello!' }]
});
console.log(completion.choices[0].message.content);
```

### List Models

```bash
curl http://localhost:3000/v1/models
```

### Example Request

```bash
curl -X POST http://localhost:3000/generate \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Hello, how are you?",
    "params": {
      "temperature": 0.7,
      "n_predict": 256
    }
  }'
```

### Response Format

```json
{
  "success": true,
  "prompt": "Hello, how are you?",
  "response": "I'm doing well, thank you for asking!...",
  "stats": {
    "tokens_generated": 50,
    "time_ms": 1234
  }
}
```

### Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `prompt` | string | required | Input text for generation |
| `params.temperature` | number | 0.7 | Sampling temperature (0.0-2.0) |
| `params.n_predict` | number | 512 | Maximum tokens to generate |
| `params.threads` | number | 4 | CPU threads to use |
| `params.ctx_size` | number | 2048 | Context size |
| `params.n_gpu_layers` | number | 0 | GPU layers (0=CPU, -1=all on GPU) |

## GPU Acceleration (v0.4.0+)

BitNet models can be accelerated using GPU offloading. The app supports configurable GPU layer offloading via the `-ngl` parameter.

### GPU Options

| Value | Description |
|-------|-------------|
| `0` | CPU only (default) |
| `-1` | Offload all layers to GPU |
| `8-48` | Partial offload (specify number of layers) |

### Requirements

To use GPU acceleration, you need a GPU-enabled build of `llama-cli.exe`:

1. **NVIDIA (CUDA)**: Download CUDA-enabled binaries or build with `LLAMA_CUDA=1`
2. **AMD/Intel (Vulkan)**: Build with `LLAMA_VULKAN=1`
3. **Apple Silicon (Metal)**: Build with `LLAMA_METAL=1`

### Setting GPU Layers

**In Chat UI:**
- Select "GPU Layers" dropdown before starting conversation

**Via HTTP API:**
```bash
curl -X POST http://localhost:3000/generate \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "Hello!",
    "params": {
      "n_gpu_layers": -1
    }
  }'
```

### CORS Configuration

By default, the server allows all origins (`*`). This is suitable for development. For production use cases with specific security requirements, modify the CORS settings in the source code.

### API Key Authentication (v0.4.0+)

The server supports optional Bearer token authentication to secure your API:

1. Go to "HTTP API Server" in the menu
2. Enable "API Key Authentication"
3. Copy your generated API key
4. Include it in requests:

```bash
curl -X POST http://localhost:3000/generate \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer bitnet_your_api_key_here" \
  -d '{"prompt": "Hello!", "params": {"temperature": 0.7}}'
```

**Notes:**
- The `/health` endpoint is always accessible without authentication
- You can regenerate the API key at any time
- When auth is disabled, no Bearer token is required

## Batch Inference (v0.4.0+)

Process multiple prompts in a single API call for bulk text generation.

### Sequential Batch Processing

```bash
curl -X POST http://localhost:3000/generate/batch \
  -H "Content-Type: application/json" \
  -d '{
    "prompts": [
      "What is 2+2?",
      "Explain quantum computing",
      "Write a haiku about coding"
    ],
    "params": {
      "temperature": 0.7,
      "n_predict": 256
    }
  }'
```

### Parallel Batch Processing

Add `"parallel": true` to process prompts concurrently:

```bash
curl -X POST http://localhost:3000/generate/batch \
  -H "Content-Type: application/json" \
  -d '{
    "prompts": ["Prompt 1", "Prompt 2", "Prompt 3"],
    "parallel": true,
    "params": {"n_predict": 128}
  }'
```

### Response Format

```json
{
  "success": true,
  "batch_size": 3,
  "successful": 3,
  "failed": 0,
  "parallel": false,
  "total_time_ms": 5432,
  "results": [
    {"index": 0, "success": true, "prompt": "...", "response": "...", "time_ms": 1500},
    {"index": 1, "success": true, "prompt": "...", "response": "...", "time_ms": 2000},
    {"index": 2, "success": true, "prompt": "...", "response": "...", "time_ms": 1932}
  ]
}
```

## Async Job Queue (v0.4.0+)

For long-running batch operations, use async jobs to avoid request timeouts.

### Submit Async Job

```bash
curl -X POST http://localhost:3000/generate/async \
  -H "Content-Type: application/json" \
  -d '{
    "prompts": ["Prompt 1", "Prompt 2"],
    "params": {"n_predict": 512}
  }'
```

Response:
```json
{
  "success": true,
  "job_id": "job_1_1710268800000",
  "status": "queued",
  "prompts_count": 2
}
```

### Check Job Status

```bash
curl http://localhost:3000/jobs/job_1_1710268800000
```

### List All Jobs

```bash
curl http://localhost:3000/jobs
```

### Delete/Cancel Job

```bash
curl -X DELETE http://localhost:3000/jobs/job_1_1710268800000
```

## How to setup this application

- Use python to prepare 1-bit models
  - Follow [Microsoft's instructions](https://github.com/microsoft/BitNet?tab=readme-ov-file#installation), installing visual studio 2022 (including c++ desktop build tools & clang build tools) and preparing Microsoft's [Official BitNet model](https://huggingface.co/microsoft/bitnet-b1.58-2B-4T) for use.
  - OR: Download Microsoft's official BitNet model directly: https://huggingface.co/microsoft/bitnet-b1.58-2B-4T-gguf
- Supports generated gguf models.
- Run the commands below to build and run the app

| Command                                | Action                                           |
| :------------------------------------- | :----------------------------------------------- |
| `npm install`                          | Installs dependencies                            |
| `npm run restart`                      | Starts local dev server at `localhost:4321`      |
| `npm run build:astro`                  | Builds the production site at `./dist/`          |
| `npm run build:astro \| npm run start` | Builds then runs the electorn app in dev mode.   |
| `npm run dist:windows-latest`          | Builds the windows application.                  |

Reference project: https://github.com/microsoft/BitNet

---

Note: At the moment only Windows is supported, Linux support may come in the future.

---

## Building the Windows Installer

See [installer/README.md](installer/README.md) for detailed instructions on building the Windows installer using Inno Setup.

Quick build commands:
```bash
npm install
npm run build:astro
npm run compile
npm run dist:windows-latest
```

Then compile `installer/electron-bitnet-cors.iss` with Inno Setup Compiler.

---

Prefer to use an installer? Check out the [latest windows releases](https://github.com/grctest/Electron-BitNet/releases)!
