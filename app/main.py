import hashlib
import json
import logging
import os
import time
import uuid
from pathlib import Path

import joblib
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.model import POLICY, ROOT, valid

log = logging.getLogger("uvicorn.error")


class Ticket(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(max_length=POLICY["max_chars"])

    @field_validator("text")
    @classmethod
    def check(cls, text):
        if not valid(text):
            raise ValueError("Invalid text")
        return text.strip()


def create_app():
    base = Path(os.getenv("MODEL_DIR", ROOT / ".local"))
    version = os.getenv("MODEL_VERSION", "v2")
    if version not in ("v1", "v2"):
        raise ValueError("Unknown release")
    meta = json.loads((base / f"{version}.json").read_text())
    path = base / "releases" / meta["run_id"] / "model.joblib"
    if meta["version"] != version or hashlib.sha256(path.read_bytes()).hexdigest() != meta["model_sha"]:
        raise RuntimeError("Invalid model artifact")
    model = joblib.load(path)
    api = FastAPI(title="Support Router")
    info = {k: meta[k] for k in ("version", "run_id", "registry", "commit")}

    @api.middleware("http")
    async def audit(request: Request, call_next):
        start = time.perf_counter()
        rid = uuid.uuid4().hex
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["X-Request-ID"] = rid
            return response
        finally:
            log.info(json.dumps(dict(**info, request_id=rid, status=status,
                                    chars=getattr(request.state, "chars", None),
                                    label=getattr(request.state, "label", None),
                                    latency_ms=round((time.perf_counter()-start)*1000, 3))))

    @api.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return JSONResponse({"detail": "Expected one printable text, 1–500 characters"}, 422)

    @api.get("/health")
    def health():
        return {"status": "ok"}

    @api.get("/version")
    def release():
        return info

    @api.post("/predict")
    def predict(ticket: Ticket, request: Request):
        request.state.chars = len(ticket.text)
        scores = model.predict_proba([ticket.text])[0]
        request.state.label = str(model.classes_[scores.argmax()])
        return dict(label=request.state.label, confidence=float(scores.max()), version=version)

    return api
