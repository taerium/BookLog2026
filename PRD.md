# PRD: BookLog (독서 기록 앱)

> 이 문서는 Claude Code가 그대로 따라 구현하기 위한 명세다. 아래 "구현 단계"를 순서대로 진행하고, 각 단계의 완료 확인 기준을 통과하면 커밋한다.

## 1. 5W1H

| 항목 | 내용 |
|---|---|
| 누가 (Who) | 읽은 책을 간단히 남기고 싶은 개인 사용자. 로그인 없음, 단일 사용자 가정 |
| 무엇을 (What) | 책 제목·저자(선택)·짧은 감상을 기록하면 AI가 감상을 2~3문장으로 요약하고 비슷한 책 3권을 추천하는 웹 앱 |
| 언제 (When) | 책을 다 읽은 직후, 또는 예전에 읽은 책을 떠올렸을 때 |
| 어디서 (Where) | 로컬 PC 브라우저(`http://127.0.0.1:5000`). 코드는 공개 GitHub 저장소에 보관 |
| 왜 (Why) | 감상이 쌓이면 독서 이력이 되고, 요약·추천으로 다음 책을 쉽게 고를 수 있다. 수업 과제로 바이브 코딩의 전체 흐름(기획 → 구현 → 테스트 → Git)을 연습한다 |
| 어떻게 (How) | Flask 서버 + HTML/CSS/바닐라 JS 한 페이지 + SQLite. AI는 서버가 OpenRouter 무료 모델을 호출한다. `MOCK_AI=1`이면 가짜 응답을 사용한다 |

## 2. 핵심 기능과 우선순위

| 우선순위 | 기능 | 설명 |
|---|---|---|
| P0 | 기록 추가 | 제목(필수), 저자(선택), 감상(필수) 입력 후 저장 |
| P0 | AI 요약·추천 | 저장 시 서버가 AI를 호출해 요약 2~3문장 + 추천 3권(제목, 저자, 이유 한 줄) 생성·저장 |
| P0 | 기록 목록 | 최신순으로 카드 목록 표시 (감상, 요약, 추천 포함) |
| P0 | 기록 삭제 | 카드의 삭제 버튼 → 확인 후 삭제 |
| P0 | MOCK_AI 모드 | `MOCK_AI=1`이면 외부 호출 없이 고정된 가짜 응답 반환 |
| P1 | AI 실패 처리 | AI 호출이 실패해도 기록은 저장하고, 카드에 "AI 분석 실패"와 [다시 시도] 버튼 표시 |
| P1 | 입력 검증 | 길이 제한, 빈 값 거부, 오류 메시지 표시 |
| P2 | 저장 중 로딩 표시 | AI 응답 대기 동안 버튼 비활성화 + "분석 중…" |

범위 밖: 로그인, 수정, 검색, 별점, 배포.

## 3. 화면 구성 (한 페이지, `/`)

1. **헤더**: 앱 이름 "BookLog"
2. **입력 폼**
   - 제목 `<input id="title">` (필수, 최대 100자)
   - 저자 `<input id="author">` (선택, 최대 50자)
   - 감상 `<textarea id="note">` (필수, 최대 1000자)
   - 저장 버튼 `<button id="save-btn">`
   - 오류/상태 메시지 영역 `<p id="message">`
3. **기록 목록** `<ul id="book-list">` (최신순). 카드 하나의 구성:
   - 제목 / 저자 / 작성일
   - 내 감상
   - **AI 요약** 박스 (2~3문장)
   - **비슷한 책 3권** (제목 — 저자: 이유)
   - [삭제] 버튼 (`data-testid="delete-btn"`)
4. 기록이 없으면 "아직 기록이 없어요. 첫 책을 남겨보세요." 표시

테스트가 쉽도록 주요 요소에 `id` 또는 `data-testid`를 붙인다. 사용자 입력은 반드시 `textContent`로 렌더링한다(`innerHTML` 금지).

## 4. API 설계

모든 응답은 JSON. 오류는 `{"error": "메시지"}`와 알맞은 상태 코드(400, 404, 500).

### `GET /` → `static/index.html` 반환 (또는 `templates/index.html`)

### `GET /api/books` → 200
```json
{
  "books": [
    {
      "id": 1,
      "title": "어린 왕자",
      "author": "생텍쥐페리",
      "note": "어른이 되면서 잊은 것들을 떠올리게 했다.",
      "summary": "어른이 되며 잃어버린 순수함을 다시 생각하게 하는 책이다. ...",
      "recommendations": [
        {"title": "연금술사", "author": "파울로 코엘료", "reason": "자기만의 보물을 찾아가는 여정을 다룬다."}
      ],
      "ai_status": "ok",
      "created_at": "2026-12-05T10:30:00"
    }
  ]
}
```

