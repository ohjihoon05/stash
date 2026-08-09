# Implementation Tasks: AI Tagger Server

**Feature**: AI Tagger Server Setup for Stash
**Branch**: `develop`
**Generated**: 2025-11-04
**Project Location**: `C:\Users\ohjh\ai_tagger_server\`

> ⚠️ **상태 참고 (2026-08-09)**: 아래 체크박스는 실제 진행과 동기화되지 않았다.
> 실제로는 Phase 1~4 (T001~T019, US1·US2 MVP)가 완료된 상태이며, 정확한 진행 상황은
> `C:\Users\ohjh\ai_tagger_server\IMPLEMENTATION_STATUS.md`가 정본이다.
> 미구현: 비동기 큐(US4), 비디오 프레임 추출, 통합 테스트(US5), 로깅 로테이션(US7).

## Overview

This document contains implementation tasks for building an AI model inference server that enables the Stash AI Tagger plugin to perform automated image and video tagging. Tasks are organized by user story to enable independent, incremental development.

### Task Format Legend
- `- [ ]` = Checkbox (task incomplete)
- `T###` = Task ID (sequential execution order)
- `[P]` = Parallelizable (can run concurrently with other [P] tasks)
- `[US#]` = User Story reference
- File paths are absolute where specified

### User Stories Summary
- **US1**: Server Startup & Health Check (P1 - MVP)
- **US2**: Image/Video Tagging API (P1 - MVP)
- **US3**: GPU/CPU Mode Support (P2)
- **US4**: Concurrent Request Handling (P2)
- **US5**: Plugin Integration Testing (P2)
- **US6**: Startup Scripts & Windows Integration (P3)
- **US7**: Error Handling & Logging (P3)

---

## Phase 1: Project Setup

**Goal**: Initialize project structure, dependencies, and development environment

**Completion Criteria**:
- ✅ Project directory structure matches plan.md
- ✅ Virtual environment created with all dependencies installed
- ✅ Git repository initialized (optional)
- ✅ Basic configuration file present

### Tasks

- [ ] T001 Create project root directory at `C:\Users\ohjh\ai_tagger_server\`
- [ ] T002 [P] Create subdirectories: `src/`, `src/models/`, `src/api/`, `src/utils/`, `tests/`, `tests/fixtures/`, `logs/`, `scripts/`
- [ ] T003 [P] Create `models/` directory for AI model files (will be gitignored)
- [ ] T004 [P] Create all `__init__.py` files in `src/`, `src/models/`, `src/api/`, `src/utils/`, `tests/`
- [ ] T005 Create Python virtual environment: `python -m venv venv` in project root
- [ ] T006 Create `requirements.txt` with core dependencies (fastapi, uvicorn, onnxruntime-gpu, numpy, Pillow, python-multipart)
- [ ] T007 Create `requirements-dev.txt` with testing dependencies (pytest, pytest-asyncio, httpx)
- [ ] T008 Install dependencies: activate venv and run `pip install -r requirements.txt -r requirements-dev.txt`
- [ ] T009 Create `.gitignore` file (ignore: venv/, models/, logs/, __pycache__/, *.pyc, .pytest_cache/)
- [ ] T010 Create basic `config.py` with ServerConfig dataclass (host, port, model_dir, log_dir, device, max_queue_size)
- [ ] T011 Create `README.md` with project overview and link to quickstart guide

---

## Phase 2: Foundational Infrastructure

**Goal**: Core infrastructure needed by all user stories (model loading, configuration, schemas)

**Completion Criteria**:
- ✅ Configuration system functional
- ✅ Pydantic schemas defined for all API entities
- ✅ Model loading infrastructure in place (without full inference)
- ✅ Basic FastAPI application structure created

**Dependencies**: Must complete Phase 1 (Setup)

### Tasks

- [ ] T012 [P] Implement ServerConfig in `config.py` with environment variable loading and validation
- [ ] T013 [P] Create Pydantic schemas in `src/api/schemas.py`: TaggingRequest, TaggingResponse, Tag, ServerStatus, ErrorResponse
- [ ] T014 [P] Implement model loader stub in `src/models/inference.py` with ModelInferenceEngine class skeleton
- [ ] T015 [P] Implement image preprocessor in `src/models/preprocessor.py` with resize to 448x448 and normalization
- [ ] T016 Create FastAPI app initialization in `server.py` with CORS and basic metadata
- [ ] T017 Implement model download script in `scripts/download_model.py` for WD14 Tagger (model.onnx, selected_tags.csv)
- [ ] T018 Add disk space check before model download (require 2GB free minimum)
- [ ] T019 Add progress indicator for model download using tqdm or similar

---

## Phase 3: US1 - Server Startup & Health Check (P1 - MVP)

**User Story**: As a user, I want the AI server to start successfully and report its health status, so I can verify it's ready to process requests.

**Goal**: Implement server startup sequence and `/health` endpoint

**Completion Criteria**:
- ✅ Server starts on localhost:8000 within 60 seconds
- ✅ GET /health returns ServerStatus with correct fields
- ✅ Model loads successfully on startup (stub for now)
- ✅ Device detection (CUDA vs CPU) works correctly
- ✅ Server logs startup information

**Test**:
```bash
# Start server
python server.py

