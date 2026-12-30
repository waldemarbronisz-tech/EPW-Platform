"""Etap A: the topology tree, built from the project.

The System Topology page used to draw a fixed tree - ENTRY GATE, EPW
Controller, ELA-01, ADA-01, EPM-01 - written into the page's own
constructor. It was the same four nodes on every installation, named
after hardware the project need not contain, and it could not show a
card the project DID contain.

The project already knows how the modules hang together: every card has
an id, a model, a Modbus unit id and a bus. That is a topology. So this
builds one from those, and nothing else:

    EPW CORE
    |- MAGISTRALA A
    |  |- ADA1    ADA-16    adres 3
    |  '- KARIS1  KARIS-8   adres 5
    '- MAGISTRALA B
       '- SEC1    (model)   adres 2

NOTHING HERE INVENTS A NAME. A card whose model this build does not know
shows the model string the project holds, verbatim, and is marked
unknown so the page can say so - never "ADA-01" because the id looked
like an ADA.

Pure: no Qt, no tags, no project manager. It takes the list of device
records the runtime already keeps (ProjectManager.config["devices"]) and
returns records. That is what makes it testable without building a
window, which is the point - the old tree could only be checked by
looking at it.
"""
from dataclasses import dataclass, field
from typing import Optional

# The compute node. Not "Orange Pi", not "Raspberry Pi": the firmware
# rules, and swapping the computer inside the cabinet must not rename
# anybody's screens.
CORE_NODE_NAME = "EPW CORE"

BUS_A = "A"
BUS_B = "B"


@dataclass(frozen=True)
class CardNode:
    """One physical module, as the project describes it."""
    card_id: str
    model: str
    unit_id: Optional[int]
    bus: str
    known_model: bool
    channel_kinds: tuple = ()          # (("DI", 16), ("DO", 16)) - as declared

    def label(self) -> str:
        """What the tree shows. The id first, because that is what the
        engineer wired and labelled; then the model, then the address.

        A missing address says so rather than showing nothing - a card
        with no unit id is not addressed yet, and that is worth seeing on
        the diagram, not worth hiding."""
        address = f"adres {self.unit_id}" if self.unit_id is not None else "bez adresu"
        model = self.model or "?"
        return f"{self.card_id}    {model}    {address}"

    # shared/project_format.py's Card and ProjectManager.config["devices"]
    # both call these two fields `id` and `modbus_unit_id`. The device
    # network view reads ONE shape, so the odd name out is this one -
    # aliased here rather than teaching the view two spellings, which is
    # how a reader starts quietly missing one of them.
    @property
    def id(self) -> str:
        return self.card_id

    @property
    def modbus_unit_id(self):
        return self.unit_id


@dataclass(frozen=True)
class BusNode:
    bus: str
    cards: tuple = ()

    def label(self) -> str:
        return f"MAGISTRALA {self.bus}"


@dataclass
class Topology:
    core_name: str = CORE_NODE_NAME
    buses: list = field(default_factory=list)

    def all_cards(self) -> list:
        return [card for bus in self.buses for card in bus.cards]

    def card(self, card_id: str):
        for found in self.all_cards():
            if found.card_id == card_id:
                return found
        return None


def _is_known_model(model: str) -> bool:
    try:
        from shared import module_catalog
        return module_catalog.is_catalog_model(model)
    except Exception:                                   # noqa: BLE001
        # The catalogue not importing is not a reason to invent an
        # answer: an unknown model shows its own string either way.
        return False


def build_topology(devices) -> Topology:
    """A Topology from ProjectManager.config["devices"].

    That list holds one entry per (card, channel kind), because
    TagManager wants it flat - a module with DI and AI appears twice.
    One row of the tree is one MODULE, so the entries are folded back
    together by id, keeping every kind it declared.

    An empty project gives a Topology with no buses at all. That is the
    correct picture of a controller with no cards, and it is not the
    same thing as four default devices.
    """
    by_id = {}
    order = []
    for entry in devices or []:
        if not isinstance(entry, dict):
            continue
        card_id = str(entry.get("id") or "").strip()
        if not card_id:
            continue
        bus = str(entry.get("bus") or BUS_A).upper()
        if card_id not in by_id:
            by_id[card_id] = {
                "model": str(entry.get("model") or "").strip(),
                "unit_id": entry.get("modbus_unit_id"),
                "bus": bus,
                "kinds": [],
            }
            order.append(card_id)
        kind = entry.get("kind")
        if kind:
            by_id[card_id]["kinds"].append((str(kind), int(entry.get("channels") or 0)))

    buses = {}
    for card_id in order:
        record = by_id[card_id]
        node = CardNode(
            card_id=card_id,
            model=record["model"],
            unit_id=record["unit_id"],
            bus=record["bus"],
            known_model=_is_known_model(record["model"]),
            channel_kinds=tuple(record["kinds"]),
        )
        buses.setdefault(node.bus, []).append(node)

    return Topology(buses=[BusNode(bus=bus, cards=tuple(buses[bus])) for bus in sorted(buses)])
