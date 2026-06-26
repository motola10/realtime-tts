# realtime-tts

FastAPI microservice for real-time Text-to-Speech, part of the **Orpin** AI voice assistant (smart home client replacing Google Nest/Alexa).

**Stack:** Python, FastAPI, Google Cloud Text-to-Speech, Docker

## What it does

- Accepts text input via HTTP and returns synthesized Indonesian speech audio
- Uses Google Cloud TTS with high-fidelity Chirp3-HD voices (`id-ID`)
- Dockerized for deployment alongside the Orpin voice assistant stack

## Setup

```bash
# 1. Set Google credentials
export GOOGLE_APPLICATION_CREDENTIALS=/path/to/service-account.json

# 2. Install deps
pip install -r requirements.txt

# 3. Run
uvicorn main:app --host 0.0.0.0 --port 8002
```

Or with Docker:

```bash
docker build -t realtime-tts .
docker run -p 8002:8002 \
  -e GOOGLE_APPLICATION_CREDENTIALS=/creds/key.json \
  -v /path/to/creds:/creds \
  realtime-tts
```

## Testing

```bash
# generate a test audio file
python3 test_google_tts.py
```

See `guidence-tts-generation.md` for full setup and voice configuration options.

## Related

Paired with `realtime-stt` (speech-to-text). Both services form the voice I/O layer of the Orpin smart home AI assistant.
