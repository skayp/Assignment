from django.test import TestCase

# Create your tests here.
import pytest
from django.urls import reverse
from transcription.models import TranscriptionTask
from unittest.mock import patch ,MagicMock
import json
from django.core.files.uploadedfile import SimpleUploadedFile
from transcription.services.blog_suggestion_service import BlogSuggestionService
import numpy as np


@pytest.fixture
def service():
    return BlogSuggestionService()


def test_clean_title_removes_stop_word(service):
    assert service._clean_title("The Future of AI") == "Future of AI"
    assert service._clean_title("AI Revolution") == "AI Revolution"


def test_generate_slug_limited_tokens(service):
    long_title = "This is a very long blog title with too many tokens"
    slug = service._generate_slug(long_title)
    assert len(slug.split("-")) <= 8
    assert slug.startswith("this-is-a-very")


@pytest.mark.django_db
def test_healthz_ok(client):
    url = reverse("healthz")
    response = client.get(url)
    assert response.status_code == 200

    data = response.json()
    # Check overall structure
    assert "healthy" in data
    assert "status" in data
    assert data["healthy"] is True

    status = data["status"]
    assert status["postgres"] is True
    assert status["redis"] is True


@pytest.mark.django_db
def test_get_transcription_status(client):
    # Create a dummy task in DB
    task = TranscriptionTask.objects.create(
        task_id="dummy-task-id",
        status="PROCESSING",
        partial_json={"text": "hello world"}
    )

    url = reverse("get_transcription_status", args=[task.task_id])
    response = client.get(url)
    assert response.status_code == 200

    data = response.json()
    assert data["task_id"] == "dummy-task-id"
    assert data["status"] == "PROCESSING"
    assert data["result"] ==None

@pytest.mark.django_db
def test_suggest_blog_metadata_valid(client):
    url = reverse("blog-suggest")
    payload = {"body_markdown": "This is a test blog body"}

    # Mock BlogSuggestionService.generate_suggestions
    with patch("transcription.views.BlogSuggestionService.generate_suggestions") as mock_generate:
        mock_generate.return_value = {"title": "Test Title", "tags": ["ai", "django"]}
        
        response = client.post(url, data=json.dumps(payload), content_type="application/json")
        
        assert response.status_code == 200
        data = response.json()
        assert "title" in data
        assert "tags" in data
        mock_generate.assert_called_once_with("This is a test blog body")


@pytest.mark.django_db
def test_suggest_blog_metadata_missing_body(client):
    url = reverse("blog-suggest")
    payload = {}  # no body_markdown

    response = client.post(url, data=json.dumps(payload), content_type="application/json")

    assert response.status_code == 400
    assert response.json()["error"] == "body_markdown is required"


@pytest.mark.django_db
def test_suggest_blog_metadata_invalid_json(client):
    url = reverse("blog-suggest")

    # Send invalid JSON
    response = client.post(url, data="not-a-json", content_type="application/json")

    assert response.status_code == 400
    assert response.json()["error"] == "Invalid JSON"


@pytest.mark.django_db
def test_start_transcription_with_file(client):
    url = reverse("start-transcription")

    fake_audio = SimpleUploadedFile("test.wav", b"fake-audio-content", content_type="audio/wav")

    with patch("transcription.views.transcribe_audio.delay") as mock_delay:
        response = client.post(url, {"file": fake_audio})

    assert response.status_code == 200
    data = response.json()
    assert "task_id" in data
    assert data["status"] == "PENDING"
    assert TranscriptionTask.objects.filter(task_id=data["task_id"]).exists()
    mock_delay.assert_called_once_with(data["task_id"])


@pytest.mark.django_db
def test_start_transcription_with_url(client):
    url = reverse("start-transcription") + "?url=http://example.com/test.wav"

    with patch("transcription.views.transcribe_audio.delay") as mock_delay:
        response = client.post(url)

    assert response.status_code == 200
    data = response.json()
    assert "task_id" in data
    assert data["status"] == "PENDING"
    assert TranscriptionTask.objects.filter(task_id=data["task_id"]).exists()
    mock_delay.assert_called_once_with(data["task_id"])


@pytest.mark.django_db
def test_start_transcription_missing_input(client):
    url = reverse("start-transcription")
    response = client.post(url)

    assert response.status_code == 400
    assert response.json()["error"] == "Provide either an audio file or a URL"


@pytest.mark.django_db
def test_start_transcription_exception(client):
    url = reverse("start-transcription")

    fake_audio = SimpleUploadedFile("test.wav", b"fake-audio-content", content_type="audio/wav")

    # Force TranscriptionTask.objects.create to raise Exception
    with patch("transcription.views.TranscriptionTask.objects.create", side_effect=Exception("DB error")):
        response = client.post(url, {"file": fake_audio})

    assert response.status_code == 500
    assert "error" in response.json()
    assert response.json()["error"] == "DB error"