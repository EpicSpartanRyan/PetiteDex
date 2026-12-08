import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from dependencies.database import get_session
from main import app

test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
SQLModel.metadata.create_all(test_engine)


def get_test_session():
    with Session(test_engine) as session:
        yield session


app.dependency_overrides[get_session] = get_test_session


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_root(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "FastVercel" in response.text
    assert "GSAP" in response.text
    assert "FastAPI" in response.text


def test_create_user(client):
    response = client.post(
        "/users/",
        json={"username": "ada", "email": "ada@example.com", "password": "secret"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["username"] == "ada"
    assert body["email"] == "ada@example.com"
    assert "id" in body
    assert "password" not in body


def test_read_users(client):
    response = client.get("/users/")
    assert response.status_code == 200
    assert any(u["username"] == "ada" for u in response.json())


def test_read_user_not_found(client):
    response = client.get("/users/9999")
    assert response.status_code == 404


def test_update_user(client):
    created = client.post(
        "/users/",
        json={"username": "grace", "email": "grace@example.com", "password": "secret"},
    ).json()
    response = client.patch(
        f"/users/{created['id']}", json={"username": "gracehopper"}
    )
    assert response.status_code == 200
    assert response.json()["username"] == "gracehopper"


def test_delete_user(client):
    created = client.post(
        "/users/",
        json={"username": "alan", "email": "alan@example.com", "password": "secret"},
    ).json()
    response = client.delete(f"/users/{created['id']}")
    assert response.status_code == 204
    assert client.get(f"/users/{created['id']}").status_code == 404


def test_usuarios_page_renders(client):
    response = client.get("/usuarios")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "htmx" in response.text
    assert "htmx.org@2.0.11" in response.text


def test_usuarios_create_edit_delete_via_htmx(client):
    # Crear por formulario, como lo haría htmx.
    response = client.post(
        "/usuarios",
        data={"username": "htmxuser", "email": "htmx@example.com", "password": "secret"},
        headers={"HX-Request": "true"},
    )
    assert response.status_code == 201
    assert "<tr" in response.text
    assert "htmxuser" in response.text

    user_id = next(
        u["id"] for u in client.get("/users/").json() if u["username"] == "htmxuser"
    )

    # Fila de edición.
    response = client.get(f"/usuarios/{user_id}/editar")
    assert response.status_code == 200
    assert "hx-patch" in response.text
    assert 'value="htmxuser"' in response.text

    # Actualizar por formulario.
    response = client.patch(
        f"/usuarios/{user_id}",
        data={"username": "htmxuser2", "email": "htmx2@example.com"},
        headers={"HX-Request": "true"},
    )
    assert response.status_code == 200
    assert "htmxuser2" in response.text

    # Borrar.
    response = client.delete(f"/usuarios/{user_id}", headers={"HX-Request": "true"})
    assert response.status_code == 200
    assert response.text == ""

    # La fila ya no existe.
    assert client.get(f"/usuarios/{user_id}/fila").status_code == 404
