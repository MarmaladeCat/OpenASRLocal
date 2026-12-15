"""Exercise offline/streaming worker framing with the real inference environment's NumPy."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from openlocalasr.engines.live_levels import LiveLevels
from openlocalasr.engines.service_engines import OfflineSession
from openlocalasr.runtimes.sensevoice_server import NativeStream, Segmenter, Utterance


class Engine:
    def __init__(self):
        self.buffers = []

    def transcribe(self, pcm):
        self.buffers.append(np.frombuffer(pcm, dtype="<i2"))
        return "recognized"


class AudioLevelTests(unittest.TestCase):
    def test_offline_ws_fast_upload_preserves_pcm_without_preview_backlog(self):
        pcm = np.tile(np.array([-1200, 1200], dtype="<i2"), 11 * 8000).tobytes()
        for size in (6400, len(pcm)):
            calls = []
            engine = SimpleNamespace(transcribe=lambda audio, options: calls.append(audio) or "country")
            with patch("openlocalasr.engines.service_engines.monotonic", return_value=0):
                session = OfflineSession(engine, {}, "realtime")
            for offset in range(0, len(pcm), size):
                self.assertEqual(session.feed(pcm[offset:offset + size]), [])
            events = session.finish()
            self.assertEqual(calls, [pcm])
            self.assertEqual([e["type"] for e in events], ["final_result"])
            self.assertEqual(events[0]["nbest"][0]["word_pieces"][0]["end"], 11000)

    def test_offline_live_previews_and_slow_decode_do_not_replay_buffered_ticks(self):
        now = 0.0
        calls = []

        def transcribe(audio, options):
            nonlocal now
            calls.append(len(audio) // 32)
            if len(calls) == 2:
                now += 9  # Inference ran slower than the incoming audio.
            return str(calls[-1])

        with patch("openlocalasr.engines.service_engines.monotonic", side_effect=lambda: now):
            session = OfflineSession(SimpleNamespace(transcribe=transcribe), {}, "realtime")
        frame = np.tile(np.array([-1200, 1200], dtype="<i2"), 1600).tobytes()
        events = []
        for tick in range(1, 13):
            now = tick / 5
            events.extend(session.feed(frame))
        self.assertEqual(calls, [1200, 2400])
        self.assertEqual([e["type"] for e in events], ["partial_result", "partial_result"])
        self.assertFalse(session.feed(frame * 43))
        self.assertEqual([e["type"] for e in session.finish()], ["final_result"])
        self.assertEqual(calls, [1200, 2400, 11000])

    def test_endpoint_wins_over_simultaneous_preview(self):
        engine = Engine()
        session = Segmenter(engine, self.args)
        speech = np.tile(np.array([-1200, 1200], dtype="<i2"), 3200).tobytes()
        events = session.feed(speech + bytes(800 * 32))
        self.assertEqual([e["type"] for e in events], ["final_result"])
        self.assertEqual(len(engine.buffers), 1)
        self.assertEqual(session.flush()[0], "")

    def test_paced_stream_slow_preview_and_silence_keep_final_priority(self):
        now = 0.0
        calls = []

        def transcribe(audio, options):
            nonlocal now
            calls.append(len(audio) // 32)
            now += 9
            return str(calls[-1])

        with patch("openlocalasr.engines.service_engines.monotonic", side_effect=lambda: now):
            session = OfflineSession(SimpleNamespace(transcribe=transcribe), {}, "realtime")
        frame = np.tile(np.array([-1200, 1200], dtype="<i2"), 1600).tobytes()
        events = []
        for tick in range(1, 56):
            # The client keeps sending every 200 ms while the worker is busy.
            now = max(now, tick / 5)
            events.extend(session.feed(frame if tick not in range(21, 25) else bytes(6400)))
        events.extend(session.finish())
        self.assertEqual(calls, [1200, 4800, 6200])
        self.assertEqual([e["type"] for e in events], ["partial_result", "final_result", "final_result"])
        self.assertEqual([e["nbest"][0]["word_pieces"][0]["end"] for e in events], [1200, 4000, 11000])

    def test_live_gain_is_packet_independent_and_flushes_quiet_tail(self):
        pcm = np.tile(np.array([-12, 12], dtype="<i2"), 2555).tobytes()
        a = LiveLevels()
        one = a.process(pcm, finish=True)
        b = LiveLevels()
        many = b"".join(b.process(pcm[i : i + 318]) for i in range(0, len(pcm), 318))
        self.assertEqual(one, many + b.process(b"", finish=True))
        self.assertEqual(len(one), len(pcm))
        self.assertGreater(np.frombuffer(one, "<i2").max(), 12)
        self.assertEqual(LiveLevels().process(bytes(1280)), bytes(1280))

    def test_native_rollover_never_replays_pcm_or_emits_an_empty_extra_final(self):
        class Decoder:
            def __init__(self):
                self.samples = bytearray()
                self.closed = False

            def push(self, audio):
                self.samples.extend(audio)
                return "partial"

            def finish(self):
                return "final"

            def close(self):
                self.closed = True

        states = []

        def create():
            states.append(Decoder())
            return states[-1]

        stream = NativeStream(SimpleNamespace(stream=create), SimpleNamespace(max_segment_ms=2))
        audio = bytes(range(128))
        events = [*stream.feed(audio[:32]), *stream.feed(audio[32:])]
        self.assertEqual(
            [e["type"] for e in events], ["partial_result", "final_result", "final_result"]
        )
        self.assertEqual([bytes(s.samples) for s in states], [audio[:64], audio[64:], b""])
        self.assertEqual(stream.flush(), ("", 4, 4))
        stream.close()
        self.assertTrue(all(s.closed for s in states))

    args = SimpleNamespace(
        speech_db=-52,
        min_speech_ms=260,
        min_segment_ms=600,
        partial_interval_ms=1200,
        final_silence_ms=800,
        max_segment_ms=18000,
    )

    def test_whole_utterance_preserves_prefix_pauses_and_duration(self):
        engine = Engine()
        utterance = Utterance(engine)
        quiet = np.tile(np.array([-8, 8], dtype="<i2"), 2400).tobytes()
        utterance.feed(quiet)
        utterance.feed(bytes(64000))
        utterance.feed(quiet)
        self.assertFalse(engine.buffers)
        self.assertEqual(utterance.flush(), ("recognized", 0, 2600))
        self.assertEqual(len(engine.buffers), 1)
        samples = engine.buffers[0]
        self.assertEqual(len(samples), 41600)
        self.assertGreater(samples[1], 8)
        self.assertEqual(samples[1], samples[-1])

    def test_silence_and_dc_do_not_invoke_model(self):
        for path in (Utterance, lambda e: Segmenter(e, self.args)):
            for value in (0, 180):
                engine = Engine()
                session = path(engine)
                session.feed(np.full(32000, value, dtype="<i2").tobytes())
                self.assertEqual(session.flush()[0], "")
                self.assertEqual(len(engine.buffers), 0)

    def test_quiet_stream_is_independent_of_chunk_size(self):
        pcm = np.tile(np.array([-16, 16], dtype="<i2"), 16000).tobytes() + bytes(32000)

        def run(size):
            session = Segmenter(Engine(), self.args)
            events = []
            for i in range(0, len(pcm), size):
                events.extend(session.feed(pcm[i : i + size]))
            return events, session.flush()

        small, large = run(322), run(32000)
        self.assertEqual(small, large)
        self.assertIn("partial_result", [e["type"] for e in small[0]])
        self.assertEqual(sum(e["type"] == "final_result" for e in small[0]), 1)
        self.assertEqual(small[1][0], "")

    def test_quiet_short_word_at_finish_is_not_gated(self):
        engine = Engine()
        session = Segmenter(engine, self.args)
        pcm = np.tile(np.array([-2, 2], dtype="<i2"), 1540).tobytes()
        session.feed(pcm)
        self.assertEqual(session.flush()[0], "recognized")
        self.assertEqual(len(engine.buffers[0]), len(pcm) // 2)

    def test_long_stream_is_bounded_and_offline_limit_is_enforced(self):
        engine = Engine()
        session = Segmenter(engine, self.args)
        for _ in range(105):
            session.feed(np.tile(np.array([-1, 1], dtype="<i2"), 1600).tobytes())
            self.assertLessEqual(len(session.buffer), self.args.max_segment_ms * 32)
        utterance = Utterance(engine)
        with self.assertRaises(ValueError):
            utterance.feed(bytes(60 * 32000 + 2))
        self.assertFalse(utterance.buffer)


if __name__ == "__main__":
    unittest.main()
