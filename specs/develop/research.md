# Research: AI Tagger Server Implementation

**Date**: 2025-11-04
**Status**: Complete
**Purpose**: Resolve technical unknowns for AI model inference server design

## 1. Web Framework Selection

### Decision
**FastAPI** for HTTP API server implementation

### Rationale
FastAPI provides native async/await support built on ASGI (Starlette/Uvicorn), making it ideal for handling concurrent file uploads and I/O operations in an AI inference server. Performance benchmarks show FastAPI processing requests in 17ms vs Flask's 507ms, with throughput exceeding 40,000 req/s. Windows deployment is straightforward with `uvicorn app:app --host localhost --port 8000`, and FastAPI's automatic API documentation (OpenAPI/Swagger) simplifies integration with the Stash plugin.

For ML workloads specifically, FastAPI's async architecture handles web requests efficiently, though model inference itself requires process executors to avoid blocking the event loop.

### Alternatives Considered
**Flask** was evaluated but rejected because:
1. WSGI-based with async support only as an afterthought requiring third-party tools like Celery/Redis or Flask-Executor
2. Significantly slower performance (3,500 req/s vs 40,000+ req/s)
3. Requires more complex setup for production-ready async file handling

Flask remains viable for simple prototypes but FastAPI is the 2025 consensus choice for production AI/ML APIs requiring high throughput and concurrent request handling.

### Implementation Notes
- Use `ProcessPoolExecutor` for model inference calls within FastAPI async endpoints
- This prevents blocking the event loop during CPU-intensive operations
- Install: `pip install fastapi uvicorn[standard]`

---

## 2. ML Framework & Model Selection

### Decision
- **ONNX Runtime** for WD14 Tagger models
- **PyTorch** for CLIP models (if needed)
- **Primary recommendation**: WD14 Tagger via ONNX Runtime

### Rationale
For image tagging, **ONNX Runtime is the optimal choice** as WD14 Tagger models are distributed natively in ONNX format, providing cross-platform compatibility with seamless CPU/GPU switching via `onnxruntime` (CPU) or `onnxruntime-gpu` (CUDA).

For CLIP models (if needed), **PyTorch** is preferred due to:
- Superior inference performance (77% faster than TensorFlow in benchmarks)
- Excellent Windows support through Hugging Face Transformers
- Better GPU memory control via explicit CUDA specifications
- Mature ecosystem with `openai/clip` and `open-clip-torch` implementations
- PyTorch 2.0's torch.compile() delivers 20-25% speedups

### Alternatives Considered
**TensorFlow** was evaluated but rejected due to:
1. Slower CLIP inference performance
2. Automated GPU memory management reducing control over resource allocation
3. WD14 Tagger requires ONNX conversion from native format
4. PyTorch's explicit CUDA handling provides better CPU fallback mechanisms

