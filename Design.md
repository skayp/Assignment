# Design Decisions – Speech Transcription

## Choice of Speech-to-Text Model: Faster Whisper vs Whisper

### 1. Background
The transcription pipeline of this project requires converting audio recordings to text efficiently while maintaining high accuracy. OpenAI’s Whisper model is a popular choice for ASR (Automatic Speech Recognition) due to its multilingual capabilities and robustness across audio quality.

There are two main implementations considered:

- **Whisper (original by OpenAI)**  
  - Python-based model for speech-to-text.  
  - High accuracy, but slower on CPUs and even on GPUs when processing long audio.  

- **Faster Whisper (community implementation by OpenAI Whisper contributors)**  
  - Optimized version of Whisper.  
  - Supports **FP16, INT8, and GPU acceleration**.  
  - Significantly faster inference, especially on **long audio segments**.  
  - Supports batch processing and streaming-friendly architecture.

### 2. Reasons for Choosing Faster Whisper

1. **Performance & Speed**  
   - Our app needs near-real-time transcription, particularly for streaming audio chunks via WebSockets.  
   - Faster Whisper uses optimized kernels and supports quantized models (`int8`) which reduces memory usage and increases throughput.  
   - On CPU-bound environments (or low-GPU memory like Tesla T4), Faster Whisper performs **3–5x faster** than the original Whisper.

2. **Lower Resource Usage**  
   - Original Whisper can require several GBs of RAM/GPU memory for larger models.  
   - Faster Whisper allows smaller, quantized models like `tiny`, `base` in `int8`, enabling deployment on **modest hardware** without sacrificing much accuracy.  

3. **Streaming Capability**  
   - Faster Whisper allows partial decoding of audio segments, which is essential for **sending partial transcription results** to the frontend via SSE (Server-Sent Events).  
   - Original Whisper is mostly batch-oriented and does not efficiently support chunked streaming.

4. **Integration with Celery & Redis**  
   - **Celery** is used to run transcription tasks asynchronously in the background. Each task handles one audio file or stream.  
   - **Redis** serves two purposes:  
     1. **Celery broker and result backend** for task queue management.  
     2. **Temporary storage for partial transcription results**, enabling the SSE endpoint to fetch and push live updates to the frontend.  
   - This setup allows multiple transcription tasks to run concurrently without blocking the main Django app and ensures partial updates are available in near real-time.

5. **Integration with Diarization**  
   - Partial results are enriched with speaker labels from pyannote.audio’s diarization pipeline.  
   - The combination of Faster Whisper + Celery + Redis + SSE enables low-latency, speaker-aware transcripts.

### 3. Trade-offs

- **Slight Accuracy Differences**  
  - Some very subtle transcription errors may appear with quantized models (`int8`), but they are minimal for our use case.  
- **Community-Supported**  
  - Faster Whisper is a community implementation, so long-term support depends on the maintainers.  
  - However, its adoption is increasing due to speed benefits.

### 4. Conclusion
Given the requirements of:

- Partial results streaming  
- CPU/GPU resource constraints  
- Fast turn-around for multiple transcription tasks  
- Multi-speaker diarization  

**Faster Whisper** combined with **Celery** and **Redis** was the optimal choice. It balances speed, resource usage, and accuracy for our production-ready transcription pipeline, while enabling real-time updates to the frontend via SSE.
