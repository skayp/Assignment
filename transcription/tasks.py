import os
import uuid
import tempfile
import librosa
from celery import shared_task
from faster_whisper import WhisperModel
from pyannote.audio import Pipeline
from .models import TranscriptionTask
from celery.signals import worker_process_init
import time
import redis
from django.conf import settings
redis_client = redis.StrictRedis.from_url(settings.CELERY_BROKER_URL)
# Initialize models as None first
whisper_model = None
diarization_pipeline = None
HUGGINGFACE_TOKEN=settings.HUGGINGFACE_TOKEN
import json

def initialize_models():
    """Initialize models with proper error handling"""
    global whisper_model, diarization_pipeline
    
    try:
        # Initialize Whisper model
        if whisper_model is None:
            print("Initializing Whisper model...")
            whisper_model = WhisperModel("tiny", device="cpu", compute_type="int8", local_files_only=False)
            print("Whisper model initialized successfully")
        
        # Initialize Diarization pipeline (with error handling)
        if diarization_pipeline is None:
            print("Initializing Diarization pipeline...")
            try:
                diarization_pipeline = Pipeline.from_pretrained(
                    "pyannote/speaker-diarization-3.1",
                    use_auth_token=HUGGINGFACE_TOKEN
                )
                print("Diarization pipeline initialized successfully")
            except Exception as e:
                print(f"Warning: Failed to initialize diarization pipeline: {e}")
                print("Continuing without diarization...")
                diarization_pipeline = None
                
    except Exception as e:
        print(f"Error initializing models: {e}")
        raise



@shared_task(bind=True)
def transcribe_audio(self, task_id):
    # Initialize models at task start (ensures they're loaded)
    initialize_models()
    
    task = TranscriptionTask.objects.get(task_id=task_id)
    task.status = "PROCESSING"
    task.save()

    try:
        audio_path = task.audio_file.path if task.audio_file else task.audio_url
        print("DEBUG audio_path:", audio_path, flush=True)
        
        # --- Step 1: Run Speaker Diarization (if available) ---
        diarization_segments = []
        
        if diarization_pipeline is not None:
            print("---------------Running Diarization")
            try:
                diarization = diarization_pipeline(audio_path, num_speakers=2)
                
                # Convert diarization to a list of segments
                for turn, _, speaker in diarization.itertracks(yield_label=True):
                    diarization_segments.append({
                        "start": turn.start,
                        "end": turn.end,
                        "speaker": speaker
                    })
                
                print(f"Diarization found {len(diarization_segments)} speaker segments")
                
            except Exception as e:
                print(f"Warning: Diarization failed: {e}")
                print("Continuing without diarization...")
                diarization_segments = []
        else:
            print("Diarization pipeline not available, continuing without diarization")
        
        # --- Step 2: Run Whisper Transcription ---
        print("---------------Transcribing")
        segments, info = whisper_model.transcribe(
            audio_path,
            language="en",
            word_timestamps=True,
            log_prob_threshold=-1.0,       # keep all words
            no_speech_threshold=0.0,       # don't filter
            compression_ratio_threshold=float("inf"),
            temperature=0,   
        )

        # --- Step 3: Assign Speakers ---
        words = []
        probs=[]
        for segment in segments:   # 🔥 streaming segment by segment
            segment_words = []
            for w in segment.words:
                probs.append(float(w.probability))
                speaker = find_speaker_for_time((w.start, w.end), diarization_segments) if diarization_segments else "speaker_1"
                word_info = {
                    "word": w.word,
                    "start": float(w.start),
                    "end": float(w.end),
                    "speaker": speaker,
                }
                words.append(word_info)
                segment_words.append(word_info)

            # 👇 Save partial transcript to DB (or Redis)
            redis_client.publish(
            f"transcribe:{task_id}",
            json.dumps({"status": "IN_PROGRESS", "segment": segment_words})
        )

        average_confidence=sum(probs) / len(probs) if probs else 0.0
        # --- Step 4: Build Speaker Summary ---

            
        speaker_stats = {}
        for word in words:
            speaker = word["speaker"]
            duration = word["end"] - word["start"]
            
            if speaker not in speaker_stats:
                speaker_stats[speaker] = {
                    "total_sec": 0.0,
                    "word_count": 0
                }
            
            speaker_stats[speaker]["total_sec"] += duration
            speaker_stats[speaker]["word_count"] += 1
        
        speakers_list = [
            {
                "id": speaker_id,
                "total_sec": round(stats["total_sec"], 2),
                "word_count": stats["word_count"]
            }
            for speaker_id, stats in speaker_stats.items()
        ]

        # --- Step 5: Store Result ---
        result = {
            "language": info.language,
            "duration_sec": round(info.duration, 2),
            "transcript": words,
            "speakers": speakers_list,
            "confidence": round(average_confidence, 2),
            "diarization_available": len(diarization_segments) > 0
        }
        redis_client.publish(
        f"transcribe:{task_id}",
        json.dumps({"status": "COMPLETED", "result": result})
        )
        task.result_json = result
        task.language = info.language
        task.duration_sec = info.duration
        task.confidence = result["confidence"]
        task.status = "COMPLETED"
        task.save()
        
        print(f"Transcription completed successfully with {len(words)} words from {len(speakers_list)} speakers")

    except Exception as e:
        print(f"ERROR: {str(e)}", flush=True)
        task.status = "FAILED"
        task.save()
        raise


def find_speaker_for_time(time_range, diarization_segments):
    """Find which speaker was active during a given time range"""
    start, end = time_range
    
    # Use midpoint for simpler matching (more efficient)
    mid_point = (start + end) / 2
    
    for seg in diarization_segments:
        if seg["start"] <= mid_point <= seg["end"]:
            return seg["speaker"]
    
    return "unknown"

