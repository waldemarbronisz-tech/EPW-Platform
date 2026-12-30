"""Etap G, "pięć płytek": the BLACK BOX - the state of EVERY tag at a
moment T, as one mechanism for the panel's time slider, the REST API and
a file taken off the controller.

How it works:
  * at start() the box takes a baseline - every tag's value, quality and
    timestamp as TagManager holds them now - and from then on records
    every `tag_changed` event (the same event the Historian consumes) in
    a ring buffer of `capacity` events. When the buffer is full the
    oldest events are folded into the baseline, so the earliest moment
    the box can answer for moves forward and the answer stays exact;
  * `state_at(t)` replays the baseline and the events up to t into a
    `TagSnapshot` - an object with get_tag()/get_value() like TagManager,
    so the synoptic's TagReader (gui/synoptic/screen_state.py) reads a
    moment in the past exactly the way it reads the present. The snapshot
    is a copy: nothing in it can be written, forced or commanded;
  * dump() writes the baseline and the events as one JSON file
    (atomic: temp file + os.replace) into `directory` - by hand (panel,
    API) or by itself when an alarm goes active, at most once per
    AUTO_DUMP_MIN_INTERVAL_S; the oldest files are pruned to keep_files;
  * load(path) gives a Recording with the same state_at() - the file
    replays like the live buffer.

What it is NOT: a historian (that one is the database, with deadbands
and retention) and never a path to the outputs. "Ekran informuje,
sprzęt chroni": the box reads, it decides nothing.

Nothing here is checked on hardware; the box sees tags, not wires.
"""
from __future__ import annotations

import bisect
import json
import os
import threading
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from epw_os.core.logging import log
from epw_os.core.tag_manager import TagQuality

FORMAT = "EPW_BLACKBOX"
SCHEMA_VERSION = 1
DEFAULT_CAPACITY = 100_000          # events in memory (~6 MB on disk when dumped)
DEFAULT_KEEP_FILES = 20
AUTO_DUMP_MIN_INTERVAL_S = 60.0
FILE_PREFIX = "blackbox_"


def _default_directory() -> str:
    """<repo root>/blackbox/ - a sibling of audit_archive/ (see
    audit_logger._default_archive_dir for why not inside epw_os/).
    Gitignored."""
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    return os.path.join(repo_root, "blackbox")


def _quality_name(quality) -> str:
    return str(getattr(quality, "value", quality) or TagQuality.BAD.value)


@dataclass
class FrozenTag:
    """What TagReader needs of a Tag, frozen at a moment: value, quality
    (a TagQuality), the timestamp of the change that gave the value."""
    name: str
    value: Any
    quality: TagQuality
    timestamp: float

    @property
    def last_update(self) -> float:
        return self.timestamp


class TagSnapshot:
    """Every tag at the moment `at`. Read-only; the TagManager look-alike
    the synoptic reads in replay."""

    def __init__(self, at: float, values: Dict[str, Tuple[Any, str, float]]):
        self.at = float(at)
        self._values = values

    def get_tag(self, name: str) -> Optional[FrozenTag]:
        entry = self._values.get(name)
        if entry is None:
            return None
        value, quality, ts = entry
        try:
            quality_enum = TagQuality(quality)
        except ValueError:
            quality_enum = TagQuality.BAD
        return FrozenTag(name, value, quality_enum, ts)

    def get_value(self, name: str) -> Any:
        entry = self._values.get(name)
        return None if entry is None else entry[0]

    def list_tags(self) -> List[str]:
        return sorted(self._values)

    def __len__(self) -> int:
        return len(self._values)

    def as_dict(self) -> Dict[str, Dict[str, Any]]:
        return {name: {"value": v, "quality": q, "timestamp": ts}
                for name, (v, q, ts) in sorted(self._values.items())}


