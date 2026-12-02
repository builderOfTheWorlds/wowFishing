"""Capture default-output audio (WASAPI loopback) as mono float32 chunks."""
import logging
import queue

import numpy as np
import pyaudiowpatch as pyaudio

from src.logging_setup import log


class AudioListener:
    def __init__(self, chunk_s: float = 0.05):
        self.chunk_s = chunk_s
        self._pa = None
        self._stream = None
        self.q: queue.Queue = queue.Queue(maxsize=400)
        self.sample_rate = 0
        self.channels = 0

    def start(self) -> None:
        self._pa = pyaudio.PyAudio()
        try:
            dev = self._pa.get_default_wasapi_loopback()
        except Exception as exc:
            log(logging.ERROR, "loopback_device_not_found", error=str(exc))
            self._pa.terminate()
            raise
        self.sample_rate = int(dev["defaultSampleRate"])
        self.channels = int(dev["maxInputChannels"])
        log(logging.INFO, "audio_start", device=dev["name"], rate=self.sample_rate, channels=self.channels)
        self._stream = self._pa.open(
            format=pyaudio.paFloat32, channels=self.channels, rate=self.sample_rate, input=True,
            input_device_index=dev["index"], frames_per_buffer=int(self.sample_rate * self.chunk_s),
            stream_callback=self._callback)

    def _callback(self, in_data, frame_count, time_info, status):
        mono = np.frombuffer(in_data, dtype=np.float32).reshape(-1, self.channels).mean(axis=1)
        try:
            self.q.put_nowait(mono)
        except queue.Full:
            pass  # consumer stalled; dropping is fine
        return (None, pyaudio.paContinue)

    def read(self, timeout: float = 0.2):
        try:
            return self.q.get(timeout=timeout)
        except queue.Empty:
            return None

    def drain(self) -> None:
        while not self.q.empty():
            try:
                self.q.get_nowait()
            except queue.Empty:
                break

    def stop(self) -> None:
        if self._stream:
            self._stream.stop_stream()
            self._stream.close()
        if self._pa:
            self._pa.terminate()
        self._stream = self._pa = None
        log(logging.INFO, "audio_stop")
