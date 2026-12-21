"""One directory per execution. Airflow invokes each stage separately."""
import argparse
import hashlib
import json
import os
import platform
import subprocess
from pathlib import Path

import joblib
import sklearn

from app.model import ROOT, POLICY, VERSIONS, evaluate, passes, train

BASE = ROOT / ".local"
NAME = "support-router"
STEPS = ("prepare", "evaluate", "validate", "publish")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(path)


def tracking():
    import mlflow
    mlflow.set_tracking_uri("sqlite:///" + str(BASE / "tracking.db"))
    if not mlflow.get_experiment_by_name(NAME):
        mlflow.create_experiment(NAME, artifact_location=(BASE / "runs").as_uri())
    mlflow.set_experiment(NAME)
    return mlflow


def step(stage, version, folder):
    folder.mkdir(exist_ok=True, parents=True)
    metadata = folder / "metadata.json"
    model = folder / "model.joblib"
    report = folder / "report.json"
    if stage == "prepare":
        estimator = train(version)
        joblib.dump(estimator, model)
        commit = os.getenv("SOURCE_COMMIT") or subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True).strip()
        meta = dict(version=version, commit=commit, python=platform.python_version(),
                    sklearn=sklearn.__version__, model_sha=digest(model),
                    train_sha=digest(ROOT / "data/train.csv"), eval_sha=digest(ROOT / "eval/cases.csv"),
                    policy_sha=digest(ROOT / "policy.json"), parameters=str(estimator))
        write(metadata, meta)
        return
    meta = json.loads(metadata.read_text())
    if meta["version"] != version or digest(model) != meta["model_sha"]:
        raise ValueError("Model mismatch")
    if stage == "evaluate":
        ml = tracking()
        estimator = joblib.load(model)
        result = evaluate(estimator)
        with ml.start_run(run_name=version) as run:
            meta["run_id"] = run.info.run_id
            ml.set_tags({k: meta[k] for k in ("commit", "eval_sha", "train_sha", "version")})
            ml.log_params({**POLICY, "pipeline": meta["parameters"], "python": meta["python"]})
            ml.log_metrics(dict(accuracy=result["accuracy"], invalid_ok=int(result["invalid_ok"])))
            write(report, {**result, "run_id": meta["run_id"]})
            write(metadata, meta)
            for path in [report, metadata, ROOT / "requirements.txt", ROOT / "requirements-api.txt"]:
                ml.log_artifact(str(path))
            ml.sklearn.log_model(estimator, "model", pip_requirements=(
                ROOT / "requirements-api.txt").read_text().splitlines())
        return
    result = json.loads(report.read_text())
    if result["run_id"] != meta["run_id"] or not passes(result):
        raise SystemExit(f"BLOCKED {version}, accuracy={result['accuracy']}")
    if stage == "validate":
        write(folder / "approved.json", {"sha": digest(report)})
        return
    if json.loads((folder / "approved.json").read_text())["sha"] != digest(report):
        raise ValueError("Approval mismatch")
    ml = tracking()
    registered = ml.register_model(f"runs:/{meta['run_id']}/model", NAME)
    meta["registry"] = registered.version
    target = BASE / "releases" / meta["run_id"]
    target.mkdir(parents=True, exist_ok=True)
    (target / model.name).write_bytes(model.read_bytes())
    write(target / metadata.name, meta)
    write(BASE / (version + ".json"), meta)
    print(json.dumps(meta))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("version", choices=VERSIONS)
    parser.add_argument("stage", choices=(*STEPS, "all"), default="all", nargs="?")
    parser.add_argument("--execution", default="manual")
    args = parser.parse_args()
    key = hashlib.sha256(args.execution.encode()).hexdigest()[:16]
    for stage in STEPS if args.stage == "all" else [args.stage]:
        step(stage, args.version, BASE / "work" / args.version / key)