class Recording:
    """A baseline plus ordered events: the one mechanism behind the live
    box and a loaded file. `state_at(t)` is exact for any t within
    span(); before the span it is the baseline, after it the latest."""

    def __init__(self, baseline: Dict[str, Tuple[Any, str, float]], start: float):
        self._baseline = dict(baseline)
        self._start = float(start)
        self._times: List[float] = []
        self._events: List[Tuple[float, str, Any, str]] = []

    # -- building ---------------------------------------------------------------------

    def append(self, t: float, name: str, value: Any, quality: str):
        self._times.append(float(t))
        self._events.append((float(t), name, value, quality))

    def fold_oldest(self, count: int):
        """Folds the `count` oldest events into the baseline - the ring
        buffer's eviction. The earliest answerable moment moves to the
        time of the newest folded event."""
        if count <= 0:
            return
        folded = self._events[:count]
        for t, name, value, quality in folded:
            self._baseline[name] = (value, quality, t)
        if folded:
            self._start = folded[-1][0]
        del self._events[:count]
        del self._times[:count]

    # -- reading ----------------------------------------------------------------------

    @property
    def start(self) -> float:
        return self._start

    @property
    def end(self) -> float:
        return self._times[-1] if self._times else self._start

    def span(self) -> Tuple[float, float]:
        return self._start, self.end

    @property
    def count(self) -> int:
        return len(self._events)

    def state_at(self, t: float) -> TagSnapshot:
        values = dict(self._baseline)
        upto = bisect.bisect_right(self._times, float(t))
        for et, name, value, quality in self._events[:upto]:
            values[name] = (value, quality, et)
        return TagSnapshot(t, values)

    def events_between(self, t0: float, t1: float) -> List[Tuple[float, str, Any, str]]:
        lo = bisect.bisect_left(self._times, float(t0))
        hi = bisect.bisect_right(self._times, float(t1))
        return list(self._events[lo:hi])

    def to_document(self, **header) -> dict:
        return {
            "format": FORMAT,
            "schema_version": SCHEMA_VERSION,
            **header,
            "span": [self._start, self.end],
            "event_count": len(self._events),
            "baseline": {name: list(entry) for name, entry in sorted(self._baseline.items())},
            "events": [list(e) for e in self._events],
        }

    @classmethod
    def from_document(cls, document: dict) -> "Recording":
        if document.get("format") != FORMAT:
            raise ValueError(f"not a black box file (format {document.get('format')!r})")
        if int(document.get("schema_version", 0)) > SCHEMA_VERSION:
            raise ValueError(f"black box schema {document.get('schema_version')} is newer than this program reads")
        baseline = {name: tuple(entry) for name, entry in (document.get("baseline") or {}).items()}
        span = document.get("span") or [0.0, 0.0]
        recording = cls(baseline, float(span[0]))
        for t, name, value, quality in document.get("events") or []:
            recording.append(t, name, value, quality)
        return recording


