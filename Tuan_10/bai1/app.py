import os
from flask import Flask, jsonify

app = Flask(__name__)


@app.get("/healthz")
def healthz():
    return jsonify(status="ok", version=os.environ.get("GIT_SHA", "dev")), 200


@app.get("/")
def index():
    return jsonify(service="tuan10-api"), 200
