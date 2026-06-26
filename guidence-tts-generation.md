# Guidance: TTS Generation Script (`test_google_tts.py`)

This document provides instructions on how to set up the environment and run the `test_google_tts.py` script to generate high-quality Indonesian speech using Google Cloud Text-to-Speech.

## Prerequisites

1.  **Google Cloud Project**: A project with the **Cloud Text-to-Speech API** enabled.
2.  **Service Account Credentials**: A JSON key file for a service account with the `Cloud Text-to-Speech` role.
3.  **Python Environment**: Python 3.9+ (Python 3.13 is confirmed working).

## Environment Setup

### 1. Identify/Create Virtual Environment
It is highly recommended to use a virtual environment to avoid dependency conflicts.

```bash
# Navigate to the project root
cd "/Users/ctoitommey/Documents/OneDrives_bak/Documents/comp/Orpin AI Speaker/dev/bmad-orpin-ai-speaker"

# Create a virtual environment if it doesn't exist
python3 -m venv .venv

# Activate the virtual environment
source .venv/bin/activate
```

### 2. Install Dependencies
Install the required Google Cloud libraries and `setuptools`.

```bash
pip install google-cloud-texttospeech setuptools
```

## Running the Script

### 1. Set Google Application Credentials
Point the script to your service account key file.

```bash
export GOOGLE_APPLICATION_CREDENTIALS="/Users/ctoitommey/Documents/OneDrives_bak/Documents/comp/Orpin AI Speaker/dev/bmad-orpin-ai-speaker/dev-Repositories/svc-orpin-tts/google-credentials.json"
```

### 2. Execute the Script
Run the test script from the `svc-orpin-tts` directory.

```bash
cd "/Users/ctoitommey/Documents/OneDrives_bak/Documents/comp/Orpin AI Speaker/dev/bmad-orpin-ai-speaker/dev-Repositories/svc-orpin-tts"
python3 test_google_tts.py
```

## Script Configuration

The `test_google_tts.py` script is currently configured with the following parameters:

| Parameter | Value | Description |
| :--- | :--- | :--- |
| `text` | `"Yaa"` | The text to be synthesized. |
| `language_code` | `id-ID` | Indonesian language code. |
| `name` | `id-ID-Chirp3-HD-Leda` | High-fidelity Indonesian voice ("Leda"). |
| `audio_encoding` | `LINEAR16` | Uncompressed 16-bit audio format. |
| `sample_rate_hertz`| `16000` | 16kHz sample rate (matched with gateway). |
| `speaking_rate` | `1.0` | Normal speaking speed. |
| `pitch` | `0.0` | Default voice pitch. |

## Troubleshooting

- **`ModuleNotFoundError: No module named 'google'`**: Ensure your virtual environment is active (`source .venv/bin/activate`).
- **`ModuleNotFoundError: No module named 'pkg_resources'`**: Ensure `setuptools` is installed (`pip install setuptools`).
- **Authentication Errors**: Verify that your `GOOGLE_APPLICATION_CREDENTIALS` path is absolute and correct.
