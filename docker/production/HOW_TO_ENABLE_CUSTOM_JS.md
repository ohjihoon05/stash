# Stash에서 Custom JavaScript 활성화하기

## 방법 1: Stash UI를 통한 설정 (권장)

1. **Stash 웹 접속**: http://localhost:9999

2. **Settings 메뉴로 이동**:
   - 오른쪽 상단의 ⚙️ (톱니바퀴) 아이콘 클릭
   - 또는 직접 URL: http://localhost:9999/settings

3. **Interface 탭 선택**:
   - 왼쪽 메뉴에서 "Interface" 클릭

4. **Custom Javascript 설정**:
   - "Custom Javascript" 입력란을 찾으세요
   - 다음 경로를 입력: `/root/.stash/custom.js`

5. **저장**:
   - 페이지 하단의 "Save" 버튼 클릭

6. **페이지 새로고침**:
   - 브라우저에서 Ctrl+Shift+R (강력 새로고침)

## 방법 2: config.yml 직접 편집 (이미 완료됨)

config.yml에 이미 다음과 같이 설정되어 있습니다:
```yaml
ui:
  advancedMode: true
  customJavascript: /root/.stash/custom.js
```

하지만 Stash가 이 설정을 인식하지 못할 수 있으므로 **방법 1을 사용하세요**.

## 확인 방법

1. Scene 페이지로 이동 (예: http://localhost:9999/scenes/20)

2. 브라우저 개발자 도구 열기 (F12)

3. Console 탭에서 다음 메시지 확인:
   ```
   [Subtitle Gen] Script loaded
   [Subtitle Gen] Initializing...
   [Subtitle Gen] Button added successfully
   ```

4. 페이지 상단에 **"🔊 Generate Subtitles"** 파란색 버튼이 보여야 함

## 문제 해결

### Custom.js가 로드되지 않는 경우:

1. **경로 확인**:
   ```bash
   docker exec stash ls -la /root/.stash/custom.js
   ```
   파일이 존재하는지 확인

2. **파일 내용 확인**:
   ```bash
   docker exec stash head -20 /root/.stash/custom.js
   ```
   JavaScript 코드가 올바른지 확인

3. **Stash 재시작**:
   ```bash
   docker compose restart stash
   ```

4. **브라우저 캐시 삭제**:
   - Ctrl+Shift+Delete
   - "Cached images and files" 선택
   - 삭제 후 브라우저 완전히 종료 후 재시작

### 여전히 안 되는 경우:

Stash 버전에 따라 Custom JavaScript 기능이 다를 수 있습니다.
Stash 버전 확인:
```bash
docker exec stash stash --version
```

최신 버전으로 업데이트:
```bash
docker compose pull
docker compose up -d
```
