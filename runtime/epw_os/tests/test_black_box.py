"""Etap G, "pięć płytek": the BLACK BOX and REPLAY.

  1. state_at(T) is exact: the value and quality a tag had at T, not the
     latest and not the baseline, from one mechanism (core/black_box.py),
  2. the ring buffer folds the oldest changes into the baseline and the
     answers stay exact for every moment still in the span,
  3. a dump is one JSON file, written atomically, pruned to keep_files,
     and loads back into the SAME state_at() as the live box,
  4. an alarm dumps by itself, at most once per interval, audited,
  5. the synoptic's slider draws the past through the same TagReader -
     the cap of an ARM button is lit at a moment the zone was armed while
     the live zone is disarmed - with every control inactive: a click
     sends nothing; "Live" returns the present and the controls,
  6. the REST API answers with the same snapshot and refuses anonymous
     and under-privileged callers.
Nothing here touches hardware; the box sees tags, not wires.
"""
import json
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from epw_os.core.access_manager import AccessLevel  # noqa: E402
from epw_os.core.apparatus import ApparatusRegistry  # noqa: E402
from epw_os.core.black_box import FORMAT, BlackBox, Recording, TagSnapshot  # noqa: E402
from epw_os.core.events import EventBus  # noqa: E402
from epw_os.core.intrusion_manager import ZoneState  # noqa: E402
from epw_os.core.tag_manager import TagManager, TagQuality, TagType  # noqa: E402
from epw_os.i18n import get_language, set_language, tr  # noqa: E402
from epw_os.tests.test_sec_module_authority import FakeAuditLogger  # noqa: E402
from epw_os.tests.test_synoptic_alarm_buttons import _Access, _Screens, _button, _intrusion  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


class Clock:
    def __init__(self, start=1_700_000_000.0):
        self.now = start

    def __call__(self):
        return self.now

    def tick(self, seconds):
        self.now += seconds
        return self.now


def _box(tmp_path, capacity=1000, **kwargs):
    bus = EventBus()
    tags = TagManager(bus)
    tags.add_tag("Q1.State", "OPEN", TagType.STRING)
    tags.add_tag("T.Room", 21.5, TagType.REAL)
    tags.add_tag("K1.Run", False, TagType.BOOL)
    clock = Clock()
    audit = FakeAuditLogger()
    box = BlackBox(bus, tags, audit_logger=audit, capacity=capacity, directory=str(tmp_path / "blackbox"),
                   clock=clock, **kwargs)
    return box, tags, bus, clock, audit


# --- 1. one mechanism: the state at T ------------------------------------------------------------

def test_state_at_gives_the_value_and_quality_a_tag_had_at_that_moment(tmp_path):
    box, tags, bus, clock, _ = _box(tmp_path)
    box.start()
    t0 = clock.now
    clock.tick(10); tags.update_tag("Q1.State", "CLOSED")
    clock.tick(10); tags.update_tag("T.Room", 23.0, quality=TagQuality.BAD)
    clock.tick(10); tags.update_tag("Q1.State", "OPEN")
    clock.tick(10); tags.update_tag("K1.Run", True)
    assert box.span() == (t0, t0 + 40)

    before = box.state_at(t0 + 5)
    assert (before.get_value("Q1.State"), before.get_value("T.Room"), before.get_value("K1.Run")) == ("OPEN", 21.5, False)
    middle = box.state_at(t0 + 25)
    assert middle.get_value("Q1.State") == "CLOSED"
    room = middle.get_tag("T.Room")
    assert (room.value, room.quality, room.timestamp) == (23.0, TagQuality.BAD, t0 + 20)
    assert middle.get_value("K1.Run") is False, "a change after T is not in the state at T"
    exact = box.state_at(t0 + 30)
    assert exact.get_value("Q1.State") == "OPEN", "a change AT T belongs to T"
    latest = box.state_at(t0 + 40)
    assert (latest.get_value("Q1.State"), latest.get_value("K1.Run")) == ("OPEN", True)
    assert latest.get_tag("K1.Run").quality == TagQuality.GOOD
    # the snapshot speaks TagManager: get_tag / get_value / list_tags, and knows nothing it was not told
    assert {"K1.Run", "Q1.State", "T.Room"} <= set(middle.list_tags())    # plus TagManager's own System.* tags
    assert middle.get_tag("Nobody") is None and middle.get_value("Nobody") is None
    assert not hasattr(middle, "update_tag") and not hasattr(middle, "publish_from_driver")
    # out of the span: clamped, never an error
    assert box.state_at(t0 - 1000).get_value("Q1.State") == "OPEN"
    assert box.state_at(t0 + 1000).get_value("K1.Run") is True
    box.stop()
    clock.tick(1); tags.update_tag("Q1.State", "CLOSED")
    assert box.state_at(clock.now).get_value("Q1.State") == "OPEN", "stopped means stopped"
    assert box.status()["events"] == 4