# Check health
curl http://localhost:8000/health | jq
# Expected: {"status": "ready", "model_loaded": true, "device": "cuda" or "cpu", "version": "1.0.0"}
```

**Dependencies**: Phase 2 (Foundational Infrastructure)

### Tasks

- [ ] T020 [US1] Implement `/health` endpoint in `src/api/routes.py` returning ServerStatus
- [ ] T021 [US1] Implement startup event handler in `server.py` to load model and initialize app state
- [ ] T022 [US1] Add ONNX Runtime session creation in `src/models/inference.py` with provider detection (CUDA/CPU)
- [ ] T023 [US1] Load tag mappings from `models/selected_tags.csv` into memory during startup
- [ ] T024 [US1] Add device detection logic: check CUDA availability and log which provider is active
- [ ] T025 [US1] Implement graceful error handling if model files missing (return 503 from /health)
- [ ] T026 [US1] Add version field to ServerStatus (hardcode "1.0.0" for now)
- [ ] T027 [US1] Add startup logging: log model name, device, tag count, startup time

**Parallel Opportunities**: T020-T024 can be developed independently, integrated in T025-T027

---

## Phase 4: US2 - Image/Video Tagging API (P1 - MVP)

**User Story**: As a user, I want to send an image to the server and receive relevant tags, so I can automatically tag my media library.

**Goal**: Implement core tagging functionality with synchronous processing

**Completion Criteria**:
- ✅ POST /tag accepts image uploads
- ✅ Model inference returns valid tags with confidence scores
- ✅ Response matches TaggingResponse schema
- ✅ Tags filtered by threshold (default 0.35)
- ✅ Tags sorted by confidence descending
- ✅ Inference completes within expected latency (GPU: 100-150ms, CPU: 800-1500ms)

**Test**:
```bash
# Tag an image
curl -X POST http://localhost:8000/tag -F "file=@test_image.jpg" -F "threshold=0.35" | jq

# Expected: {"status": "success", "tags": [{"name": "tag1", "confidence": 0.95, ...}], ...}
```

**Dependencies**: Phase 3 (US1 - Server Startup)

### Tasks

- [ ] T028 [P] [US2] Implement POST `/tag` endpoint in `src/api/routes.py` accepting UploadFile and query parameters
- [ ] T029 [P] [US2] Implement file validation: check file size (<50MB), format (JPEG, PNG, WebP, BMP)
- [ ] T030 [US2] Implement synchronous inference flow in `src/models/inference.py`: preprocess → infer → postprocess
- [ ] T031 [US2] Implement model inference using ONNX Runtime: run session with preprocessed image
- [ ] T032 [US2] Implement tag filtering by threshold and max_tags limit
- [ ] T033 [US2] Implement tag sorting by confidence (descending)
- [ ] T034 [US2] Map tag indices to tag names using loaded CSV mappings
- [ ] T035 [US2] Add category assignment to tags (simplified: all "general" for MVP)
- [ ] T036 [US2] Implement inference timing measurement (return inference_time_ms)
- [ ] T037 [US2] Add request/response validation using Pydantic schemas
- [ ] T038 [US2] Handle inference errors and return ErrorResponse with appropriate HTTP status

**Parallel Opportunities**: T028-T029 (API layer) parallel with T030-T035 (inference layer)

---

## Phase 5: US3 - GPU/CPU Mode Support (P2)

**User Story**: As a user, I want the server to automatically use my GPU if available and fall back to CPU mode if not, so I get optimal performance for my hardware.

**Goal**: Implement robust GPU detection and CPU fallback with clear logging

**Completion Criteria**:
- ✅ Server detects NVIDIA GPU and uses CUDA when available
- ✅ Server falls back to CPU gracefully if no GPU detected
- ✅ Startup logs clearly indicate which mode is active
- ✅ GET /health shows correct device and gpu_name fields
- ✅ Performance meets targets: GPU 100-150ms, CPU 800-1500ms per image

**Test**:
```bash
# With GPU
python server.py
# Expected log: "✓ Model loaded on CUDAExecutionProvider"
# Expected log: "GPU: NVIDIA GeForce GTX 1080"

