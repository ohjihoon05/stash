# Data Model: AI Tagger Server

**Date**: 2025-11-04
**Purpose**: Define data structures for AI model inference API

## 1. Core Entities

### TaggingRequest
Represents an inference request from the Stash AI Tagger plugin.

**Fields**:
- `task_id`: string (UUID) - Unique identifier for tracking request
- `file_path`: string - Absolute path to image/video file OR
- `file_data`: bytes - Base64-encoded file content (for direct upload)
- `file_type`: enum ["image", "video"] - Media type
- `model`: enum ["wd14", "clip"] - Which model to use (default: "wd14")
- `threshold`: float [0.0-1.0] - Minimum confidence threshold (default: 0.35)
- `max_tags`: integer - Maximum number of tags to return (default: 50)

**Validation Rules**:
- Either `file_path` OR `file_data` must be provided (not both)
- `file_type` must match actual file format
- `threshold` must be between 0.0 and 1.0
- `max_tags` must be positive integer

**State Transitions**: N/A (stateless request)

---

### TaggingResponse
Represents the inference result returned to the plugin.

**Fields**:
- `task_id`: string (UUID) - Matches request task_id
- `status`: enum ["success", "error", "processing"] - Request status
- `tags`: array of Tag objects - Detected tags with confidence scores
- `model_used`: string - Which model performed inference
- `inference_time_ms`: integer - Time taken for inference
- `error_message`: string (optional) - Error details if status="error"

**Validation Rules**:
- `status` must be one of: "success", "error", "processing"
- If status="success", `tags` must be non-empty array
- If status="error", `error_message` must be provided
- `inference_time_ms` must be non-negative

---

### Tag
Represents a single detected tag with confidence score.

**Fields**:
- `name`: string - Tag label (e.g., "1girl", "outdoors", "blue_sky")
- `category`: enum ["general", "character", "artist", "copyright", "meta"] - Tag classification (WD14-specific)
- `confidence`: float [0.0-1.0] - Model confidence score
- `aliases`: array of strings (optional) - Alternative tag names

**Validation Rules**:
- `name` must be non-empty string
- `confidence` must be between 0.0 and 1.0
- Tags sorted by confidence descending

---

### ServerStatus
Represents server health and configuration.

**Fields**:
- `status`: enum ["ready", "loading", "error"] - Server operational status
- `model_loaded`: boolean - Whether ML model is loaded in memory
- `model_name`: string - Currently loaded model identifier
- `device`: enum ["cuda", "cpu"] - Inference device being used
- `gpu_name`: string (optional) - GPU model name if using CUDA
- `version`: string - Server version (semver format)
- `queue_size`: integer - Current number of pending requests
- `max_queue_size`: integer - Maximum queue capacity

**Validation Rules**:
- If `device="cuda"`, `gpu_name` should be provided
- `queue_size` must be non-negative
- `max_queue_size` must be positive

---

## 2. Data Relationships

```
┌─────────────────┐
│ TaggingRequest  │
└────────┬────────┘
         │
         │ 1:1
         ↓
┌─────────────────┐       ┌──────────┐
│TaggingResponse  │───┬──→│   Tag    │
└─────────────────┘   │   └──────────┘
                      │   (many)
                      │
                      └──→ (ordered by confidence)
```

No persistent relationships - all requests are stateless and processed independently.

---

## 3. Storage Strategy

### File Storage
- **Model files**: `{MODEL_DIR}/wd-vit-large-tagger-v3.onnx` (~600MB)
- **Model config**: `{MODEL_DIR}/config.json` (model metadata)
- **Tag mappings**: `{MODEL_DIR}/selected_tags.csv` (tag ID to label mapping)

**Location**: Configurable via environment variable `MODEL_DIR` (default: `C:\Users\ohjh\ai_models`)

### In-Memory Storage
- **Model instance**: Singleton ONNX Runtime inference session (600MB RAM)
- **Request queue**: `asyncio.Queue` with max 100 items (ephemeral)
- **Tag cache**: LRU cache for common tag lookups (optional optimization)

### Logs
- **Access logs**: `logs/access.log` (request/response records)
- **Error logs**: `logs/error.log` (exceptions and failures)
- **Inference logs**: `logs/inference.log` (model predictions with timestamps)

**Rotation**: Daily rotation, keep 7 days of logs

---

## 4. Configuration Model

### ServerConfig
Application configuration loaded from environment variables or config file.

