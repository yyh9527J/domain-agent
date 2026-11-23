"""HTTP 接口测试（不调用大模型，不连接数据库）。"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import create_app


def make_client() -> TestClient:
    return TestClient(create_app())


def test_health() -> None:
    response = make_client().get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["domain"] == "general"
    assert body["tools"] == 11


def test_tools_endpoint() -> None:
    response = make_client().get("/tools")
    assert response.status_code == 200
    names = {item["name"] for item in response.json()}
    assert "query_database" in names
    assert "ask_knowledge_base" in names


def test_domain_endpoint() -> None:
    response = make_client().get("/domain")
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "general"
    assert body["examples"]


def test_database_connections_hide_password() -> None:
    response = make_client().get("/database/connections")
    assert response.status_code == 200
    body = response.json()
    assert body["current"]
    assert body["connections"]
    assert "password" not in body["connections"][0]


def test_file_analyze_rejects_path_escape() -> None:
    response = make_client().post("/files/analyze", json={"path": "../../etc/passwd"})
    assert response.status_code == 400


def test_chat_page_is_served() -> None:
    response = make_client().get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert 'id="composer"' in response.text


def test_request_id_header_is_returned() -> None:
    response = make_client().get("/health", headers={"X-Request-ID": "test-id"})
    assert response.headers["X-Request-ID"] == "test-id"
