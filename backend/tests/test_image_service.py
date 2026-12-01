from types import SimpleNamespace

import pytest
from fastapi import HTTPException


@pytest.mark.parametrize("key", [None, ""])
def test_get_image_url_empty_key_returns_none(image_service, key):
    assert image_service.get_image_url(key) is None
    image_service.s3_client.generate_presigned_url.assert_not_called()


def test_get_image_url_without_aws_does_not_sign(image_service):
    assert image_service.get_image_url("garments/a.png") is None
    image_service.s3_client.generate_presigned_url.assert_not_called()


def test_upload_image_without_aws_returns_503(image_service):
    file = SimpleNamespace(filename="a.png", file=object(), content_type="image/png")
    with pytest.raises(HTTPException) as exc:
        image_service.upload_image(file)
    assert exc.value.status_code == 503
    image_service.s3_client.upload_fileobj.assert_not_called()


def test_get_image_url_signs_for_600_seconds(image_service, monkeypatch):
    monkeypatch.setattr(image_service.settings, "aws_access_key_id", "test-access")
    monkeypatch.setattr(image_service.settings, "aws_secret_access_key", "test-secret")
    monkeypatch.setattr(image_service.settings, "aws_region", "ap-northeast-2")
    monkeypatch.setattr(image_service.settings, "s3_bucket_name", "test-bucket")
    monkeypatch.setattr(image_service, "BUCKET_NAME", "test-bucket")
    image_service.s3_client.generate_presigned_url.return_value = "https://fake.invalid/signed"
    assert image_service.get_image_url("garments/a.png") == "https://fake.invalid/signed"
    image_service.s3_client.generate_presigned_url.assert_called_once_with(
        "get_object", Params={"Bucket": "test-bucket", "Key": "garments/a.png"}, ExpiresIn=600,
    )
