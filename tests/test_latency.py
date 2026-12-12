from __future__ import annotations

import json

import pytest

from voice_agent.cli import main
from voice_agent.latency import (
    LatencyTracker,
    expand_paths,
    load_latencies,
    make_latency_observer,
    percentile,
    summarize,
)
from voice_agent.transcript import TranscriptLogger


def test_tracker_pairs_user_stop_with_next_bot_start():
    tracker = LatencyTracker()
    tracker.user_stopped(10.0)
    assert tracker.bot_started(11.25) == pytest.approx(1.25)


def test_tracker_ignores_bot_speech_without_user_turn():
    tracker = LatencyTracker()
    assert tracker.bot_started(5.0) is None  # câu chào lúc mới kết nối


def test_tracker_uses_last_pause_and_counts_each_turn_once():
    tracker = LatencyTracker()
    tracker.user_stopped(1.0)
    tracker.user_stopped(2.0)  # người dùng ngập ngừng rồi nói tiếp
    assert tracker.bot_started(2.5) == pytest.approx(0.5)
    # BotStartedSpeakingFrame được phát cả upstream lẫn downstream: lần thứ hai bỏ qua.
    assert tracker.bot_started(2.6) is None


def test_percentile_and_summary():
    values = [float(v) for v in range(1, 11)]
    assert percentile(values, 90) == 9.0
    assert percentile(values, 50) == 5.0
    stats = summarize(values)
    assert stats["count"] == 10 and stats["mean"] == pytest.approx(5.5) and stats["max"] == 10
    with pytest.raises(ValueError):
        summarize([])


def test_load_latencies_reads_only_latency_rows(tmp_path):
    log = TranscriptLogger("s1", log_dir=tmp_path)
    log.write("user", "xin chào")
    log.write("latency", "1.200s", latency_s=1.2)
    log.write("assistant", "chào bạn")
    log.write("latency", "0.800s", latency_s=0.8)
    assert load_latencies([log.path]) == [1.2, 0.8]


def test_expand_paths_handles_globs(tmp_path):
    for name in ("transcript-a.jsonl", "transcript-b.jsonl", "other.txt"):
        (tmp_path / name).write_text("", encoding="utf-8")
    paths = expand_paths([str(tmp_path / "transcript-*.jsonl")])
    assert [p.name for p in paths] == ["transcript-a.jsonl", "transcript-b.jsonl"]


def test_cli_latency_prints_mean_and_p90(tmp_path, capsys):
    path = tmp_path / "transcript-x.jsonl"
    rows = [{"role": "latency", "text": f"{v}s", "latency_s": v} for v in (1.0, 2.0, 3.0)]
    path.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    assert main(["latency", str(path)]) == 0
    out = capsys.readouterr().out
    assert "3 lượt" in out and "mean  2.000 s" in out and "p90   3.000 s" in out


def test_cli_latency_fails_without_data(tmp_path, capsys):
    path = tmp_path / "transcript-empty.jsonl"
    path.write_text(json.dumps({"role": "user", "text": "hi"}), encoding="utf-8")
    assert main(["latency", str(path)]) == 1
    assert main(["latency", str(tmp_path / "missing.jsonl")]) == 1


async def test_observer_measures_from_vad_silence_to_bot_speech():
    from pipecat.frames.frames import BotStartedSpeakingFrame, VADUserStoppedSpeakingFrame
    from pipecat.observers.base_observer import FramePushed
    from pipecat.processors.frame_processor import FrameDirection

    measured: list[float] = []
    observer = make_latency_observer(measured.append, clock=lambda: 101.5)

    def pushed(frame):
        return FramePushed(
            source=None,
            destination=None,
            frame=frame,
            direction=FrameDirection.DOWNSTREAM,
            timestamp=0,
        )

    await observer.on_push_frame(pushed(BotStartedSpeakingFrame()))  # câu chào: bỏ qua
    # VAD kết luận lúc 100.2 sau 0.2s im lặng -> người dùng thực sự ngừng nói lúc 100.0.
    await observer.on_push_frame(
        pushed(VADUserStoppedSpeakingFrame(stop_secs=0.2, timestamp=100.2))
    )
    await observer.on_push_frame(pushed(BotStartedSpeakingFrame()))
    assert measured == [pytest.approx(1.5)]
    assert observer.observe_every_push is False
