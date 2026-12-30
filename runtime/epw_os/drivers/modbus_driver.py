"""Modbus I/O driver (punkt 2 / luka 6: "Modbus driver in runtime").

The controller reaches every ELA/ADA/EPM/ADA-16/KARIS-8 module over its
RS-485 buses (projekt.epw's `modbus_bus` = bus A and, since CORE01 rev.
D, `modbus_bus_b` = bus B; or TCP to a gateway), each card answering
under its own `modbus_unit_id` on its own bus. ONE ModbusDriver instance
serves ONE bus: its own transport, its own client, its own polling
thread, so a fault on one bus (unplugged, all cards silent, a port that
cannot be opened) never slows or stops the other. EPWCore builds one
instance per configured bus and registers them under DRIVER_ID (bus A)
and DRIVER_ID_B (bus B); everything above the driver layer (TagManager,
CommandManager, the pages) only sees BaseDriver's neutral interface.

Address mapping of the cards of the first generation (the standard one
for discrete I/O modules; channel n of a card is address n-1 on the
unit):

    DI  <card>.DI.n   read  FC2 (discrete inputs)
    DO  <card>.DO.n   write FC5 (single coil), read back FC1 (coils)
    AI  <card>.AI.n   read  FC4 (input registers)   - the RAW register
                      value; analog_scaling.py turns it into engineering
                      units exactly as it does for the simulator's raw
                      values
    AO  <card>.AO.n   write FC6 (single holding register)

The modules of the CORE01 generation (shared/module_catalog.py: ADA-16,
KARIS-8 - models known by name, never guessed from a prefix) are read
with ONE FC4 request per cycle, their IMAGE block: inputs, measured
outputs, analog values with their status, the status word and the
checksum of the settings the module runs with. Their supply voltages are
read every few seconds, their identity (IDENT) when they (re)appear on
the bus. Their settings are DERIVED from the project (module_catalog.
settings_words()), sent, committed, read back and compared whenever the
module's checksum differs from the project's - a module that lost them
(a replaced board, a factory reset) gets them again by itself. A module
that answers a block with a Modbus exception does not have it: the
driver falls back to the first-generation reads for that card. Outputs
are written as before: FC5, only on a change - a controller restart
writes no output image and so switches nothing.

A card that stays silent is asked less and less often (the interval
doubles up to `silent_retry_max_s`, a few seconds), so a dead module
costs one short timeout every few seconds instead of a full timeout
every cycle; its return is noticed on the next attempt by itself.
Response timeouts: TCP as before (`timeout_s`); RTU `rtu_timeout_ms`
(50 ms) plus the time the frame itself takes on the wire at the bus's
baud rate.

A card with no `modbus_unit_id` is not polled at all (logged once at
configure time) - "not configured" is reported, never guessed.

Framing and the PDUs are implemented here with the standard library
only - no new dependency. A TCP bus needs nothing else; an RTU bus needs
the serial port, which Python cannot open without pyserial: that import
is optional, and a controller without it gets a clear startup issue
("install pyserial") instead of a crash. Errors on the bus are counted
per card in CommDiagnostics (the Bus Diagnostics page) and never stop
the poll loop - a cable unplugged at boot is retried, the same as one
unplugged later.
"""
import socket
import struct
import sys
import threading
import time
from pathlib import Path

from epw_os.core.comm_diagnostics import (CommDiagnostics, ERROR_CRC, ERROR_INVALID_RESPONSE,
                                          ERROR_TIMEOUT)
from epw_os.core.logging import log
from epw_os.drivers.base_driver import BaseDriver

# shared/module_catalog.py lives in the repository root, next to shared/
# project_format.py - appended, never inserted first, the way core/
# logic_runtime.py reaches shared.logic (see its own comment).
_REPO_ROOT = str(Path(__file__).resolve().parents[3])
if _REPO_ROOT not in sys.path:
    sys.path.append(_REPO_ROOT)

from shared import module_catalog as MC  # noqa: E402

DRIVER_ID = "MODBUS_DRIVER"          # bus A
DRIVER_ID_B = "MODBUS_DRIVER_B"      # bus B
DRIVER_IDS = {"A": DRIVER_ID, "B": DRIVER_ID_B}

FC_READ_COILS = 1
FC_READ_DISCRETE_INPUTS = 2
FC_READ_HOLDING_REGISTERS = 3
FC_READ_INPUT_REGISTERS = 4
FC_WRITE_SINGLE_COIL = 5
FC_WRITE_SINGLE_REGISTER = 6
FC_WRITE_MULTIPLE_REGISTERS = 16

MODBUS_EXCEPTIONS = {
    1: "ILLEGAL_FUNCTION", 2: "ILLEGAL_DATA_ADDRESS", 3: "ILLEGAL_DATA_VALUE", 4: "SLAVE_DEVICE_FAILURE",
    5: "ACKNOWLEDGE", 6: "SLAVE_DEVICE_BUSY", 8: "MEMORY_PARITY_ERROR", 10: "GATEWAY_PATH_UNAVAILABLE",
    11: "GATEWAY_TARGET_FAILED_TO_RESPOND",
}


def driver_id_for_bus(bus_name: str) -> str:
    return DRIVER_IDS.get(str(bus_name or "A").upper(), DRIVER_ID)


class ModbusError(Exception):
    """One failed exchange. `kind` is a comm_diagnostics error type
    (TIMEOUT / CRC / INVALID_RESPONSE) so the Bus Diagnostics page can
    count it without knowing anything Modbus-specific. `exception_code`
    is set when the DEVICE answered with a Modbus exception - it is on
    the bus and said no, which is not a communication failure."""

    def __init__(self, kind: str, message: str, exception_code: int = None):
        super().__init__(message)
        self.kind = kind
        self.exception_code = exception_code

    @property
    def is_exception(self) -> bool:
        return self.exception_code is not None

    @property
    def is_missing_block(self) -> bool:
        """The device answered "I do not have that" - ILLEGAL_FUNCTION /
        ILLEGAL_DATA_ADDRESS / ILLEGAL_DATA_VALUE. A firmware without the
        block. ACKNOWLEDGE / SLAVE_DEVICE_BUSY / SLAVE_DEVICE_FAILURE and
        the gateway codes are transient and say nothing about the map
        (review 912dcba, point 9)."""
        return self.exception_code in (1, 2, 3)


class TransportUnavailable(Exception):
    """The bus cannot be opened on this controller at all (an RTU bus
    without pyserial installed, an unknown transport name) - a
    configuration fact worth a startup issue, unlike a cable that is
    merely unplugged right now."""


# --- framing (pure functions, no I/O) -------------------------------------------------