# Without GPU (or force CPU)
AI_SERVER_DEVICE=cpu python server.py
# Expected log: "✓ Model loaded on CPUExecutionProvider"
```

**Dependencies**: Phase 4 (US2 - Tagging API)

### Tasks

- [ ] T039 [P] [US3] Implement GPU detection using onnxruntime.get_available_providers()
- [ ] T040 [P] [US3] Add provider priority list: prefer CUDA, fallback to CPU
- [ ] T041 [US3] Add environment variable override: AI_SERVER_DEVICE (auto, cuda, cpu)
- [ ] T042 [US3] Query GPU name using appropriate library (py3nvml or similar) when CUDA active
- [ ] T043 [US3] Add detailed logging: GPU model, CUDA version, driver version (if applicable)
- [ ] T044 [US3] Update /health endpoint to include gpu_name field when device=cuda
- [ ] T045 [US3] Add performance logging: log actual inference time per request
- [ ] T046 [US3] Document GPU requirements in README (NVIDIA GTX 1080+, CUDA 12.x)

**Parallel Opportunities**: T039-T042 can be developed independently

---

## Phase 6: US4 - Concurrent Request Handling (P2)

**User Story**: As a user, I want the server to handle multiple tagging requests without blocking, so I can process many images efficiently.

**Goal**: Implement async queue-based request processing

**Completion Criteria**:
- ✅ POST /tag returns immediately with task_id (async mode)
- ✅ GET /status/{task_id} returns processing status
- ✅ Background worker processes queue sequentially
- ✅ Queue has max capacity (100 items) with backpressure (503 when full)
- ✅ Multiple concurrent requests handled correctly
- ✅ /health shows current queue_size

**Test**:
```bash
# Submit async request
curl -X POST http://localhost:8000/tag -F "file=@image1.jpg"
# Expected: {"task_id": "uuid", "status": "queued", "queue_position": 1}