### `POST /api/books` → 201 (생성 + AI 호출)
요청:
```json
{"title": "어린 왕자", "author": "생텍쥐페리", "note": "어른이 되면서 잊은 것들을 떠올리게 했다."}
```
응답: 위 `books`의 원소 하나와 같은 객체.
- `title`, `note`가 비었거나 길이 제한 초과 → 400
- AI 실패 시에도 201로 저장하고 `"ai_status": "failed"`, `summary: null`, `recommendations: []`

### `POST /api/books/<id>/analyze` → 200 (P1, AI 재시도)
응답: 갱신된 책 객체. 없는 id → 404.

### `DELETE /api/books/<id>` → 200 `{"deleted": 1}`, 없는 id → 404

### AI 호출 규격 (서버 내부 함수 `analyze_note(title, author, note)`)
- `MOCK_AI=1`이면 외부 호출 없이 고정 응답 반환:
  ```json
  {"summary": "[MOCK] 감상을 요약한 두세 문장입니다. 테스트용 가짜 응답입니다.",
   "recommendations": [
     {"title": "[MOCK] 책 A", "author": "저자 A", "reason": "테스트용 추천 이유 A"},
     {"title": "[MOCK] 책 B", "author": "저자 B", "reason": "테스트용 추천 이유 B"},
     {"title": "[MOCK] 책 C", "author": "저자 C", "reason": "테스트용 추천 이유 C"}]}
  ```