class BlackBox:
    """The live ring buffer on the controller. One per EPWCore."""

    def __init__(self, event_bus, tag_manager, audit_logger=None, capacity: int = DEFAULT_CAPACITY,
                 directory: Optional[str] = None, keep_files: int = DEFAULT_KEEP_FILES,
                 auto_dump_min_interval_s: float = AUTO_DUMP_MIN_INTERVAL_S, clock=time.time):
        self.event_bus = event_bus
        self.tag_manager = tag_manager
        self.audit_logger = audit_logger
        self.capacity = max(100, int(capacity))
        self.keep_files = max(1, int(keep_files))
        self.auto_dump_min_interval_s = float(auto_dump_min_interval_s)
        self._directory = directory
        self._clock = clock
        self._lock = threading.RLock()
        self._recording: Optional[Recording] = None
        self._running = False
        self._last_auto_dump = 0.0
        self._dumps = 0
        self._auto_dumps_skipped = 0

    # -- lifecycle --------------------------------------------------------------------

    @property
    def directory(self) -> str:
        return self._directory or _default_directory()

    def start(self):
        """Baseline now, then every change. Idempotent."""
        with self._lock:
            if self._running:
                return
            baseline = {}
            now = self._clock()
            for entry in self.tag_manager.list_tags():     # TagManager gives Tag objects; a stand-in may give names
                tag = entry if hasattr(entry, "value") else self.tag_manager.get_tag(entry)
                if tag is None:
                    continue
                baseline[tag.name] = (tag.value, _quality_name(tag.quality), float(tag.timestamp or now))
            self._recording = Recording(baseline, now)
            self._running = True
        self.event_bus.subscribe("tag_changed", self._on_tag_changed)
        self.event_bus.subscribe("alarm_triggered", self._on_alarm_triggered)
        log.info(f"Black box recording {len(baseline)} tags, capacity {self.capacity} events")

    def stop(self):
        with self._lock:
            if not self._running:
                return
            self._running = False
        self.event_bus.unsubscribe("tag_changed", self._on_tag_changed)
        self.event_bus.unsubscribe("alarm_triggered", self._on_alarm_triggered)

    @property
    def running(self) -> bool:
        return self._running

    # -- recording --------------------------------------------------------------------

    def _on_tag_changed(self, name, value, quality):
        with self._lock:
            recording = self._recording
            if recording is None or not self._running:
                return
            recording.append(self._clock(), name, value, _quality_name(quality))
            overflow = recording.count - self.capacity
            if overflow > 0:
                # fold in chunks, so a full buffer does not fold one event per change
                recording.fold_oldest(max(overflow, self.capacity // 8))

    def _on_alarm_triggered(self, alarm):
        now = self._clock()
        with self._lock:
            if now - self._last_auto_dump < self.auto_dump_min_interval_s:
                self._auto_dumps_skipped += 1
                return
            self._last_auto_dump = now
        reason = f"alarm:{getattr(alarm, 'id', '?')}"
        threading.Thread(target=self._dump_quietly, args=(reason, "SYSTEM"), name="BlackBoxDump", daemon=True).start()

    def _dump_quietly(self, reason, actor):
        try:
            self.dump(reason=reason, actor=actor)
        except Exception as exc:  # noqa: BLE001 - a failed dump must never reach the alarm path
            log.error(f"Black box dump failed: {exc}")

    # -- reading ----------------------------------------------------------------------

    def span(self) -> Optional[Tuple[float, float]]:
        with self._lock:
            return None if self._recording is None else self._recording.span()

    def state_at(self, t: float) -> Optional[TagSnapshot]:
        with self._lock:
            if self._recording is None:
                return None
            start, end = self._recording.span()
            return self._recording.state_at(min(max(float(t), start), end))

    def status(self) -> dict:
        with self._lock:
            recording = self._recording
            span = recording.span() if recording is not None else None
            return {
                "running": self._running,
                "span": list(span) if span else None,
                "events": recording.count if recording is not None else 0,
                "tags": len(recording._baseline) if recording is not None else 0,
                "capacity": self.capacity,
                "directory": self.directory,
                "dumps": self._dumps,
                "auto_dumps_skipped": self._auto_dumps_skipped,
                "files": self.list_dumps(),
            }

    # -- files ------------------------------------------------------------------------

    def list_dumps(self) -> List[str]:
        directory = self.directory
        if not os.path.isdir(directory):
            return []
        names = [n for n in os.listdir(directory) if n.startswith(FILE_PREFIX) and n.endswith(".json")]
        return sorted(names)

    def dump(self, reason: str = "manual", actor: str = "SYSTEM") -> str:
        """Writes the whole recording as one file; returns its path."""
        with self._lock:
            if self._recording is None:
                raise RuntimeError("the black box is not recording")
            now = self._clock()
            document = self._recording.to_document(
                dumped_at=now, dumped_at_iso=time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now)),
                reason=str(reason), actor=str(actor))
        directory = self.directory
        os.makedirs(directory, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S", time.localtime(now))
        safe_reason = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in str(reason))[:40]
        path = os.path.join(directory, f"{FILE_PREFIX}{stamp}_{safe_reason}.json")
        counter = 1
        while os.path.exists(path):
            counter += 1
            path = os.path.join(directory, f"{FILE_PREFIX}{stamp}_{safe_reason}_{counter}.json")
        tmp_path = path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as handle:
            json.dump(document, handle, ensure_ascii=False, separators=(",", ":"))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
        with self._lock:
            self._dumps += 1
        self._prune(directory)
        if self.audit_logger is not None:
            try:
                self.audit_logger.record("BLACKBOX_DUMP", actor,
                                         f"{reason}: {document['event_count']} events -> {os.path.basename(path)}")
            except Exception as exc:  # noqa: BLE001
                log.error(f"Black box dump audit failed: {exc}")
        return path

    def _prune(self, directory: str):
        names = self.list_dumps()
        for name in names[:-self.keep_files]:
            try:
                os.remove(os.path.join(directory, name))
            except OSError as exc:
                log.warning(f"Black box could not remove {name}: {exc}")

    @staticmethod
    def load(path: str) -> Recording:
        with open(path, "r", encoding="utf-8") as handle:
            return Recording.from_document(json.load(handle))
