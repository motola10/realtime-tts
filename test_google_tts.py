from google.cloud import texttospeech

client = texttospeech.TextToSpeechClient()
input_text = texttospeech.SynthesisInput(text="Jalan-jalan ke kota manggis liat si manid di jantung hati")
voice = texttospeech.VoiceSelectionParams(
    language_code="id-ID",
    name="id-ID-Chirp3-HD-Leda"
)
audio_config = texttospeech.AudioConfig(
    audio_encoding=texttospeech.AudioEncoding.LINEAR16,
    sample_rate_hertz=48000,
    speaking_rate=1.0,
    pitch=0.0
)
response = client.synthesize_speech(
    input=input_text,
    voice=voice,
    audio_config=audio_config
)
print("Audio length:", len(response.audio_content))
with open("output.wav", "wb") as out:
    out.write(response.audio_content)
print("Wrote output.wav") 