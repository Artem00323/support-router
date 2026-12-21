import json
import logging
import joblib
import pytest
from fastapi.testclient import TestClient
from sklearn.pipeline import Pipeline

from app.main import create_app
from app.model import evaluate, passes, train
from pipeline.run import digest


@pytest.fixture
def client(tmp_path, monkeypatch):
    folder = tmp_path / "releases" / "test"
    folder.mkdir(parents=True)
    file = folder / "model.joblib"
    joblib.dump(train("v2"), file)
    meta = dict(version="v2", registry="1", run_id="test", commit="abc", model_sha=digest(file))
    (tmp_path / "v2.json").write_text(json.dumps(meta))
    monkeypatch.setenv("MODEL_DIR", str(tmp_path))
    monkeypatch.setenv("MODEL_VERSION", "v2")
    return TestClient(create_app())


def test_api(client, caplog):
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/version").json()["version"] == "v2"
    with caplog.at_level(logging.INFO):
        response = client.post("/predict", json={"text": "Забыл пароль"})
    assert response.json()["label"] == "login"
    assert response.headers["X-Request-ID"] in caplog.text
    assert "пароль" not in caplog.text


@pytest.mark.parametrize("body", [{}, {"text": "  "}, {"text": 4}, {"text": "a"*501},
                                  {"text": "abc\nFAKE LOG"}, {"text": "x", "secret": "abc"}])
def test_bad_input(client, body, monkeypatch):
    monkeypatch.setattr(Pipeline, "predict_proba", lambda *_: pytest.fail("Inference called"))
    assert client.post("/predict", json=body).status_code == 422


def test_gate():
    assert passes(evaluate(train("v2")))
    assert not passes(evaluate(train("baseline")))
    assert not passes(dict(accuracy=1.0, invalid_ok=False))
