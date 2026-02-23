# Changelog

All notable changes to this project are documented in this file.

## [0.1.0] - 2026-02-22

### Added

- OpenAI-compatible `POST /v1/audio/speech` endpoint.
- Streaming audio generation with sentence-level chunking.
- Audio output formats: `mp3`, `wav`, `flac`.
- `GET /v1/audio/voices` and `GET /health` endpoints.
- Built-in browser test UI at `GET /test.html` with short/long playback controls.
- Setup documentation and first open-source contribution docs.
- Basic API tests and CI workflow.

### Changed

- Default response format set to `mp3` for better compatibility with streaming clients.
- Default bind host set to `127.0.0.1` for safer local-first operation.
- Kokoro pipeline now sets explicit repo id (`hexgrad/Kokoro-82M`) to avoid warning spam.
- Startup now performs model warmup by default to reduce first-request latency surprise.
- Request logging now avoids logging full input text.
- Tensor-to-numpy conversion hardened for non-CPU tensors.
