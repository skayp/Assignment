import os
from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "transcriber.settings")

app = Celery("transcriber")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
