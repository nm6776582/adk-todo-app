import os
import sqlite3
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

BASE_DIR = Path(__file__).parent
STATIC_DIR = BASE_DIR / "static"
DEFAULT_DB_PATH = BASE_DIR / "todos.db"

app = FastAPI(title="Todo App")

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class TodoCreate(BaseModel):
    title: str
    description: Optional[str] = None
    completed: bool = False


class TodoUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    completed: Optional[bool] = None


class Todo(BaseModel):
    id: int
    title: str
    description: Optional[str] = None
    completed: bool = False


def get_db_path() -> str:
    return os.getenv("DB_PATH", str(DEFAULT_DB_PATH))


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS todos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            completed INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    conn.commit()
    return conn


def row_to_todo(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "title": row["title"],
        "description": row["description"],
        "completed": bool(row["completed"]),
    }


def fetch_todo(conn: sqlite3.Connection, todo_id: int) -> dict:
    row = conn.execute(
        "SELECT id, title, description, completed FROM todos WHERE id = ?",
        (todo_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Todo not found")
    return row_to_todo(row)


@app.get("/", response_class=FileResponse)
def read_index():
    index_path = STATIC_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="index.html not found")
    return FileResponse(index_path)


@app.post("/todos", response_model=Todo, status_code=201)
def create_todo(todo: TodoCreate):
    conn = get_db()
    try:
        cursor = conn.execute(
            "INSERT INTO todos (title, description, completed) VALUES (?, ?, ?)",
            (todo.title, todo.description, 1 if todo.completed else 0),
        )
        conn.commit()
        todo_id = cursor.lastrowid
    finally:
        conn.close()
    return {
        "id": todo_id,
        "title": todo.title,
        "description": todo.description,
        "completed": todo.completed,
    }


@app.get("/todos", response_model=List[Todo])
def list_todos():
    conn = get_db()
    try:
        rows = conn.execute("SELECT id, title, description, completed FROM todos ORDER BY id").fetchall()
    finally:
        conn.close()
    return [row_to_todo(row) for row in rows]


@app.get("/todos/{todo_id}", response_model=Todo)
def get_todo(todo_id: int):
    conn = get_db()
    try:
        return fetch_todo(conn, todo_id)
    finally:
        conn.close()


@app.put("/todos/{todo_id}", response_model=Todo)
def update_todo(todo_id: int, todo_update: TodoUpdate):
    conn = get_db()
    try:
        existing = fetch_todo(conn, todo_id)
        new_title = todo_update.title if todo_update.title is not None else existing["title"]
        new_description = (
            todo_update.description if todo_update.description is not None else existing["description"]
        )
        new_completed = (
            todo_update.completed if todo_update.completed is not None else existing["completed"]
        )
        conn.execute(
            "UPDATE todos SET title = ?, description = ?, completed = ? WHERE id = ?",
            (new_title, new_description, 1 if new_completed else 0, todo_id),
        )
        conn.commit()
    finally:
        conn.close()
    return {
        "id": todo_id,
        "title": new_title,
        "description": new_description,
        "completed": new_completed,
    }


@app.patch("/todos/{todo_id}/toggle", response_model=Todo)
def toggle_todo(todo_id: int):
    conn = get_db()
    try:
        existing = fetch_todo(conn, todo_id)
        new_completed = not existing["completed"]
        conn.execute(
            "UPDATE todos SET completed = ? WHERE id = ?",
            (1 if new_completed else 0, todo_id),
        )
        conn.commit()
    finally:
        conn.close()
    return {
        "id": todo_id,
        "title": existing["title"],
        "description": existing["description"],
        "completed": new_completed,
    }


@app.delete("/todos/{todo_id}")
def delete_todo(todo_id: int):
    conn = get_db()
    try:
        todo = fetch_todo(conn, todo_id)
        conn.execute("DELETE FROM todos WHERE id = ?", (todo_id,))
        conn.commit()
    finally:
        conn.close()
    return {"message": "Todo deleted", "todo": todo}
