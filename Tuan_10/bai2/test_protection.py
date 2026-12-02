from datetime import timedelta

from flask_jwt_extended import create_access_token

from app import app

HTTPS = {"X-Forwarded-Proto": "https"}


def login(client, email, password="password123"):
    return client.post("/api/auth/login", json={"email": email, "password": password}, headers=HTTPS)


def auth(token):
    return {**HTTPS, "Authorization": f"Bearer {token}"}


def token_for(client, email):
    return login(client, email).get_json()["access"]


def test_http_is_redirected_to_https(client):
    response = client.get("/api/orders/1")
    assert response.status_code == 302
    assert response.headers["Location"].startswith("https://")


def test_security_headers_present(client):
    response = client.get("/api/orders/1", headers=HTTPS)
    assert "max-age" in response.headers["Strict-Transport-Security"]
    assert response.headers["Content-Security-Policy"] == "default-src 'none'"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert "no-store" in response.headers["Cache-Control"]


def test_missing_token_is_401(client):
    response = client.post("/api/orders", json={"item": "book"}, headers=HTTPS)
    assert response.status_code == 401


def test_garbage_token_is_401(client):
    response = client.post("/api/orders", json={"item": "book"}, headers=auth("abc.def.ghi"))
    assert response.status_code in (401, 422)


def test_expired_token_is_401(client):
    with app.app_context():
        token = create_access_token(identity="1", expires_delta=timedelta(seconds=-5))
    response = client.post("/api/orders", json={"item": "book"}, headers=auth(token))
    assert response.status_code == 401


def test_valid_token_creates_order(client):
    token = token_for(client, "an@vnu.edu.vn")
    response = client.post("/api/orders", json={"item": "book"}, headers=auth(token))
    assert response.status_code == 201
    assert response.get_json()["item"] == "book"


def test_invalid_input_is_400(client):
    token = token_for(client, "an@vnu.edu.vn")
    for body in ({}, {"item": ""}, {"item": 123}, {"item": "x" * 65}):
        response = client.post("/api/orders", json=body, headers=auth(token))
        assert response.status_code == 400


def test_viewer_cannot_write(client):
    token = token_for(client, "binh@vnu.edu.vn")
    response = client.post("/api/orders", json={"item": "book"}, headers=auth(token))
    assert response.status_code == 403


def test_user_cannot_read_other_users_order(client):
    token = token_for(client, "binh@vnu.edu.vn")
    assert client.get("/api/orders/2", headers=auth(token)).status_code == 200
    assert client.get("/api/orders/1", headers=auth(token)).status_code == 403


def test_login_is_rate_limited_per_ip(client):
    codes = [login(client, "an@vnu.edu.vn", "wrong").status_code for _ in range(6)]
    assert codes[:5] == [401] * 5
    assert codes[5] == 429


def test_create_order_is_rate_limited_per_user(client):
    token = token_for(client, "an@vnu.edu.vn")
    codes = [client.post("/api/orders", json={"item": "b"}, headers=auth(token)).status_code for _ in range(11)]
    assert codes[:10] == [201] * 10
    assert codes[10] == 429
    other = token_for(client, "binh@vnu.edu.vn")
    assert client.post("/api/orders", json={"item": "b"}, headers=auth(other)).status_code == 403