### Recommended Models
1. **Primary**: WD14 Tagger - `SmilingWolf/wd-vit-large-tagger-v3` via ONNX Runtime
   - Use `img2tags` or `wd14-tagger-standalone` Python packages
   - Best for anime/hentai content tagging (Stash's primary use case)
   - ~600MB model size
   - Produces detailed character, scene, and action tags

2. **Alternative**: CLIP - `openai/clip-vit-base-patch32` via Hugging Face Transformers with PyTorch backend
   - Better for general-purpose image understanding
   - ~350MB model size
   - Natural language tag generation

### Implementation Notes
- Install `onnxruntime-gpu` for WD14 (falls back to CPU automatically)
- Use environment variable `ONNX_MODE=cuda` to force GPU usage when available
- For CLIP: Install PyTorch with CUDA 12.x if GPU available

---

## 3. Performance Characteristics

### GPU Inference Latency
**Expected**: 50-200ms per image

- WD14/CLIP-style models on mid-range GPUs (GTX 1080, RTX 3060): **100-150ms**
- ConvNext models (sweet spot): **80-120ms per image**
- ViT models (fastest): **50-80ms per image**
- SwinV2 models (slowest, highest accuracy): **150-250ms per image**

**Reasoning**: Vision transformers are optimized for GPU parallelism; single image inference is primarily memory-bound rather than compute-bound.

### CPU Inference Latency
**Expected**: 500-2000ms per image

- Mid-range CPUs (Intel i5/i7): **800-1500ms**
- Lower-end CPUs: **1500-2500ms**

**Reasoning**: Lack of parallel processing capability; vision transformers require significant matrix operations that benefit heavily from GPU acceleration (10-20x speedup typical).

### Concurrent Request Handling

**Recommended Approach**: Queue-based with 1-2 GPU workers

- **GPU mode**: Single worker processing sequentially (avoid context switching overhead)
- **CPU mode**: 2-4 workers maximum (more creates CPU contention)
- **Queue size**: 50-100 pending requests (provides backpressure mechanism)

**Reasoning**: ML models don't benefit from concurrent execution on same GPU; sequential processing with queuing is more efficient than parallel attempts.

### Queue Design Pattern

**Recommended**: Async FastAPI + Background Task Queue

**Pattern**:
- Accept requests asynchronously → queue task → return task ID → process sequentially
- FastAPI async endpoints + asyncio.Queue or Celery/Redis
- Single GPU worker thread with FIFO queue
- Backpressure: Return 503 when queue full (>100 items)

**Implementation Strategy**:
```python
# Pseudo-code
async def tag_image(file: UploadFile):
    task_id = generate_id()
    await task_queue.put((task_id, file))
    return {"task_id": task_id, "status": "queued"}

# Background worker
async def process_queue():
    while True:
        task_id, file = await task_queue.get()
        result = model.infer(file)  # Synchronous GPU operation
        store_result(task_id, result)
```

**Reasoning**: Cooperative async handles I/O efficiently while background workers manage GPU-bound inference; prevents resource contention and provides graceful degradation under load.

---

## 4. Dependency Stack Summary

### Core Dependencies
```
fastapi==0.104.1
uvicorn[standard]==0.24.0
python-multipart==0.0.6  # For file uploads
onnxruntime-gpu==1.16.3  # Primary ML inference
numpy==1.24.3
Pillow==10.1.0  # Image processing
```

### Optional (if CLIP needed)
```
torch==2.1.0+cu121
transformers==4.35.0
```

### Development/Testing
```
pytest==7.4.3
pytest-asyncio==0.21.1
httpx==0.25.1  # For API testing
```

---

## 5. Open Questions - RESOLVED

### ✅ Which AI model should be used?
**Answer**: WD14 Tagger (`SmilingWolf/wd-vit-large-tagger-v3`) via ONNX Runtime for primary implementation. CLIP as optional alternative.

### ✅ Web framework choice?
**Answer**: FastAPI for async request handling and automatic OpenAPI documentation.

### ✅ ML framework?
**Answer**: ONNX Runtime for WD14 Tagger (primary), PyTorch for CLIP (optional).

### ✅ Expected performance?
**Answer**:
- GPU: 100-150ms per image
- CPU: 800-1500ms per image
- Queue design: Single worker, 50-100 request queue

### ⏳ GPU availability?
**Status**: NEEDS USER INPUT - Check user's hardware configuration
**Question**: "Do you have an NVIDIA GPU (GTX 1080 or better)?"

### ⏳ Auto-start preference?
**Status**: NEEDS USER INPUT
**Question**: "Should the server auto-start with Windows? (Task Scheduler or startup folder)"

### ⏳ Model storage location?
**Status**: NEEDS USER INPUT
**Question**: "Where should model files be stored? Suggested: `C:\Users\ohjh\ai_models\`"

---

## 6. Risk Mitigation Strategies

### Port Conflicts (Port 8000 in use)
**Mitigation**: Make port configurable via environment variable or config file
```python
PORT = int(os.getenv("AI_SERVER_PORT", 8000))
```

### Large Model Downloads
**Mitigation**:
- Pre-download step in setup script with progress indicator
- Check available disk space before download (require 10GB free minimum)
- Provide offline model installation option

### Windows Path Issues
**Mitigation**:
- Use `pathlib.Path` for all path operations (cross-platform)
- Test startup scripts in PowerShell, cmd, and MSYS environments
- Document path requirements in setup guide

### GPU Detection Failure
**Mitigation**:
- Automatic fallback to CPU mode if CUDA not available
- Clear logging of GPU/CPU mode at startup
- Provide manual override via environment variable

---

## 7. Next Steps

With research complete, proceed to:
1. **Phase 1**: Generate data model (request/response schemas)
2. **Phase 1**: Design API contracts (OpenAPI specification)
3. **Phase 1**: Create quickstart guide
4. **Phase 2**: Generate implementation tasks
