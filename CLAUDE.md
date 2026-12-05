# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 프로젝트

BookLog: 책 감상을 기록하면 AI가 요약과 추천 3권을 붙여 주는 단일 사용자 웹 앱(수업 과제). `PRD.md`가 명세이며 API, 데이터 모델, AI 호출 규격, 테스트 시나리오는 모두 거기에 있다. 이 폴더가 PRD의 `booklog/`이다.

## 작업 규칙 (PRD 7·9절)

- 요청받은 단계 하나만 구현하고, 그 단계의 "완료 확인"을 직접 실행해 통과한 뒤 커밋한다. 커밋 메시지는 PRD에 단계별로 정해져 있다.
- PRD에 없는 기능(로그인, 수정, 검색, 별점, 배포)은 추가하지 않는다.
- 막히면 설계를 임의로 바꾸지 말고 문제를 먼저 설명한다.
- 현재 상태: 1단계(초기 설정)까지 완료. 아직 테스트 코드와 린터는 없다. 테스트는 5단계에서 Playwright MCP로 한다(PRD 8절).

## 명령

PowerShell 기준.

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe app.py                              # http://127.0.0.1:5000
.venv\Scripts\python.exe -m flask --app app run --port 5001  # 5000번이 사용 중일 때
$env:MOCK_AI = "1"; .venv\Scripts\python.exe app.py          # 가짜 AI 응답 (3단계부터)
```

- 5000번 포트는 이 PC의 다른 앱이 쓰고 있을 수 있다. 그 프로세스를 끄지 말고 다른 포트를 쓰며, 응답이 BookLog의 것인지 확인한다.
- Claude Code의 셸에는 `PIP_PREFIX`, `PYTHONHOME`이 설정돼 있을 수 있다. 그대로 두면 패키지가 `.venv` 밖에 설치되므로, venv 생성·설치·실행 전에 해제한다(Bash: `unset PIP_PREFIX PYTHONHOME`).

## 구조

`app.py`(Flask 서버)가 `static/`의 한 페이지(HTML/CSS/바닐라 JS)를 제공한다. 이후 단계에서 브라우저는 `/api/...`만 호출하고, SQLite(`booklog.db`)와 OpenRouter 호출은 서버가 맡는다.

## 반드시 지킬 것 (PRD 6절)

- `OPENROUTER_API_KEY`는 `.env`에만 두고 서버 코드에서만 읽는다. 브라우저 코드, API 응답, 로그, 커밋에 넣지 않는다. `.env`는 사용자가 직접 관리한다.
- 사용자 입력은 서버에서 검증하고, 화면에는 `textContent`로만 출력한다(`innerHTML` 금지). SQL은 `?` 바인딩만 쓴다.
- AI 호출이 실패해도 기록은 저장한다(`ai_status = "failed"`).
- 저장소가 공개이므로 예시와 테스트에는 가상의 감상만 쓴다. 커밋 전에 `git status`로 `.env`, `*.db`, `.playwright-mcp/`가 없는지 확인한다.

## 직접 추가한 규칙 (이태림)

1. **AI 호출 아끼기:** 개발과 테스트는 항상 `MOCK_AI=1`로 실행한다. 실제 OpenRouter 호출은 내가 "실제 호출해줘"라고 요청했을 때만, 한 번에 최대 2회까지 한다. 무료 모델은 하루 요청 수가 정해져 있기 때문이다.
2. **브라우저 코드 키 검사:** `static/` 안의 파일(html, js, css)에는 `openrouter`, `api_key`, `sk-or` 같은 문자열을 쓰지 않는다. 커밋하기 전에 `grep -riE "openrouter|api_key|sk-or" static/` 결과가 비어 있는지 확인한다.
3. **포트:** 이 PC에서는 5000번 포트를 다른 앱이 쓰므로 BookLog는 `PORT` 환경변수(기본값 5001)로 실행한다.
4. **언어:** 커밋 메시지와 나에게 하는 설명은 한국어로 쓴다.
