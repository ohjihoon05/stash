# Stash Custom JavaScript 활성화 가이드

Stash에서 자막 생성 버튼을 사용하기 위한 Custom JS 설정 방법입니다.

## 1. Custom JS 파일 복사

이미 `config/custom.js` 파일이 준비되어 있습니다.

## 2. Stash 설정에서 활성화

1. Stash 웹 UI 접속: http://localhost:9999
2. 우측 상단 톱니바퀴 아이콘 클릭 → **Settings** 메뉴
3. 좌측 메뉴에서 **Interface** 클릭
4. **Custom CSS/JavaScript** 섹션 찾기
5. **Custom Javascript** 입력란에 다음 내용 붙여넣기:

```javascript
// config/custom.js 파일 내용을 여기에 복사하거나
// 또는 아래와 같이 외부 파일로 로드

(function() {
    const script = document.createElement('script');
    script.src = '/config/custom.js?v=' + Date.now();
    document.head.appendChild(script);
})();
```

**권장 방법**: `config/custom.js` 파일의 전체 내용을 직접 복사하여 붙여넣기

6. 하단의 **Save** 버튼 클릭
7. 페이지 새로고침 (F5)

## 3. 동작 확인

1. Stash에서 아무 Scene(영상) 페이지 접속
2. 비디오 플레이어 하단 컨트롤바에 **🔊** 버튼이 추가되었는지 확인
3. 버튼 클릭 시 자막 생성 요청이 정상적으로 작동하는지 테스트

## 4. 문제 해결

### 버튼이 보이지 않는 경우

1. **브라우저 콘솔 확인**:
   - F12 키를 눌러 개발자 도구 열기
   - Console 탭에서 `[Subtitle Gen]` 메시지 확인
   - 에러 메시지가 있다면 확인

2. **Custom JS 저장 확인**:
   - Settings → Interface → Custom Javascript 내용이 올바르게 저장되었는지 확인
   - 페이지를 새로고침하여 스크립트가 다시 로드되도록 함

3. **VideoJS 플레이어 확인**:
   - Scene 페이지에서 비디오가 정상적으로 로드되는지 확인
   - VideoJS 플레이어가 활성화되어 있어야 버튼이 추가됨

### API 연결 오류

1. **Subtitle API 서버 실행 확인**:
   ```bash
   python subtitle_api.py
   ```
   또는 자동 실행 스크립트 사용:
   ```bash
   auto_start_subtitle_api.bat
   ```

2. **API 서버 접근 테스트**:
   - 브라우저에서 http://localhost:5000/health 접속
   - `{"status": "ok"}` 응답이 오는지 확인

3. **CORS 설정 확인**:
   - `subtitle_api.py`의 CORS 설정이 활성화되어 있는지 확인
   - 필요시 브라우저 콘솔에서 CORS 에러 메시지 확인

## 5. 파일 구조

```
stash/
├── config/
│   └── custom.js              # Custom JavaScript 파일
├── .env                       # 환경 변수 설정
├── docker-compose.yml         # Docker 설정
├── subtitle_api.py            # 자막 생성 API 서버
├── generate_subtitles.py      # CLI 자막 생성 도구
└── HOW_TO_ENABLE_CUSTOM_JS.md # 이 문서
```

## 6. 참고사항

- Custom JS는 Stash 설정에 저장되므로 한 번만 설정하면 됩니다
- Docker 컨테이너를 재시작해도 설정이 유지됩니다
- `config/custom.js` 파일을 수정한 경우, Stash Settings에서도 업데이트해야 합니다
- API 서버(`subtitle_api.py`)는 Windows 호스트에서 실행되어야 합니다 (Docker 컨테이너 내부 X)

## 7. 자동 시작 설정

Windows 부팅 시 자동으로 Subtitle API 서버를 실행하려면:

```bash
# 자동 시작 작업 스케줄러에 등록
create_startup_task.bat

# 또는 VBScript로 백그라운드 실행 등록
add_to_startup.vbs
```
