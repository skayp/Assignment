import uuid
import json
import time
from pathlib import Path
from django.http import JsonResponse, StreamingHttpResponse
from rest_framework.decorators import api_view
from .models import TranscriptionTask
from .tasks import transcribe_audio
from rest_framework.response import Response
from rest_framework import status
import json
from .services.blog_suggestion_service import BlogSuggestionService
import redis
from django.conf import settings
from django.db import connection

from logging_config import get_logger

logger = get_logger({"service": "transcriber"})


@api_view(["POST"])
def start_transcription(request):
    """
    Create a transcription task and enqueue it.
    Accepts either file upload or ?url= query parameter.
    """
    try:
        audio_file = request.FILES.get("file")
        audio_url = request.query_params.get("url")
        logger.info("Transcription API hit....")

        if not audio_file and not audio_url:
            return JsonResponse({"error": "Provide either an audio file or a URL"}, status=400)

        task_id = str(uuid.uuid4())
        task = TranscriptionTask.objects.create(
            task_id=task_id,
            audio_file=audio_file if audio_file else None,
            audio_url=audio_url if audio_url else None,
            status="PENDING",
        )

        # Enqueue Celery worker
        transcribe_audio.delay(task_id)

        return JsonResponse({"task_id": task_id, "status": "PENDING"})
    except Exception as e:
        logger.error(f"{str(e)}")
        return Response(
            {'error': str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )



@api_view(["GET"])
def get_transcription_status(request, task_id):
    """
    Poll the task status and result.
    """
    try:
        task = TranscriptionTask.objects.get(task_id=task_id)
    except TranscriptionTask.DoesNotExist:
        return JsonResponse({"error": "Not found"}, status=404)

    return JsonResponse({
        "task_id": task.task_id,
        "status": task.status,
        "result": task.result_json if task.status == "COMPLETED" else None,
    })

def sse_stream(request, task_id):
    def event_stream():
        r = redis.StrictRedis.from_url(settings.CELERY_BROKER_URL)
        pubsub = r.pubsub()
        pubsub.subscribe(f"transcribe:{task_id}")
        logger.info("Streaming....")
        for message in pubsub.listen():
            if message["type"] != "message":
                continue

            data = message["data"].decode("utf-8")
            yield f"data: {data}\n\n"

            # Parse status from the published data
            parsed = json.loads(data)
            if parsed.get("status") in ("COMPLETED", "FAILED"):
                # Final update sent → stop streaming
                break

        pubsub.unsubscribe(f"transcribe:{task_id}")
        pubsub.close()

    return StreamingHttpResponse(event_stream(), content_type="text/event-stream")



@api_view(['POST'])
def suggest_blog_metadata(request):
    try:
        data = json.loads(request.body)
        body_markdown = data.get('body_markdown', '')
        
        if not body_markdown:
            return Response(
                {'error': 'body_markdown is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        service = BlogSuggestionService()
        suggestions = service.generate_suggestions(body_markdown)
        
        return Response(suggestions)
        
    except json.JSONDecodeError:
        return Response(
            {'error': 'Invalid JSON'},
            status=status.HTTP_400_BAD_REQUEST
        )
    except Exception as e:
        return Response(
            {'error': str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )
    


def healthz(request):
    status = {"postgres": False, "redis": False}

    logger.info("Health check endpoint hit")
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1;")
            cursor.fetchone()
        status["postgres"] = True
    except Exception as e:
        status["postgres"] = str(e)

    # Check Redis
    try:
        r = redis.StrictRedis.from_url(settings.CELERY_BROKER_URL)
        r.ping()
        status["redis"] = True
    except Exception as e:
        status["redis"] = str(e)

    # Decide overall health
    is_healthy = all(v is True for v in status.values())
    http_status = 200 if is_healthy else 503

    return JsonResponse({"status": status, "healthy": is_healthy}, status=http_status)

