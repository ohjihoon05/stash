# Quickstart Guide: AI Tagger Server

**Purpose**: Get the AI Tagger server running on your Windows machine in under 15 minutes

## Prerequisites

### Required
- ✅ Windows 10/11 (MSYS_NT-10.0-26100)
- ✅ Python 3.11+ installed (`python --version`)
- ✅ 10GB free disk space (for model files)
- ✅ 4GB free RAM minimum (8GB recommended)

### Optional (for GPU acceleration)
- NVIDIA GPU (GTX 1080 or better)
- CUDA Toolkit 12.x installed

---

## Quick Setup (5 steps)

### Step 1: Check Your GPU (Optional)

```powershell
# Check if NVIDIA GPU is available
nvidia-smi
```

**If you see GPU info** → Proceed with GPU setup
**If command not found** → Proceed with CPU-only setup (slower but works)

---

### Step 2: Create Project Directory

```powershell
# Create server directory
mkdir C:\Users\ohjh\ai_tagger_server
cd C:\Users\ohjh\ai_tagger_server

# Create subdirectories
mkdir models logs
```

---

### Step 3: Install Dependencies

#### For GPU (NVIDIA CUDA available):
```powershell
# Create virtual environment
python -m venv venv
.\venv\Scripts\activate

# Install FastAPI and ONNX Runtime with GPU support
pip install fastapi uvicorn[standard] python-multipart
pip install onnxruntime-gpu numpy Pillow
pip install pytest pytest-asyncio httpx  # For testing
```

#### For CPU-only:
```powershell
# Create virtual environment
python -m venv venv
.\venv\Scripts\activate

# Install FastAPI and ONNX Runtime (CPU)
pip install fastapi uvicorn[standard] python-multipart
pip install onnxruntime numpy Pillow
pip install pytest pytest-asyncio httpx  # For testing
```

---

### Step 4: Download WD14 Tagger Model

```powershell
# Download model files (run from ai_tagger_server directory)
# This downloads ~600MB - may take 5-10 minutes

python -c "
import urllib.request
import os

model_dir = 'models'
base_url = 'https://huggingface.co/SmilingWolf/wd-vit-large-tagger-v3/resolve/main/'

files = [
    'model.onnx',
    'selected_tags.csv'
]

for file in files:
    url = base_url + file
    output_path = os.path.join(model_dir, file)
    print(f'Downloading {file}...')
    urllib.request.urlretrieve(url, output_path)
    print(f'✓ Downloaded {file}')
"
```

**Expected result**:
```
Downloading model.onnx...
✓ Downloaded model.onnx
Downloading selected_tags.csv...
✓ Downloaded selected_tags.csv
```

---

### Step 5: Create Server Script

Create `server.py` in the `ai_tagger_server` directory:

```python
# server.py - Minimal AI Tagger Server

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse
import uvicorn
import onnxruntime as ort
import numpy as np
from PIL import Image
import csv
import io
import os
from typing import List, Dict

app = FastAPI(title="AI Tagger Server", version="1.0.0")

# Global model session
model_session = None
tag_names = []

def load_model():
    """Load ONNX model and tag mappings"""
    global model_session, tag_names

    model_path = "models/model.onnx"
    tags_path = "models/selected_tags.csv"

    # Check GPU availability
    providers = ['CUDAExecutionProvider', 'CPUExecutionProvider']
    model_session = ort.InferenceSession(model_path, providers=providers)

    # Load tag mappings
    with open(tags_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        tag_names = [row['name'] for row in reader]

    # Check which provider is being used
    device = model_session.get_providers()[0]
    print(f"✓ Model loaded on {device}")
    print(f"✓ Loaded {len(tag_names)} tags")

def preprocess_image(image: Image.Image) -> np.ndarray:
    """Prepare image for model input"""
    # Resize to 448x448 (WD14 Tagger input size)
    image = image.convert('RGB').resize((448, 448))

    # Convert to numpy array and normalize
    img_array = np.array(image).astype(np.float32) / 255.0

    # Add batch dimension: (1, height, width, channels)
    img_array = np.expand_dims(img_array, axis=0)

    return img_array

@app.on_event("startup")
async def startup_event():
    """Load model on server startup"""
    print("Starting AI Tagger Server...")
    load_model()
    print("✓ Server ready on http://localhost:8000")

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    device = model_session.get_providers()[0] if model_session else "not_loaded"

    return {
        "status": "ready" if model_session else "loading",
        "model_loaded": model_session is not None,
        "model_name": "wd-vit-large-tagger-v3",
        "device": "cuda" if "CUDA" in device else "cpu",
        "version": "1.0.0",
        "queue_size": 0,
        "max_queue_size": 100
    }

@app.post("/tag")
async def tag_image(file: UploadFile = File(...), threshold: float = 0.35):
    """Tag uploaded image"""
    try:
        # Read and open image
        contents = await file.read()
        image = Image.open(io.BytesIO(contents))

        # Preprocess
        img_array = preprocess_image(image)

        # Run inference
        input_name = model_session.get_inputs()[0].name
        outputs = model_session.run(None, {input_name: img_array})

        # Get predictions
        predictions = outputs[0][0]  # Remove batch dimension

        # Filter by threshold and create tag list
        tags = []
        for idx, score in enumerate(predictions):
            if score >= threshold:
                tags.append({
                    "name": tag_names[idx],
                    "confidence": float(score),
                    "category": "general"  # Simplified for quickstart
                })

        # Sort by confidence
        tags.sort(key=lambda x: x["confidence"], reverse=True)

        return {
            "status": "success",
            "tags": tags[:50],  # Limit to top 50
            "model_used": "wd-vit-large-tagger-v3",
            "inference_time_ms": 0  # TODO: Add timing
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
```

