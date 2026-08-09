# CLAUDE.md

이 저장소에서 작업할 때 Claude Code가 따라야 할 지침.

## 저장소 정체

[stashapp/stash](https://github.com/stashapp/stash)의 **공개 fork** (Go + React 미디어 서버) 위에
개인 커스텀 사이드카를 얹은 구조다. **업스트림 코드(`cmd/`, `internal/`, `pkg/`, `ui/` 등)는 수정하지 않는다.**
커스텀 작업물은 리포 루트의 파이썬 스크립트와 `docker/production/config/` 설정이 전부다.

- 전체 인수인계 문서: **`docs/HANDOFF.md`** (먼저 읽을 것)
- 과거 사건 요약: `docs/HISTORY_SUBTITLE_API.md`

## 시스템 구성 (포트 통일: 2026-08-09)

| 구성요소 | 실행 | 포트 |
|---|---|---|
| Stash | Docker (`docker/production/docker-compose.yml`) | **9090** |
| 자막 API (`subtitle_api.py`, Flask+Whisper) | Windows 호스트, `127.0.0.1` 바인딩 | **5000** |
| AI Tagger (리포 밖 `C:\Users\ohjh\ai_tagger_server\`) | Windows 호스트 | 8000 |

- 미디어: `D:\Util` ↔ 컨테이너 `/data`
- Stash 설정: `docker\production\config\` ↔ `/root/.stash`
- `STASH_PORT` 환경변수가 config.yml의 `port:`를 **덮어쓴다** — 포트 바꿀 땐 양쪽 다 맞출 것

## 🔴 절대 커밋 금지

- `.env`, `docker/production/config/config.yml` — **시크릿 포함** (jwt_secret_key 등). gitignore 처리돼 있음.
- 템플릿 수정은 `.env.example` / `config.yml.example`에.
- origin은 공개 저장소다. push 전 diff에서 시크릿 확인.

## 주요 명령

```powershell
# Stash
cd docker\production; docker compose up -d

# 자막 API (수동 실행/감시)
python subtitle_api.py
.\start_monitor.bat   # 모니터 경유 (권장)
.\stop_monitor.bat

# 자동시작 등록 (관리자, 1회)
create_startup_task.bat
```

## 주의사항

- CSP: custom.js의 fetch 허용은 `docker/production/config/plugins/whisper-subtitle/whisper-subtitle.yml`의
  `ui.csp.connect-src`가 담당. config.yml의 `security.csp`는 Stash가 읽지 않는 무효 키다 — 추가하지 말 것.
- 자동시작 메커니즘은 `create_startup_task.bat` → `monitor_subtitle_api.ps1` **하나만** 사용.
  레거시는 `scripts/deprecated/`.
- `auto_tag_extractor.py`는 기본 dry-run (`--apply`시만 쓰기). 신규 태깅은 pathParser 플러그인 권장.
- Windows 프로세스 조회는 `Get-CimInstance` 사용 (`Get-WmiObject`/`wmic`는 이 환경에서 미동작).
- `specs/develop/`는 AI Tagger 스펙 (진행 상태는 `C:\Users\ohjh\ai_tagger_server\IMPLEMENTATION_STATUS.md`가 정본).
