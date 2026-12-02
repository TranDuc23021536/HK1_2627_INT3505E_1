import random
import time
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8000"


def call(method, path):
    request = urllib.request.Request(BASE + path, method=method, data=b"{}" if method == "POST" else None)
    try:
        urllib.request.urlopen(request, timeout=5).read()
    except urllib.error.HTTPError:
        pass


while True:
    roll = random.random()
    if roll < 0.35:
        call("POST", "/orders")
    elif roll < 0.85:
        call("GET", f"/orders/{random.randint(1, 100)}")
    else:
        call("GET", "/reports/slow")
    time.sleep(random.uniform(0.02, 0.15))
