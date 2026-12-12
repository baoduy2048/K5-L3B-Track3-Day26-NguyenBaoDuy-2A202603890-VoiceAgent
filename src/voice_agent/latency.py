"""Đo latency từng lượt: từ lúc người dùng ngừng nói đến lúc bot phát tiếng đầu tiên.

Bài nâng cao C. Phần tính toán (``LatencyTracker``, ``summarize``, ``load_latencies``) là
Python thuần để test offline; ``make_latency_observer`` là lớp mỏng gắn vào Pipecat.

Mốc "ngừng nói" lấy giống ``UserBotLatencyObserver`` của Pipecat: thời điểm VAD kết luận
im lặng trừ đi ``stop_secs`` (VAD phải chờ hết khoảng im lặng đó mới kết luận), nên số đo
gồm cả thời gian chờ VAD — đúng với cảm nhận của người dùng.

Mỗi lượt đo được ghi vào transcript JSONL một dòng ``{"role": "latency", "latency_s": ...}``.
"""

from __future__ import annotations

import glob
import json
import math
import time
from collections.abc import Callable, Iterable
from pathlib import Path

LATENCY_ROLE = "latency"


class LatencyTracker:
    """Ghép mỗi lần bot bắt đầu nói với lần người dùng ngừng nói gần nhất trước đó."""

    def __init__(self) -> None:
        self._user_stopped_at: float | None = None

    def user_stopped(self, at: float) -> None:
        # Người dùng ngập ngừng rồi nói tiếp: lấy lần ngừng sau cùng.
        self._user_stopped_at = at

    def bot_started(self, at: float) -> float | None:
        """Trả về latency (giây) của lượt này, hoặc None nếu bot tự nói (vd: câu chào)."""
        stopped, self._user_stopped_at = self._user_stopped_at, None
        if stopped is None or at < stopped:
            return None
        return at - stopped


def percentile(values: list[float], pct: float) -> float:
    """Percentile kiểu nearest-rank (p90 của 10 số là số lớn thứ 9)."""
    if not values:
        raise ValueError("Không có số liệu")
    ordered = sorted(values)
    rank = max(1, math.ceil(pct / 100 * len(ordered)))
    return ordered[rank - 1]


def summarize(values: list[float]) -> dict[str, float]:
    if not values:
        raise ValueError("Không có số liệu")
    return {
        "count": len(values),
        "mean": sum(values) / len(values),
        "p50": percentile(values, 50),
        "p90": percentile(values, 90),
        "max": max(values),
    }


def expand_paths(patterns: Iterable[str]) -> list[Path]:
    """Mở rộng glob (PowerShell không tự mở rộng ``logs/transcript-*.jsonl``)."""
    paths: list[Path] = []
    for pattern in patterns:
        matches = sorted(glob.glob(pattern)) if glob.has_magic(pattern) else [pattern]
        paths.extend(Path(m) for m in matches)
    return paths


def load_latencies(paths: Iterable[Path]) -> list[float]:
    values: list[float] = []
    for path in paths:
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            if record.get("role") == LATENCY_ROLE and "latency_s" in record:
                values.append(float(record["latency_s"]))
    return values


def make_latency_observer(
    on_latency: Callable[[float], None], clock: Callable[[], float] = time.time
):
    """Observer Pipecat gọi ``on_latency(giây)`` mỗi khi đo xong một lượt."""
    from pipecat.frames.frames import BotStartedSpeakingFrame, VADUserStoppedSpeakingFrame
    from pipecat.observers.base_observer import BaseObserver, FramePushed

    class LatencyObserver(BaseObserver):
        def __init__(self) -> None:
            # Mỗi frame chỉ cần thấy một lần, không cần mỗi lần chuyển giữa các processor.
            super().__init__(observe_every_push=False)
            self.tracker = LatencyTracker()

        async def on_push_frame(self, data: FramePushed) -> None:
            frame = data.frame
            if isinstance(frame, VADUserStoppedSpeakingFrame):
                self.tracker.user_stopped(frame.timestamp - frame.stop_secs)
            elif isinstance(frame, BotStartedSpeakingFrame):
                latency = self.tracker.bot_started(clock())
                if latency is not None:
                    on_latency(latency)

    return LatencyObserver()