# Check status
curl http://localhost:8000/status/{task_id}
# Expected: {"status": "processing"} or {"status": "success", "tags": [...]}
```

**Dependencies**: Phase 4 (US2 - Tagging API)

### Tasks

- [ ] T047 [P] [US4] Implement task queue in `src/utils/queue.py` using asyncio.Queue with max size 100
- [ ] T048 [P] [US4] Implement task result storage using dict (task_id → result) with TTL cleanup
- [ ] T049 [US4] Modify POST /tag to support async mode: enqueue task, return task_id and 202 status
- [ ] T050 [US4] Add query parameter `?sync=true` to preserve synchronous mode for backward compatibility
- [ ] T051 [US4] Implement GET `/status/{task_id}` endpoint returning task status or result
- [ ] T052 [US4] Implement background worker coroutine in `src/utils/queue.py` processing queue items
- [ ] T053 [US4] Add queue full detection: return 503 with retry_after when queue at capacity
- [ ] T054 [US4] Update /health endpoint to report current queue_size and max_queue_size
- [ ] T055 [US4] Add task timeout handling: fail tasks that exceed inference_timeout_sec (default 30s)
- [ ] T056 [US4] Implement result TTL: clean up completed task results after 5 minutes

**Parallel Opportunities**: T047-T048 (queue infrastructure) parallel with T051 (status endpoint)

---

## Phase 7: US5 - Plugin Integration Testing (P2)

**User Story**: As a user, I want to verify the Stash AI Tagger plugin can successfully communicate with the server, so I can use automated tagging in Stash.

**Goal**: End-to-end integration testing with Stash plugin

**Completion Criteria**:
- ✅ Plugin config.py points to correct server URL
- ✅ Plugin successfully calls /health and confirms server ready
- ✅ Plugin sends image via /tag and receives valid tags
- ✅ Tags are applied to Stash scene/image correctly
- ✅ Integration test script validates full workflow

**Test**:
```bash
# Integration test
pytest tests/test_integration.py::test_plugin_integration -v
```

**Dependencies**: Phase 4 (US2 - Tagging API)

### Tasks

- [ ] T057 [P] [US5] Create integration test in `tests/test_integration.py` simulating plugin requests
- [ ] T058 [P] [US5] Add test fixtures: sample images in `tests/fixtures/test_images/`
- [ ] T059 [US5] Implement test: verify /health returns expected ServerStatus
- [ ] T060 [US5] Implement test: POST image to /tag and validate TaggingResponse schema
- [ ] T061 [US5] Implement test: verify tags have confidence scores and are sorted
- [ ] T062 [US5] Verify Stash plugin config.py has correct API_BASE_URL setting
- [ ] T063 [US5] Document plugin configuration steps in README
- [ ] T064 [US5] Create manual testing checklist for Stash UI integration

**Parallel Opportunities**: T057-T061 (tests) parallel with T062-T064 (docs)

---

## Phase 8: US6 - Startup Scripts & Windows Integration (P3)

**User Story**: As a user, I want easy-to-use startup scripts and optional auto-start, so I don't have to manually start the server every time.

**Goal**: Windows-compatible startup automation

**Completion Criteria**:
- ✅ `start_server.bat` successfully starts server
- ✅ `stop_server.bat` gracefully stops server
- ✅ `setup.ps1` performs one-time setup (venv, deps, model download)
- ✅ Auto-start option documented (Task Scheduler or startup folder)
- ✅ All scripts tested on Windows PowerShell and cmd

**Test**:
```bash
# Setup (one-time)
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1

# Start server
scripts/start_server.bat

# Stop server
scripts/stop_server.bat
```

**Dependencies**: Phase 4 (US2 - Tagging API)

### Tasks

- [ ] T065 [P] [US6] Create `scripts/start_server.bat` activating venv and starting server
- [ ] T066 [P] [US6] Create `scripts/stop_server.bat` finding and killing server process by port
- [ ] T067 [P] [US6] Create `scripts/setup.ps1` with full setup automation (venv, deps, model download)
- [ ] T068 [US6] Add pre-flight checks to setup.ps1: Python version, disk space, internet connection
- [ ] T069 [US6] Add interactive prompts to setup.ps1: model directory location, auto-start preference
- [ ] T070 [US6] Implement Task Scheduler creation in setup.ps1 if user chooses auto-start
- [ ] T071 [US6] Test all scripts in PowerShell, cmd, and Git Bash (MSYS)
- [ ] T072 [US6] Document script usage and troubleshooting in README
- [ ] T073 [US6] Add server shutdown graceful handling (SIGTERM, cleanup tasks)

**Parallel Opportunities**: T065-T067 (scripts) can be developed independently

---

## Phase 9: US7 - Error Handling & Logging (P3)

**User Story**: As a user, I want comprehensive error messages and logging, so I can troubleshoot issues and monitor server health.

**Goal**: Production-grade error handling and observability

**Completion Criteria**:
- ✅ All errors return structured ErrorResponse
- ✅ Logs written to files: access.log, error.log, inference.log
- ✅ Log rotation configured (daily, keep 7 days)
- ✅ All API requests logged with timestamps and durations
- ✅ Inference results logged with model predictions
- ✅ Error scenarios handled gracefully (invalid file, GPU error, timeout, etc.)

**Test**:
```bash
# Test error handling
curl -X POST http://localhost:8000/tag -F "file=@invalid.txt"
# Expected: {"error": "INVALID_FILE", "message": "Unsupported file format: .txt"}