# --- 2. the ring buffer ---------------------------------------------------------------------------

def test_the_ring_buffer_folds_the_oldest_changes_into_the_baseline_and_stays_exact(tmp_path):
    box, tags, bus, clock, _ = _box(tmp_path, capacity=100)   # the floor: capacity is at least 100
    box.start()
    t0 = clock.now
    for i in range(1, 251):
        clock.tick(1)
        tags.update_tag("T.Room", float(i))
        if i % 50 == 0:
            tags.update_tag("Q1.State", "CLOSED" if (i // 50) % 2 else "OPEN")
    status = box.status()
    assert status["events"] <= 100, "the buffer holds at most its capacity"
    start, end = box.span()
    assert end == t0 + 250 and start > t0, "the earliest answerable moment moved forward"
    # every moment still in the span answers exactly
    for t in (start, start + 7, end - 1, end):
        state = box.state_at(t)
        assert state.get_value("T.Room") == float(int(t - t0))
        expected_zone = "CLOSED" if (int(t - t0) // 50) % 2 else "OPEN"
        assert state.get_value("Q1.State") == expected_zone
    # before the span: the folded baseline, i.e. the state at the span's start
    assert box.state_at(t0).get_value("T.Room") == box.state_at(start).get_value("T.Room")
    # a tag that never changed is still there
    assert box.state_at(end).get_value("K1.Run") is False


# --- 3. the file ----------------------------------------------------------------------------------

def test_a_dump_is_one_atomic_json_file_that_loads_into_the_same_state(tmp_path):
    box, tags, bus, clock, audit = _box(tmp_path, keep_files=2)
    box.start()
    t0 = clock.now
    clock.tick(5); tags.update_tag("Q1.State", "CLOSED")
    clock.tick(5); tags.update_tag("T.Room", 19.0, quality=TagQuality.BAD)
    clock.tick(5); tags.update_tag("Q1.State", "OPEN")
    path = box.dump(reason="manual", actor="Jan Kowalski")
    assert os.path.dirname(path) == str(tmp_path / "blackbox") and os.path.basename(path).startswith("blackbox_")
    assert sorted(os.listdir(tmp_path / "blackbox")) == [os.path.basename(path)], "no temp file left behind"
    document = json.loads(Path(path).read_text(encoding="utf-8"))
    assert document["format"] == FORMAT and document["schema_version"] == 1
    assert (document["reason"], document["actor"], document["event_count"]) == ("manual", "Jan Kowalski", 3)
    assert document["span"] == [t0, t0 + 15]
    assert document["baseline"]["Q1.State"][:2] == ["OPEN", "GOOD"]      # the baseline keeps the tag's own timestamp
    assert document["events"][1] == [t0 + 10, "T.Room", 19.0, "BAD"]
    assert ("BLACKBOX_DUMP", "Jan Kowalski") == audit.entries[-1][:2] and "3 events" in audit.entries[-1][2]

    loaded = BlackBox.load(path)
    assert isinstance(loaded, Recording) and loaded.span() == (t0, t0 + 15)
    for t in (t0, t0 + 5, t0 + 10, t0 + 12, t0 + 15):
        assert loaded.state_at(t).as_dict() == box.state_at(t).as_dict(), f"the file replays differently at {t - t0}"
    # the oldest files go: keep_files = 2
    clock.tick(60); box.dump(reason="second", actor="X")
    clock.tick(60); box.dump(reason="third", actor="X")
    names = sorted(os.listdir(tmp_path / "blackbox"))
    assert len(names) == 2 and not any("manual" in n for n in names) and any("third" in n for n in names)
    assert box.status()["files"] == names and box.status()["dumps"] == 3
    # a file that is not a black box is refused by name
    other = tmp_path / "other.json"
    other.write_text(json.dumps({"format": "SOMETHING"}), encoding="utf-8")
    with pytest.raises(ValueError, match="not a black box file"):
        BlackBox.load(str(other))
    with pytest.raises(RuntimeError, match="not recording"):
        BlackBox(bus, tags, directory=str(tmp_path / "never")).dump()


# --- 4. the alarm dumps by itself ------------------------------------------------------------------

def test_an_alarm_dumps_the_box_by_itself_at_most_once_per_interval(tmp_path):
    box, tags, bus, clock, audit = _box(tmp_path, auto_dump_min_interval_s=60)
    box.start()
    clock.tick(3); tags.update_tag("K1.Run", True)
    bus.emit("alarm_triggered", SimpleNamespace(id="K1_OVERLOAD", message="Overload"))
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline and box.status()["dumps"] < 1:
        time.sleep(0.02)
    files = box.list_dumps()
    assert len(files) == 1 and "alarm_K1_OVERLOAD" in files[0]
    assert audit.entries[-1][:2] == ("BLACKBOX_DUMP", "SYSTEM") and "alarm:K1_OVERLOAD" in audit.entries[-1][2]
    # a second alarm 10 s later: skipped, counted; 61 s later: dumped again
    clock.tick(10)
    bus.emit("alarm_triggered", SimpleNamespace(id="K2", message="x"))
    time.sleep(0.2)
    assert box.status()["auto_dumps_skipped"] == 1 and len(box.list_dumps()) == 1
    clock.tick(61)
    bus.emit("alarm_triggered", SimpleNamespace(id="K3", message="x"))
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline and box.status()["dumps"] < 2:
        time.sleep(0.02)
    assert len(box.list_dumps()) == 2 and any("alarm_K3" in n for n in box.list_dumps())
    loaded = BlackBox.load(os.path.join(box.directory, box.list_dumps()[-1]))
    assert loaded.state_at(loaded.end).get_value("K1.Run") is True


# --- 5. the synoptic's time slider -----------------------------------------------------------------

def test_the_slider_draws_the_past_through_the_same_reader_and_every_control_is_inactive(app, monkeypatch, tmp_path):
    from epw_os.gui.synoptic.page_synoptic import PageSynoptic
    manager, tags, audit = _intrusion(None)   # no module: the software alarm system decides
    if tags.get_tag("Security.Zone.PARTER.State") is None:
        tags.add_tag("Security.Zone.PARTER.State", ZoneState.DISARMED, TagType.STRING)
    else:
        tags.update_tag("Security.Zone.PARTER.State", ZoneState.DISARMED)
    clock = Clock()
    box = BlackBox(tags.event_bus, tags, audit_logger=audit, directory=str(tmp_path / "blackbox"), clock=clock)
    box.start()
    t0 = clock.now
    clock.tick(30); tags.update_tag("Security.Zone.PARTER.State", ZoneState.ARMED)
    clock.tick(30); tags.update_tag("Security.Zone.PARTER.State", ZoneState.DISARMED)
    armed_moment, now = t0 + 45, clock.now

    before = get_language()
    set_language("pl")
    shown = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: shown.append(a[2]))
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: shown.append(a[2]))
    try:
        access = _Access(AccessLevel.OPERATOR, actor="Jan Kowalski")
        page = PageSynoptic(tags, project_manager=_Screens([_button(x=100, y=100)]), apparatus_registry=ApparatusRegistry(),
                            access_manager=access, command_manager=None, internal_bits=None,
                            intrusion_manager=manager, black_box=box)
        page.confirm_alarm_action = lambda action, target_name: True
        page.resize(900, 700)
        page.show()
        app.processEvents()
        arm = page.screen.document.project.objects[0]
        assert page.replay_row.isVisible() and page.replay_button.text() == "Odtwarzanie"
        live = page.screen.presentation_for(arm)
        assert (live.state, live.commandable) == ("RELEASED", True), "live: the zone is disarmed, the button works"

        # the past: at armed_moment the zone was ARMED - the same present_object() lights the cap
        page.show_moment(armed_moment)
        app.processEvents()
        assert page.replaying is True and page.replay_button.text() == "Na żywo"
        assert page.replay_slider.isEnabled() and page.replay_slider.value() == 45
        past = page.screen.presentation_for(arm)
        assert (past.state, past.live) == ("PRESSED", True), "the cap shows the state of the chosen moment"
        assert past.commandable is False, "but nothing is commandable in the past"
        stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t0 + 45))
        assert page.replay_time.text() == stamp
        assert page.screen.replay_banner_text() == f"ODTWARZANIE {stamp} - sterowanie nieaktywne"
        assert page.status_label.text() == tr("pages.synoptic.replay_status", time=stamp) and "nie przyjmują poleceń" in page.status_label.text()
        assert tags.get_value("Security.Zone.PARTER.State") == ZoneState.DISARMED, "the live tag is untouched"

        # a click on the button in the past: no request, no confirmation, no audit entry
        audits_before = len(audit.entries)
        centre = page.screen._transform.map(QPoint(175, 175))
        QTest.mouseClick(page.screen, Qt.MouseButton.LeftButton, pos=centre)
        app.processEvents()
        page._on_object_clicked(arm, past, None)
        assert len(audit.entries) == audits_before, "a click on the past is not even a request"
        assert manager.get_zone_state("PARTER") == ZoneState.DISARMED
        assert shown == []

        # the slider's ends: the start shows the baseline, the end the present
        page.replay_slider.setValue(0)
        assert page.screen.presentation_for(arm).state == "RELEASED"
        page.replay_slider.setValue(page.replay_slider.maximum())
        assert page.screen.presentation_for(arm).state == "RELEASED" and page.replay_time.text() == time.strftime(
            "%Y-%m-%d %H:%M:%S", time.localtime(now))

        # "Live": the present again, and the button works again
        page.replay_button.setChecked(False)
        app.processEvents()
        assert page.replaying is False and page.replay_button.text() == "Odtwarzanie"
        assert not page.replay_slider.isEnabled() and page.replay_time.text() == ""
        assert page.screen.presentation_for(arm).commandable is True
        page._on_object_clicked(arm, page.screen.presentation_for(arm), None)
        assert manager.get_zone_state("PARTER") in (ZoneState.ARMED, ZoneState.EXIT_DELAY), "live again: the click arms"
        assert tags.get_value("Security.Zone.PARTER.State") in (ZoneState.ARMED, ZoneState.EXIT_DELAY)

        # a dump from the panel: Operator, audited by name, told where the file went
        path = page.dump_black_box()
        assert path and os.path.exists(path) and shown[-1].endswith(path) and "zdarzeń" in shown[-1]
        assert audit.entries[-1][:2] == ("BLACKBOX_DUMP", "Jan Kowalski")
        os.remove(path)
        # a User may look but not dump
        denied = []
        page.access_manager = _Access(AccessLevel.USER)
        page.window().deny_access = lambda level, purpose: denied.append((level, purpose))
        assert page.dump_black_box() == "" and denied == [(AccessLevel.OPERATOR, "Zrzut czarnej skrzynki z ekranu synoptycznego")]
        page.shutdown()
    finally:
        set_language(before)
        box.stop()


