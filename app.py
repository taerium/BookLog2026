import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

load_dotenv()

DB_PATH = Path(__file__).with_name("booklog.db")
MAX_LENGTHS = {"title": 100, "author": 50, "note": 1000}
LABELS = {"title": "제목", "author": "저자", "note": "감상"}
MAX_ID = 2**63 - 1  # SQLite INTEGER 최댓값

app = Flask(__name__)
app.json.ensure_ascii = False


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


def to_book(row):
    book = dict(row)
    book["recommendations"] = json.loads(book["recommendations"] or "[]")
    book["created_at"] = book["created_at"].replace(" ", "T")
    return book


def error(message, status):
    return jsonify(error=message), status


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
        cursor = conn.execute(
            "INSERT INTO books (title, author, note) VALUES (?, ?, ?)",
            (values["title"], values["author"], values["note"]),
        )
        row = conn.execute(
            "SELECT * FROM books WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
    return jsonify(to_book(row)), 201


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
    return error(exc.description, exc.code)


@app.errorhandler(Exception)
def handle_unexpected_error(exc):
    app.logger.exception("처리하지 못한 오류")
    return error("서버 오류가 발생했습니다.", 500)


init_db()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT") or 5001))