# Check logs
cat logs/error.log
cat logs/inference.log
```

**Dependencies**: Phase 4 (US2 - Tagging API)

### Tasks

- [ ] T074 [P] [US7] Implement logging configuration in `src/utils/logging.py` with file handlers
- [ ] T075 [P] [US7] Configure log rotation: daily rotation, keep 7 days, 10MB max size
- [ ] T076 [P] [US7] Implement access logging: log all requests with method, path, status, duration
- [ ] T077 [P] [US7] Implement inference logging: log image path, model, inference time, tag count
- [ ] T078 [US7] Add error type handlers for all ErrorResponse types (MODEL_LOAD_ERROR, INVALID_FILE, etc.)
- [ ] T079 [US7] Implement GPU_ERROR handling: catch CUDA exceptions, fallback to CPU, log error
- [ ] T080 [US7] Implement FILE_NOT_FOUND handling: validate file paths, return 400 with clear message
- [ ] T081 [US7] Implement QUEUE_FULL handling: return 503 with retry_after_seconds
- [ ] T082 [US7] Implement INFERENCE_TIMEOUT handling: cancel long-running tasks, return error
- [ ] T083 [US7] Add exception middleware to FastAPI: catch unhandled exceptions, log, return 500
- [ ] T084 [US7] Add structured logging format: JSON logs for easy parsing

**Parallel Opportunities**: T074-T077 (logging) parallel with T078-T082 (error handlers)

---

## Phase 10: Polish & Cross-Cutting Concerns

**Goal**: Final touches, documentation, and production readiness

**Completion Criteria**:
- ✅ All TODO comments removed or converted to issues
- ✅ README complete with setup, usage, troubleshooting
- ✅ Code formatting consistent (black, isort)
- ✅ Type hints added to all functions
- ✅ API documentation accessible at /docs (FastAPI auto-generated)
- ✅ Performance benchmarked and documented
- ✅ All acceptance tests passing

**Dependencies**: All previous phases

### Tasks

- [ ] T085 [P] Run code formatter: `black .` and `isort .` on all Python files
- [ ] T086 [P] Add type hints to all function signatures in src/
- [ ] T087 [P] Remove all TODO comments or convert to GitHub issues
- [ ] T088 [P] Update README with complete setup guide (link to quickstart.md)
- [ ] T089 [P] Add troubleshooting section to README (common errors and solutions)
- [ ] T090 Verify FastAPI /docs endpoint shows all endpoints correctly
- [ ] T091 Run all acceptance tests from spec.md and verify passing
- [ ] T092 Benchmark performance: measure inference time across 100 images, document results
- [ ] T093 Test memory usage: verify <8GB (GPU) and <4GB (CPU) constraints met
- [ ] T094 Run 24-hour stability test: server processes requests continuously without crashes
- [ ] T095 Create CHANGELOG.md documenting v1.0.0 features
- [ ] T096 Tag release: `git tag v1.0.0` (if using git)

---

## Dependencies & Execution Order

### Critical Path (Sequential)
```
Phase 1 (Setup)
  ↓
Phase 2 (Foundational)
  ↓
Phase 3 (US1: Health Check) ──→ MVP Milestone
  ↓
Phase 4 (US2: Tagging API) ────→ MVP Milestone
  ↓
Phase 5-9 (US3-US7) ──→ Production Ready
  ↓
