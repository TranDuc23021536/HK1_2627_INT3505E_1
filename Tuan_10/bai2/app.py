import os
from functools import wraps

import bcrypt
from flask import Flask, g, jsonify, request
from flask_jwt_extended import (
    JWTManager,
    create_access_token,
    decode_token,
    get_jwt,
    get_jwt_identity,
    jwt_required,
)
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_talisman import Talisman

app = Flask(__name__)
app.config.update(
    JWT_SECRET_KEY=os.environ["JWT_SECRET"],
    JWT_ACCESS_TOKEN_EXPIRES=int(os.environ.get("JWT_TTL", "900")),
    DEBUG=False,
)
jwt = JWTManager(app)

Talisman(
    app,
    force_https=True,
    strict_transport_security=True,
    content_security_policy={"default-src": "'none'"},
)


def client_key():
    header = request.headers.get("Authorization", "")
    if header.startswith("Bearer "):
        try:
            return "u:" + str(decode_token(header[7:])["sub"])
        except Exception:
            pass
    return "ip:" + get_remote_address()


limiter = Limiter(
    client_key,
    app=app,
    storage_uri=os.environ.get("RATELIMIT_STORAGE_URI", "memory://"),
    default_limits=["200/hour"],
    headers_enabled=True,
)

PWD = bcrypt.hashpw(b"password123", bcrypt.gensalt())
USERS = {
    "an@vnu.edu.vn": {"id": 1, "pwd_hash": PWD, "roles": ["admin"], "scopes": ["orders:read", "orders:write"]},
    "binh@vnu.edu.vn": {"id": 2, "pwd_hash": PWD, "roles": ["viewer"], "scopes": ["orders:read"]},
}
USERS_BY_ID = {u["id"]: u for u in USERS.values()}
ORDERS = {1: {"owner_id": 1, "item": "laptop"}, 2: {"owner_id": 2, "item": "keyboard"}}


@app.after_request
def no_store_for_api(resp):
    if request.path.startswith("/api/"):
        resp.cache_control.no_store = True
    return resp


@app.errorhandler(429)
def too_many(e):
    return jsonify(error="too_many_requests"), 429


def load_current_user(fn):
    @wraps(fn)
    def w(*a, **kw):
        g.current_user = USERS_BY_ID[int(get_jwt_identity())]
        return fn(*a, **kw)

    return w


def require_scopes(*needed):
    def d(fn):
        @wraps(fn)
        def w(*a, **kw):
            granted = set(get_jwt().get("scopes", []))
            if not set(needed).issubset(granted):
                return jsonify(error="insufficient_scope", need_all_of=list(needed)), 403
            return fn(*a, **kw)

        return w

    return d


def user_owns_resource(param="id"):
    def d(fn):
        @wraps(fn)
        def w(*a, **kw):
            row = ORDERS.get(kw[param])
            if not row:
                return jsonify(error="not_found"), 404
            owner = str(row["owner_id"]) == str(g.current_user["id"])
            if not owner and "admin" not in g.current_user["roles"]:
                return jsonify(error="forbidden"), 403
            return fn(*a, **kw)

        return w

    return d


@app.post("/api/auth/login")
@limiter.limit("5/minute", key_func=get_remote_address)
def login():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify(error="invalid_body"), 400
    email = body.get("email")
    password = body.get("password")
    if not isinstance(email, str) or not isinstance(password, str) or len(email) > 128 or len(password) > 128:
        return jsonify(error="invalid_body"), 400
    user = USERS.get(email)
    if not user or not bcrypt.checkpw(password.encode(), user["pwd_hash"]):
        return jsonify(error="invalid_credentials"), 401
    claims = {"roles": user["roles"], "scopes": user["scopes"]}
    return jsonify(access=create_access_token(identity=str(user["id"]), additional_claims=claims))


@app.get("/api/orders/<int:id>")
@jwt_required()
@load_current_user
@require_scopes("orders:read")
@user_owns_resource("id")
def get_order(id):
    return jsonify(ORDERS[id])


@app.post("/api/orders")
@limiter.limit("10/minute")
@jwt_required()
@load_current_user
@require_scopes("orders:write")
def create_order():
    body = request.get_json(silent=True)
    item = body.get("item") if isinstance(body, dict) else None
    if not isinstance(item, str) or not 1 <= len(item.strip()) <= 64:
        return jsonify(error="invalid_item"), 400
    new_id = max(ORDERS) + 1
    ORDERS[new_id] = {"owner_id": g.current_user["id"], "item": item.strip()}
    return jsonify(id=new_id, item=item.strip()), 201


if __name__ == "__main__":
    app.run(port=5010)
