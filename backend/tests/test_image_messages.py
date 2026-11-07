import os
from pathlib import Path

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-not-for-production")

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models.counsellor import Counsellor
from app.models.image_message import ImageMessage
from app.models.parent import Parent
from app.models.student import Student
from app.models.student_counsellor_assignment import StudentCounsellorAssignment
from app.models.user import User
from app.routes import message


@pytest.fixture
def image_message_client(monkeypatch, tmp_path):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine)
    image_dir = tmp_path / "images"
    monkeypatch.setattr(message, "SessionLocal", factory)
    monkeypatch.setattr(message, "IMAGE_DIR", image_dir)

    session = factory()
    counsellor_user = User(
        user_id="COUNSELLOR100",
        name="Test Counsellor",
        password_hash="hash",
        role="counsellor",
    )
    parent_user = User(
        user_id="PARENT100",
        name="Test Parent",
        password_hash="hash",
        role="parent",
    )
    other_parent_user = User(
        user_id="PARENT200",
        name="Other Parent",
        password_hash="hash",
        role="parent",
    )
    student_user = User(
        user_id="STUDENT100",
        name="Test Student",
        password_hash="hash",
        role="student",
    )
    session.add_all(
        [counsellor_user, parent_user, other_parent_user, student_user]
    )
    session.flush()

    student = Student(
        user_id=student_user.id,
        student_id="STUDENT100",
        department="Internet of Things",
        year=1,
    )
    session.add(student)
    session.flush()
    counsellor = Counsellor(
        user_id=counsellor_user.id,
        department="Internet of Things",
    )
    session.add(counsellor)
    session.flush()
    session.add_all(
        [
            Parent(user_id=parent_user.id, student_id=student.id),
            StudentCounsellorAssignment(
                student_id=student.id,
                counsellor_id=counsellor.id,
            ),
        ]
    )
    session.commit()
    session.close()

    identity = {
        "user_id": "COUNSELLOR100",
        "role": "counsellor",
        "roles": ["counsellor"],
        "must_change_password": False,
    }
    app = FastAPI()
    app.include_router(message.router)
    app.dependency_overrides[message.get_current_user] = lambda: identity

    try:
        with TestClient(app) as client:
            yield client, factory, identity, image_dir, app
    finally:
        engine.dispose()


@pytest.mark.parametrize(
    ("filename", "image_bytes", "media_type"),
    [
        (
            "trip.png",
            bytes.fromhex("89504e470d0a1a0a") + b"png-image-data",
            "image/png",
        ),
        ("trip.jpg", bytes.fromhex("ffd8ff") + b"jpeg-image-data", "image/jpeg"),
        ("trip.jpeg", bytes.fromhex("ffd8ff") + b"jpeg-image-data", "image/jpeg"),
        (
            "trip.webp",
            b"RIFF" + bytes(4) + b"WEBP" + b"webp-image-data",
            "image/webp",
        ),
    ],
)
def test_counsellor_upload_parent_lists_and_downloads_authorized_image(
    image_message_client, filename, image_bytes, media_type
):
    client, factory, identity, image_dir, app = image_message_client
    uploaded = client.post(
        "/messages/send-image",
        data={
            "receiver_user_id": "PARENT100",
            "student_registration_number": "STUDENT100",
            "caption": "Field trip",
        },
        files={"image_file": (filename, image_bytes, media_type)},
    )

    assert uploaded.status_code == 200
    uploaded_data = uploaded.json()
    assert uploaded_data["image_url"] == (
        f"/messages/image/{uploaded_data['image_message_id']}"
    )

    session = factory()
    record = session.query(ImageMessage).one()
    stored_path = record.image_path
    session.close()
    assert stored_path.startswith("uploads/images/")
    assert (image_dir / Path(stored_path).name).read_bytes() == image_bytes

    identity.update(user_id="PARENT100", role="parent", roles=["parent"])
    received = client.get("/messages/images/received")
    assert received.status_code == 200
    received_data = received.json()["messages"]
    assert len(received_data) == 1
    assert received_data[0]["caption"] == "Field trip"
    assert received_data[0]["image_url"] == uploaded_data["image_url"]

    downloaded = client.get(received_data[0]["image_url"])
    assert downloaded.status_code == 200
    assert downloaded.headers["content-type"] == media_type
    assert downloaded.content == image_bytes

    identity.update(user_id="PARENT200", role="parent", roles=["parent"])
    assert client.get(received_data[0]["image_url"]).status_code == 403
    assert client.get("/messages/images/received").json()["messages"] == []

    app.dependency_overrides.pop(message.get_current_user)
    assert client.get(received_data[0]["image_url"]).status_code in (401, 403)