Phase 10 (Polish) ──→ v1.0.0 Release
```

### User Story Dependencies
- **US1** (Health Check): No dependencies (after Phase 2)
- **US2** (Tagging API): Requires US1
- **US3** (GPU/CPU): Requires US2 (can run parallel with US4)
- **US4** (Concurrent): Requires US2 (can run parallel with US3, US5)
- **US5** (Integration): Requires US2 (can run parallel with US3, US4)
- **US6** (Scripts): Requires US2 (can run parallel with US3-US5)
- **US7** (Logging): Requires US2 (can run parallel with US3-US6)

### Parallel Execution Examples

**Phase 2 (Foundational) - 4 parallel streams**:
```bash
Stream 1: T012 (Config)
Stream 2: T013 (Schemas)
Stream 3: T014 → T015 (Model infrastructure)
Stream 4: T017 → T018 → T019 (Model download)
```

**Phase 4 (US2 Tagging) - 2 parallel streams**:
```bash
Stream 1: T028 → T029 → T037 (API layer)
Stream 2: T030 → T031 → T032 → T033 → T034 → T035 (Inference layer)
Then merge: T036 → T038
```

**Phases 5-9 - 5 parallel user stories**:
```bash
US3 (GPU/CPU): T039 → T040 → T041 → T042 → T043 → T044 → T045 → T046
US4 (Concurrent): T047 → T049 → T050 → T052 → T053 → T054 → T055 → T056
US5 (Integration): T057 → T058 → T059 → T060 → T061
US6 (Scripts): T065 → T066 → T067 → T068 → T069 → T070 → T071 → T072
US7 (Logging): T074 → T075 → T076 → T077 → T078 → T079 → T080 → T081
```

---

## MVP Scope (Recommended First Iteration)

**Minimum Viable Product**: Phases 1-4 only (US1 + US2)

**Deliverable**: Working AI tagger server that:
- ✅ Starts successfully and reports health
- ✅ Accepts image uploads
- ✅ Returns tags with confidence scores
- ✅ Runs in synchronous mode (no queue)
- ✅ Works on both GPU and CPU (basic detection)

**Estimated Effort**: ~20 tasks (T001-T038, excluding some optional tasks)

**Time to MVP**:
- Solo developer: 1-2 days
- Following quickstart guide: 15 minutes for basic version, 1 day for production polish

**Validation**:
```bash
# Start server
python server.py

# Health check
curl http://localhost:8000/health

# Tag image
curl -X POST http://localhost:8000/tag -F "file=@test.jpg" -F "threshold=0.35"
```

**Next Iterations**:
- **Iteration 2**: Add US3 (GPU/CPU refinement) + US4 (async queue) for production use
- **Iteration 3**: Add US5 (integration) + US6 (scripts) for ease of use
- **Iteration 4**: Add US7 (logging) + Phase 10 (polish) for v1.0.0 release

---

## Implementation Strategy

### Approach: Incremental Delivery with Independent Testing

Each user story is designed to be:
1. **Independently testable**: Can verify functionality without other stories
2. **Incrementally deliverable**: Adds value on top of previous stories
3. **Optionally parallelizable**: Stories US3-US7 have no cross-dependencies

### Testing Strategy

**Unit Tests** (if TDD requested):
- Test each module independently (inference, preprocessor, queue)
- Mock external dependencies (ONNX Runtime, file I/O)
- Run with: `pytest tests/ -v`

**Integration Tests**:
- Test API endpoints with real requests
- Test plugin communication flow
- Run with: `pytest tests/test_integration.py -v`

**Acceptance Tests** (from spec.md):
- Manual testing following Test 1-5 procedures
- Automated where possible using pytest
- Document results in test report

### Quality Gates

Before marking user story complete:
1. ✅ All tasks in phase completed
2. ✅ Independent test criteria met
3. ✅ No regression in previous user stories
4. ✅ Code formatted and type-checked
5. ✅ Documentation updated

---

## Notes

- **Model files**: Not included in repository. Download on first setup using `scripts/download_model.py`
- **Test data**: Include small sample images (<1MB each) in `tests/fixtures/` for automated testing
- **Configuration**: All settings configurable via environment variables or config.py
- **Port conflicts**: If 8000 in use, set `AI_SERVER_PORT` environment variable
- **GPU requirements**: Optional but recommended. Server works in CPU mode without GPU.
- **Windows paths**: Use `pathlib.Path` throughout to avoid path separator issues

---

## Task Summary

**Total Tasks**: 96
- Phase 1 (Setup): 11 tasks
- Phase 2 (Foundational): 8 tasks
- Phase 3 (US1): 8 tasks
- Phase 4 (US2): 11 tasks
- Phase 5 (US3): 8 tasks
- Phase 6 (US4): 10 tasks
- Phase 7 (US5): 8 tasks
- Phase 8 (US6): 9 tasks
- Phase 9 (US7): 11 tasks
- Phase 10 (Polish): 12 tasks

**Parallel Opportunities**: 42 tasks marked [P] can run concurrently

**MVP Tasks**: 31 tasks (Phases 1-4 + essential infrastructure)

**Estimated Timeline**:
- MVP (US1 + US2): 1-2 days
- Production-ready (US1-US7): 4-5 days
- Fully polished v1.0.0: 5-7 days

---

**Next Command**: `/speckit.implement` to begin implementation workflow