- 실제 모드: `POST https://openrouter.ai/api/v1/chat/completions`, 헤더 `Authorization: Bearer <OPENROUTER_API_KEY>`, 모델은 환경변수 `OPENROUTER_MODEL`(기본값은 OpenRouter 모델 목록에서 `:free`가 붙은 모델 중 하나를 골라 `.env.example`에 적는다. 무료 모델 목록은 자주 바뀐다), `timeout=30`.
- 프롬프트: "JSON만 출력. 형식: `{"summary": "2~3문장", "recommendations": [{"title","author","reason"} x3]}`. 한국어로 답할 것."
- 응답은 `json.loads`로 파싱하고(코드블록 ```json 제거 처리), `summary`가 문자열이고 `recommendations`가 길이 3인 리스트인지 검증한다. 실패하면 예외 → `ai_status = "failed"`.

## 5. 데이터 모델 (SQLite, `booklog.db`)

```sql
CREATE TABLE IF NOT EXISTS books (
  id              INTEGER PRIMARY KEY AUTOINCREMENT,
  title           TEXT NOT NULL,
  author          TEXT,
  note            TEXT NOT NULL,
  summary         TEXT,
  recommendations TEXT,                       -- JSON 문자열 (배열)
  ai_status       TEXT NOT NULL DEFAULT 'ok', -- 'ok' | 'failed'
  created_at      TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
```
- 서버 시작 시 테이블이 없으면 생성한다.
- `recommendations`는 저장할 때 `json.dumps`, 반환할 때 `json.loads`.
- 모든 쿼리는 `?` 파라미터 바인딩을 사용한다(문자열 이어붙이기 금지).

## 6. 보안 요구사항

1. `OPENROUTER_API_KEY`는 `.env`에만 둔다. 서버 파이썬 코드(`os.environ`, `python-dotenv`)에서만 읽는다.
2. `index.html`, `app.js`, `style.css` 등 브라우저 코드와 API 응답에는 키를 절대 넣지 않는다. 브라우저는 `/api/...`만 호출한다.
3. `.gitignore`에 최소 다음을 포함한다: `.env`, `.playwright-mcp/`, `*.db`, `__pycache__/`, `.venv/`
4. `.env.example`을 만들어 변수 이름만 적는다(실제 키 금지):
   ```
   OPENROUTER_API_KEY=
   OPENROUTER_MODEL=
   MOCK_AI=0
   ```
5. 사용자 입력은 서버에서 길이·공백을 검증하고, 화면에는 `textContent`로만 출력한다(XSS 방지). SQL은 파라미터 바인딩.
6. 오류 응답과 로그에 API 키나 요청 헤더를 출력하지 않는다.
7. 개인정보는 다루지 않는다. 테스트·README 예시는 가상의 감상만 사용한다.
8. 커밋 전 `git status`로 `.env`, `*.db`, `.playwright-mcp`가 목록에 없는지 확인한다.

## 7. 구현 단계별 계획

권장 파일 구조:
```
booklog/
├─ app.py
├─ requirements.txt      # flask, python-dotenv, requests
├─ .env.example
├─ .gitignore
├─ README.md
├─ PRD.md
└─ static/ (index.html, app.js, style.css)
```

### 1단계: 프로젝트 준비 + Git
- 가상환경, `requirements.txt`, `.gitignore`, `.env.example`, `PRD.md`, 최소 Flask 앱(`/`에서 "BookLog" 표시) 생성
- `git init` → 커밋 `chore: 프로젝트 초기 설정` → 공개 GitHub 저장소 생성 후 push
- **완료 확인**: `flask run` 또는 `python app.py` 실행 시 브라우저에 페이지가 열린다. GitHub 저장소에 `.env`, `*.db`가 없다.

### 2단계: DB + 기록 API (AI 없이)
- SQLite 초기화, `GET/POST/DELETE /api/books` 구현(이 단계에서는 `summary`는 비워 둔다), 입력 검증
- 커밋 `feat: 기록 추가/목록/삭제 API`
- **완료 확인**: `curl`로 추가 → 목록 조회 → 삭제가 동작한다. 제목이 빈 요청은 400을 반환한다. 없는 id 삭제는 404.

### 3단계: AI 연동 + MOCK_AI
- `analyze_note()` 구현(MOCK 분기, OpenRouter 호출, JSON 파싱·검증), `POST`에서 호출, 실패 시 `ai_status=failed`, `/analyze` 재시도 엔드포인트
- 커밋 `feat: AI 요약·추천 및 MOCK_AI 모드`
- **완료 확인**: `MOCK_AI=1`일 때 `POST` 응답에 가짜 요약과 추천 3개가 들어 있다. (선택) 실제 키로 1~2회만 수동 호출해 형식이 맞는지 확인한다. 브라우저 코드에서 `grep -ri "openrouter\|api_key" static/` 결과가 없다.

### 4단계: 프론트엔드 한 페이지
- 입력 폼, 목록 렌더링(`fetch`), 삭제 확인(`confirm`), 로딩·오류 메시지, 간단한 CSS(모바일에서도 읽히는 폭)
- 커밋 `feat: 프론트엔드 화면`
- **완료 확인**: 브라우저에서 기록 추가 → 카드에 요약·추천 3권 표시 → 삭제가 동작한다. 새로고침해도 기록이 남아 있다.

### 5단계: Playwright 테스트 + 마무리
- 아래 8번의 테스트를 실행하고 결과를 `README.md`에 기록, 사용법·실행법·MOCK_AI 설명 작성
- 커밋 `test: Playwright MCP로 핵심 기능 확인`, `docs: README 작성` → push
- **완료 확인**: 테스트 시나리오가 모두 통과한다. 최종 `git status`가 깨끗하고 GitHub에 최신 커밋이 보인다.

## 8. 테스트 계획

환경: 테스트용 DB를 따로 쓰기 위해 `MOCK_AI=1`로 서버를 띄운다(예: `MOCK_AI=1 python app.py`). 실제 AI 호출은 하지 않는다. Playwright MCP로 `http://127.0.0.1:5000`에 접속해 진행한다.

| # | 시나리오 | 절차 | 기대 결과 |
|---|---|---|---|
| T1 | 기록 추가 | 제목 "테스트 책", 저자 "테스트 저자", 감상 "재미있게 읽었다"를 입력하고 저장 클릭 | 목록 맨 위에 "테스트 책" 카드가 나타나고 입력창이 비워진다 |
| T2 | AI 요약·추천 표시 | T1 직후 카드를 확인 | `[MOCK]`으로 시작하는 요약과 추천 책 3권(제목·저자·이유)이 보인다 |
| T3 | 기록 삭제 | 삭제 버튼 클릭 → 확인 대화상자 수락 | 해당 카드가 사라지고, 새로고침해도 돌아오지 않는다 |
| T4 | 입력 검증 | 제목을 비우고 저장 클릭 | 오류 메시지가 표시되고 목록은 변하지 않는다 |
| T5 | 키 노출 점검 | 페이지 소스·`app.js`에서 `OPENROUTER`, `sk-or` 검색 | 발견되지 않는다 |

- T1~T3은 필수, T4~T5는 권장. 각 시나리오마다 스크린샷을 `.playwright-mcp/`에 남기되 커밋하지 않는다.
- 결과는 README의 "테스트 결과" 항목에 표(시나리오, 통과 여부)로 정리한다.

## 9. Claude Code 작업 규칙

- 한 번에 한 단계만 구현하고, 완료 확인 기준을 직접 실행해 통과한 뒤 커밋한다.
- 요구하지 않은 기능(로그인, 수정, 검색 등)은 추가하지 않는다.
- 막히면 임의로 설계를 바꾸지 말고 무엇이 문제인지 먼저 설명한다.
