from django.urls import path
from . import views

urlpatterns = [
    path("", views.start_transcription,name="start-transcription"),
    path("healthz/", views.healthz, name="healthz"),
    path("<str:task_id>/", views.get_transcription_status, name="get_transcription_status"),
    path("<str:task_id>/stream/", views.sse_stream),
    path('blog/suggest/', views.suggest_blog_metadata, name='blog-suggest'),
    
]
