# kokoro-dev

A minimal [Kokoro TTS](https://github.com/hexgrad/kokoro) server that's easy to set up, run on a dev machine, and modify.

Single-file server (~190 lines), OpenAI-compatible API, Apple Silicon GPU acceleration. Read the whole codebase in five minutes.

## Setup

```bash
brew install espeak-ng ffmpeg
cd ~/git/kokoro-mps-server
uv sync
uv pip install https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl
```

## Run

```bash
uv run server.py
```

Server starts at `http://localhost:8880`. First run downloads model files (~327MB).

## Try it

```bash
curl -X POST http://localhost:8880/v1/audio/speech \
  -H "Content-Type: application/json" \
  -d '{"model":"kokoro","input":"Hello world.","voice":"af_heart","response_format":"mp3"}' \
  --output test.mp3
```

Or open `http://localhost:8880/test.html` for in-browser playback.

## API

### `POST /v1/audio/speech`

- `model` (string, optional): default `"kokoro"`.
- `input` (string, required): text to synthesize.
- `voice` (string, optional): default `"af_heart"`.
- `response_format` (string, optional): default `"mp3"`. Also supports `wav`, `flac`.
- `speed` (float, optional): default `1.0`.

Returns a streaming audio response.

### `GET /v1/audio/voices`

Returns available voice names.

### `GET /health`

Returns `{"status": "ok"}`.

## Environment variables

| Variable | Default | Description |
|----------|---------|-------------|
| `KOKORO_PORT` | `8880` | Server port |
| `KOKORO_HOST` | `127.0.0.1` | Bind address |
| `KOKORO_VOICE` | `af_heart` | Default voice |
| `KOKORO_LANG` | `a` | Language code |
| `KOKORO_REPO_ID` | `hexgrad/Kokoro-82M` | Model repo |
| `KOKORO_WARMUP_ON_STARTUP` | `1` | Set `0` to skip warmup |

## License

MIT
