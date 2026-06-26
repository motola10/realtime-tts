import asyncio
import logging
import json
import base64
import io
import re
from typing import AsyncGenerator, Dict, Optional, List
from datetime import datetime

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import os
from google.cloud import texttospeech
from google.cloud.texttospeech import SsmlVoiceGender
import wave

# Import centralized logging configuration
from log_config import setup_logging, LogContext

# Configure logging with file output and rotation
logger = setup_logging(
    service_name="tts",
    log_level=os.getenv("LOG_LEVEL", "INFO"),
    log_dir=os.getenv("LOG_DIR", "/app/logs"),
    console_output=True,
    backup_count=int(os.getenv("LOG_BACKUP_COUNT", "0"))
)

app = FastAPI(
    title="TTS Service",
    description="Text-to-Speech service with Google Cloud TTS",
    version="1.0.0"
)

# Google Cloud TTS client
try:
    credentials_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    if credentials_path and os.path.exists(credentials_path):
        tts_client = texttospeech.TextToSpeechClient()
        logger.info("Google Cloud TTS client initialized with credentials")
    else:
        tts_client = None
        logger.warning("Google Cloud credentials not found, using mock TTS")
except Exception as e:
    tts_client = None
    logger.error(f"Failed to initialize Google TTS client: {e}")

class SynthesisRequest(BaseModel):
    session_id: str
    text: str
    voice_name: str = "id-ID-Chirp3-HD-Achernar"  # Chirp3 HD Achernar voice for Indonesian TTS
    language_code: str = "id-ID"
    speaking_rate: float = 1.0
    pitch: float = 0.0
    volume_gain_db: float = 0.0

class SessionManager:
    def __init__(self):
        self.active_sessions: Dict[str, Dict] = {}
        self.voice_configs: Dict[str, texttospeech.VoiceSelectionParams] = {}
        self.audio_configs: Dict[str, texttospeech.AudioConfig] = {}

    def create_session(self, session_id: str, request: SynthesisRequest):
        """Create a new TTS session with voice configuration"""
        self.active_sessions[session_id] = {
            "created_at": datetime.now(),
            "config": request,
            "status": "active"
        }
        
        # Configure voice selection
        # Determine gender based on voice name patterns
        # Chirp HD voices: en-US-Chirp-HD-Male, en-US-Chirp-HD-Female
        # Neural2 voices: en-US-Neural2-C (female), en-US-Neural2-D (male)
        is_female_voice = (
            "Female" in request.voice_name or 
            request.voice_name.endswith("-C") or  # Neural2-C is female
            request.voice_name.endswith("-F") or  # Female voices often end with F
            "female" in request.voice_name.lower() or
            "Chirp-HD-Female" in request.voice_name  # Chirp HD female voices
        )
        
        self.voice_configs[session_id] = texttospeech.VoiceSelectionParams(
            language_code=request.language_code,
            name=request.voice_name,
            ssml_gender=SsmlVoiceGender.FEMALE if is_female_voice else SsmlVoiceGender.MALE,
        )
        
        # Configure audio output
        self.audio_configs[session_id] = texttospeech.AudioConfig(
            audio_encoding=texttospeech.AudioEncoding.LINEAR16,
            speaking_rate=request.speaking_rate,
            pitch=request.pitch,
            volume_gain_db=request.volume_gain_db,
            sample_rate_hertz=48000,
        )

    def cleanup_session(self, session_id: str):
        """Clean up session resources"""
        if session_id in self.active_sessions:
            del self.active_sessions[session_id]
        if session_id in self.voice_configs:
            del self.voice_configs[session_id]
        if session_id in self.audio_configs:
            del self.audio_configs[session_id]

session_manager = SessionManager()


@app.post("/synthesize")
async def synthesize_speech(request: SynthesisRequest):
    """Synthesize speech from text with streaming support"""
    try:
        logger.info(f"[TTS] /synthesize endpoint called for session {request.session_id}")
        logger.info(f"[TTS] Request payload: {request.json() if hasattr(request, 'json') else request}")
        logger.info(f"[TTS] Request details: text_length={len(request.text)}, voice={request.voice_name}")
        
        # Create session if it doesn't exist
        if request.session_id not in session_manager.active_sessions:
            logger.info(f"[TTS] Creating new session for {request.session_id}")
            session_manager.create_session(request.session_id, request)
        else:
            logger.info(f"[TTS] Using existing session for {request.session_id}")
        
        logger.info(f"[TTS] Returning StreamingResponse for session {request.session_id}")
        try:
            response = StreamingResponse(
                stream_tts_response(request.session_id, request.text),
                media_type="application/x-ndjson"
            )
            logger.info(f"[TTS] StreamingResponse created for session {request.session_id}")
            return response
        except Exception as e:
            logger.error(f"[TTS] Exception while creating StreamingResponse: {e}")
            import traceback
            logger.error(f"[TTS] Full traceback: {traceback.format_exc()}")
            raise
            
    except Exception as e:
        logger.error(f"[TTS] /synthesize endpoint error for session {getattr(request, 'session_id', 'unknown')}: {e}")
        logger.error(f"[TTS] Exception type: {type(e).__name__}")
        import traceback
        logger.error(f"[TTS] Full traceback: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Speech synthesis failed: {str(e)}")

