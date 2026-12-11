import importlib.util
from pathlib import Path

import pytest
from dotenv import dotenv_values

from app.ops.cli import promote_admin

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location(
    "deployment_config", ROOT / "infrastructure/scripts/configure.py"
)
deployment_config = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deployment_config)


@pytest.mark.parametrize("mode", ["native", "docker"])
def test_config_generator_preserves_credentials_and_never_uses_template_secrets(tmp_path, mode):
    (tmp_path / "infrastructure/docker").mkdir(parents=True)
    for name in [".env.example", "infrastructure/docker/.env.example"]:
        (tmp_path / name).write_bytes((ROOT / name).read_bytes())
    path = deployment_config.create_config(mode, tmp_path)
    before = path.read_bytes()
    values = dotenv_values(path)
    assert len(values["JWT_SIGNING_SECRET"]) >= 48
    assert len(values["ML_ARTIFACT_SIGNING_SECRET"]) >= 48
    assert values["JWT_SIGNING_SECRET"] != values["ML_ARTIFACT_SIGNING_SECRET"]
    if mode == "docker":
        assert len(values["POSTGRES_PASSWORD"]) >= 48
        assert values["POSTGRES_PASSWORD"].replace("-", "").replace("_", "").isalnum()
    else:
        assert values["DATABASE_URL"] == ""
    with pytest.raises(FileExistsError):
        deployment_config.create_config(mode, tmp_path)
    assert path.read_bytes() == before


def test_local_admin_command_refuses_production_before_database_access():
    with pytest.raises(ValueError, match="refuses production"):
        promote_admin(None, "test-only@example.org", "production")
