from django.db import models

class TranscriptionTask(models.Model):
    STATUS_CHOICES = [
        ("PENDING", "Pending"),
        ("PROCESSING", "Processing"),
        ("COMPLETED", "Completed"),
        ("FAILED", "Failed"),
    ]

    task_id = models.CharField(max_length=100, unique=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="PENDING")
    audio_file = models.FileField(upload_to="uploads/", null=True, blank=True)
    audio_url = models.URLField(null=True, blank=True)
    language = models.CharField(max_length=10, null=True, blank=True)
    duration_sec = models.FloatField(null=True, blank=True)
    confidence = models.FloatField(null=True, blank=True)
    result_json = models.JSONField(null=True, blank=True)
    partial_json = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Task {self.task_id} - {self.status}"
    


class TitleCorpus(models.Model):
    title = models.TextField()
    embedding = models.BinaryField(null=True, blank=True)
    
    class Meta:
        db_table = 'title_corpus'
