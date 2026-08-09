# Feature Specification: AI Tagger Server Setup for Stash

## Overview

Set up and configure an AI model server to enable the Stash AI Tagger plugin to perform automated image and video tagging using machine learning models.

## Background

The Stash AI Tagger plugin (`C:\Users\ohjh\stash\plugins\ai_tagger`) is currently installed but non-functional because it requires a separate AI model server running on `localhost:8000`. The plugin acts as a client that sends image/video data to the AI server for analysis, and the server returns tagging results.

### Current Architecture

```
Stash (with AI Tagger plugin) → HTTP Request → AI Model Server (port 8000)
                                                 ↓
                                              AI Model (GPU/CPU)
                                                 ↓
                                          Tags/Metadata ← Response
```

## Problem Statement

Users cannot use the AI Tagger plugin because:
1. No AI model server is running on port 8000
2. Setup instructions for the AI server are unclear or missing
3. GPU/CPU configuration requirements are unknown
4. Integration between Stash and the AI server is not configured

## Requirements

### Functional Requirements

**FR1**: AI model server must run on `localhost:8000` and respond to API requests from the AI Tagger plugin

**FR2**: Server must accept image and video files as input and return structured tagging data

**FR3**: Server must support both GPU-accelerated and CPU-only operation modes

**FR4**: Server must handle concurrent requests from multiple Stash instances if needed

**FR5**: Provide startup/shutdown scripts for easy server management

### Non-Functional Requirements

**NFR1**: Server startup time should be under 60 seconds (excluding model loading)

**NFR2**: Support NVIDIA GPUs (GTX 1080 or better) for accelerated inference

**NFR3**: Graceful degradation to CPU mode if no GPU is available

**NFR4**: Memory usage should not exceed 8GB in GPU mode, 4GB in CPU mode

**NFR5**: Server should log all requests and errors for debugging

## Technical Approach

### Technology Stack
- **Python 3.11+**: AI model server implementation
- **FastAPI or Flask**: HTTP API framework
- **PyTorch or TensorFlow**: ML framework for model inference
- **CUDA Toolkit**: For GPU acceleration (if available)
- **Model**: TBD (likely CLIP, WD14 Tagger, or similar vision-language model)

### Integration Points
- Stash AI Tagger plugin configuration (`config.py` line 5: `API_BASE_URL`)
- HTTP API endpoints for image/video processing
- Model file storage location
- Log file location

## Success Criteria

1. AI Tagger plugin successfully connects to the AI server on port 8000
2. Sample image/video can be tagged with relevant metadata
3. Server runs stably for at least 24 hours without crashes
4. Documentation for setup, configuration, and troubleshooting is complete
5. Startup scripts work on Windows (MSYS/PowerShell/cmd)

## Out of Scope

- Training new AI models (use pre-trained models only)
- Multi-language support beyond English tags
- Distributed server setup across multiple machines
- Authentication/authorization (local-only setup assumed)
- Web UI for the AI server (CLI/API only)

## Risks & Constraints

### Technical Risks
- **GPU availability**: May not have compatible NVIDIA GPU → Mitigate with CPU fallback
- **Model size**: Large models (>2GB) may be slow to download → Pre-download step in setup
- **Port conflicts**: Port 8000 may be in use → Make port configurable
- **Windows compatibility**: Path issues, service management → Test all scripts on Windows

### Resource Constraints
- **Disk space**: AI models can be 2-10GB → Check available space before download
- **Memory**: Model inference requires 4-8GB RAM → Validate system resources
- **Network**: Initial model download requires stable internet connection

## Open Questions

1. Which AI model should be used? (CLIP, WD14 Tagger, other?)
2. What GPU does the user have available? (NVIDIA GTX/RTX series?)
3. Should the server auto-start with Windows? (via Task Scheduler or startup folder?)
4. Where should model files be stored? (e.g., `C:\Users\ohjh\ai_models\`)
5. What tagging schema should be used? (categories, confidence scores, tag format)

## Acceptance Testing

**Test 1: Server Startup**
- Start AI server
- Verify server responds to health check on `http://localhost:8000/health`

**Test 2: Plugin Connection**
- Configure AI Tagger plugin to point to `localhost:8000`
- Verify plugin can connect and retrieve server status

**Test 3: Image Tagging**
- Send test image to API endpoint
- Verify response contains valid tags with confidence scores

**Test 4: GPU Detection**
- If GPU available, verify CUDA is detected and utilized
- If no GPU, verify CPU mode works

**Test 5: Error Handling**
- Send invalid file format
- Verify server returns appropriate error message
- Verify server remains stable after error
