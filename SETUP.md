# kokoro-dev — Setup from Scratch

For public project overview and API docs, see `README.md`.

## System Dependencies (brew)

```bash
brew install espeak-ng ffmpeg
```

## Project Setup

```bash
cd ~/git/kokoro-mps-server
uv sync
uv pip install https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl
```

This installs all Python dependencies locally in `.venv/` (no global installs).
The spacy model is required by kokoro's G2P engine (misaki) and must be installed separately.

## Running

```bash
cd ~/git/kokoro-mps-server
uv run server.py
```

First run will download the kokoro model (~327MB).
By default, startup includes a warmup request so first user request is not unexpectedly slow.

Server listens on `http://localhost:8880`.

## Environment Variables (optional)

| Variable | Default | Description |
|----------|---------|-------------|
| `KOKORO_PORT` | `8880` | Server port |
| `KOKORO_HOST` | `127.0.0.1` | Bind address |
| `KOKORO_VOICE` | `af_heart` | Default voice |
| `KOKORO_LANG` | `a` | Language code |
| `KOKORO_REPO_ID` | `hexgrad/Kokoro-82M` | Model repo id |
| `KOKORO_WARMUP_ON_STARTUP` | `1` | Set `0` to disable startup warmup |

## Testing

```bash
# Health check
curl http://localhost:8880/health

# Open browser test page
open http://localhost:8880/test.html

# Generate speech (mp3)
curl -X POST http://localhost:8880/v1/audio/speech \
  -H "Content-Type: application/json" \
  -d '{"model":"kokoro","input":"Hello world","voice":"af_heart","response_format":"mp3"}' \
  --output test.mp3

# Generate speech (wav)
curl -X POST http://localhost:8880/v1/audio/speech \
  -H "Content-Type: application/json" \
  -d '{"model":"kokoro","input":"Hello world","voice":"af_heart","response_format":"wav"}' \
  --output test.wav
```

Supported formats: `mp3`, `wav`, `flac`.

## Local Checks

```bash
.venv/bin/python -m py_compile server.py
.venv/bin/python -m unittest discover -s tests -v
```