def crc16(data: bytes) -> int:
    """Modbus RTU CRC-16 (polynomial 0xA001 reflected, init 0xFFFF)."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
    return crc


def build_rtu_frame(unit: int, pdu: bytes) -> bytes:
    body = bytes([unit]) + pdu
    return body + struct.pack("<H", crc16(body))  # CRC low byte first, per the spec


def parse_rtu_frame(frame: bytes) -> tuple:
    """(unit, pdu) - raises ModbusError(CRC) on a bad checksum."""
    if len(frame) < 4:
        raise ModbusError(ERROR_INVALID_RESPONSE, f"RTU frame too short ({len(frame)} bytes)")
    body, (crc,) = frame[:-2], struct.unpack("<H", frame[-2:])
    if crc16(body) != crc:
        raise ModbusError(ERROR_CRC, "RTU CRC mismatch")
    return body[0], body[1:]


def build_tcp_frame(transaction_id: int, unit: int, pdu: bytes) -> bytes:
    return struct.pack(">HHHB", transaction_id & 0xFFFF, 0, len(pdu) + 1, unit) + pdu


def rtu_response_length(head: bytes) -> int:
    """Total RTU frame length once its first three bytes (unit, function,
    third byte) are known - how many bytes to wait for on the wire."""
    function, third = head[1], head[2]
    if function & 0x80:
        return 5
    if function in (FC_READ_COILS, FC_READ_DISCRETE_INPUTS, FC_READ_HOLDING_REGISTERS, FC_READ_INPUT_REGISTERS):
        return 3 + third + 2
    if function in (FC_WRITE_SINGLE_COIL, FC_WRITE_SINGLE_REGISTER, 15, FC_WRITE_MULTIPLE_REGISTERS):
        return 8
    raise ModbusError(ERROR_INVALID_RESPONSE, f"Unexpected function code {function} in response")


def pdu_read(function: int, start: int, count: int) -> bytes:
    return struct.pack(">BHH", function, start, count)


def pdu_write_coil(address: int, value: bool) -> bytes:
    return struct.pack(">BHH", FC_WRITE_SINGLE_COIL, address, 0xFF00 if value else 0x0000)


def pdu_write_register(address: int, value: int) -> bytes:
    return struct.pack(">BHH", FC_WRITE_SINGLE_REGISTER, address, value & 0xFFFF)


def pdu_write_registers(start: int, values) -> bytes:
    values = [int(v) & 0xFFFF for v in values]
    return struct.pack(">BHHB", FC_WRITE_MULTIPLE_REGISTERS, start, len(values), 2 * len(values)) + struct.pack(
        ">" + "H" * len(values), *values)


def check_response(request_pdu: bytes, response_pdu: bytes) -> bytes:
    """The response PDU for `request_pdu`, or ModbusError for an
    exception reply / a reply to a different function."""
    if not response_pdu:
        raise ModbusError(ERROR_INVALID_RESPONSE, "Empty response PDU")
    function = request_pdu[0]
    if response_pdu[0] == (function | 0x80):
        code = response_pdu[1] if len(response_pdu) > 1 else 0
        raise ModbusError(ERROR_INVALID_RESPONSE,
                          f"Modbus exception {code} ({MODBUS_EXCEPTIONS.get(code, 'UNKNOWN')}) to function {function}",
                          exception_code=code)
    if response_pdu[0] != function:
        raise ModbusError(ERROR_INVALID_RESPONSE, f"Response function {response_pdu[0]} does not match request {function}")
    return response_pdu


def unpack_bits(response_pdu: bytes, count: int) -> list:
    """FC1/FC2 reply -> [bool] * count (LSB of the first byte = first channel)."""
    if len(response_pdu) < 2 or len(response_pdu) < 2 + response_pdu[1]:
        raise ModbusError(ERROR_INVALID_RESPONSE, "Truncated bit response")
    byte_count = response_pdu[1]
    if byte_count < (count + 7) // 8:
        raise ModbusError(ERROR_INVALID_RESPONSE, f"Bit response carries {byte_count} bytes, {count} bits needed")
    payload = response_pdu[2:2 + byte_count]
    return [bool((payload[i // 8] >> (i % 8)) & 1) for i in range(count)]


def unpack_registers(response_pdu: bytes, count: int, signed: bool = False) -> list:
    """FC3/FC4 reply -> [int] * count (big-endian 16-bit)."""
    if len(response_pdu) < 2 or len(response_pdu) < 2 + response_pdu[1]:
        raise ModbusError(ERROR_INVALID_RESPONSE, "Truncated register response")
    byte_count = response_pdu[1]
    if byte_count < 2 * count:
        raise ModbusError(ERROR_INVALID_RESPONSE, f"Register response carries {byte_count} bytes, {count} registers needed")
    fmt = ">" + ("h" if signed else "H") * count
    return list(struct.unpack(fmt, response_pdu[2:2 + 2 * count]))


def word_bits(word: int, count: int) -> list:
    """A 16-bit register -> [bool] * count, bit 0 first (DI 1 = bit 0)."""
    return [bool((int(word) >> i) & 1) for i in range(count)]


# --- transports ------------------------------------------------------------------------

class TcpTransport:
    """Modbus TCP over a plain socket (a gateway, or a module with its
    own Ethernet port). Opens lazily, drops the socket on any error so
    the next exchange reconnects."""

    def __init__(self, host: str, port: int = 502, timeout: float = 1.0):
        self.host, self.port, self.timeout = host, int(port), float(timeout)
        self._sock = None
        self._transaction = 0

    @property
    def is_open(self) -> bool:
        return self._sock is not None

    def open(self):
        if self._sock is None:
            self._sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
            self._sock.settimeout(self.timeout)

    def close(self):
        if self._sock is not None:
            try:
                self._sock.close()
            finally:
                self._sock = None

    def _recv_exact(self, n: int) -> bytes:
        chunks = b""
        while len(chunks) < n:
            part = self._sock.recv(n - len(chunks))
            if not part:
                raise ModbusError(ERROR_INVALID_RESPONSE, "Connection closed by the remote side")
            chunks += part
        return chunks

    def exchange(self, unit: int, pdu: bytes) -> bytes:
        try:
            self.open()
            self._transaction = (self._transaction + 1) & 0xFFFF
            self._sock.sendall(build_tcp_frame(self._transaction, unit, pdu))
            header = self._recv_exact(7)
            transaction, protocol, length, reply_unit = struct.unpack(">HHHB", header)
            if protocol != 0 or length < 2:
                raise ModbusError(ERROR_INVALID_RESPONSE, "Malformed MBAP header")
            reply = self._recv_exact(length - 1)
            if transaction != self._transaction:
                raise ModbusError(ERROR_INVALID_RESPONSE, "Transaction id mismatch")
            if reply_unit != unit:
                raise ModbusError(ERROR_INVALID_RESPONSE, f"Reply from unit {reply_unit}, expected {unit}")
            return reply
        except socket.timeout as e:
            self.close()
            raise ModbusError(ERROR_TIMEOUT, f"Timeout talking to unit {unit}") from e
        except (OSError, ConnectionError) as e:
            self.close()
            raise ModbusError(ERROR_TIMEOUT, f"{self.host}:{self.port} unreachable: {e}") from e
        except ModbusError:
            self.close()
            raise


class SerialTransport:
    """Modbus RTU on a serial port through pyserial - imported only here,
    only when an RTU bus is configured, so a controller without it still
    starts (TransportUnavailable says what to install).

    `response_timeout`: how long the module may take to START answering
    (the CORE01 modules: ~50 ms); on top of it comes the time the request
    and the reply themselves occupy the wire at this baud rate, computed
    per exchange - a 36-register block at 9600 baud is not the same wait
    as a coil echo at 115200. `timeout` is only the upper bound used
    while opening the port."""

    def __init__(self, port: str, baud_rate: int = 9600, parity: str = "N", data_bits: int = 8, stop_bits: int = 1,
                 timeout: float = 1.0, response_timeout: float = None):
        try:
            import serial  # noqa: F401 - optional dependency, checked here on purpose
        except ImportError as e:
            raise TransportUnavailable("Modbus RTU needs the pyserial package (pip install pyserial).") from e
        self._serial_module = serial
        self.port, self.baud_rate, self.parity = port, int(baud_rate), (parity or "N")[0].upper()
        self.data_bits, self.stop_bits, self.timeout = int(data_bits), int(stop_bits), float(timeout)
        self.response_timeout = float(timeout if response_timeout is None else response_timeout)
        self._port = None

    @property
    def is_open(self) -> bool:
        return self._port is not None

    @property
    def char_time_s(self) -> float:
        """One character on the wire: start bit, data bits, a parity bit
        when used, stop bit(s)."""
        bits = 1 + self.data_bits + (1 if self.parity != "N" else 0) + self.stop_bits
        return bits / float(self.baud_rate or 9600)

    def open(self):
        if self._port is None:
            serial = self._serial_module
            parity = {"N": serial.PARITY_NONE, "E": serial.PARITY_EVEN, "O": serial.PARITY_ODD}.get(
                self.parity, serial.PARITY_NONE)
            self._port = serial.Serial(port=self.port, baudrate=self.baud_rate, bytesize=self.data_bits,
                                       parity=parity, stopbits=self.stop_bits, timeout=self.timeout)

    def close(self):
        if self._port is not None:
            try:
                self._port.close()
            finally:
                self._port = None

    def _read_exact(self, n: int, wait_s: float) -> bytes:
        self._port.timeout = max(0.005, wait_s)
        data = self._port.read(n)
        if len(data) < n:
            raise ModbusError(ERROR_TIMEOUT, f"Timeout: {len(data)} of {n} bytes received")
        return data

    def exchange(self, unit: int, pdu: bytes) -> bytes:
        try:
            self.open()
            self._port.reset_input_buffer()
            frame = build_rtu_frame(unit, pdu)
            self._port.write(frame)
            char = self.char_time_s
            # The request has to leave, the module may think for
            # response_timeout, then the first three reply bytes arrive.
            head = self._read_exact(3, self.response_timeout + (len(frame) + 3) * char + 0.005)
            remaining = rtu_response_length(head) - 3
            frame = head + self._read_exact(remaining, (remaining + 2) * char + 0.02)
            reply_unit, reply_pdu = parse_rtu_frame(frame)
            if reply_unit != unit:
                raise ModbusError(ERROR_INVALID_RESPONSE, f"Reply from unit {reply_unit}, expected {unit}")
            return reply_pdu
        except ModbusError:
            raise
        except Exception as e:  # pyserial's own SerialException family
            self.close()
            raise ModbusError(ERROR_TIMEOUT, f"Serial port {self.port}: {e}") from e


def make_transport(bus: dict, timeout: float = 1.0, rtu_timeout: float = None):
    """projekt.epw's `modbus_bus` / `modbus_bus_b` section -> a transport,
    or TransportUnavailable when this controller cannot open that kind
    of bus. `rtu_timeout`: the module's response time on a serial bus
    (SerialTransport.response_timeout); None = the same as `timeout`."""
    transport = str(bus.get("transport") or "RTU").upper()
    if transport == "TCP":
        if not bus.get("host"):
            raise TransportUnavailable("Modbus TCP bus has no host configured.")
        return TcpTransport(bus["host"], bus.get("tcp_port") or 502, timeout=timeout)
    if transport == "RTU":
        if not bus.get("port"):
            raise TransportUnavailable("Modbus RTU bus has no serial port configured.")
        return SerialTransport(bus["port"], bus.get("baud_rate") or 9600, bus.get("parity") or "N",
                               bus.get("data_bits") or 8, bus.get("stop_bits") or 1, timeout=timeout,
                               response_timeout=rtu_timeout)
    raise TransportUnavailable(f"Unknown Modbus transport {transport!r} (RTU or TCP).")


# --- client ------------------------------------------------------------------------------

class ModbusClient:
    """One request/response at a time on one bus (a serial line is
    physically half-duplex; a TCP gateway to RS-485 behaves the same)."""

    def __init__(self, transport, retries: int = 1):
        self.transport = transport
        self.retries = max(0, int(retries))
        self._lock = threading.RLock()

    def _request(self, unit: int, pdu: bytes) -> bytes:
        with self._lock:
            last = None
            for _attempt in range(self.retries + 1):
                try:
                    return check_response(pdu, self.transport.exchange(unit, pdu))
                except ModbusError as e:
                    last = e
                    if e.is_exception:
                        raise  # the device answered; asking again changes nothing
            raise last

    def read_bits(self, unit: int, function: int, start: int, count: int) -> list:
        return unpack_bits(self._request(unit, pdu_read(function, start, count)), count)

    def read_registers(self, unit: int, function: int, start: int, count: int, signed: bool = False) -> list:
        return unpack_registers(self._request(unit, pdu_read(function, start, count)), count, signed)

    def write_coil(self, unit: int, address: int, value: bool):
        self._request(unit, pdu_write_coil(address, value))

    def write_register(self, unit: int, address: int, value: int):
        self._request(unit, pdu_write_register(address, value))

    def write_registers(self, unit: int, start: int, values):
        self._request(unit, pdu_write_registers(start, values))

    def close(self):
        with self._lock:
            self.transport.close()


# --- the driver ---------------------------------------------------------------------------

UNSUPPORTED_BLOCK_RETRY_S = 30.0
DISCOVERY_PROBES_PER_CYCLE = 2
# A TCP gateway answers for a unit id nobody holds with one of these
# (GATEWAY_PATH_UNAVAILABLE / GATEWAY_TARGET_FAILED_TO_RESPOND): for a
# discovery that is silence, not a device.
GATEWAY_NO_DEVICE = (10, 11)

SETTINGS_UNKNOWN, SETTINGS_OK, SETTINGS_MISMATCH = "UNKNOWN", "OK", "MISMATCH"
SETTINGS_UNSUPPORTED, SETTINGS_TYPE_MISMATCH, SETTINGS_NONE = "UNSUPPORTED", "TYPE_MISMATCH", "NONE"

# The tags a CORE01-generation module publishes besides its channels
# (EPWCore creates them from module_tag()/ai_status_tag(); the driver
# fills them).
MODULE_TAG_SUFFIXES = ("Supply24V", "Supply5V", "Supply3V3", "ComAReversed", "ComBReversed", "SettingsOk",
                       "LinkLossState")


def module_tag(card_id: str, suffix: str) -> str:
    return f"Device.{card_id}.{suffix}"


def ai_status_tag(card_id: str, channel: int) -> str:
    return f"Device.{card_id}.AI{channel}.Status"


class ModbusDriver(BaseDriver):
    """Polls the project's cards of ONE bus - see the module docstring
    for the mapping. `configure()` takes projekt.epw's own data
    (ProjectManager.get_modbus_bus()/get_modbus_bus_b(), the flat
    `devices` view, the derived module settings and RGB rules) and the
    controller-local polling settings; `start()` never fails on an
    unplugged bus, only on a bus this controller cannot open at all."""

    def __init__(self, event_bus, bus_name: str = "A", tag_reader=None, sec_request_reader=None):
        self.bus_name = str(bus_name or "A").upper()
        self.driver_id = driver_id_for_bus(self.bus_name)
        super().__init__("ModbusDriver" if self.bus_name == "A" else f"ModbusDriver{self.bus_name}", event_bus)
        self._tag_reader = tag_reader      # callable(tag name) -> value, for tag-driven RGB rules
        # Etap F: callable(card id) -> (code, argument, sequence) of the ADA
        # Secure request being handed over (SecModuleAuthority.outgoing_request)
        self._sec_request_reader = sec_request_reader
        self._thread = None
        self._lock = threading.RLock()
        self._client = None
        self._bus = {}
        self._cards = []       # [{"id", "unit", "kinds": {"DI": n, ...}, "model", "spec"}]
        self._skipped = []     # card ids without a unit id
        self._poll_interval = 0.25
        self._timeout = 1.0
        self._rtu_timeout = 0.05
        self._retries = 1
        self._ai_signed = False
        self._read_back_outputs = True
        self._silent_retry_max = 2.0
        # The end of the last complete polling cycle (monotonic) - what the
        # CORE board's watchdog judges, against max_cycle_s(): a thread
        # that is blocked is still "alive", a stale stamp is not (review
        # 912dcba, point 1).
        self.last_cycle_at = None
        self._started_at = None
        self._diag_interval = 5.0
        self._settings_retry_max = 60.0
        self._modules = {"settings": {}, "rgb": {}}
        self._state = {}       # card_id -> the polling thread's own per-card state
        self._comm_diagnostics = CommDiagnostics()
        self.unavailable_reason = None
        # (card_id, block) -> monotonic time until which the block is not
        # asked for again: a firmware without it answers "illegal address",
        # which is not a communication error.
        self._unsupported_blocks = {}
        self._discovery = None

    # -- configuration -----------------------------------------------------------------

    def configure(self, bus: dict, cards: list, settings: dict = None, modules: dict = None):
        """`cards`: the flat project view entries ({id, kind, channels,
        modbus_unit_id, model, bus}) - one physical card may appear once
        per kind; only the entries of THIS driver's bus (an absent "bus"
        is bus A) are taken. `modules`: {"settings": {card_id: {address:
        value}}, "rgb": {card_id: [rule, ...]}} from the project view.
        Returns the ids of cards that will be polled."""
        settings = settings or {}
        modules = modules or {}
        with self._lock:
            self._bus = dict(bus or {})
            self._poll_interval = max(0.02, float(settings.get("poll_interval_ms", 250)) / 1000.0)
            self._timeout = max(0.05, float(settings.get("timeout_s", 1.0)))
            self._rtu_timeout = max(0.005, float(settings.get("rtu_timeout_ms", 50)) / 1000.0)
            self._retries = int(settings.get("retries", 1))
            self._ai_signed = bool(settings.get("ai_signed", False))
            self._read_back_outputs = bool(settings.get("read_back_outputs", True))
            self._silent_retry_max = max(self._poll_interval, float(settings.get("silent_retry_max_s", 2.0)))
            self._diag_interval = max(0.5, float(settings.get("diag_interval_s", 5.0)))
            self._settings_retry_max = max(1.0, float(settings.get("settings_retry_max_s", 60.0)))
            self._modules = {
                "settings": {str(k): {int(a): int(v) for a, v in (words or {}).items()}
                             for k, words in (modules.get("settings") or {}).items()},
                "rgb": {str(k): list(rules or []) for k, rules in (modules.get("rgb") or {}).items()},
            }
            by_id, order, skipped = {}, [], []
            for entry in cards:
                card_id = entry.get("id")
                kind = entry.get("kind")
                if str(entry.get("bus") or "A").upper() != self.bus_name:
                    continue
                # A card with no channel kind (an EPM meter) is still on
                # the bus for its register blocks (device_blocks.py).
                if not card_id or (kind is not None and kind not in ("DI", "DO", "AI", "AO")):
                    continue
                unit = entry.get("modbus_unit_id")
                if unit is None:
                    if card_id not in skipped:
                        skipped.append(card_id)
                    continue
                if card_id not in by_id:
                    model = entry.get("model") or ""
                    by_id[card_id] = {"id": card_id, "unit": int(unit), "kinds": {}, "model": model,
                                      "spec": MC.module_spec(model)}
                    order.append(card_id)
                if kind is not None:
                    by_id[card_id]["kinds"][kind] = int(entry.get("channels") or 0)
            self._cards = [by_id[i] for i in order]
            self._skipped = skipped
            self._state = {c["id"]: self._fresh_state() for c in self._cards}
            self._client = None
            self.unavailable_reason = None
            try:
                self._client = ModbusClient(make_transport(self._bus, timeout=self._timeout,
                                                           rtu_timeout=self._rtu_timeout), retries=self._retries)
            except TransportUnavailable as e:
                self.unavailable_reason = str(e)
                log.error(f"{self.name}: bus {self.bus_name} cannot be opened on this controller - {e}")
        for card_id in skipped:
            log.warning(f"{self.name}: card {card_id} has no Modbus unit id - not polled.")
        return [c["id"] for c in self._cards]

    @staticmethod
    def _fresh_state() -> dict:
        return {
            "online": False, "backoff": 0.0, "next_poll": 0.0, "failures": 0,
            "legacy": False, "legacy_until": 0.0, "ident": None, "ident_checked": False, "type_mismatch": False,
            "settings_state": SETTINGS_UNKNOWN, "settings_retry_at": 0.0, "settings_retry_s": 2.0,
            "module_crc": None, "status_word": None, "diag_at": 0.0, "voltages": None,
            "rgb_sent": {}, "last_ai": {}, "ai_status": {},
            # Etap H (rozszerzenie): the LED image the module reports (what
            # its LEDs show NOW), and when we last sent it a frame / got
            # one back - the TX/RX indicator on the screen is inferred
            # from these two stamps and says so.
            "image": None, "leds": None, "sent_at": 0.0, "answered_at": 0.0,
        }

    def polled_card_ids(self) -> list:
        with self._lock:
            return [c["id"] for c in self._cards]

    def skipped_card_ids(self) -> list:
        with self._lock:
            return list(self._skipped)

    def bus_state(self) -> dict:
        """What the COMM signals and the watchdog need to know about this
        bus as a whole."""
        with self._lock:
            return {"bus": self.bus_name, "driver_id": self.driver_id,
                    "transport": str(self._bus.get("transport") or "RTU").upper(),
                    "port": self._bus.get("port") or "", "host": self._bus.get("host") or "",
                    "unavailable_reason": self.unavailable_reason, "alive": self.is_alive(),
                    "cards": [c["id"] for c in self._cards]}

    # -- lifecycle --------------------------------------------------------------------

    def start(self):
        super().start()
        self._thread = threading.Thread(target=self._run_loop, daemon=True, name=self.name)
        self._thread.start()
        log.info(f"{self.name} started (bus {self.bus_name}, {self._bus.get('transport', 'RTU')}, "
                 f"{len(self._cards)} card(s) polled).")

    def stop(self):
        super().stop()
        if self._thread:
            self._thread.join(timeout=max(2.0, self._timeout * 3))
        with self._lock:
            if self._client is not None:
                self._client.close()
        log.info(f"{self.name} stopped.")

    def is_alive(self) -> bool:
        return self.is_running and self._thread is not None and self._thread.is_alive()

    # -- liveness for the CORE board's watchdog --------------------------------------------

    def _request_time_s(self) -> float:
        """The longest one request may take: every attempt timing out."""
        transport = str(self._bus.get("transport") or "RTU").upper()
        per_attempt = self._timeout if transport == "TCP" else (self._rtu_timeout + 0.1)
        return per_attempt * (self._retries + 1)

    def max_cycle_s(self) -> float:
        """The longest LEGITIMATE polling cycle: every card asked, every
        request timing out (a silent module is a legitimate state), the
        discovery probes while a sweep runs, the poll interval - with a
        half on top and half a second, so a slow machine never looks
        hung. Beyond this the loop is stuck, whatever its thread says."""
        with self._lock:
            cards = list(self._cards)
            discovering = self._discovery is not None and self._discovery["running"]
            rgb_rules = self._modules["rgb"]
        requests = 0
        for card in cards:
            if card.get("spec") is not None:
                # IDENT, IMAGE, LED image, settings blocks + commit + read-back, voltages, the configured LEDs
                blocks = len(card["spec"].settings_blocks)
                requests += 3 + 2 * blocks + 1 + 1 + min(MC.RGB_COUNT, len(rgb_rules.get(card["id"]) or []))
            else:
                from epw_os.drivers import device_blocks as B
                requests += len([k for k in card["kinds"] if k in ("DI", "DO", "AI")]) + len(B.blocks_for_model(card["model"]))
        if discovering:
            requests += DISCOVERY_PROBES_PER_CYCLE * 2
        return 1.5 * (self._poll_interval + requests * self._request_time_s()) + 0.5

    def is_responsive(self, now: float = None) -> bool:
        """True while the polling loop completes its cycles in time. Before
        the first cycle: measured from start(). Not running: False."""
        if not self.is_running:
            return False
        now = time.monotonic() if now is None else now
        last = self.last_cycle_at if self.last_cycle_at is not None else self._started_at
        if last is None:
            return False
        return now - last <= self.max_cycle_s()

    # -- polling -----------------------------------------------------------------------

    def _run_loop(self):
        self._started_at = time.monotonic()
        while self.is_running:
            cycle_start = time.time()
            with self._lock:
                cards = [dict(c, kinds=dict(c["kinds"])) for c in self._cards]
                client = self._client
            if client is not None:
                for card in cards:
                    if not self.is_running:
                        break
                    state = self._state.get(card["id"])
                    if state is None:
                        continue
                    if state["next_poll"] > time.monotonic():
                        continue
                    self._after_poll(card, state, self.poll_card(card, client))
                self._discovery_step(client)
            elapsed_ms = (time.time() - cycle_start) * 1000.0
            self.last_cycle_at = time.monotonic()
            self.event_bus.emit("driver_scan_cycle", self.name, elapsed_ms)
            remaining = self._poll_interval - (time.time() - cycle_start)
            if remaining > 0:
                time.sleep(remaining)

    def _silent_pause_cap(self, card: dict) -> float:
        """The longest pause between probes of a silent card: silent_retry_
        max_s, but for a module with link-loss handling never more than a
        third of its link-loss time and never more than 2 s - a live
        module that lost a few frames must be reached again well before
        it drops its outputs (review 912dcba, point 14)."""
        cap = self._silent_retry_max
        if card.get("spec") is not None:
            words = self._modules["settings"].get(card["id"]) or {}
            link_loss_s = words.get(MC.SETTINGS_LINK_LOSS, 0) * 0.1
            if link_loss_s > 0:
                cap = min(cap, 2.0, link_loss_s / 3.0)
        return max(self._poll_interval, cap)

    def _after_poll(self, card: dict, state: dict, ok: bool):
        """The silent-card schedule: a card that answered is asked every
        cycle; one that did not is asked after a pause that doubles up to
        _silent_pause_cap(). Its return resets the pause at once."""
        if ok:
            state["online"], state["failures"], state["backoff"], state["next_poll"] = True, 0, 0.0, 0.0
            return
        state["failures"] += 1
        if (state["online"] or state["failures"] == 1) and card.get("spec") is not None \
                and card["spec"].model == MC.MODEL_SEC:
            # Etap F: the alarm module fell silent - its authority (core)
            # drops every tag to BAD quality; "calm" is not an answer.
            self.event_bus.emit("sec_module_link_lost", card["id"], "no answer on the bus")
        if state["online"] or state["failures"] == 1:
            # Whatever we knew about the module may be stale after a
            # power cycle: identity, settings, LEDs - and whether it is a
            # module of this generation at all - are checked again when it
            # answers next.
            state.update(online=False, ident_checked=False, rgb_sent={}, settings_retry_at=0.0,
                         legacy=False, legacy_until=0.0)
            if state["settings_state"] == SETTINGS_UNSUPPORTED:
                state["settings_state"] = SETTINGS_UNKNOWN
        state["backoff"] = min(self._silent_pause_cap(card), max(self._poll_interval, state["backoff"] * 2))
        state["next_poll"] = time.monotonic() + state["backoff"]

    def poll_card(self, card: dict, client=None) -> bool:
        """One poll of one card - every kind it has, in one go. Emits
        the tag updates and the comm heartbeat; on any failure counts the
        error and withholds the heartbeat. Returns success."""
        client = client or self._client
        card_id, unit = card["id"], card["unit"]
        state = self._state.setdefault(card_id, self._fresh_state())
        from epw_os.core.addressing import format_address
        updates, blocks = [], []
        self._comm_diagnostics.record_frame_sent(card_id)
        state["sent_at"] = time.monotonic()
        t0 = time.perf_counter()
        try:
            handled = False
            if card.get("spec") is not None and state["legacy"] and time.monotonic() >= state["legacy_until"]:
                # A "legacy" verdict is never final (review 912dcba, point
                # 9): after UNSUPPORTED_BLOCK_RETRY_S the module is asked
                # again whether it is one of ours.
                state.update(legacy=False, ident_checked=False)
                if state["settings_state"] == SETTINGS_UNSUPPORTED:
                    state["settings_state"] = SETTINGS_UNKNOWN
            if card.get("spec") is not None and not state["legacy"]:
                result = self._poll_module(card, state, client)
                if result is not None:
                    updates, blocks = result, []
                    handled = True
            if not handled:
                for kind, count in card["kinds"].items():
                    if count <= 0:
                        continue
                    if kind == "DI":
                        values = client.read_bits(unit, FC_READ_DISCRETE_INPUTS, 0, count)
                    elif kind == "DO":
                        if not self._read_back_outputs:
                            continue
                        values = client.read_bits(unit, FC_READ_COILS, 0, count)
                    elif kind == "AI":
                        values = client.read_registers(unit, FC_READ_INPUT_REGISTERS, 0, count, self._ai_signed)
                    else:
                        continue  # AO: write-only
                    updates.extend((format_address(card_id, kind, n + 1), value, "GOOD")
                                   for n, value in enumerate(values))
                blocks = self._read_blocks(card, client)
        except ModbusError as e:
            # No heartbeat this cycle: DeviceManager's watchdog flips the
            # card to COMM_FAILURE by itself (the same path a stalled
            # simulator takes); the tags keep their last value.
            self._comm_diagnostics.record_error(card_id, e.kind, str(e))
            log.debug(f"{self.name}: card {card_id} (unit {unit}) - {e}")
            return False
        self._comm_diagnostics.record_success(card_id, (time.perf_counter() - t0) * 1000.0)
        for tag_name, value, quality in updates:
            self.event_bus.emit("driver_update", tag_name, value, quality)
        for block, values in blocks:
            self.event_bus.emit("device_block_read", card_id, block, values)
        self.event_bus.emit("driver_comm_ok", card_id)
        return True

    def _read_blocks(self, card: dict, client) -> list:
        """The register blocks the card's model carries (device_blocks.py):
        PROT on an ADA, POWER on an EPM, DIAG on every first-generation
        card. A Modbus exception (illegal address - a firmware without
        the block) marks the block unsupported for a while and is not a
        comm error; a timeout or CRC error is, and propagates like a
        channel read's."""
        from epw_os.drivers import device_blocks as B
        out = []
        now = time.monotonic()
        for block in B.blocks_for_model(card.get("model", "")):
            until = self._unsupported_blocks.get((card["id"], block), 0.0)
            if until > now:
                continue
            start, count = B.BLOCK_RANGES[block]
            try:
                values = client.read_registers(card["unit"], B.FC_READ_INPUT_REGISTERS, start, count)
            except ModbusError as e:
                if e.is_missing_block:
                    self._unsupported_blocks[(card["id"], block)] = now + UNSUPPORTED_BLOCK_RETRY_S
                    log.info(f"{self.name}: card {card['id']} has no {block} block ({e}) - not asked again for "
                             f"{UNSUPPORTED_BLOCK_RETRY_S:.0f} s.")
                    continue
                raise
            out.append((block, values))
        return out

    # -- the CORE01-generation modules (shared/module_catalog.py) -----------------------------

    def _poll_module(self, card: dict, state: dict, client):
        """One cycle of an ADA-16 / KARIS-8: IDENT when the module (re)
        appears, the IMAGE block every cycle, voltages every few seconds,
        settings whenever the module's checksum differs from the
        project's, LEDs on a change. Returns the tag updates, or None
        when the module turned out not to know the IMAGE block (the
        caller then reads it the first-generation way). A ModbusError
        that is not an exception reply propagates - a comm error."""
        spec, card_id, unit = card["spec"], card["id"], card["unit"]
        from epw_os.core.addressing import format_address
        if not state["ident_checked"]:
            try:
                words = client.read_registers(unit, FC_READ_INPUT_REGISTERS, *MC.IDENT_BLOCK)
            except ModbusError as e:
                if not e.is_missing_block:
                    raise                       # silence, BUSY, a gateway: a comm error, retried next cycle
                words = None
            state["ident_checked"] = True
            ident = MC.decode_ident(words) if words else None
            if ident is None:
                # Something answers at this address, but it is not a module
                # of this generation (an older card, a wrong unit id):
                # read it the old way and say so - and ask again later.
                state["legacy"] = True
                state["legacy_until"] = time.monotonic() + UNSUPPORTED_BLOCK_RETRY_S
                state["ident"] = None
                self._set_settings_state(card_id, state, SETTINGS_UNSUPPORTED)
                log.warning(f"{self.name}: card {card_id} (unit {unit}) does not identify itself as an EPW module - "
                            f"read as a first-generation card.")
                return None
            state["ident"] = ident
            mismatch = ident["type"] != spec.type_code
            if mismatch and not state["type_mismatch"]:
                log.error(f"{self.name}: card {card_id} (unit {unit}) is a {ident['model'] or 'type ' + str(ident['type'])}, "
                          f"the project says {spec.model} - settings are NOT sent.")
            state["type_mismatch"] = mismatch
            if mismatch:
                self._set_settings_state(card_id, state, SETTINGS_TYPE_MISMATCH)
        try:
            image = client.read_registers(unit, FC_READ_INPUT_REGISTERS, *spec.image_block)
        except ModbusError as e:
            if not e.is_missing_block:
                raise
            state["legacy"] = True
            state["legacy_until"] = time.monotonic() + UNSUPPORTED_BLOCK_RETRY_S
            log.info(f"{self.name}: card {card_id} has no IMAGE block ({e}) - read as a first-generation card.")
            return None

        updates = []
        status = image[MC.IMAGE_STATUS - MC.IMAGE_BASE]
        state["status_word"] = status
        state["module_crc"] = image[MC.IMAGE_SETTINGS_CRC - MC.IMAGE_BASE]
        state["image"] = {MC.IMAGE_BASE + i: int(w) for i, w in enumerate(image)}
        state["answered_at"] = time.monotonic()
        kinds = card["kinds"]
        if spec.model == MC.MODEL_SEC:
            # Etap F: the 24 alarm lines as DI tags (what the contact reads,
            # from the module's own line state and the line type it runs),
            # the whole image plus the command block for SecModuleAuthority
            # (core) - the module's word about the alarm, never this
            # driver's. Word 1003 here is the system state, not DI bits.
            updates.extend(self._sec_line_updates(card, image))
            self._read_sec_command_block(card, state, client)
            words = dict(state["image"])
            words.update(state.get("sec_command") or {})
            self.event_bus.emit("sec_module_image", card_id, words)
        elif kinds.get("DI"):
            bits = word_bits(image[MC.IMAGE_DI - MC.IMAGE_BASE], min(16, kinds["DI"]))
            updates.extend((format_address(card_id, "DI", n + 1), value, "GOOD") for n, value in enumerate(bits))
        if kinds.get("DO") and self._read_back_outputs:
            bits = word_bits(image[MC.IMAGE_DO_MEASURED - MC.IMAGE_BASE], min(16, kinds["DO"]))
            updates.extend((format_address(card_id, "DO", n + 1), value, "GOOD") for n, value in enumerate(bits))
        settings_ok = bool(status & MC.STATUS_SETTINGS_ACCEPTED)
        if kinds.get("AI") and len(image) >= MC.IMAGE_AI_STATUS_BASE - MC.IMAGE_BASE + spec.ai_count:
            settings = self._modules["settings"].get(card_id, {})
            for n in range(1, min(spec.ai_count, kinds["AI"]) + 1):
                raw = image[MC.IMAGE_AI_BASE - MC.IMAGE_BASE + n - 1]
                ai_status = image[MC.IMAGE_AI_STATUS_BASE - MC.IMAGE_BASE + n - 1]
                mode = settings.get(MC.SETTINGS_AI_MODE_BASE + n - 1, MC.AI_MODE_OFF)
                state["ai_status"][n] = ai_status
                updates.append((ai_status_tag(card_id, n), int(ai_status), "GOOD"))
                value = MC.ai_engineering_raw(raw, mode)
                tag = format_address(card_id, "AI", n)
                if value is None or not settings_ok:
                    # An input the project does not use - or a module not yet
                    # running the project's modes: whatever it measures now is
                    # not this point's signal, and 0 mA is not a reading. The
                    # tag is still refreshed every cycle, as "not read" (or
                    # the last good value, uncertain): a tag never touched
                    # goes STALE and the SafetyKernel would then call the
                    # whole module unhealthy and block EVERY command.
                    if n in state["last_ai"]:
                        updates.append((tag, state["last_ai"][n], "UNCERTAIN"))
                    else:
                        updates.append((tag, 0.0, "NOT_INITIALIZED"))
                    continue
                if ai_status in MC.AI_STATUS_VALUE_USABLE:
                    state["last_ai"][n] = value
                    updates.append((tag, value, "GOOD" if ai_status == MC.AI_STATUS_OK else "UNCERTAIN"))
                elif n in state["last_ai"]:
                    # Open loop, over range, overload, converter fault: the
                    # value is NOT trustworthy and is never replaced by 0 -
                    # the last good reading stays, marked BAD.
                    updates.append((tag, state["last_ai"][n], "BAD"))
        updates.append((module_tag(card_id, "ComAReversed"), bool(status & MC.STATUS_COM_A_REVERSED), "GOOD"))
        updates.append((module_tag(card_id, "ComBReversed"), bool(status & MC.STATUS_COM_B_REVERSED), "GOOD"))
        updates.append((module_tag(card_id, "LinkLossState"), bool(status & MC.STATUS_LINK_LOSS_STATE), "GOOD"))

        self._reconcile_settings(card, state, client, settings_ok)
        updates.append((module_tag(card_id, "SettingsOk"), state["settings_state"] == SETTINGS_OK, "GOOD"))
        updates.extend(self._read_voltages(card, state, client))
        self._update_rgb(card, state, client)
        self._read_leds(card, state, client)
        return updates

    def _sec_line_updates(self, card: dict, image: list) -> list:
        """`<card>.DI.<n>` for the 24 lines of an ADA Secure: TRUE = the
        contact is closed. The module reports a STATE (SECURE, VIOLATED,
        TAMPER...) and runs a line TYPE (NC/NO, from the settings this
        driver sent), so the contact reading is derived: an NC line is
        closed while SECURE, an NO line while VIOLATED. TAMPER, SHORT,
        FAULT_OPEN and UNDETERMINED are not a contact reading - the tag
        keeps the "secure" value at BAD quality so the intrusion page's
        line shows what the module says, not a guess."""
        from epw_os.core.addressing import format_address
        settings = self._modules["settings"].get(card["id"], {})
        updates = []
        for line in range(1, MC.SEC_LINE_COUNT + 1):
            code = image[MC.IMAGE_SEC_LINE_STATE_BASE - MC.IMAGE_BASE + line - 1]
            line_type = settings.get(MC.SETTINGS_SEC_LINE_TYPE_BASE + line - 1, MC.SEC_LINE_NC)
            normally_open = line_type == MC.SEC_LINE_NO
            if code == MC.SEC_STATE_SECURE:
                closed, quality = (not normally_open), "GOOD"
            elif code == MC.SEC_STATE_VIOLATED:
                closed, quality = normally_open, "GOOD"
            else:
                closed, quality = (not normally_open), "BAD"
            updates.append((format_address(card["id"], "DI", line), closed, quality))
        return updates

    def _read_sec_command_block(self, card: dict, state: dict, client):
        """400-403 (FC3): the module's answer (403) to the request whose
        sequence is in 402. Read every cycle - four words - so a refusal
        reaches the authority on the next poll rather than never. A
        firmware without the block is left alone for a while."""
        key = (card["id"], "SEC_COMMAND")
        now = time.monotonic()
        if self._unsupported_blocks.get(key, 0.0) > now:
            return
        try:
            words = client.read_registers(card["unit"], FC_READ_HOLDING_REGISTERS, *MC.COMMAND_BLOCK_SEC)
        except ModbusError as e:
            if e.is_missing_block:
                self._unsupported_blocks[key] = now + UNSUPPORTED_BLOCK_RETRY_S
                state["sec_command"] = None
                log.info(f"{self.name}: card {card['id']} has no SEC command block ({e}) - not asked again for "
                         f"{UNSUPPORTED_BLOCK_RETRY_S:.0f} s.")
                return
            raise
        state["sec_command"] = {MC.COMMAND_SEC_CODE + i: int(w) for i, w in enumerate(words)}

    def _write_sec_request(self, card: dict, code: int, client) -> bool:
        """Etap F: one FC16 of 400-402 - code, argument, sequence - as
        SecModuleAuthority set them up just before asking CommandManager
        (the one road every alarm request takes; `code` is what
        CommandManager hands over, the authority's words must agree).
        Nothing else about the alarm is ever written from here."""
        outgoing = self._sec_request_reader(card["id"]) if self._sec_request_reader is not None else None
        if not outgoing:
            log.error(f"{self.name}: {card['id']}: no request words from the module's authority - nothing written.")
            return False
        out_code, argument, sequence = outgoing
        if int(out_code) != int(code):
            log.error(f"{self.name}: {card['id']}: CommandManager hands code {code!r}, the authority prepared "
                      f"{out_code!r} - nothing written.")
            return False
        words = MC.sec_command_words(int(code), int(argument), int(sequence))
        client.write_registers(card["unit"], MC.COMMAND_SEC_CODE, words)
        log.info(f"{self.name}: {card['id']} <- SEC request {MC.SEC_CMD_NAMES[int(code)]} "
                 f"argument {int(argument)} sequence {int(sequence)}")
        return True

    def _read_leds(self, card: dict, state: dict, client):
        """The LED IMAGE block (module_catalog LEDS_BASE, etap H): what the
        module's LEDs SHOW at this moment, as the module itself drives
        them - colour, level, blink phase included. Read every cycle,
        AFTER the rules were sent, so the screen can show the colour that
        is actually lit and never the one we asked for. A module without
        the block (a firmware older than the contract) is asked again
        after UNSUPPORTED_BLOCK_RETRY_S; meanwhile its colour LEDs are
        "unknown" on screen, not the rule's colour."""
        card_id, unit, spec = card["id"], card["unit"], card["spec"]
        now = time.monotonic()
        if self._unsupported_blocks.get((card_id, "LEDS"), 0.0) > now:
            state["leds"] = None
            return
        try:
            words = client.read_registers(unit, FC_READ_INPUT_REGISTERS, *spec.leds_block)
        except ModbusError as e:
            if not e.is_missing_block:
                raise
            self._unsupported_blocks[(card_id, "LEDS")] = now + UNSUPPORTED_BLOCK_RETRY_S
            state["leds"] = None
            log.info(f"{self.name}: card {card_id} has no LED image block ({e}) - its colour LEDs stay unknown.")
            return
        decoded = MC.decode_led_image(words, spec)
        if decoded is not None and decoded["count"] != spec.colour_led_count:
            log.warning(f"{self.name}: card {card_id} reports {decoded['count']} colour LEDs, the catalogue says "
                        f"{spec.colour_led_count} - showing the catalogue's slots as read.")
        state["leds"] = decoded

    def _traffic(self, state: dict, now: float = None) -> dict:
        """{"tx": bool|None, "rx": bool|None}: did we send this module a
        frame, and did one come back, within the last cycle or so. This
        is NOT the TX/RX lamp - that flickers with every frame - it is
        what the controller can honestly say from its own polling, and
        the screen marks it as inferred."""
        now = time.monotonic() if now is None else now
        window = max(1.0, 3.0 * self._poll_interval + self._request_time_s())
        if not state["sent_at"]:
            return {"tx": None, "rx": None}
        return {"tx": now - state["sent_at"] <= window, "rx": now - state["answered_at"] <= window}

    def _reconcile_settings(self, card: dict, state: dict, client, accepted: bool):
        """The settings cycle: the module's checksum (and its ACCEPTED bit)
        against the project's. Equal: nothing to do. Different: send,
        commit, read back, compare - with a growing pause between
        attempts, never in a tight loop."""
        card_id, spec, unit = card["id"], card["spec"], card["unit"]
        words = self._modules["settings"].get(card_id)
        if not words:
            self._set_settings_state(card_id, state, SETTINGS_NONE)
            return
        now = time.monotonic()
        if state["type_mismatch"]:
            return
        if state["settings_state"] == SETTINGS_UNSUPPORTED and now < state["settings_retry_at"]:
            return
        expected = MC.settings_crc(words)
        if accepted and state["module_crc"] == expected:
            state["settings_retry_s"] = 2.0
            self._set_settings_state(card_id, state, SETTINGS_OK)
            return
        if now < state["settings_retry_at"]:
            return
        try:
            ok = self._send_settings(unit, spec, words, client)
        except ModbusError as e:
            if e.is_missing_block:
                state["settings_retry_at"] = now + UNSUPPORTED_BLOCK_RETRY_S
                self._set_settings_state(card_id, state, SETTINGS_UNSUPPORTED)
                log.warning(f"{self.name}: card {card_id} refuses its settings registers ({e}) - asked again in "
                            f"{UNSUPPORTED_BLOCK_RETRY_S:.0f} s.")
                return
            raise
        if ok:
            log.info(f"{self.name}: card {card_id} settings sent and confirmed (CRC 0x{expected:04X}).")
            state["settings_retry_s"] = 2.0
            # The module reports the new checksum in its next image; until
            # then the state stays as it was, flipping to OK on that read.
            state["settings_retry_at"] = now + self._poll_interval
            return
        state["settings_retry_at"] = now + state["settings_retry_s"]
        state["settings_retry_s"] = min(self._settings_retry_max, state["settings_retry_s"] * 2)
        self._set_settings_state(card_id, state, SETTINGS_MISMATCH)
        log.error(f"{self.name}: card {card_id} settings differ after writing (project CRC 0x{expected:04X}, "
                  f"module 0x{(state['module_crc'] or 0):04X}) - next attempt in {state['settings_retry_s']:.0f} s.")

    def _send_settings(self, unit: int, spec, words: dict, client) -> bool:
        """Write every settings block (FC16), commit (FC6 399 = 0xA55A),
        read every block back (FC3) and compare word for word."""
        blocks = MC.settings_blocks_to_write(words, spec)
        for start, values in blocks:
            client.write_registers(unit, start, values)
        client.write_register(unit, MC.COMMIT_REGISTER, MC.COMMIT_MAGIC)
        for start, values in blocks:
            if client.read_registers(unit, FC_READ_HOLDING_REGISTERS, start, len(values)) != list(values):
                return False
        return True

    def _set_settings_state(self, card_id: str, state: dict, new_state: str):
        if state["settings_state"] == new_state:
            return
        state["settings_state"] = new_state
        self.event_bus.emit("module_state", card_id, self._module_report(card_id, state))

    def _read_voltages(self, card: dict, state: dict, client) -> list:
        card_id, unit = card["id"], card["unit"]
        now = time.monotonic()
        if now - state["diag_at"] < self._diag_interval or self._unsupported_blocks.get((card_id, "VOLTAGES"), 0.0) > now:
            return []
        state["diag_at"] = now
        try:
            words = client.read_registers(unit, FC_READ_INPUT_REGISTERS, *MC.VOLTAGES_BLOCK)
        except ModbusError as e:
            if not e.is_missing_block:
                raise
            self._unsupported_blocks[(card_id, "VOLTAGES")] = now + UNSUPPORTED_BLOCK_RETRY_S
            return []
        state["voltages"] = {"v24": words[0] / 1000.0, "v5": words[1] / 1000.0, "v3v3": words[2] / 1000.0,
                             "faults": words[3], "v24_sensors": words[4] / 1000.0}
        return [(module_tag(card_id, "Supply24V"), words[0] / 1000.0, "GOOD"),
                (module_tag(card_id, "Supply5V"), words[1] / 1000.0, "GOOD"),
                (module_tag(card_id, "Supply3V3"), words[2] / 1000.0, "GOOD")]

    def _update_rgb(self, card: dict, state: dict, client):
        """The module's LEDs follow the project's rules; registers are
        written only when the effect that applies changes (or after the
        module reappeared, when its registers may have been reset)."""
        card_id, unit = card["id"], card["unit"]
        rules = self._modules["rgb"].get(card_id) or []
        if not rules or self._unsupported_blocks.get((card_id, "RGB"), 0.0) > time.monotonic():
            return
        for n, rule in enumerate(rules[:MC.RGB_COUNT], 1):
            tag = MC._attr(rule, "tag", "")
            value = self._tag_reader(tag) if (tag and self._tag_reader is not None) else None
            words = MC.rgb_words(MC.rgb_effect_for(rule, value))
            if state["rgb_sent"].get(n) == words:
                continue
            try:
                client.write_registers(unit, MC.rgb_registers(n), words)
            except ModbusError as e:
                if not e.is_missing_block:
                    raise
                self._unsupported_blocks[(card_id, "RGB")] = time.monotonic() + UNSUPPORTED_BLOCK_RETRY_S
                return
            state["rgb_sent"][n] = words

    def _module_report(self, card_id: str, state: dict) -> dict:
        words = self._modules["settings"].get(card_id)
        return {
            "id": card_id, "bus": self.bus_name, "online": state["online"], "legacy": state["legacy"],
            "ident": state["ident"], "type_mismatch": state["type_mismatch"],
            "settings_state": state["settings_state"],
            "settings_crc_project": MC.settings_crc(words) if words else None,
            "settings_crc_module": state["module_crc"], "status_word": state["status_word"],
            "voltages": state["voltages"], "ai_status": dict(state["ai_status"]),
            "leds": state["leds"], "traffic": self._traffic(state),
        }

    def led_image(self, card_id: str):
        """What the device-network page (and Studio, through /modules)
        needs to draw one module's front from READINGS: the module's
        image words, its voltage words, the decoded LED image and the
        traffic stamps. None for a card this bus does not poll or one
        that has not answered yet. Nothing in here comes from the rules
        the controller sent."""
        with self._lock:
            state = self._state.get(card_id)
            if state is None or not state["online"] or state["image"] is None:
                return None
            voltages = state["voltages"] or {}
            return {
                "id": card_id, "bus": self.bus_name, "online": True,
                "image": dict(state["image"]),
                "voltages": {MC.VOLTAGE_24V: int(voltages["v24"] * 1000), MC.VOLTAGE_5V: int(voltages["v5"] * 1000),
                             MC.VOLTAGE_3V3: int(voltages["v3v3"] * 1000), MC.VOLTAGE_FAULTS: voltages["faults"]}
                if voltages else {},
                "leds": state["leds"], "traffic": self._traffic(state),
            }

    def bus_traffic(self) -> dict:
        """{"tx": bool|None, "rx": bool|None} for the whole bus - the CORE
        front's TX A / RX A lamps, inferred the same way."""
        with self._lock:
            states = list(self._state.values())
        if not self.is_running or self._client is None or not states:
            return {"tx": None, "rx": None}
        now = time.monotonic()
        parts = [self._traffic(s, now) for s in states]
        return {"tx": any(p["tx"] for p in parts if p["tx"] is not None) if any(p["tx"] is not None for p in parts) else None,
                "rx": any(p["rx"] for p in parts if p["rx"] is not None) if any(p["rx"] is not None for p in parts) else None}

    def module_status(self) -> list:
        """Every card of this bus as the API shows it (GET /api/v1/modules)."""
        with self._lock:
            cards = list(self._cards)
        out = []
        for card in cards:
            state = self._state.get(card["id"]) or self._fresh_state()
            report = self._module_report(card["id"], state)
            report.update(unit=card["unit"], model=card["model"], catalog=card.get("spec") is not None)
            out.append(report)
        return out

    # -- discovery -----------------------------------------------------------------------------

    def start_discovery(self, first: int = MC.MIN_UNIT_ID, last: int = MC.MAX_UNIT_ID) -> dict:
        """Starts a sweep of unit ids on this bus (Engineer). Runs inside
        the polling thread, a couple of probes per cycle, so normal
        polling goes on; reads IDENT only - writes nothing to anything.
        The modules of this generation answer 1..127 (module_catalog.
        MAX_UNIT_ID), so that is the whole range swept. Refused while a
        sweep is already running."""
        first, last = max(MC.MIN_UNIT_ID, int(first)), min(MC.MAX_UNIT_ID, int(last))
        if last < first:
            raise ValueError("the last unit id is below the first")
        with self._lock:
            if self._discovery is not None and self._discovery["running"]:
                raise RuntimeError("a discovery is already running on this bus")
            if self._client is None:
                raise RuntimeError(self.unavailable_reason or "the bus is not open")
            self._discovery = {"running": True, "bus": self.bus_name, "first": first, "last": last, "next": first,
                               "found": [], "started_at": time.time(), "finished_at": None}
            return self.discovery_status()

    def discovery_status(self) -> dict:
        with self._lock:
            if self._discovery is None:
                return {"running": False, "bus": self.bus_name, "found": [], "progress": 0, "total": 0}
            d = self._discovery
            return {"running": d["running"], "bus": d["bus"], "first": d["first"], "last": d["last"],
                    "progress": d["next"] - d["first"], "total": d["last"] - d["first"] + 1,
                    "found": [dict(f) for f in d["found"]], "started_at": d["started_at"],
                    "finished_at": d["finished_at"]}

    def _discovery_step(self, client):
        with self._lock:
            d = self._discovery
            if d is None or not d["running"]:
                return
            known = {c["unit"]: c["id"] for c in self._cards}
        for _ in range(DISCOVERY_PROBES_PER_CYCLE):
            if not self.is_running:
                return
            with self._lock:
                if d["next"] > d["last"]:
                    d["running"], d["finished_at"] = False, time.time()
                    return
                unit = d["next"]
                d["next"] += 1
            found = self._probe(unit, client)
            if found is not None:
                found["in_project"] = known.get(unit)
                with self._lock:
                    d["found"].append(found)

    def _probe(self, unit: int, client):
        """IDENT of one unit id. A module of this generation describes
        itself; something else that answers (an older card) is reported
        as such; silence is nothing."""
        try:
            words = client.read_registers(unit, FC_READ_INPUT_REGISTERS, *MC.IDENT_BLOCK)
        except ModbusError as e:
            if not e.is_exception or e.exception_code in GATEWAY_NO_DEVICE:
                return None                 # silence, or a gateway saying "nobody there"
            # It answered, with an exception: a device without IDENT. Is it
            # an I/O card at all? One discrete input tells.
            try:
                client.read_bits(unit, FC_READ_DISCRETE_INPUTS, 0, 1)
                responds = True
            except ModbusError as e2:
                responds = e2.is_exception and e2.exception_code not in GATEWAY_NO_DEVICE
            return {"unit": unit, "ident": None, "model": None, "responds": responds} if responds else None
        ident = MC.decode_ident(words)
        if ident is None:
            return {"unit": unit, "ident": None, "model": None, "responds": True}
        return {"unit": unit, "ident": ident, "model": ident["model"], "responds": True}

    # -- registers and commands ----------------------------------------------------------------

    def write_device_register(self, card_id: str, address: int, value: int) -> bool:
        """One holding register of a card - the command registers of the
        maps (PROT_CMD, DIAG_CMD, ...). False, logged, when the card is
        not on this bus or the write fails."""
        card = self._card_for(card_id)
        with self._lock:
            client = self._client
        if card is None or client is None:
            log.error(f"{self.name}: {card_id} is not on bus {self.bus_name} - register {address} not written.")
            return False
        try:
            client.write_register(card["unit"], int(address), int(value) & 0xFFFF)
        except (ModbusError, TypeError, ValueError) as e:
            self._comm_diagnostics.record_error(card_id, getattr(e, "kind", ERROR_INVALID_RESPONSE), str(e))
            log.error(f"{self.name}: write {card_id} register {address} = {value} failed - {e}")
            return False
        return True

    def reconnect(self) -> bool:
        """Closes and reopens the transport (REQ.DEV.<id>.RECONNECT)."""
        with self._lock:
            if self._client is not None:
                try:
                    self._client.close()
                except Exception:  # noqa: BLE001 - a transport that will not close is replaced anyway
                    pass
            try:
                self._client = ModbusClient(make_transport(self._bus, timeout=self._timeout,
                                                           rtu_timeout=self._rtu_timeout), retries=self._retries)
                self.unavailable_reason = None
            except TransportUnavailable as e:
                self._client = None
                self.unavailable_reason = str(e)
                log.error(f"{self.name}: reconnect failed - {e}")
                return False
        return True

    def _sec_request_card(self, tag_name: str):
        """The ADA Secure card whose request tag this is
        (sec_module_authority.command_tag), or None."""
        from epw_os.core.sec_module_authority import TAG_PREFIX as SEC_TAG_PREFIX
        prefix, suffix = SEC_TAG_PREFIX + ".", ".CommandRequest"
        name = str(tag_name or "")
        if not (name.startswith(prefix) and name.endswith(suffix)):
            return None
        card_id = name[len(prefix):-len(suffix)]
        if not card_id or "." in card_id:
            return None
        card = self._card_for(card_id)
        if card is None or card.get("spec") is None or card["spec"].model != MC.MODEL_SEC:
            return None
        return card

    def _card_for(self, card_id: str):
        with self._lock:
            for card in self._cards:
                if card["id"] == card_id:
                    return card
        return None

    def has_card(self, card_id: str) -> bool:
        return self._card_for(card_id) is not None

    def write_tag(self, tag_name: str, value) -> bool:
        from epw_os.core.addressing import try_parse_address
        sec_card = self._sec_request_card(tag_name)
        if sec_card is not None:
            with self._lock:
                client = self._client
            if client is None:
                log.error(f"{self.name}: {tag_name} - bus {self.bus_name} is not open - nothing written.")
                return False
            try:
                written = self._write_sec_request(sec_card, value, client)
            except (ModbusError, TypeError, ValueError) as e:
                self._comm_diagnostics.record_error(sec_card["id"], getattr(e, "kind", ERROR_INVALID_RESPONSE), str(e))
                log.error(f"{self.name}: SEC request {tag_name} = {value!r} failed - {e}")
                return False
            if written:
                self.event_bus.emit("driver_update", tag_name, int(value), "GOOD")
            return written
        parsed = try_parse_address(tag_name)
        if parsed is None:
            log.error(f"{self.name}: {tag_name!r} is not a channel address - nothing written.")
            return False
        card_id, kind, channel = parsed
        card = self._card_for(card_id)
        with self._lock:
            client = self._client
        if card is None or client is None:
            log.error(f"{self.name}: {tag_name} - card {card_id} is not on bus {self.bus_name} - nothing written.")
            return False
        try:
            if kind == "DO":
                client.write_coil(card["unit"], channel - 1, bool(value))
                written = bool(value)
            elif kind == "AO":
                written = int(round(float(value)))
                client.write_register(card["unit"], channel - 1, written)
            else:
                log.error(f"{self.name}: {tag_name} is an input - it cannot be written.")
                return False
        except (ModbusError, TypeError, ValueError) as e:
            kind_name = getattr(e, "kind", ERROR_INVALID_RESPONSE)
            self._comm_diagnostics.record_error(card_id, kind_name, str(e))
            log.error(f"{self.name}: write {tag_name} = {value!r} failed - {e}")
            return False
        # The output tag reflects the command at once (SimulatorDriver
        # does the same); the next poll's read-back confirms it.
        self.event_bus.emit("driver_update", tag_name, written, "GOOD")
        return True

    # -- neutral diagnostics interface --------------------------------------------------

    def get_comm_stats(self):
        return self._comm_diagnostics.get_all_stats()

    def reset_comm_stats(self, device_id: str = None):
        self._comm_diagnostics.reset(device_id)
