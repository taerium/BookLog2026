# BookLog

읽은 책의 제목, 저자(선택), 짧은 감상을 기록하면 AI가 감상을 2~3문장으로 요약하고 비슷한 책 3권을 추천하는 웹 앱이다. 로그인 없이 혼자 쓰는 것을 가정한 수업 과제이며, 명세는 [PRD.md](PRD.md)에 있다.

- 기록 추가, 최신순 목록, 삭제
- AI 요약·추천. 호출이 실패해도 기록은 저장되고 [다시 시도]할 수 있다
- Flask + SQLite + HTML/CSS/바닐라 JS

## 설치

Python 3가 필요하다. 아래 명령은 PowerShell에서 프로젝트 폴더를 연 상태를 기준으로 한다.

```powershell
git clone https://github.com/taerium/BookLog2026.git
cd BookLog2026
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## .env 설정

예시 파일을 복사한 뒤 값을 채운다.

```powershell
Copy-Item .env.example .env
notepad .env
```

| 변수 | 설명 |
|---|---|
| `OPENROUTER_API_KEY` | OpenRouter에서 발급받은 API 키 |
| `OPENROUTER_MODEL` | 사용할 모델 ID. 비우면 아래 기본 모델 |
| `MOCK_AI` | `1`이면 가짜 응답, `0`이면 실제 호출 |

`.env`는 `.gitignore`에 있어 저장소에 올라가지 않는다. 키는 서버 코드에서만 읽는다.

## 실행

```powershell
.venv\Scripts\python.exe app.py
```

브라우저에서 http://127.0.0.1:5001 을 연다. 끌 때는 `Ctrl+C`를 누른다.

포트는 `PORT` 환경변수로 바꾼다(기본값 5001).

```powershell
$env:PORT = "5002"; .venv\Scripts\python.exe app.py
```

기록은 프로젝트 폴더의 `booklog.db`에 저장된다.

## MOCK_AI

`MOCK_AI=1`이면 외부 호출 없이 `[MOCK]`으로 시작하는 고정된 요약과 추천 3권을 돌려준다. API 키가 없어도 되고 무료 모델의 호출 한도를 쓰지 않으므로 개발과 테스트에 쓴다.

```powershell
$env:MOCK_AI = "1"; .venv\Scripts\python.exe app.py
```

PowerShell에서 지정한 값은 `.env`보다 우선하며 같은 창에서 계속 유지된다. 해제하려면 다음을 실행한다.

```powershell
Remove-Item Env:MOCK_AI
```

## 사용한 모델

`nvidia/nemotron-3-ultra-550b-a55b:free` (OpenRouter 무료 모델)

무료 모델 목록과 사용 한도는 자주 바뀐다. 호출이 계속 실패하면 `.env`의 `OPENROUTER_MODEL`을 다른 `:free` 모델로 바꾼다.

## 테스트 결과

2026-12-05, Playwright MCP로 `MOCK_AI=1` 서버(`http://127.0.0.1:5001`)에서 확인했다. 실제 AI 호출은 하지 않았다.

| 시나리오 | 확인 내용 | 통과 여부 |
|---|---|---|
| T1 기록 추가 | 저장하면 "테스트 책" 카드가 나타나고 입력창이 비워진다 | 통과 |
| T2 AI 요약·추천 표시 | `[MOCK]` 요약과 추천 3권(제목·저자·이유)이 보인다 | 통과 |
| T3 기록 삭제 | 확인 대화상자를 수락하면 카드가 사라지고, 새로고침해도 돌아오지 않는다 | 통과 |
| T4 입력 검증 | 제목을 비우고 저장하면 오류 메시지가 나오고 목록은 변하지 않는다 | 통과 |
| T5 키 노출 점검 | 페이지, `app.js`, `style.css`, `/api/books` 응답에 `OPENROUTER`, `sk-or`, `api_key`가 없다 | 통과 |

스크린샷은 로컬 `.playwright-mcp/` 폴더에 두며 저장소에는 올리지 않는다.