def test_a_page_without_a_black_box_hides_the_slider_and_an_empty_box_says_so(app):
    from epw_os.gui.synoptic.page_synoptic import PageSynoptic
    manager, tags, _ = _intrusion(None)
    page = PageSynoptic(tags, project_manager=_Screens([_button()]), apparatus_registry=ApparatusRegistry(),
                        access_manager=_Access(), intrusion_manager=manager)
    page.show()
    app.processEvents()
    assert page.replay_row.isHidden() and page.replaying is False
    page.shutdown()
    box = BlackBox(tags.event_bus, tags, clock=Clock())
    box.start()                                       # a span of zero seconds: nothing to slide over
    before = get_language()
    set_language("pl")
    try:
        page = PageSynoptic(tags, project_manager=_Screens([_button()]), apparatus_registry=ApparatusRegistry(),
                            access_manager=_Access(), intrusion_manager=manager, black_box=box)
        page.show()
        app.processEvents()
        page.replay_button.setChecked(True)
        assert page.replay_button.isChecked() is False and page.replaying is False
        assert page.status_label.text() == "Czarna skrzynka nie ma jeszcze zapisu do odtworzenia."
        page.shutdown()
    finally:
        set_language(before)
        box.stop()


# --- 6. the REST API ------------------------------------------------------------------------------

