# HANDOFF — Stash 커스텀 시스템 인수인계 문서

> 최종 업데이트: 2026-08-09. 이 문서가 이 저장소 커스텀 작업의 **단일 진입점**입니다.
> 과거 사건 기록은 [HISTORY_SUBTITLE_API.md](HISTORY_SUBTITLE_API.md), 원본 문서는 [archive/](archive/) 참조.

## 1. 시스템 개요

이 저장소는 [stashapp/stash](https://github.com/stashapp/stash)의 **공개 fork**입니다.
업스트림 Go/React 코드는 손대지 않았고, 그 위에 개인 사이드카 시스템을 얹었습니다.

| 구성요소 | 위치 | 실행 방식 | 포트 |
|---|---|---|---|
| Stash 본체 | Docker (`stashapp/stash:latest`) | `docker/production/docker-compose.yml` | **9090** |
| 자막 생성 API | `subtitle_api.py` (Flask + openai-whisper) | Windows 호스트에서 직접 실행 | **5000** |
| AI Tagger 서버 | `C:\Users\ohjh\ai_tagger_server\` (**리포 밖**, FastAPI + ONNX/WD14) | Windows 호스트 | **8000** |

- **미디어 라이브러리**: `D:\Util` → 컨테이너 `/data`
- **Stash 설정/플러그인**: `docker\production\config\` → 컨테이너 `/root/.stash`
- **포트는 9090으로 통일됨** (2026-08-09). 이전에는 config.yml=9090 vs compose=9999로 불일치했고,
  `STASH_PORT` 환경변수가 config.yml을 **덮어쓰기 때문에** 실제로는 9999로 떠 있었음.
  현재는 compose·config.yml·.env·스크립트 전부 9090.

### 자막 생성 흐름

1. Stash 씬 페이지의 Video.js 컨트롤바 버튼 (`docker/production/config/custom.js`)
2. → `GET http://localhost:5000/scene/<id>` (헬스체크 후 큐 투입)
3. → subtitle_api.py가 Stash GraphQL로 파일 경로 조회 → `/data/...`를 `D:/Util/...`로 변환
4. → Whisper(base)로 전사 → 영상 옆에 `.en.srt` 저장 → Stash 스캔 트리거
5. 진행률은 custom.js가 `GET /queue/status`를 2초 폴링 (CSP 허용은 플러그인 경유, 아래 참조)

## 2. 운영 방법

### 기동/중지

```powershell
# Stash (Docker)
cd C:\Users\ohjh\stash\docker\production
docker compose up -d          # 기동
docker compose down           # 중지

# 자막 API (수동)
cd C:\Users\ohjh\stash
python subtitle_api.py        # 콘솔 실행 (로그 표시)
# 또는 모니터 통해 실행 (권장):
.\start_monitor.bat           # 전경 모니터 실행 (API 자동 기동·감시)
.\stop_monitor.bat            # 모니터+API 모두 중지
```

### 자동시작 (정본은 1개)

**`create_startup_task.bat`을 관리자 권한으로 1회 실행** → 로그온 시
`monitor_subtitle_api.ps1`이 자동 시작되어 API를 기동·감시(30초 간격, 죽으면 재시작)합니다.

⚠️ 과거에 자동시작 메커니즘이 3중으로 만들어져 있었습니다. 중복 기동(포트 5000 충돌)을 막으려면
레거시 등록이 남아있는지 확인 후 제거하세요:

```bat
schtasks /query /tn "StashSubtitleAPIMonitor"
schtasks /delete /tn "Stash Subtitle API AutoStart" /f
del "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Stash Subtitle API.lnk"
```

레거시 스크립트 원본은 `scripts/deprecated/`에 보관.

### 로그

| 로그 | 위치 |
|---|---|
| 자막 API | `logs/subtitle_api.log` (10MB 로테이션 ×5) |
| 모니터 | `logs/subtitle_api_monitor.log` |
| Stash | `docker logs stash` |

### 백업 대상

- `docker/production/config/stash-go.sqlite` (Stash DB)
- `docker/production/config/config.yml` (**시크릿 포함 — git에 절대 커밋 금지**, gitignore 처리됨)
- `docker/production/blobs/`, `metadata/`

## 3. 2026-08-09 적용된 변경 (이번 정비)

### P0 — 보안·치명 버그

1. **시크릿 커밋 차단**: `.gitignore`에 `.env`, `docker/production/config/config.yml` 추가.
   (이전에 `*.yml` 규칙이 삭제되어 `jwt_secret_key`/`session_store_key` 평문이 커밋 가능한 상태였음.
   커밋 이력에는 유출된 적 없음.) 템플릿: `.env.example`, `config.yml.example`.
2. **Whisper preload 매 기동 실패 버그 수정** (`subtitle_api.py`):
   무콘솔(pythonw) 실행 시 `sys.stdout=None` → whisper/tqdm 진행바 write 크래시
   (`'NoneType' object has no attribute 'write'`, 로그에 202회 누적, 문서화 안 돼 있었음).
   → stdout/stderr devnull 가드 + `TQDM_DISABLE=1`. **pythonw 재기동으로 preload 성공 검증 완료.**
3. **API 보안 하드닝** (`subtitle_api.py`):
   - `0.0.0.0` → `127.0.0.1` 바인딩 (LAN 노출 제거. 컨테이너의 플러그인 태스크는
     Docker Desktop의 `host.docker.internal` 프록시로 여전히 접근 가능 — 검증 완료)
   - `/generate`·`/scene` 경로 화이트리스트: `D:/Util` 밖 경로는 400 (임의 파일 읽기/쓰기 차단)
   - 모델(`tiny/base/small/medium/large`)·언어 파라미터 검증
   - JSONP `callback` 반사 제거 (XSS 벡터)
   - `/scene`의 요청측 `stash_url` 파라미터 제거 (SSRF 벡터)
4. **CSP 올바른 해결**: config.yml의 `security.csp` 블록은 **Stash가 읽지 않는 무효 키**라서 삭제.
   지원되는 방식인 플러그인 매니페스트(`plugins/whisper-subtitle/whisper-subtitle.yml`)의
   `ui.csp.connect-src`에 `localhost:5000` 추가. **응답 CSP 헤더에 반영 검증 완료.**

### P1 — 안정화

5. CORS 이중 헤더 제거 (CORS() + after_request 중복 → 브라우저가 응답 거부하던 원인).
   origins도 `*` → `localhost:9090`으로 축소.
6. 포트 9090 통일: `docker-compose.yml`(루트·docker/production 둘 다), `.env`,
   `auto_tag_extractor.py`. 컨테이너 재생성 완료 → **이제 http://localhost:9090 으로 접속**.
7. 자동시작 일원화 (위 2절). `monitor_subtitle_api.ps1`은 `Get-WmiObject`(PS7 미지원) →
   `Get-CimInstance`로 교체, **전사 진행 중이면 재시작 보류**(메모리 큐 유실 방지),
   기동 유예 60초로 확대(모델 로드 시간).
8. `requirements.txt` 신규 (버전 고정). `subtitle_api.py`가 `.env`를 실제로 읽도록 수정
   (자체 미니 로더, 하드코딩은 기본값으로 강등).
9. `auto_tag_extractor.py`: 기본 **dry-run**으로 변경 (`--apply`시만 DB 쓰기), GraphQL 에러 가드,
   포트 9090. ⚠️ 휴리스틱 파서가 쓰레기 Performer를 만들 수 있으므로 **pathParser 플러그인 사용 권장** (deprecated 예정).

### 운영 이벤트 (2026-08-09, 같은 날)

- **DB 스키마 마이그레이션 72 → 75 수행.** 컨테이너 재생성 시 `stashapp/stash:latest`의
  더 새로운 이미지가 적용되면서 `NEEDS_MIGRATION` 상태가 됨 (이 상태에서는 DB가 안 열려
  findScenes 등 GraphQL이 nil 패닉). 백업 2벌 생성 후 GraphQL `migrate` 뮤테이션으로 완료:
  - `docker/production/config/stash-go.sqlite.pre-migration-backup-20260809` (수동)
  - `docker/production/config/stash-go.sqlite.schema72.backup` (migrate가 생성)
  - 문제 시 롤백: 컨테이너 중지 → 백업을 `stash-go.sqlite`로 복원 → 구버전 이미지 태그로 고정
  - ⚠️ `latest` 태그 사용 중이므로 재생성 때마다 같은 일이 생길 수 있음. 안정 운영을 원하면
    compose의 이미지를 특정 버전 태그로 고정할 것.
- **자동시작 정본 등록 완료**: 사용자 수준 스케줄드 태스크 `StashSubtitleAPIMonitor`
  (로그온 시 `monitor_subtitle_api.ps1`) 등록, 시작 폴더의 레거시 `Stash Subtitle API.lnk` 제거.
  다른 레거시 등록은 없음을 확인.
- 스테일 씬 발견: 일부 씬(예: 447, 391)의 파일이 디스크에서 삭제된 상태 —
  Settings → Tasks → **Clean** 실행해 DB 정리 권장 (Scan은 자막 생성 완료 시 자동 수행됨).
- **E2E 검증 성공** (씬 570, 18.4분 영상): `/scene/570` 트리거 → 큐 처리 → Whisper 전사
  (약 3분 소요, CPU/base 모델) → `Scene02.en.srt` 생성 → Stash 스캔 자동 트리거 →
  씬에 `en/srt` 캡션 등록 확인. 파이프라인 전 구간 정상.
- **Clean 실행 완료**: dry-run으로 230개 스테일 파일 항목 확인 후 실제 Clean 수행.
  `/data/10` 신규 파일 704개 스캔 반영 포함, 최종 씬 319개.
- **pathParser 업스트림 버그 로컬 패치**: `plugins/community/pathParser/pathParser.js`의
  `getId()`가 `var` 없이 `id`에 할당해 strict mode에서 `ReferenceError` 발생 → `var id` 선언 추가.
  (플러그인 디렉토리는 gitignore라 커밋에 없음 — **플러그인 업데이트 시 패치가 덮어써질 수 있음**.
  증상 재발 시 같은 수정 재적용.) 현재 "No rule matches id" 로그는 규칙 미설정 상태의 정상 메시지 —
  Settings → Plugins → Path Parser에서 파일명 규칙 설정 후 testRules 태스크로 미리보기 검증할 것.

### P2 — 정리

10. 루트 35MB `subtitle_api.log` 삭제, 유령 디렉토리 `config/`(구버전 custom.js) 삭제,
    `HOW_TO_ENABLE_CUSTOM_JS.md` 중복 2벌 → `docs/`로 일원화.
11. 사건 기록 문서 6개 → `docs/archive/` 이동, 요약본 `docs/HISTORY_SUBTITLE_API.md` 작성.

## 4. 플러그인 (2026-08-09에 6종 추가)

설치 위치: `docker/production/config/plugins/community/` (gitignore됨).
Stash UI: Settings → Plugins. 소스: CommunityScripts(stable), Valkyr-JS 등록돼 있음.

| 플러그인 | 용도 | 비고 |
|---|---|---|
| **pathParser** ✨ | 파일명→스튜디오/배우/제목 규칙 매핑 | `auto_tag_extractor.py`의 안전한 대체재. **먼저 규칙 설정 후 미리보기로 소량 테스트할 것** |
| **PythonDepManager** ✨ | 파이썬 플러그인 의존성 자동 설치 | extractSubtitles/timestampTrade가 사용 |
| **extractSubtitles** ✨ | 영상 내장 자막 추출 | 내장 자막 있으면 Whisper 전사 불필요 — 자막 시스템과 보완 |
| **stats** ✨ | 확장 통계 대시보드 | |
| **themeSwitch** ✨ | 테마 전환 | |
| **timestampTrade** ✨ | 마커/메타데이터 공유(timestamp.trade) | |
| whisper-subtitle | 자막 생성 태스크 + **CSP 허용 담당** | `ui.csp` 블록 삭제하면 진행률 폴링이 다시 깨짐 |
| ai_tagger / stashai | AI 태깅 연동 | ai_tagger 서버는 리포 밖 (아래 5절) |
| 기타 | AudioPlayer, ThumbPreviews, audio-transcodes, AdulttimeInteractiveDL, CommunityScriptsUILibrary | 기존 설치분 |

전체 14종 로드·활성화 상태 검증 완료 (2026-08-09).

## 5. 미해결 이슈 / 다음 단계

### AI Tagger (리포 밖 `C:\Users\ohjh\ai_tagger_server\`)
- MVP만 완료 (FastAPI `/health`·`/tag`, ONNX+WD14). 스펙은 `specs/develop/` 참조.
- **미구현**: 비디오 프레임 추출, 비동기 큐(`/status/{task_id}`), 통합 테스트, 로깅 로테이션, GPU 모니터링
- `specs/develop/tasks.md` 체크박스는 실제 진행과 미동기화 — 실상은
  `C:\Users\ohjh\ai_tagger_server\IMPLEMENTATION_STATUS.md`가 정확함
- `specs/develop/plan.md`는 빈 템플릿 (채우거나 삭제)
- 포트 8000은 CSP connect-src에 **없음** — 브라우저에서 직접 호출하려면 플러그인 yml에 추가 필요
- 24시간 안정성 미검증, 모델 파일(`model.onnx`) 다운로드 상태 확인 필요

### 자막 API 남은 개선 (동작에는 지장 없음)
- `/generate`가 큐를 우회하고 동기 블로킹 (UI는 `/scene`만 쓰므로 실사용 영향 없음)
- 진행률이 잡별이 아닌 전역 상태 (동시 사용자 2명이면 서로 진행률 혼선)
- 자막 1건 생성마다 전체 라이브러리 `metadataScan` 호출 (라이브러리 크면 부담)
- Flask 개발 서버 상시 운영 중 (waitress 등으로 교체 고려)
- 인증 없음 (127.0.0.1 바인딩으로 완화됐지만, LAN 개방하려면 토큰 인증 추가 필요)

### 기타
- Stash 자체에 **인증 미설정** (`host: 0.0.0.0`, 계정 없음) — LAN 노출 시 Settings → Security에서 계정 설정 권장
- `.specify/` 스캐폴드와 `specs/develop/` 스펙 문서 정리 여부 결정 필요
- 커밋 후 origin(공개 fork)에 push하기 전 **반드시 diff에서 시크릿 재확인**

## 6. 트러블슈팅 요약

| 증상 | 확인 | 해결 |
|---|---|---|
| 자막 버튼 눌러도 "서버가 응답하지 않습니다" | `curl http://localhost:5000/health` | 모니터/API 재시작 (`start_monitor.bat`) |
| 진행률 안 보임 (콘솔에 CSP 오류) | 응답 헤더 CSP에 `localhost:5000` 있는지 | `whisper-subtitle.yml`의 `ui.csp` 확인 → 플러그인 Reload |
| preload 실패 `NoneType ... write` | `logs/subtitle_api.log` | stdout 가드가 있는 최신 `subtitle_api.py`인지 확인 |
| Stash 접속 안 됨 | `docker ps` — 포트가 9090인지 | compose 재기동, 브라우저 주소 `localhost:9090` |
| 플러그인 태스크가 API 연결 실패 | 컨테이너에서 `wget http://host.docker.internal:5000/health` | Docker Desktop 필수 (Linux docker는 불가 — 바인딩을 0.0.0.0으로 되돌리고 방화벽 규칙 필요) |
| API 이중 기동 (포트 5000 충돌) | 레거시 자동시작 잔존 여부 | 위 2절 레거시 제거 명령 |

## 7. 커밋 규칙

- 브랜치: `local-customizations` (upstream 추적을 위해 develop는 깨끗하게 유지 권장)
- **커밋 금지**: `.env`, `docker/production/config/config.yml`, `*.sqlite`, `logs/`, `.specify/`
- push 전 `git diff origin/develop --stat`으로 시크릿·대용량 파일 확인
