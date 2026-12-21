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


def test_eval_is_separate_and_balanced():
    from collections import Counter
    from app.model import rows
    cases = rows("eval/cases.csv")
    data = rows("data/train.csv")
    assert len({c["id"] for c in cases}) == len(cases)
    assert not {c["text"].casefold() for c in cases} & {r["text"].casefold() for r in data}
    assert Counter(c["expected"] for c in cases) == dict(login=4, plan=4, bug=4, billing=4, reject=2)


def test_failed_release_does_not_change_live_pointer(tmp_path, monkeypatch):
    from pipeline import run
    monkeypatch.setattr(run, "BASE", tmp_path)
    monkeypatch.setenv("SOURCE_COMMIT", "unit-test")
    folder = tmp_path / "job"
    run.step("prepare", "v2", folder)
    meta = folder / "metadata.json"
    meta.write_text(json.dumps({**json.loads(meta.read_text()), "run_id": "failed"}))
    (folder / "report.json").write_text(json.dumps(dict(run_id="failed", accuracy=0.75, invalid_ok=True)))
    live = tmp_path / "v2.json"
    live.write_text("previous")
    for stage in ("validate", "publish"):
        with pytest.raises(SystemExit, match="BLOCKED"):
            run.step(stage, "v2", folder)
    assert not (folder / "approved.json").exists()
    assert live.read_text() == "previous"