def test_the_api_answers_with_the_same_snapshot_and_refuses_the_anonymous_and_the_unprivileged(tmp_path):
    from fastapi.testclient import TestClient
    from epw_os.backend.api import app
    from epw_os.backend.deps import _require_operator, _require_reader
    from epw_os.tests.test_api import _make_authed_core_and_tokens
    core, tokens = _make_authed_core_and_tokens(str(tmp_path))
    clock = Clock()
    core.black_box = BlackBox(core.tag_manager.event_bus, core.tag_manager, audit_logger=core.audit_logger,
                              directory=str(tmp_path / "blackbox"), clock=clock)
    core.black_box.start()
    t0 = clock.now
    first_entry = core.tag_manager.list_tags()[0]
    name = getattr(first_entry, "name", first_entry)
    tag = core.tag_manager.get_tag(name)
    first = tag.value
    changed = (not first) if isinstance(first, bool) else (str(first) + "x" if isinstance(first, str) else (first or 0) + 1)
    clock.tick(10); core.tag_manager.update_tag(name, changed)
    app.state.core = core
    anonymous = TestClient(app)
    for method, path in (("GET", "/api/v1/blackbox"), ("GET", f"/api/v1/blackbox/state?at={t0}"), ("POST", "/api/v1/blackbox/dump")):
        assert anonymous.request(method, path).status_code == 401, f"anonymous {method} {path}"
    client = TestClient(app, headers={"Authorization": f"Bearer {tokens['Operator']}"})
    status = client.get("/api/v1/blackbox").json()
    assert status["running"] is True and status["events"] == 1 and status["span"] == [t0, t0 + 10]
    assert status["directory"] == str(tmp_path / "blackbox") and status["files"] == []
    past = client.get("/api/v1/blackbox/state", params={"at": t0 + 5}).json()
    assert past["at"] == t0 + 5 and past["tags"][name]["value"] == first
    assert past["tags"] == core.black_box.state_at(t0 + 5).as_dict(), "the API and the panel read one snapshot"
    latest = client.get("/api/v1/blackbox/state").json()
    assert latest["at"] == t0 + 10 and latest["tags"][name]["value"] == changed and latest["tags"][name]["timestamp"] == t0 + 10
    dumped = client.post("/api/v1/blackbox/dump").json()
    assert os.path.exists(dumped["path"]) and dumped["files"] == [dumped["file"]] and dumped["dumps"] == 1
    assert ("BLACKBOX_DUMP", "API:Operator") == core.audit_logger.entries[-1][:2]
    # the dump needs an Operator, the reads a reader - by the route table, not by a test's good will
    guards = {}
    for route in app.routes:
        if getattr(route, "path", "").startswith("/api/v1/blackbox"):
            guards[(route.path, tuple(sorted(route.methods)))] = {d.call for d in route.dependant.dependencies}
    assert _require_operator in guards[("/api/v1/blackbox/dump", ("POST",))]
    assert _require_reader in guards[("/api/v1/blackbox", ("GET",))] and _require_reader in guards[("/api/v1/blackbox/state", ("GET",))]
    # a core without a box
    core.black_box = None
    assert client.get("/api/v1/blackbox").status_code == 404