---

## Start the Server

```powershell
# Activate virtual environment (if not already active)
.\venv\Scripts\activate

# Start server
python server.py
```

**Expected output**:
```
Starting AI Tagger Server...
✓ Model loaded on CUDAExecutionProvider  # or CPUExecutionProvider
✓ Loaded 9083 tags
✓ Server ready on http://localhost:8000
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
```

---

## Test the Server

### Test 1: Health Check
```powershell
# In a new PowerShell window
Invoke-WebRequest -Uri http://localhost:8000/health | ConvertFrom-Json
```

**Expected response**:
```json
{
  "status": "ready",
  "model_loaded": true,
  "model_name": "wd-vit-large-tagger-v3",
  "device": "cuda",
  "version": "1.0.0"
}
```

### Test 2: Tag an Image
```powershell
# Test with a sample image
$imagePath = "D:\Util\test_image.jpg"
curl -X POST http://localhost:8000/tag -F "file=@$imagePath" | ConvertFrom-Json
```

**Expected response**:
```json
{
  "status": "success",
  "tags": [
    {"name": "1girl", "confidence": 0.985, "category": "general"},
    {"name": "blue_eyes", "confidence": 0.872, "category": "general"}
  ],
  "model_used": "wd-vit-large-tagger-v3"
}
```

---

## Configure Stash AI Tagger Plugin

1. Open your Stash AI Tagger plugin configuration
2. Locate `config.py` (likely at `C:\Users\ohjh\stash\plugins\ai_tagger\config.py`)
3. Verify the API_BASE_URL setting:

```python
# config.py
API_BASE_URL = 'http://localhost:8000'  # Should already be correct
```

4. Restart Stash or reload the plugin
5. Try tagging an image from Stash UI

---

## Auto-Start Setup (Optional)

### Option 1: Task Scheduler (Recommended)

Create `start_server.bat`:
```batch
@echo off
cd C:\Users\ohjh\ai_tagger_server
call venv\Scripts\activate
python server.py
```

Then create a Windows Task Scheduler task:
- **Trigger**: At log on
- **Action**: Start program `C:\Users\ohjh\ai_tagger_server\start_server.bat`
- **Run whether user is logged on or not**: Unchecked

### Option 2: Startup Folder

1. Press `Win + R`
2. Type `shell:startup` and press Enter
3. Create shortcut to `start_server.bat` in the opened folder

---

## Troubleshooting

### Server won't start
- ✅ Check Python version: `python --version` (need 3.11+)
- ✅ Verify virtual environment activated: `(venv)` in prompt
- ✅ Check port 8000 not in use: `netstat -an | findstr ":8000"`

### "CUDA not available" warning
- This is OK - server will use CPU mode
- Performance: CPU is 5-10x slower than GPU but functional

### Model download fails
- Check internet connection
- Manually download from: https://huggingface.co/SmilingWolf/wd-vit-large-tagger-v3/tree/main
- Place `model.onnx` and `selected_tags.csv` in `models/` directory

### Stash plugin can't connect
- Verify server is running: `curl http://localhost:8000/health`
- Check Stash config.py has correct URL
- Restart Stash after configuration changes

### Out of memory errors
- Reduce image size before tagging
- Close other applications
- Consider upgrading RAM (8GB+ recommended)

---

## Next Steps

After successful setup:

1. **Performance Tuning**: Implement async queue (see `research.md`)
2. **Production Hardening**: Add request validation, rate limiting
3. **Monitoring**: Set up log rotation and health monitoring
4. **Model Management**: Add CLIP model support as alternative
5. **Integration Testing**: Run automated tests with pytest

See `plan.md` and `tasks.md` for full implementation roadmap.

---

## Quick Reference

**Start server**: `.\venv\Scripts\activate && python server.py`
**Stop server**: `Ctrl + C`
**Check status**: `curl http://localhost:8000/health`
**Test tagging**: `curl -X POST http://localhost:8000/tag -F "file=@image.jpg"`
**View logs**: Check console output (or `logs/` once implemented)

**Port configuration**: Edit `server.py`, change `port=8000` to desired port
**Model location**: `C:\Users\ohjh\ai_tagger_server\models\`
**Performance**: GPU mode = 100-150ms, CPU mode = 800-1500ms per image