async def stream_tts_response(session_id: str, text: str) -> AsyncGenerator[str, None]:
    """Stream TTS response by phrases for lower latency"""
    try:
        logger.info(f"[TTS] Streaming TTS response started for session {session_id}")
        if not text.strip():
            logger.info(f"[TTS] No valid text to synthesize for session {session_id}")
            yield json.dumps({
                "type": "error",
                "message": "No valid text to synthesize",
                "session_id": session_id
            }) + "\n"
            return

        # Treat the entire text as a single phrase (Gateway handles splitting)
        phrases = [text]
        logger.info(f"[TTS] Synthesizing {len(phrases)} atomic phrase(s) for session {session_id}")
        for i, phrase in enumerate(phrases):
            if not phrase.strip():
                continue
            try:
                logger.info(f"[TTS] Synthesizing phrase {i+1}/{len(phrases)}: '{phrase}' for session {session_id}")
                if tts_client:
                    audio_data = await synthesize_phrase_with_google(session_id, phrase)
                else:
                    audio_data = await mock_tts_synthesis(phrase)
                logger.info(f"[TTS] Yielding audio_chunk for phrase {i+1}/{len(phrases)} (len={len(audio_data)}) for session {session_id}")
                yield json.dumps({
                    "type": "audio_chunk",
                    "audio_data": base64.b64encode(audio_data).decode('utf-8'),
                    "format": "wav",
                    "phrase_index": i,
                    "phrase_text": phrase,
                    "session_id": session_id,
                    "timestamp": datetime.now().isoformat()
                }) + "\n"
                # await asyncio.sleep(1.2)  # Changed from 0.3 to 0.5 seconds (500ms)
            except Exception as e:
                logger.error(f"[TTS] Error synthesizing phrase '{phrase}' for session {session_id}: {e}")
                import traceback
                logger.error(f"[TTS] Full traceback: {traceback.format_exc()}")
                yield json.dumps({
                    "type": "error",
                    "message": f"Failed to synthesize phrase: {str(e)}",
                    "phrase_text": phrase,
                    "session_id": session_id
                }) + "\n"
        # Send completion signal
        logger.info(f"[TTS] Streaming TTS response complete for session {session_id}")
        yield json.dumps({
            "type": "synthesis_complete",
            "total_phrases": len(phrases),
            "session_id": session_id,
            "timestamp": datetime.now().isoformat()
        }) + "\n"
    except Exception as e:
        logger.error(f"[TTS] TTS streaming error for session {session_id}: {e}")
        import traceback
        logger.error(f"[TTS] Full traceback: {traceback.format_exc()}")
        yield json.dumps({
            "type": "error",
            "message": f"TTS streaming failed: {str(e)}",
            "session_id": session_id
        }) + "\n"

async def synthesize_phrase_with_google(session_id: str, phrase: str) -> bytes:
    """Synthesize a single phrase using Google Cloud TTS"""
    try:
        logger.info(f"[TTS] synthesize_phrase_with_google: Starting synthesis for session {session_id}, phrase: '{phrase}'")
        
        # Check if session exists
        if session_id not in session_manager.voice_configs:
            logger.error(f"[TTS] Session {session_id} not found in voice_configs")
            raise Exception(f"Session {session_id} not found")
            
        voice_config = session_manager.voice_configs[session_id]
        audio_config = session_manager.audio_configs[session_id]
        synthesis_input = texttospeech.SynthesisInput(text=phrase)
        
        logger.info(f"[TTS] About to call Google TTS API for session {session_id}")
        loop = asyncio.get_event_loop()
        
        # Add timeout to prevent hanging
        try:
            response = await asyncio.wait_for(
                loop.run_in_executor(
                    None,
                    lambda: tts_client.synthesize_speech(
                        input=synthesis_input,
                        voice=voice_config,
                        audio_config=audio_config
                    )
                ),
                timeout=30.0  # 30 second timeout
            )
            logger.info(f"[TTS] Google TTS API call completed for session {session_id}")
        except asyncio.TimeoutError:
            logger.error(f"[TTS] Google TTS API call timed out for session {session_id}")
            raise Exception("Google TTS API call timed out")
        
        audio_data = response.audio_content
        logger.info(f"[TTS] synthesize_phrase_with_google: Got audio for session {session_id}, phrase: '{phrase}', audio_data len: {len(audio_data)}")
        return audio_data
    except Exception as e:
        logger.error(f"[TTS] synthesize_phrase_with_google: Google TTS synthesis error for session {session_id}, phrase: '{phrase}': {e}")
        logger.error(f"[TTS] Exception type: {type(e).__name__}")
        import traceback
        logger.error(f"[TTS] Full traceback: {traceback.format_exc()}")
        raise



async def mock_tts_synthesis(text: str) -> bytes:
    """Generate mock audio data for development"""
    # Create a simple sine wave as mock audio
    import numpy as np
    
    duration = min(len(text) * 0.05, 5.0)  # Roughly 50ms per character, max 5 seconds
    sample_rate = 16000
    frequency = 440  # A4 note
    
    t = np.linspace(0, duration, int(sample_rate * duration), False)
    audio_data = np.sin(2 * np.pi * frequency * t) * 0.3  # Lower volume
    
    # Convert to 16-bit PCM
    audio_data = (audio_data * 32767).astype(np.int16)
    
    # Create WAV file in memory
    wav_buffer = io.BytesIO()
    with wave.open(wav_buffer, 'wb') as wav_file:
        wav_file.setnchannels(1)  # Mono
        wav_file.setsampwidth(2)  # 16-bit
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(audio_data.tobytes())
    
    return wav_buffer.getvalue()



@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "tts",
        "google_tts_available": tts_client is not None,
        "active_sessions": len(session_manager.active_sessions),
        "timestamp": datetime.now().isoformat()
    }

@app.get("/")
async def root():
    return {"message": "TTS Service API", "version": "1.0.0"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app, 
        host="0.0.0.0", 
        port=8003, 
        log_level="info"
    ) 