def test_the_texts_exist_in_both_languages_and_the_help_explains_the_replay():
    before = get_language()
    try:
        for code, words in (("pl", ("Odtwarzanie", "Na żywo", "sterowanie nieaktywne")), ("en", ("Replay", "Live", "controls inactive"))):
            set_language(code)
            assert tr("pages.synoptic.replay_button") == words[0] and tr("pages.synoptic.replay_live") == words[1]
            assert words[2] in tr("pages.synoptic.replay_banner", time="T")
            for key in ("replay_dump", "replay_status", "replay_empty", "replay_dumped", "replay_dump_failed", "replay_access_purpose"):
                assert tr(f"pages.synoptic.{key}", time="T", events=1, path="p", reason="r") != f"pages.synoptic.{key}"
    finally:
        set_language(before)
    help_dir = _REPO_ROOT / "runtime" / "epw_os" / "help"
    pl = (help_dir / "pl" / "mv_synoptic.md").read_text(encoding="utf-8")
    en = (help_dir / "en" / "mv_synoptic.md").read_text(encoding="utf-8")
    assert "## Odtwarzanie (czarna skrzynka)" in pl and "nie przyjmują poleceń" in pl and "blackbox/" in pl
    assert "## Replay (the black box)" in en and "take no commands" in en and "blackbox/" in en
