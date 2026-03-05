import os
import unittest
from unittest.mock import patch

import numpy as np
from fastapi.testclient import TestClient

os.environ["KOKORO_WARMUP_ON_STARTUP"] = "0"
import server


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(server.app)

    def test_health(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_list_voices(self):
        response = self.client.get("/v1/audio/voices")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertIn("voices", body)
        self.assertIn("af_heart", body["voices"])

    def test_test_page(self):
        response = self.client.get("/test.html")
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/html", response.headers["content-type"])
        self.assertIn("kokoro-dev test", response.text)

    def test_reject_empty_input(self):
        response = self.client.post(
            "/v1/audio/speech",
            json={"input": "   ", "response_format": "mp3"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("input must not be empty", response.text)

    def test_reject_unsupported_format(self):
        response = self.client.post(
            "/v1/audio/speech",
            json={"input": "Hello", "response_format": "opus"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Unsupported format", response.text)

    def test_speech_mp3_stream(self):
        calls = []

        def fake_pipe(*, text, voice, speed, split_pattern):
            calls.append(
                {
                    "text": text,
                    "voice": voice,
                    "speed": speed,
                    "split_pattern": split_pattern,
                }
            )
            yield "g", "p", np.zeros(2400, dtype=np.float32)
            yield "g", "p", np.ones(2400, dtype=np.float32) * 0.05

        with patch("server.get_pipeline", return_value=fake_pipe):
            response = self.client.post(
                "/v1/audio/speech",
                json={"input": "Hello. World.", "response_format": "mp3"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["content-type"], "audio/mpeg")
        self.assertGreater(len(response.content), 0)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["split_pattern"], r"(?<=[.!?])\s+")

    def test_speech_segment_stream(self):
        def fake_pipe(*, text, voice, speed, split_pattern):
            yield "g", "p", np.zeros(2400, dtype=np.float32)
            yield "g", "p", np.ones(2400, dtype=np.float32) * 0.05

        with patch("server.get_pipeline", return_value=fake_pipe):
            response = self.client.post(
                "/v1/audio/speech/segments",
                json={"input": "Hello. World.", "response_format": "mp3"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn("multipart/mixed", response.headers["content-type"])
        self.assertIn('boundary="kokoro-segment"', response.headers["content-type"])
        self.assertIn(b"X-Segment-Index: 1", response.content)
        self.assertIn(b"X-Segment-Index: 2", response.content)
        self.assertIn(b"X-Segment-Duration-Ms:", response.content)
        self.assertIn(b"--kokoro-segment--", response.content)


if __name__ == "__main__":
    unittest.main()
