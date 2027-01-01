import os

import pytest
from fastapi.testclient import TestClient

from app import app

client = TestClient(app)

DEFAULT_DB = os.path.join(os.path.dirname(__file__), "todos.db")


@pytest.fixture(autouse=True)
def fresh_db(tmp_path, monkeypatch):
    """Give every test its own fresh SQLite database.

    DB_PATH points at a temp file so tests never touch todos.db.
    """
    db_file = tmp_path / "test_todos.db"
    monkeypatch.setenv("DB_PATH", str(db_file))
    yield
    # tmp_path cleans up the temporary database automatically.


def test_create_todo():
    response = client.post("/todos", json={"title": "Test Todo", "description": "A test description"})
    assert response.status_code == 201
    data = response.json()
    assert data["id"] == 1
    assert data["title"] == "Test Todo"
    assert data["description"] == "A test description"
    assert data["completed"] is False


def test_create_todo_defaults():
    response = client.post("/todos", json={"title": "Buy groceries"})
    assert response.status_code == 201
    data = response.json()
    assert data["description"] is None
    assert data["completed"] is False


def test_list_todos():
    client.post("/todos", json={"title": "Todo 1"})
    client.post("/todos", json={"title": "Todo 2"})

    response = client.get("/todos")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2
    assert data[0]["title"] == "Todo 1"
    assert data[1]["title"] == "Todo 2"


def test_list_todos_empty():
    response = client.get("/todos")
    assert response.status_code == 200
    assert response.json() == []


def test_get_todo_success():
    create_res = client.post("/todos", json={"title": "Sample Todo", "description": "Details"})
    todo_id = create_res.json()["id"]

    response = client.get(f"/todos/{todo_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == todo_id
    assert data["title"] == "Sample Todo"


def test_get_todo_not_found():
    response = client.get("/todos/999")
    assert response.status_code == 404
    assert response.json()["detail"] == "Todo not found"


def test_update_todo_success():
    create_res = client.post("/todos", json={"title": "Old Title", "completed": False})
    todo_id = create_res.json()["id"]

    response = client.put(f"/todos/{todo_id}", json={"title": "New Title", "completed": True})
    assert response.status_code == 200
    data = response.json()
    assert data["title"] == "New Title"
    assert data["completed"] is True


def test_update_todo_partial():
    create_res = client.post("/todos", json={"title": "Keep me", "description": "Also keep me"})
    todo_id = create_res.json()["id"]

    response = client.put(f"/todos/{todo_id}", json={"completed": True})
    assert response.status_code == 200
    data = response.json()
    assert data["title"] == "Keep me"
    assert data["description"] == "Also keep me"
    assert data["completed"] is True


def test_update_todo_not_found():
    response = client.put("/todos/999", json={"title": "New Title"})
    assert response.status_code == 404
    assert response.json()["detail"] == "Todo not found"


def test_delete_todo_success():
    create_res = client.post("/todos", json={"title": "To be deleted"})
    todo_id = create_res.json()["id"]

    delete_res = client.delete(f"/todos/{todo_id}")
    assert delete_res.status_code == 200

    get_res = client.get(f"/todos/{todo_id}")
    assert get_res.status_code == 404


def test_delete_todo_not_found():
    response = client.delete("/todos/999")
    assert response.status_code == 404
    assert response.json()["detail"] == "Todo not found"


def test_toggle_todo_false_to_true():
    create_res = client.post("/todos", json={"title": "Toggle Task", "completed": False})
    todo_id = create_res.json()["id"]

    toggle_res = client.patch(f"/todos/{todo_id}/toggle")
    assert toggle_res.status_code == 200
    data = toggle_res.json()
    assert data["id"] == todo_id
    assert data["title"] == "Toggle Task"
    assert data["completed"] is True


def test_toggle_todo_true_to_false():
    create_res = client.post("/todos", json={"title": "Completed Task", "completed": True})
    todo_id = create_res.json()["id"]

    toggle_res = client.patch(f"/todos/{todo_id}/toggle")
    assert toggle_res.status_code == 200
    data = toggle_res.json()
    assert data["completed"] is False


def test_toggle_todo_persists():
    create_res = client.post("/todos", json={"title": "Persist check"})
    todo_id = create_res.json()["id"]

    client.patch(f"/todos/{todo_id}/toggle")
    get_res = client.get(f"/todos/{todo_id}")
    assert get_res.status_code == 200
    assert get_res.json()["completed"] is True


def test_toggle_todo_not_found():
    response = client.patch("/todos/999/toggle")
    assert response.status_code == 404
    assert response.json()["detail"] == "Todo not found"


def test_data_isolated_between_tests():
    # The fixture guarantees each test starts with a fresh, empty database.
    response = client.get("/todos")
    assert response.status_code == 200
    assert response.json() == []


def test_root_returns_html():
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "<!DOCTYPE html>" in response.text
    assert "<title>Todo App</title>" in response.text
    # Plain JavaScript, no frameworks
    assert "fetch(" in response.text
    assert "cdn" not in response.text.lower()


def test_todos_db_never_touched():
    # DB_PATH override must be active; the real todos.db must not exist.
    import app as app_module

    assert app_module.get_db_path().endswith("test_todos.db")
    assert not os.path.exists(DEFAULT_DB)
