"""Etap C, "pięć płytek": co operator widzi, gdy alarmem rządzi moduł.

Dwie rzeczy mają być na ekranie ZAWSZE, nie w podstronie: co jest teraz
zablokowane i czy w ogóle rozmawiamy z modułem. Brak odpowiedzi znaczy
„nie wiem", nigdy „spokój" — i to jest sprawdzane na prawdziwej stronie,
nie na samej logice.
"""
import pytest

from epw_os.core.intrusion_manager import ZoneState
from epw_os.core.sec_module_authority import SecModuleAuthority
from epw_os.core.tag_manager import TagManager
from epw_os.core.events import EventBus
from epw_os.gui.pages.page_intrusion import PageIntrusionOverview
from epw_os.i18n import tr
from gui_smoke._mocks import PageMockAccessManager

from shared import module_catalog as MC


class FakeIntrusion:
    """Tylko ta część IntrusionManagera, którą ta strona czyta."""

    sec_authority = None

    def get_zones(self): return [{"id": "PARTER", "name": "Parter"}]
    def get_lines(self): return []
    def get_zone_state(self, zone_id): return ZoneState.DISARMED
    def get_zone_arm_mode(self, zone_id): return "FULL"
    def get_countdown_remaining(self, zone_id): return 0
    def get_alarm_memory(self, zone_id): return {"active": False}
    def is_walk_test_active(self, zone_id): return False
    def get_walk_test_status(self, zone_id): return {}
    def siren_active(self): return False


def _image(state=MC.SEC_SYSTEM_DISARMED, bypass_low=0, warmup=0):
    words = {
        MC.IMAGE_SEC_SYSTEM_STATE: state,
        MC.IMAGE_SEC_ALARM_FLAGS: 0,
        MC.IMAGE_SEC_BYPASS_LOW: bypass_low,
        MC.IMAGE_SEC_BYPASS_HIGH: 0,
        MC.IMAGE_SEC_WARMUP_REMAINING: warmup,
    }
    for line in range(1, MC.SEC_LINE_COUNT + 1):
        words[MC.IMAGE_SEC_LINE_STATE_BASE + line - 1] = MC.SEC_STATE_SECURE
    return words


@pytest.fixture
def authority():
    tags = TagManager(EventBus())
    authority = SecModuleAuthority(tags, "SEC1", zone_numbers={"PARTER": 1}, line_numbers={})
    authority.register_tags()
    return authority


def _page(qapp, authority=None, intrusion=None):
    page = PageIntrusionOverview(intrusion or FakeIntrusion(), PageMockAccessManager(),
                                 sec_authority=authority)
    page.window().request_access = lambda level: True
    page.refresh()
    return page


def _shown(label):
    """`isVisible()` is False for every widget whose window was never
    shown, so it would pass this file's assertions for the wrong reason.
    `isVisibleTo(parent)` asks the only question that matters here: was
    this label hidden ON PURPOSE?"""
    return label.isVisibleTo(label.parentWidget())


def test_without_an_ada_sec_module_the_strip_is_not_there_at_all(qapp):
    """Projekt bez tej karty działa jak dotąd — żadnego nowego paska."""
    page = _page(qapp)
    assert _shown(page.lbl_module) is False
    assert _shown(page.lbl_bypass) is False


def test_the_bypass_list_is_on_screen_at_all_times_not_behind_a_subpage(qapp, authority):
    authority.apply_module_image(_image(bypass_low=0b1010))
    page = _page(qapp, authority)
    assert _shown(page.lbl_bypass) is True
    assert "2" in page.lbl_bypass.text() and "4" in page.lbl_bypass.text()


def test_with_nothing_bypassed_the_list_says_so_rather_than_disappearing(qapp, authority):
    """Pusty pasek i brak paska to dwie różne wiadomości — operator ma
    widzieć „brak blokad", a nie puste miejsce, które można wziąć za
    nieodświeżony ekran."""
    authority.apply_module_image(_image())
    page = _page(qapp, authority)
    assert _shown(page.lbl_bypass) is True
    assert page.lbl_bypass.text() == tr("pages.intrusion.bypass_none")


def test_a_lost_link_says_the_state_is_unknown_and_does_not_blank_the_strip(qapp, authority):
    authority.apply_module_image(_image(state=MC.SEC_SYSTEM_ARMED, bypass_low=0b1))
    authority.mark_link_lost("timeout")
    page = _page(qapp, authority)

    assert _shown(page.lbl_module) is True, (
        "ukrycie paska przy utracie łączności zamienia 'nie widzę systemu' w puste miejsce")
    assert page.lbl_module.text() == tr("pages.intrusion.module_no_link")
    # Ostatnio znane blokady zostają, ale JAWNIE opisane jako nieaktualne.
    assert _shown(page.lbl_bypass) is True
    assert "1" in page.lbl_bypass.text()
    assert page.lbl_bypass.text() != tr("pages.intrusion.bypass_list", lines="1"), (
        "nieaktualna lista nie może być pokazana jako bieżąca")


def test_the_module_state_shown_is_the_module_s_own_word(qapp, authority):
    authority.apply_module_image(_image(state=MC.SEC_SYSTEM_ARMED))
    page = _page(qapp, authority)
    assert page.lbl_module.text() == tr("pages.intrusion.module_state", state="ARMED")


def test_the_detector_warmup_is_shown_as_a_state_not_as_silence(qapp, authority):
    authority.apply_module_image(_image(warmup=37))
    page = _page(qapp, authority)
    assert "37" in page.lbl_module.text()


def test_the_strip_is_also_found_through_the_manager_when_the_page_was_not_given_one(qapp, authority):
    """EPWCore wiesza autorytet na menedżerze — strona ma go stamtąd wziąć."""
    intrusion = FakeIntrusion()
    intrusion.sec_authority = authority
    authority.apply_module_image(_image(bypass_low=0b1))
    page = _page(qapp, intrusion=intrusion)
    assert _shown(page.lbl_bypass) is True
    assert "1" in page.lbl_bypass.text()
