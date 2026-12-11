import hashlib
import hmac
import importlib.metadata
import json
import math
from pathlib import Path

import joblib

from app.ml.datasets import ensure_under, sha256
from app.ml.policy import MLUnavailable

LIBRARIES = ("numpy", "pandas", "scikit-learn", "xgboost", "shap", "joblib")


def versions():
    return {name: importlib.metadata.version(name) for name in LIBRARIES}


def write_json(path, value):
    Path(path).write_text(
        json.dumps(value, indent=2, allow_nan=False, default=str), encoding="utf-8"
    )


def json_parameters(value):
    """Represent non-finite hyperparameter sentinels without illegal JSON numbers."""
    if isinstance(value, dict):
        return {str(k): json_parameters(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_parameters(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if hasattr(value, "item"):
        return json_parameters(value.item())
    return value


def signing_key(settings):
    secret = settings.ml_artifact_signing_secret or settings.jwt_signing_secret
    return hmac.new(
        secret.get_secret_value().encode(), b"aerosense-model-artifact-v1", hashlib.sha256
    ).digest()


def seal(directory, metadata, settings):
    directory = ensure_under(directory, settings.model_artifact_root)
    files = {
        p.name: sha256(p) for p in directory.iterdir() if p.is_file() and p.name != "manifest.json"
    }
    manifest = {**metadata, "files": files, "library_versions": versions()}
    canonical = json.dumps(
        manifest, sort_keys=True, separators=(",", ":"), allow_nan=False, default=str
    ).encode()
    manifest["signature"] = hmac.new(signing_key(settings), canonical, hashlib.sha256).hexdigest()
    path = directory / "manifest.json"
    write_json(path, manifest)
    return path, sha256(path)


def load_artifact(model, settings):
    try:
        path = ensure_under(model.artifact_uri, settings.model_artifact_root)
        if sha256(path) != model.checksum:
            raise MLUnavailable(
                "ARTIFACT_CHECKSUM_MISMATCH", "Model manifest checksum verification failed"
            )
        manifest = json.loads(path.read_text(encoding="utf-8"))
        signature = manifest.pop("signature")
        body = json.dumps(
            manifest, sort_keys=True, separators=(",", ":"), allow_nan=False, default=str
        ).encode()
        if not hmac.compare_digest(
            signature, hmac.new(signing_key(settings), body, hashlib.sha256).hexdigest()
        ):
            raise MLUnavailable(
                "ARTIFACT_SIGNATURE_INVALID",
                "Model artifact is not from a trusted local training run",
            )
        if manifest["model_version"] != model.version:
            raise MLUnavailable(
                "ARTIFACT_IDENTITY_MISMATCH", "Model artifact identity does not match registry"
            )
        for name, checksum in manifest["files"].items():
            if (
                Path(name).name != name
                or sha256(ensure_under(path.parent / name, settings.model_artifact_root))
                != checksum
            ):
                raise MLUnavailable(
                    "ARTIFACT_CHECKSUM_MISMATCH", "A model artifact file was modified"
                )
        for name in ("numpy", "scikit-learn", "xgboost"):
            if manifest["library_versions"][name] != importlib.metadata.version(name):
                raise MLUnavailable(
                    "ARTIFACT_ENVIRONMENT_MISMATCH",
                    "Model requires its locked training environment",
                )
        pipeline = joblib.load(
            ensure_under(path.parent / "pipeline.joblib", settings.model_artifact_root)
        )
        return pipeline, manifest, path.parent
    except MLUnavailable:
        raise
    except Exception:
        raise MLUnavailable(
            "MODEL_LOAD_FAILURE", "Trusted model artifact could not be loaded"
        ) from None
