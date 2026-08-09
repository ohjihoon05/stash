# 자막 시스템 사건 기록 요약 (2025-10 ~ 2026-08)

원본 문서 6개는 [archive/](archive/)에 보관. 같은 사건을 중복 기술하고 있어 여기 결론만 요약한다.

## 타임라인

| 시점 | 사건 | 원본 문서 |
|---|---|---|
| 2025-10-10 | Whisper 자막 시스템 최초 도입 (커밋 `717d9f99`) | — |
| 2025-10-20 | Video.js 컨트롤바 통합 + 자동시작 (커밋 `f919b8ae`). 같은 날 한국어 번역 버튼은 미구현 `/translate` 참조로 다시 제거 | archive/TROUBLESHOOTING_REPORT.md |
| 2025-10-20 | 루트 `.env`·`docker-compose.yml` 신설, custom.js 버전 정리, `.gitignore`에서 `*.yml` 제거(→ 이게 나중에 시크릿 유출 위험이 됨) | archive/TROUBLESHOOTING_REPORT.md |
| 2025-10-20 | CSP `script-src-elem` 위반 → **JSONP 방식 폐기, fetch()로 전환** | archive/CSP_FIX_RESOLUTION.md |
| 2025-10-20 | fetch 전환 후에도 NetworkError → "서버가 안 떠 있는 게 원인"으로 진단, retry/헬스체크/모니터 5단계 구현 | archive/SUBTITLE_API_ERROR_DIAGNOSIS.md, SUBTITLE_API_FIX_PLAN.md, IMPLEMENTATION_COMPLETE.md |
| 2026-08-09 | 전면 재점검 (아래 "최종 결론") | docs/HANDOFF.md |

## 최종 결론 (2026-08-09 정비에서 확정)

당시 "해결됨"으로 선언됐지만 실제로는 **세 가지 진짜 원인이 남아 있었다**:

1. **CSP는 해결된 게 아니었다.** config.yml의 `security.csp`는 Stash가 읽지 않는 무효 키.
   fetch() 폴링은 계속 차단되고 있었고, 생성 트리거(`new Image()`)만 `img-src` 와일드카드로 통과해서
   "생성은 되는데 진행률만 안 보이는" 혼란이 생겼다.
   → 올바른 해결: 플러그인 매니페스트의 `ui.csp.connect-src` (whisper-subtitle.yml).
2. **CORS 헤더가 이중으로 붙고 있었다.** `CORS()` 확장 + `after_request`의 `headers.add`가 중복되어
   브라우저가 "multiple values" 로 응답을 거부 → NetworkError의 또 다른 원인.
3. **Whisper preload가 매 기동마다 실패하고 있었다** (`'NoneType' object has no attribute 'write'`).
   자동시작이 무콘솔(pythonw)로 실행 → `sys.stdout=None` → whisper/tqdm 진행바 크래시.
   `/health`는 정상 응답하므로 모니터에는 "정상"으로 보여 10개월간 은폐됐다 (로그 202회).

세 가지 모두 2026-08-09 정비에서 수정·검증 완료. 상세는 [HANDOFF.md](HANDOFF.md) 3절.

## 교훈

- "완료" 선언 전에 **런타임 로그를 실제로 읽을 것** (헬스체크 통과 ≠ 정상)
- 설정 키는 소스 코드에서 실제로 읽히는지 확인할 것 (`security.csp`는 사문 키였다)
- 같은 헤더를 두 곳에서 설정하지 말 것
- 자동시작 메커니즘은 반드시 1개만 (3중 등록 → 포트 충돌)
