FROM python:3.10-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

ARG BHASHA_WHISPER_MODEL=tiny

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/app/.cache/huggingface \
    BHASHA_ASR_BACKEND=whisper \
    BHASHA_WHISPER_MODEL=${BHASHA_WHISPER_MODEL} \
    BHASHA_DEVICE=cpu \
    BHASHA_COMPUTE_TYPE=int8 \
    BHASHA_WHISPER_CPU_THREADS=1 \
    BHASHA_WHISPER_BEAM_SIZE=1 \
    OMP_NUM_THREADS=1 \
    MALLOC_ARENA_MAX=2 \
    BHASHA_NLU_BACKEND=auto \
    BHASHA_CORS_ORIGINS=*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Train the lightweight TF-IDF intent classifier from tracked data/train_text.jsonl
RUN python train.py

# Pre-cache Whisper weights so cold start is fast and /api/health reports asr_ready=true
RUN python -c "import os; from faster_whisper import WhisperModel; WhisperModel(os.environ['BHASHA_WHISPER_MODEL'], device='cpu', compute_type='int8')"

EXPOSE 8000

CMD ["sh", "-c", "uvicorn app:app --host 0.0.0.0 --port ${PORT:-8000}"]
