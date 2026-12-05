"use strict";

const form = document.getElementById("book-form");
const formFields = document.getElementById("form-fields");
const titleInput = document.getElementById("title");
const authorInput = document.getElementById("author");
const noteInput = document.getElementById("note");
const saveButton = document.getElementById("save-btn");
const message = document.getElementById("message");
const emptyMessage = document.getElementById("empty-message");
const bookList = document.getElementById("book-list");

// 사용자 입력과 AI 결과는 항상 textContent로만 넣는다.
function el(tag, testId, text) {
  const node = document.createElement(tag);
  if (testId) node.dataset.testid = testId;
  if (text !== undefined) node.textContent = text;
  return node;
}

function showMessage(text, isError = false) {
  message.textContent = text;
  message.classList.toggle("error", isError);
}

async function api(path, options) {
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new Error("서버에 연결할 수 없습니다.");
  }
  const data = await response.json().catch(() => null);
  if (!response.ok || !data) {
    const error = new Error(data?.error || "요청을 처리하지 못했습니다.");
    error.status = response.status;
    throw error;
  }
  return data;
}

function renderSummary(book) {
  const box = el("section", "summary-box");
  box.className = "summary";
  box.append(el("h3", null, "AI 요약"), el("p", "book-summary", book.summary));
  return box;
}

function renderRecommendations(book) {
  const section = el("section", "recommendations");
  const list = el("ul");
  for (const item of book.recommendations) {
    list.append(el("li", "recommendation", `${item.title} — ${item.author}: ${item.reason}`));
  }
  section.append(el("h3", null, "비슷한 책 3권"), list);
  return section;
}

function renderFailure(book) {
  const box = el("div", "ai-failed");
  box.className = "failed";
  const retry = el("button", "retry-btn", "다시 시도");
  retry.type = "button";
  retry.addEventListener("click", () => retryAnalysis(book.id, retry));
  box.append(el("span", null, "AI 분석 실패"), retry);
  return box;
}

function renderBook(book) {
  const card = el("li", "book-card");
  card.className = "card";
  card.dataset.id = book.id;

  card.append(el("h2", "book-title", book.title));
  if (book.author) card.append(el("p", "book-author", book.author));

  const date = el("time", "book-date", book.created_at.slice(0, 16).replace("T", " "));
  date.dateTime = book.created_at;
  card.append(date, el("p", "book-note", book.note));

  if (book.summary) card.append(renderSummary(book));
  if (book.recommendations.length) card.append(renderRecommendations(book));
  if (book.ai_status === "failed") card.append(renderFailure(book));

  const remove = el("button", "delete-btn", "삭제");
  remove.type = "button";
  remove.className = "delete";
  remove.addEventListener("click", () => deleteBook(book, remove));
  card.append(remove);
  return card;
}

function updateEmptyMessage() {
  emptyMessage.hidden = bookList.children.length > 0;
}

async function loadBooks() {
  try {
    const { books } = await api("/api/books");
    bookList.replaceChildren(...books.map(renderBook));
    updateEmptyMessage();
  } catch (error) {
    showMessage(`목록을 불러오지 못했습니다. ${error.message}`, true);
  }
}

async function saveBook(event) {
  event.preventDefault();
  const body = {
    title: titleInput.value.trim(),
    author: authorInput.value.trim(),
    note: noteInput.value.trim(),
  };
  if (!body.title || !body.note) {
    showMessage("제목과 감상을 입력해주세요.", true);
    (body.title ? noteInput : titleInput).focus();
    return;
  }

  // 응답을 기다리는 동안 입력과 저장 버튼을 모두 막는다.
  formFields.disabled = true;
  saveButton.textContent = "분석 중…";
  showMessage("분석 중…");
  try {
    await api("/api/books", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    form.reset();
    showMessage("");
    await loadBooks();
  } catch (error) {
    showMessage(error.message, true);
  } finally {
    formFields.disabled = false;
    saveButton.textContent = "저장";
  }
}

async function retryAnalysis(id, button) {
  button.disabled = true;
  button.textContent = "분석 중…";
  showMessage("");
  try {
    const book = await api(`/api/books/${id}/analyze`, { method: "POST" });
    // 기다리는 동안 목록이 다시 그려졌을 수 있어 id로 카드를 찾는다.
    bookList.querySelector(`[data-id="${id}"]`)?.replaceWith(renderBook(book));
    if (book.ai_status === "failed") showMessage("AI 분석에 다시 실패했습니다.", true);
  } catch (error) {
    showMessage(error.message, true);
    // 404는 이미 삭제된 기록이므로 화면에서도 지운다.
    if (error.status === 404) {
      bookList.querySelector(`[data-id="${id}"]`)?.remove();
      updateEmptyMessage();
      return;
    }
    button.disabled = false;
    button.textContent = "다시 시도";
  }
}

async function deleteBook(book, button) {
  if (!confirm(`"${book.title}" 기록을 삭제할까요?`)) return;
  button.disabled = true;
  showMessage("");
  try {
    await api(`/api/books/${book.id}`, { method: "DELETE" });
  } catch (error) {
    // 404는 이미 삭제된 기록이므로 화면에서도 지운다.
    if (error.status !== 404) {
      showMessage(error.message, true);
      button.disabled = false;
      return;
    }
  }
  bookList.querySelector(`[data-id="${book.id}"]`)?.remove();
  updateEmptyMessage();
}

form.addEventListener("submit", saveBook);
loadBooks();