**Fields**:
- `host`: string (default: "127.0.0.1")
- `port`: integer (default: 8000)
- `model_dir`: string (path to model files)
- `log_dir`: string (path to logs)
- `device`: enum ["auto", "cuda", "cpu"] (default: "auto")
- `max_queue_size`: integer (default: 100)
- `inference_timeout_sec`: integer (default: 30)
- `enable_cors`: boolean (default: false)

**Validation Rules**:
- `port` must be 1024-65535
- `model_dir` must exist and be readable
- `log_dir` must be writable
- `max_queue_size` must be positive
- `inference_timeout_sec` must be positive

---

## 5. Error Handling Model

### ErrorResponse
Standard error response format.

**Fields**:
- `error`: string - Error type code (e.g., "MODEL_LOAD_ERROR", "INVALID_FILE")
- `message`: string - Human-readable error description
- `task_id`: string (optional) - Task ID if applicable
- `details`: object (optional) - Additional error context

**Error Types**:
- `MODEL_LOAD_ERROR`: Failed to load ML model
- `INVALID_FILE`: Unsupported file format or corrupted file
- `QUEUE_FULL`: Request queue at capacity (503 response)
- `INFERENCE_TIMEOUT`: Model inference exceeded timeout
- `GPU_ERROR`: CUDA/GPU-related failure
- `FILE_NOT_FOUND`: Specified file path doesn't exist

---

## 6. API Request Flow

```
1. Client (Stash plugin) → POST /tag
   └─ Request: TaggingRequest

2. Server validates request
   ├─ Valid → Enqueue task
   │   └─ Return: TaskID + status "queued" (202 Accepted)
   └─ Invalid → Return: ErrorResponse (400 Bad Request)

3. Background worker processes queue
   ├─ Load image
   ├─ Run model inference
   ├─ Filter tags by threshold
   └─ Store result

4. Client polls → GET /status/{task_id}
   ├─ Processing → Return: status "processing" (200 OK)
   ├─ Complete → Return: TaggingResponse (200 OK)
   └─ Error → Return: ErrorResponse (500 Internal Server Error)
```

**Alternative (Synchronous)**:
```
1. Client → POST /tag?sync=true
   └─ Request: TaggingRequest

2. Server processes immediately (blocks)
   ├─ Success → Return: TaggingResponse (200 OK)
   └─ Error → Return: ErrorResponse (400/500)
```

---

## 7. Data Validation Rules Summary

### Request Validation
- File size limit: 50MB per request
- Supported image formats: JPEG, PNG, WebP, BMP
- Supported video formats: MP4, WebM, AVI (extract first frame)
- File path must be absolute and exist (if using file_path)
- Base64 data must be valid image (if using file_data)

### Response Validation
- All confidence scores between 0.0 and 1.0
- Tags sorted by confidence (descending)
- Maximum 1000 tags per response (safety limit)
- Inference time reported in milliseconds

### Configuration Validation
- Port availability check on startup
- Model files existence check on startup
- GPU availability check (fail gracefully to CPU)
- Log directory write permission check

---

## 8. Example Data

### Example TaggingRequest
```json
{
  "task_id": "550e8400-e29b-41d4-a716-446655440000",
  "file_path": "D:/Util/test_image.jpg",
  "file_type": "image",
  "model": "wd14",
  "threshold": 0.35,
  "max_tags": 50
}
```

### Example TaggingResponse
```json
{
  "task_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "success",
  "tags": [
    {
      "name": "1girl",
      "category": "general",
      "confidence": 0.985,
      "aliases": ["solo_female"]
    },
    {
      "name": "blue_eyes",
      "category": "general",
      "confidence": 0.872
    },
    {
      "name": "long_hair",
      "category": "general",
      "confidence": 0.834
    }
  ],
  "model_used": "wd-vit-large-tagger-v3",
  "inference_time_ms": 127
}
```

### Example ServerStatus
```json
{
  "status": "ready",
  "model_loaded": true,
  "model_name": "wd-vit-large-tagger-v3",
  "device": "cuda",
  "gpu_name": "NVIDIA GeForce GTX 1080",
  "version": "1.0.0",
  "queue_size": 3,
  "max_queue_size": 100
}
```

### Example ErrorResponse
```json
{
  "error": "INVALID_FILE",
  "message": "Unsupported file format: .txt",
  "task_id": "550e8400-e29b-41d4-a716-446655440000",
  "details": {
    "supported_formats": ["jpg", "png", "webp", "bmp", "mp4", "webm", "avi"]
  }
}
```
