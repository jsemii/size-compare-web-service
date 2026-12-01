"""테스트 수집부터 .env 로딩과 실제 AWS 클라이언트 생성을 차단한다."""
from unittest.mock import Mock

import boto3
import pytest
from pydantic_settings.sources import DotEnvSettingsSource


def pytest_configure(config):
    patches = pytest.MonkeyPatch()
    patches.setattr(DotEnvSettingsSource, "_read_env_files", lambda self: {})
    patches.setattr(boto3, "client", Mock(side_effect=lambda *args, **kwargs: Mock()))
    config.add_cleanup(patches.undo)


@pytest.fixture
def image_service(monkeypatch):
    from app.services import image_service as service

    client = Mock()
    monkeypatch.setattr(service, "s3_client", client)
    monkeypatch.setattr(service.settings, "aws_access_key_id", "")
    monkeypatch.setattr(service.settings, "aws_secret_access_key", "")
    monkeypatch.setattr(service.settings, "aws_region", "")
    monkeypatch.setattr(service.settings, "s3_bucket_name", "")
    monkeypatch.setattr(service, "BUCKET_NAME", "")
    return service
