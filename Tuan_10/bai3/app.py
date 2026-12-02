import random
import time

from flask import Flask, jsonify
from prometheus_flask_exporter import PrometheusMetrics

app = Flask(__name__)
metrics = PrometheusMetrics(app, buckets=(0.05, 0.1, 0.25, 0.5, 1, 2.5))


@app.get("/health")
def health():
    return "ok"


@app.post("/orders")
def create_order():
    time.sleep(random.uniform(0.01, 0.15))
    return jsonify(id=random.randint(1, 10000)), 201


@app.get("/orders/<int:order_id>")
def get_order(order_id):
    time.sleep(random.uniform(0.01, 0.1))
    if random.random() < 0.08:
        return jsonify(error="internal_error"), 500
    return jsonify(id=order_id, item="book")


@app.get("/reports/slow")
def slow_report():
    time.sleep(random.uniform(0.6, 1.2))
    return jsonify(report="done")
