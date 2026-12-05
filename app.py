import json
import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path

import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

load_dotenv()

DB_PATH = Path(__file__).with_name("booklog.db")
MAX_LENGTHS = {"title": 100, "author": 50, "note": 1000}
LABELS = {"title": "제목", "author": "저자", "note": "감상"}
MAX_ID = 2**63 - 1  # SQLite INTEGER 최댓값

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"
SYSTEM_PROMPT = (
    "너는 독서 감상을 요약하고 비슷한 책을 추천하는 도우미다. "
    "JSON만 출력. 형식: "
    '{"summary": "2~3문장", '
    '"recommendations": [{"title": "", "author": "", "reason": "한 줄"}]} '
    "summary는 감상을 2~3문장으로 요약하고, recommendations는 정확히 3개를 담는다. "
    "한국어로 답할 것."
)
MOCK_RESULT = {
    "summary": "[MOCK] 감상을 요약한 두세 문장입니다. 테스트용 가짜 응답입니다.",
    "recommendations": [
        {"title": f"[MOCK] 책 {x}", "author": f"저자 {x}", "reason": f"테스트용 추천 이유 {x}"}
        for x in "ABC"
    ],
}

app = Flask(__name__)
app.json.ensure_ascii = False
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024

HTTP_ERROR_MESSAGES = {
    404: "요청한 주소를 찾을 수 없습니다.",
    405: "허용되지 않는 요청 방식입니다.",
    413: "요청 본문이 너무 큽니다. (최대 64KB)",
}


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with closing(get_db()) as conn, conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS books (
              id              INTEGER PRIMARY KEY AUTOINCREMENT,
              title           TEXT NOT NULL,
              author          TEXT,
              note            TEXT NOT NULL,
              summary         TEXT,
              recommendations TEXT,
              ai_status       TEXT NOT NULL DEFAULT 'ok',
              created_at      TEXT NOT NULL DEFAULT (datetime('now','localtime'))
            )
            """
        )


def parse_ai_response(content):
    """모델이 돌려준 문자열을 파싱·검증한다. 형식이 다르면 ValueError."""
    text = content.strip()
    fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, re.DOTALL | re.IGNORECASE)
    if fenced:
        text = fenced.group(1)
    data = json.loads(text)

    def is_text(value):
        return isinstance(value, str) and bool(value.strip())

    if not isinstance(data, dict) or not is_text(data.get("summary")):
        raise ValueError("summary가 올바르지 않습니다.")
    items = data.get("recommendations")
    if not isinstance(items, list) or len(items) != 3:
        raise ValueError("recommendations는 3개여야 합니다.")
    keys = ("title", "author", "reason")
    if not all(isinstance(i, dict) and all(is_text(i.get(k)) for k in keys) for i in items):
        raise ValueError("추천 항목의 형식이 올바르지 않습니다.")
    return {
        "summary": data["summary"].strip(),
        "recommendations": [{k: i[k].strip() for k in keys} for i in items],
    }


def analyze_note(title, author, note):
    """감상 요약과 추천 3권을 돌려준다. 실패하면 예외를 던진다."""
    if os.environ.get("MOCK_AI") == "1":
        return MOCK_RESULT

    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("API 키가 설정되지 않았습니다.")

    response = requests.post(
        OPENROUTER_URL,
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": os.environ.get("OPENROUTER_MODEL") or DEFAULT_MODEL,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": f"제목: {title}\n저자: {author or '미상'}\n감상: {note}",
                },
            ],
        },
        timeout=30,
    )
    response.raise_for_status()
    return parse_ai_response(response.json()["choices"][0]["message"]["content"])


def find_book(book_id):
    if book_id > MAX_ID:
        return None
    with closing(get_db()) as conn:
        return conn.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()


def run_analysis(row):
    """AI 분석 결과를 저장하고 갱신된 행을 돌려준다(그사이 삭제됐으면 None)."""
    try:
        result = analyze_note(row["title"], row["author"], row["note"])
    except Exception as exc:
        # 예외 메시지에는 요청 헤더가 섞일 수 있어 종류와 상태 코드만 남긴다.
        status = getattr(getattr(exc, "response", None), "status_code", None)
        app.logger.warning("AI 분석 실패: %s (HTTP %s)", type(exc).__name__, status)
        # 이미 성공한 요약이 있으면 그대로 둔다.
        query = "UPDATE books SET ai_status = 'failed' WHERE id = ? AND summary IS NULL"
        params = (row["id"],)
    else:
        query = (
            "UPDATE books SET summary = ?, recommendations = ?, ai_status = 'ok' "
            "WHERE id = ?"
        )
        params = (
            result["summary"],
            json.dumps(result["recommendations"], ensure_ascii=False),
            row["id"],
        )
    with closing(get_db()) as conn, conn:
        conn.execute(query, params)
    return find_book(row["id"])


def to_book(row):
    book = dict(row)
    book["recommendations"] = json.loads(book["recommendations"] or "[]")
    book["created_at"] = book["created_at"].replace(" ", "T")
    return book


def error(message, status):
    return jsonify(error=message), status


def is_allowed_origin():
    """Origin 헤더가 없거나 이 서버 자신의 주소면 True."""
    origin = request.headers.get("Origin")
    if origin is None:
        return True
    port = request.environ["SERVER_PORT"]
    return origin in (f"http://127.0.0.1:{port}", f"http://localhost:{port}")


def validate_book(data):
    """(정리한 값, None) 또는 (None, 오류 메시지)를 돌려준다."""
    if not isinstance(data, dict):
        return None, "JSON 객체 형식으로 보내주세요."

    values = {}
    for field, max_length in MAX_LENGTHS.items():
        label = LABELS[field]
        value = data.get(field)
        if value is None:
            value = ""
        if not isinstance(value, str):
            return None, f"{label}: 문자열이어야 합니다."
        value = value.strip()
        if not value and field != "author":
            return None, f"{label}: 필수 입력 항목입니다."
        if len(value) > max_length:
            return None, f"{label}: {max_length}자 이하로 입력해주세요."
        values[field] = value or None
    return values, None


@app.get("/")
def index():
    return app.send_static_file("index.html")


@app.get("/api/books")
def list_books():
    with closing(get_db()) as conn:
        rows = conn.execute(
            "SELECT * FROM books ORDER BY created_at DESC, id DESC"
        ).fetchall()
    return jsonify(books=[to_book(row) for row in rows])


@app.post("/api/books")
def create_book():
    values, message = validate_book(request.get_json(silent=True))
    if message:
        return error(message, 400)

    with closing(get_db()) as conn, conn:
        # 분석이 끝나기 전에 중단돼도 재시도할 수 있게 'failed'로 먼저 저장한다.
        cursor = conn.execute(
            "INSERT INTO books (title, author, note, ai_status) VALUES (?, ?, ?, 'failed')",
            (values["title"], values["author"], values["note"]),
        )
        row = conn.execute(
            "SELECT * FROM books WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
    # AI 호출 전에 커밋해 두어, 실패해도 기록은 남는다.
    return jsonify(to_book(run_analysis(row) or row)), 201


@app.post("/api/books/<int:book_id>/analyze")
def analyze_book(book_id):
    # 다른 웹사이트가 보낸 요청으로 AI 호출 한도가 소모되지 않게 한다.
    if not is_allowed_origin():
        return error("허용되지 않은 출처의 요청입니다.", 403)
    row = find_book(book_id)
    if row:
        row = run_analysis(row)
    if not row:
        return error("해당 기록이 없습니다.", 404)
    return jsonify(to_book(row))


@app.delete("/api/books/<int:book_id>")
def delete_book(book_id):
    deleted = 0
    if book_id <= MAX_ID:
        with closing(get_db()) as conn, conn:
            deleted = conn.execute(
                "DELETE FROM books WHERE id = ?", (book_id,)
            ).rowcount
    if not deleted:
        return error("해당 기록이 없습니다.", 404)
    return jsonify(deleted=book_id)


@app.errorhandler(HTTPException)
def handle_http_error(exc):
    return error(HTTP_ERROR_MESSAGES.get(exc.code, exc.description), exc.code)


@app.errorhandler(Exception)
def handle_unexpected_error(exc):
    app.logger.exception("처리하지 못한 오류")
    return error("서버 오류가 발생했습니다.", 500)


init_db()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT") or 5001))
