import json
import sys
import time
from urllib.request import urlopen
from urllib.error import URLError, HTTPError

url = "http://127.0.0.1:8000/"


def request(path, text=None):
    data = json.dumps({"text": text}).encode() if text is not None else None
    from urllib.request import Request
    with urlopen(Request(url + path, data, {"Content-Type": "application/json"}), timeout=3) as r:
        return json.load(r)


for _ in range(60):
    try:
        assert request("health") == {"status": "ok"}
        break
    except (URLError, ConnectionError, TimeoutError):
        time.sleep(1)
else:
    raise RuntimeError("Service unavailable")
version = request("version")
print(version)
assert version["version"] == sys.argv[1]
for text, label in [("Забыл пароль", "login"), ("Двойное списание", "billing"),
                    ("Белый экран", "bug"), ("Продление подписки", "plan")]:
    answer = request("predict", text)
    print(answer)
    assert answer["label"] == label and answer["version"] == sys.argv[1]
try:
    request("predict", " ")
except HTTPError as exc:
    assert exc.code == 422
else:
    raise AssertionError("Invalid input accepted")
