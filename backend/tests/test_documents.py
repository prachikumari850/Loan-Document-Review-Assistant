import asyncio
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from backend.app.api.v1.routes import documents as documents_route


APPLICATION_ID = "0c1b41dc-6d5f-4008-8548-dc4a48b677a6"
DUPLICATE_CONSTRAINT = "uq_documents_application_sha256"


def create_file_details(tmp_path):
    file_path = tmp_path / "test_upload.pdf"
    file_path.write_bytes(b"test pdf content")

    return {
        "original_filename": "test_upload.pdf",
        "stored_filename": "test_upload.pdf",
        "storage_path": str(file_path),
        "content_type": "application/pdf",
        "file_size_bytes": file_path.stat().st_size,
        "sha256": "a" * 64,
    }


def create_fake_db(existing_document=None):
    db = Mock()
    db.get.return_value = Mock()
    db.execute.return_value.scalar_one_or_none.return_value = existing_document

    return db


def create_upload(file_details):
    async def fake_save_uploaded_file(file):
        return file_details

    return fake_save_uploaded_file


def test_duplicate_upload_returns_409_and_removes_file(
    tmp_path,
    monkeypatch,
):
    file_details = create_file_details(tmp_path)
    db = create_fake_db()

    monkeypatch.setattr(
        documents_route,
        "save_uploaded_file",
        create_upload(file_details),
    )

    original_error = SimpleNamespace(
        diag=SimpleNamespace(
            constraint_name=DUPLICATE_CONSTRAINT,
        )
    )

    db.commit.side_effect = IntegrityError(
        "INSERT INTO documents",
        {},
        original_error,
    )

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(
            documents_route.upload_document(
                application_id=APPLICATION_ID,
                document_type="payslip",
                file=Mock(),
                db=db,
            )
        )

    assert exc_info.value.status_code == 409
    assert exc_info.value.detail == (
        "This file has already been uploaded for this application."
    )
    db.rollback.assert_called_once()
    assert not tmp_path.joinpath("test_upload.pdf").exists()


def test_other_integrity_error_returns_500_and_removes_file(
    tmp_path,
    monkeypatch,
):
    file_details = create_file_details(tmp_path)
    db = create_fake_db()

    monkeypatch.setattr(
        documents_route,
        "save_uploaded_file",
        create_upload(file_details),
    )

    original_error = SimpleNamespace(
        diag=SimpleNamespace(
            constraint_name="some_other_constraint",
        )
    )

    db.commit.side_effect = IntegrityError(
        "INSERT INTO documents",
        {},
        original_error,
    )

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(
            documents_route.upload_document(
                application_id=APPLICATION_ID,
                document_type="payslip",
                file=Mock(),
                db=db,
            )
        )

    assert exc_info.value.status_code == 500
    assert exc_info.value.detail == (
        "Database integrity error while saving document."
    )
    db.rollback.assert_called_once()
    assert not tmp_path.joinpath("test_upload.pdf").exists()


def test_database_error_rolls_back_and_removes_file(
    tmp_path,
    monkeypatch,
):
    file_details = create_file_details(tmp_path)
    db = create_fake_db()

    monkeypatch.setattr(
        documents_route,
        "save_uploaded_file",
        create_upload(file_details),
    )

    db.commit.side_effect = SQLAlchemyError("Database unavailable")

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(
            documents_route.upload_document(
                application_id=APPLICATION_ID,
                document_type="payslip",
                file=Mock(),
                db=db,
            )
        )

    assert exc_info.value.status_code == 500
    assert exc_info.value.detail == "Could not save document metadata."
    db.rollback.assert_called_once()
    assert not tmp_path.joinpath("test_upload.pdf").exists()


def test_existing_duplicate_returns_409_without_database_insert(
    tmp_path,
    monkeypatch,
):
    file_details = create_file_details(tmp_path)
    existing_document = Mock()
    db = create_fake_db(existing_document=existing_document)

    monkeypatch.setattr(
        documents_route,
        "save_uploaded_file",
        create_upload(file_details),
    )

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(
            documents_route.upload_document(
                application_id=APPLICATION_ID,
                document_type="payslip",
                file=Mock(),
                db=db,
            )
        )

    assert exc_info.value.status_code == 409
    assert exc_info.value.detail == (
        "This file has already been uploaded for this application."
    )
    db.add.assert_not_called()
    db.commit.assert_not_called()
    assert not tmp_path.joinpath("test_upload.pdf").exists()
