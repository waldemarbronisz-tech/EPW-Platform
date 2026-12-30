from epw_os.core.events import EventBus
from epw_os.core.tag_manager import TagManager
from epw_os.core.alarm_manager import AlarmManager
from epw_os.core.project_manager import ProjectManager
from epw_os.core.logic_engine import LogicEngine
from epw_os.core.safety_kernel import SafetyKernel
from epw_os.core.command_manager import CommandManager
from epw_os.core.access_manager import AccessManager
from epw_os.core.api_auth import ApiAuth
from epw_os.core.time_sync_monitor import TimeSyncMonitor
from epw_os.core.audit_logger import AuditLogger
from epw_os.core.mqtt_manager import MqttManager
from epw_os.core.logging import log

class EPWCore:
    """
    The composition root and lifecycle manager for EPW OS.
    Headless by design. Contains NO PyQt references.
    """
    def __init__(self):
        self.is_running = False
        self.event_bus = EventBus()
        
        log.info("Initializing EPWCore services...")
        self.tag_manager = TagManager(self.event_bus)
        self.alarm_manager = AlarmManager(self.event_bus)

        # Runtime's one shared view of "what apparatuses (aparaty) exist" -
        # page_entry_gate.py and protection_verifier.py both read THIS
        # instead of keeping their own literal channel numbers (task
        # "migracja adresacji", point 1.2). Empty until startup() fills it
        # from projekt.epw's own apparatus register (task "runtime czyta
        # projekt.epw", 3.2) - see apparatus.py.
        from epw_os.core.apparatus import ApparatusRegistry
        self.apparatus_registry = ApparatusRegistry()

        self.project_manager = ProjectManager()
        # Set by _configure_io_driver() (None = this controller runs on
        # the simulator). Declared here so a reload can tell "no bus
        # driver yet" from "a bus driver that has to be stopped first".
        self.modbus_driver = None
        # EPW CONNECT (third-party devices) and ENERGY MANAGER - built in
        # startup(), see _configure_connect().
        self.connect_manager = None
        self.energy_manager = None
        self.logic_engine = LogicEngine(self.tag_manager)
        self.safety_kernel = SafetyKernel(self.tag_manager)
        # Always starts at User, regardless of who was logged in on a
        # previous run - there is no persisted session, only persisted PIN
        # hashes (epw_os/config/access.local.json, gitignored).
        self.access_manager = AccessManager(self.event_bus)
        # REST API bearer-token auth (Task: zamkniecie luki bezpieczenstwa
        # w REST API - see epw_os/backend/api.py and api_auth.py's own
        # docstring for why this is a separate module, not an extension
        # of AccessManager above). Same "no persisted state but the
        # token hashes themselves" stance as access_manager - constructed
        # unconditionally here, no project data needed.
        self.api_auth = ApiAuth()
        # Passwords and browser sessions of the named accounts (etap 4,
        # core/web_accounts.py): the same people AccessManager knows, one
        # more credential each, kept in web_accounts.local.json. Session
        # timings come from controller.local.json once the project is
        # loaded (_configure_web_accounts()).
        from epw_os.core.web_accounts import WebAccounts
        self.web_accounts = WebAccounts(self.access_manager, event_bus=self.event_bus)

        # Time sync indicator (Windows Time service, not a direct NTP
        # query - see time_sync_monitor.py's module docstring) and the
        # independent security/config audit trail (separate from the
        # operational Event Recorder - see audit_logger.py).
        self.time_sync_monitor = TimeSyncMonitor(self.event_bus)
        self.audit_logger = AuditLogger(self.event_bus)
        self.event_bus.subscribe("login_attempt", self._on_login_attempt)
        self.event_bus.subscribe("pin_changed", self._on_pin_changed)
        self.event_bus.subscribe("login_lockout", self._on_login_lockout)

        # MQTT integration (Task: "integracja MQTT") - constructed
        # unconditionally, same "always exists, decides for itself
        # whether it's actually active" stance as ApiAuth/AccessManager
        # above: MqttManager.start() (called from startup() below, after
        # load_project()) is the one place that reads whether the
        # integration is enabled at all, whether paho-mqtt is even
        # installed, and every connection setting - constructing the
        # object here costs nothing and needs no project data yet (its
        # own __init__ never touches the network). GRANICE: "Integracja
        # MQTT domyslnie WYLACZONA" - see project_manager.get_mqtt_config()'s
        # own "enabled": False default.
        self.mqtt_manager = MqttManager(self.event_bus, self.tag_manager, self.project_manager, self.audit_logger)

        from epw_os.core.health_manager import HealthManager
        from epw_os.core.historian import Historian
        from epw_os.drivers.simulator_driver import SimulatorDriver
        from epw_os.core.driver_manager import DriverManager
        from epw_os.core.device_manager import DeviceManager
        from epw_os.simulation.simulated_plant import SimulatedPlant
        self.health_manager = HealthManager(self.event_bus)
        # audit_logger (Task: retention) - already constructed above,
        # passed straight through so a retention config change/purge can
        # be recorded to the audit trail (see historian.py's own
        # configure_retention()/_enforce_retention()).
        self.historian = Historian(self.event_bus, audit_logger=self.audit_logger)
        # Etap G: the black box - every tag at a moment T, a ring buffer
        # fed by the same tag_changed the Historian reads, dumped to a
        # file by hand or on an alarm. Baseline taken in startup(), once
        # the project's tags exist. See core/black_box.py.
        from epw_os.core.black_box import BlackBox
        self.black_box = BlackBox(self.event_bus, self.tag_manager, audit_logger=self.audit_logger)
        # switching_counters/service_notes are NOT constructed here like
        # the managers above - unlike them, their constructors read
        # persisted project data immediately, and self.project_manager
        # is still empty at this point (ProjectManager() only loads its
        # config later, in startup()). Constructed in startup() instead,
        # right after load_project() - see there.
        self.switching_counters = None
        self.service_notes = None
        # Intrusion (burglar) alarm system (Task: "system alarmowy...
        # konfigurowalne linie dozorowe i strefy") - same "waits for
        # load_project()" reason as switching_counters/service_notes
        # above, PLUS it needs the DI/device tags its own lines
        # reference to already exist (so it can seed each line's live
        # violated state at construction, not just react to future
        # tag_changed events) - constructed later in startup() than
        # those two, right after DI/device registration. See there.
        self.intrusion_manager = None
        # Etap C: {card id: SecModuleAuthority} for the project's ADA Secure
        # modules; empty whenever the alarm is this software's own.
        self.sec_authorities = {}
        # Process protections (page-split task, part 1 - "Zabezpieczenia
        # procesowe") - same "waits for load_project(), and for the
        # analog input tags it references to already exist" reason as
        # intrusion_manager above. See _start_process_protection().
        self.process_protection_manager = None
        # Feature configuration (Task: "okno konfiguracji funkcji") -
        # same deferred-to-startup() reason as everything else on this
        # page: needs load_project() to have populated the persisted
        # section first. An empty dict here is never actually consulted
        # for anything (is_feature_enabled() would read every togglable
        # feature as its own fail-open default anyway) - startup()
        # always overwrites this with normalize_enabled_features()'s
        # real result before anything else checks it.
        self.enabled_features = {}
        # Problems found while starting that nobody should have to dig out
        # of a log file (task "runtime czyta projekt.epw": a project that
        # did not load, a lost arming state, logic or screens referring to
        # a module this device does not have). Each is also raised as an
        # alarm; MainWindow shows the list when it opens. Every entry:
        # {"id", "key", "params", "text"} - key/params for tr(), text for
        # logs and alarms.
        self.startup_issues = []
        # The register's SYS lifecycle (core/runtime_state_signals.py):
        # STARTING until startup() completes, RUNNING, STOPPING from the
        # first line of shutdown().
        self.lifecycle = "STARTING"
        # MODE.* (core/operating_mode.py) - built in startup(), after the
        # runtime state it is restored from has been read.
        self.operating_mode = None
        # RT.SYNOPTIC.* - the screens verdict (core/synoptic_status.py),
        # refreshed whenever the screens are (re)bound.
        self.synoptic_status = {}
        # Alarm event history for the intrusion module (Task: "historia
        # zdarzen alarmowych") - same deferred-to-startup() reason as
        # intrusion_manager itself just above (needs load_project() to
        # have populated the persisted retention config), constructed
        # right before it so IntrusionManager can be handed a real
        # reference instead of None.
        self.intrusion_alarm_history = None
        # Training Mode (Task: tryb cwiczebny) - unlike switching_counters/
        # service_notes above, this has no persisted data to wait for
        # (it's never persisted at all, by design - see
        # training_mode.py), so it's constructed here in __init__ like
        # the other plain headless managers rather than deferred to
        # startup(). Needs audit_logger (already constructed above) and
        # needs to exist before DriverManager, which reads it in
        # route_command() - the actual cutoff point.
        from epw_os.core.training_mode import TrainingModeManager
        self.training_mode = TrainingModeManager(self.event_bus, self.audit_logger)
        self.driver_manager = DriverManager(self.event_bus, training_mode=self.training_mode)
        self.device_manager = DeviceManager(self.event_bus)
        
        self.sim_driver = SimulatorDriver(self.event_bus)
        self.driver_manager.register_driver("SIM_DRIVER", self.sim_driver)
        self.restart_requested = None   # set by request_restart(); main.py exits with RESTART_EXIT_CODE
        # Punkt 2 / luka 6: the real bus. Built in startup() only when
        # controller.local.json says io_driver.driver = "MODBUS" (see
        # _configure_io_driver()); until then the simulator is the I/O
        # driver, exactly as before.
        self.modbus_driver = None          # bus A (projekt.epw's modbus_bus)
        self.modbus_driver_b = None        # bus B (modbus_bus_b, CORE01 rev. D, 2026-12)
        self._modbus_card_ids = set()
        self._modbus_card_bus = {}         # card id -> "A" | "B"
        self._module_tag_names = set()     # the Device.<card>.* tags of the CORE01-generation modules
        # The CORE01 board (hardware/core_board.py): built in startup() when
        # the project names a board. A test or a bench sets
        # `hardware_backend` (hardware/fake_backend.py) before startup();
        # otherwise the real Raspberry Pi 5 backend is tried.
        self.hardware_backend = None
        self.core_board = None
        self.shutdown_requested = None     # set by request_shutdown(); main.py exits with SHUTDOWN_EXIT_CODE
        self.last_authenticated_api_access = 0.0
        # The process loop (Qt or headless, main.py) beats here; the CORE
        # board's watchdog judges the beat's age once main.py registers it
        # (supervise_process_loop). None = no process loop registered (a
        # test, an embedding): not supervised.
        self.process_heartbeat_at = None
        self.process_heartbeat_max_age_s = None

        # SafetyKernel was constructed above with only tag_manager (before
        # device_manager/driver_manager/alarm_manager/audit_logger
        # existed) - wire the rest of what its health checks read/signal
        # through in now, the same set_driver_manager()-style pattern
        # CommandManager already uses a few lines below.
        self.safety_kernel.set_device_manager(self.device_manager)
        self.safety_kernel.set_driver_manager(self.driver_manager)
        self.safety_kernel.set_alarm_manager(self.alarm_manager)
        self.safety_kernel.set_audit_logger(self.audit_logger)

        # Simulated Plant mappings
        plant_mappings = {
            "ADA01.DO01": {
                "trigger_value": True,
                "delay_ms": 50,
                "feedback_tag": "ELA01.DI03",
                "feedback_value": True
            }
        }
        self.simulated_plant = SimulatedPlant(self.event_bus, mappings=plant_mappings)
        
        from epw_os.core.force_manager import ForceManager
        self.force_manager = ForceManager(self.event_bus, self.tag_manager, self.driver_manager, self.audit_logger,
                                          self.apparatus_registry, driver_for_tag=self._driver_id_for_tag)
        self.command_manager = CommandManager(self.tag_manager, self.logic_engine, self.safety_kernel, self.event_bus)
        # Internal bits IN/OUT: the one door for writes from outside the
        # logic, and the apparatus -> permission bit lookup the command
        # manager asks before switching anything on.
        from epw_os.core.internal_bit_gate import InternalBitGate
        self.internal_bits = InternalBitGate(self)
        self.command_manager.permission_bits = self._permission_bit_for
        self.force_manager._internal_bit_direction = self.internal_bits.direction_of
        self.force_manager._internal_bit_force_allowed = self.internal_bits.force_allowed
        self.command_manager.force_manager = self.force_manager
        # The "internal Omicron" (SPEC): forced state, measured response, a report.
        from epw_os.core.protection_test import ProtectionTestRunner
        self.protection_tests = ProtectionTestRunner(self)
        self.command_manager.set_driver_manager(self.driver_manager)

        # Presentation Mode (Task: scenariusz demonstracyjny uruchamiany
        # jednym poleceniem) - constructed here like every other
        # runtime-only manager (TrainingModeManager, SwitchingCounterManager)
        # rather than in the GUI layer: it's system-wide state (one
        # source of truth for "is a demo running right now"), not a
        # page-scoped tool. Needs command_manager, so built right after
        # it. Requires Training Mode active to ever run a scenario - see
        # presentation_mode.py's own docstring for the full reasoning.
        # driver_manager/device_manager (Task: 4 more scenarios - scenario
        # 2's device_comm steps) are already constructed above this
        # point, wired in now the same way command_manager/alarm_manager/
        # training_mode already are. switching_counters is NOT ready yet
        # here (it needs project_manager, only built in startup() below)
        # - see set_switching_counter_manager() call in startup(), the
        # same deferred-wiring pattern safety_kernel's
        # set_device_manager()/set_driver_manager() already use for
        # exactly this ordering reason.
        from epw_os.core.presentation_mode import PresentationMode
        self.presentation_mode = PresentationMode(
            self.event_bus, self.tag_manager, self.command_manager, self.alarm_manager,
            self.training_mode, self.audit_logger,
            driver_manager=self.driver_manager, device_manager=self.device_manager,
        )

        self.event_bus.subscribe("driver_to_tag", self._bridge_driver_to_tag)
        self.event_bus.subscribe("mode_change_request", self._handle_mode_request)
        self.event_bus.subscribe("driver_comm_ok", self._on_driver_comm_ok)
        self.event_bus.subscribe("module_state", self._on_module_state)
        # Etap F: the ADA Secure module's own image and silence, from the
        # bus driver to the module's authority (core/sec_module_authority).
        self.event_bus.subscribe("sec_module_image", self._on_sec_module_image)
        self.event_bus.subscribe("sec_module_link_lost", self._on_sec_module_link_lost)
        self.event_bus.subscribe("device_status_changed", self._on_device_status_changed)
        # Real alarm sources for AlarmManager (see _on_device_status_changed
        # and _on_tag_changed_for_alarms below) - purely observational
        # (read a tag, raise/clear a UI alarm), no safety decision and no
        # command dispatch, so this is safe to wire here rather than in
        # safety_kernel.py/interlock_engine.py.
        self.event_bus.subscribe("tag_changed", self._on_tag_changed_for_alarms)
        # SafetyKernel's Fault latches clear ONLY via manual acknowledgement
        # on the existing Alarms page (task requirement) - AlarmManager
        # already emits this event from acknowledge_alarm(), so this is
        # purely a bridge, not a new acknowledgement mechanism.
        self.event_bus.subscribe("alarm_acknowledged", self._on_alarm_acknowledged)

    # --- I/O driver choice (punkt 2 / luka 6: Modbus driver) ---------------

    def _configure_io_driver(self, devices):
        """Builds and registers the Modbus driver when controller.local.json
        says so (ProjectManager.get_io_driver_config()); the simulator
        stays registered either way (its cabinet-status devices and
        Sim.* tags are independent of the bus). Cards the Modbus driver
        polls are remembered so commands and heartbeats for them route
        there and the simulator leaves their analog tags alone."""
        from epw_os.drivers.modbus_driver import DRIVER_ID, DRIVER_ID_B, ModbusDriver
        # A reload runs this a second time. The previous bus drivers'
        # polling threads have to be stopped first - two of them on one
        # bus is worse than none (register_driver() replaces the
        # reference and would leave the old thread reading).
        for driver_id in (DRIVER_ID, DRIVER_ID_B):
            if self.driver_manager.get_driver(driver_id) is not None:
                self.driver_manager.unregister_driver(driver_id)
        self.modbus_driver = None
        self.modbus_driver_b = None
        self._modbus_card_ids = set()
        self._modbus_card_bus = {}
        self._remove_module_tags()
        io = self.project_manager.get_io_driver_config()
        if io["driver"] != "MODBUS":
            return
        # One driver per bus (CORE01 rev. D has two RS-485 ports): its own
        # transport, client and thread, so a dead bus B never stalls bus
        # A. Bus A is always built (as before); bus B only when the
        # project configures it - a card that says "B" without it is
        # reported and left to the simulator, like a card without a unit
        # id.
        buses = {"A": self.project_manager.get_modbus_bus(), "B": self.project_manager.get_modbus_bus_b()}
        modules = self.project_manager.get_module_config()
        bus_b_configured = bool(buses["B"].get("port") or buses["B"].get("host"))
        if not bus_b_configured:
            orphans = sorted({d.get("id") for d in devices
                              if d.get("id") and str(d.get("bus") or "A").upper() == "B"})
            for card_id in orphans:
                self._startup_issue(f"MODBUS_BUS_B_MISSING.{card_id}", "startup.modbus_bus_b_missing",
                                    {"card": card_id},
                                    f"Card {card_id} is on Modbus bus B, but the project does not configure bus B - "
                                    f"it is not polled.", priority=2)
        for bus_name, bus in buses.items():
            if bus_name == "B" and not bus_b_configured:
                continue
            driver = ModbusDriver(self.event_bus, bus_name=bus_name, tag_reader=self.rgb_tag_reader(self.tag_manager),
                                  sec_request_reader=self._sec_request_words)
            polled = driver.configure(bus, devices, io, modules)
            if bus_name == "A":
                self.modbus_driver = driver
            else:
                self.modbus_driver_b = driver
            self._modbus_card_ids.update(polled)
            for card_id in polled:
                self._modbus_card_bus[card_id] = bus_name
            self.driver_manager.register_driver(driver.driver_id, driver)
            if driver.unavailable_reason:
                if bus_name == "A":
                    self._startup_issue("MODBUS_BUS_UNAVAILABLE", "startup.modbus_bus_unavailable",
                                        {"reason": driver.unavailable_reason},
                                        f"The Modbus bus cannot be opened on this controller: "
                                        f"{driver.unavailable_reason}", priority=3)
                else:
                    self._startup_issue("MODBUS_BUS_B_UNAVAILABLE", "startup.modbus_bus_b_unavailable",
                                        {"reason": driver.unavailable_reason},
                                        f"Modbus bus B cannot be opened on this controller: "
                                        f"{driver.unavailable_reason}", priority=3)
            for card_id in driver.skipped_card_ids():
                self._startup_issue(f"MODBUS_NO_UNIT_ID.{card_id}", "startup.modbus_no_unit_id", {"card": card_id},
                                    f"Card {card_id} has no Modbus unit id in the project - it is not polled.",
                                    priority=2)
        self._add_module_tags(devices)

    @property
    def modbus_drivers(self) -> list:
        """The bus drivers this controller runs (bus A, bus B), in order."""
        return [d for d in (self.modbus_driver, self.modbus_driver_b) if d is not None]

    # --- etap H (rozszerzenie): fronts drawn from readings ---------------------

    def module_led_image(self, card_id: str):
        """The readings the device-network page draws a module's front
        from (ModbusDriver.led_image): image words, voltages, the LED
        image the module reports, the traffic stamps. None when no bus
        polls the card or it has not answered - the front stays unknown."""
        for driver in self.modbus_drivers:
            reader = getattr(driver, "led_image", None)
            if not callable(reader):
                continue
            image = reader(card_id)
            if image is not None:
                return image
        return None

    def core_led_image(self):
        """What the CORE front is drawn from: the board service's read-back
        of its own LED pins and LED driver (CoreBoardService.led_image).
        None without a board - every CORE lamp is then unknown, which is
        the truth about a controller that has no CORE01 under it."""
        board = self.core_board
        reader = getattr(board, "led_image", None)
        return reader() if callable(reader) else None

    def _add_module_tags(self, devices):
        """The tags of the CORE01-generation modules beyond their channels
        (shared/module_catalog.py; the Modbus driver fills them): supply
        voltages, reversed COM groups, settings state, the status of every
        analog input. Only for cards the bus drivers actually poll."""
        from epw_os.core.tag_manager import TagQuality, TagType
        from epw_os.drivers.modbus_driver import ai_status_tag, module_tag
        from shared.module_catalog import module_spec
        seen = set()
        for dev in devices:
            card_id = dev.get("id")
            spec = module_spec(dev.get("model"))
            if not card_id or spec is None or card_id in seen or card_id not in self._modbus_card_ids:
                continue
            seen.add(card_id)

            def add(name, value, tag_type, description):
                self.tag_manager.add_tag(name, value, tag_type, description=description, timeout=0,
                                         source="HARDWARE", quality=TagQuality.NOT_INITIALIZED)
                self._module_tag_names.add(name)

            for suffix, text in (("Supply24V", "24 V supply of module '{id}' as the module measures it (V)."),
                                 ("Supply5V", "5 V rail of module '{id}' (V)."),
                                 ("Supply3V3", "3.3 V rail of module '{id}' (V).")):
                add(module_tag(card_id, suffix), 0.0, TagType.REAL, text.format(id=card_id))
            for suffix, text in (("ComAReversed", "Output group A of module '{id}': COM polarity reversed."),
                                 ("ComBReversed", "Output group B of module '{id}': COM polarity reversed."),
                                 ("LinkLossState", "Module '{id}' is holding its link-loss output states."),
                                 ("SettingsOk", "Module '{id}' runs exactly the settings derived from the project.")):
                add(module_tag(card_id, suffix), False, TagType.BOOL, text.format(id=card_id))
            for n in range(1, spec.ai_count + 1):
                add(ai_status_tag(card_id, n), 0, TagType.INT,
                    f"Status of analog input {n} of module '{card_id}': 0 ok, 1 open loop, 2 over range, "
                    f"3 overload, 4 not calibrated, 5 converter fault.")

    def _remove_module_tags(self):
        for name in sorted(self._module_tag_names):
            self.tag_manager.remove_tag(name)
        self._module_tag_names = set()

    def _sec_request_words(self, card_id: str):
        """Etap F: the words of the ADA Secure request being handed to the
        bus driver (SecModuleAuthority.outgoing_request), or None."""
        authority = self.sec_authorities.get(card_id)
        return authority.outgoing_request() if authority is not None else None

    def _on_sec_module_image(self, card_id: str, words: dict):
        authority = self.sec_authorities.get(card_id)
        if authority is not None:
            authority.apply_module_image(words)

    def _on_sec_module_link_lost(self, card_id: str, reason: str = ""):
        authority = self.sec_authorities.get(card_id)
        if authority is not None:
            authority.mark_link_lost(reason)

    def _on_module_state(self, card_id: str, report: dict):
        """A bus driver's verdict on a CORE01-generation module: the module
        under this address is of another type than the project says, or
        its settings could not be made to match the project's - alarms,
        cleared when the state clears. Exposing, not deciding: the module
        itself keeps whatever it last accepted."""
        state = report.get("settings_state")
        if report.get("type_mismatch"):
            ident = report.get("ident") or {}
            found = ident.get("model") or f"type {ident.get('type')}"
            self.alarm_manager.trigger_alarm(f"MODULE_TYPE_{card_id}",
                                             f"Module {card_id}: the module on the bus is a {found}, the project "
                                             f"expects another model - its settings are not sent.", priority=3)
        else:
            self.alarm_manager.clear_alarm(f"MODULE_TYPE_{card_id}")
        if state == "MISMATCH":
            self.alarm_manager.trigger_alarm(f"MODULE_SETTINGS_{card_id}",
                                             f"Module {card_id} did not accept the settings derived from the "
                                             f"project (checksum differs after writing) - retrying.", priority=3)
        elif state == "UNSUPPORTED":
            self.alarm_manager.trigger_alarm(f"MODULE_SETTINGS_{card_id}",
                                             f"Module {card_id} does not identify itself as an EPW module of this "
                                             f"generation - read as a first-generation card, settings not sent.",
                                             priority=2)
        elif state in ("OK", "NONE", "UNKNOWN"):
            self.alarm_manager.clear_alarm(f"MODULE_SETTINGS_{card_id}")

    # --- the CORE01 board (hardware/core_board.py) ----------------------------

    def _configure_core_board(self):
        """(Re)builds the CORE board service from the project's `core`
        section. No board named (a PC, CI, a controller without the
        board): nothing is built and nothing is reported - exactly as
        before the board existed. A board named but not drivable here (not
        a Raspberry Pi, libraries missing): a startup issue, and EPW OS
        runs without it."""
        from epw_os.hardware.backend import HardwareUnavailable
        from epw_os.hardware.core_board import CoreBoardService
        if self.core_board is not None:
            self.core_board.stop()
            self.core_board = None
        config = self.project_manager.config.get("core")
        config = config if isinstance(config, dict) else {}
        board = str(config.get("board") or "").strip()
        if not board:
            return
        backend = self.hardware_backend
        if backend is None:
            from epw_os.hardware.core01_backend import Core01Backend
            backend = Core01Backend()
        service = CoreBoardService(self, backend, config)
        try:
            service.start()
        except HardwareUnavailable as e:
            self._startup_issue("CORE_BOARD_UNAVAILABLE", "startup.core_board_unavailable",
                                {"board": board, "reason": str(e)},
                                f"The project names the {board} board, but it cannot be driven from this controller: "
                                f"{e}. EPW OS runs without it.", priority=2)
            return
        except Exception as e:  # noqa: BLE001 - the board must never keep the controller down
            log.error(f"CORE board service did not start: {e}", exc_info=True)
            self._startup_issue("CORE_BOARD_UNAVAILABLE", "startup.core_board_unavailable",
                                {"board": board, "reason": f"{type(e).__name__}: {e}"},
                                f"The project names the {board} board, but it cannot be driven from this controller: "
                                f"{e}. EPW OS runs without it.", priority=2)
            return
        self.core_board = service

    def request_shutdown(self, reason: str, actor: str = "SYSTEM"):
        """Asks the process to end with SHUTDOWN_EXIT_CODE - the service
        unit powers the machine off (the CORE board: battery run out,
        pushbutton held). The same shape as request_restart(); the core
        itself only stops cleanly, it never calls the operating system."""
        self.shutdown_requested = reason
        if self.audit_logger is not None:
            try:
                self.audit_logger.record("SHUTDOWN_REQUESTED", actor, reason, success=True)
            except Exception as e:  # noqa: BLE001 - the database may be unwritable on a dying supply
                log.warning(f"Shutdown request not audited: {e}")
        log.warning(f"Safe shutdown requested: {reason}")
        self.event_bus.emit("shutdown_requested", reason)

    def _configure_web_accounts(self):
        """Session timings from controller.local.json (api.session_idle_
        minutes / session_max_hours) - a controller-local choice, like
        the REST port."""
        settings = self.project_manager.get_api_settings()
        self.web_accounts.idle_seconds = max(60.0, float(settings["session_idle_minutes"]) * 60.0)
        self.web_accounts.max_seconds = max(self.web_accounts.idle_seconds, float(settings["session_max_hours"]) * 3600.0)

    def note_api_access(self, level: str):
        """An authenticated REST request happened (backend/api.py) - the
        CORE board's STUDIO LED shows a live engineering link."""
        import time
        self.last_authenticated_api_access = time.monotonic()

    def supervise_process_loop(self, max_age_s: float = 5.0):
        """main.py: from now on the process loop (Qt / headless) must call
        heartbeat() at least every `max_age_s`, or the CORE board stops
        kicking the watchdog (review 912dcba, point 1)."""
        import time
        self.process_heartbeat_max_age_s = float(max_age_s)
        self.process_heartbeat_at = time.monotonic()

    def heartbeat(self):
        import time
        self.process_heartbeat_at = time.monotonic()

    @staticmethod
    def rgb_tag_reader(tag_manager):
        """What a tag-driven LED rule reads: the tag's value when the tag
        exists and its quality is GOOD, otherwise None - and None lights
        nothing (shared/module_catalog.rgb_effect_for; review 912dcba,
        point 10). "No alarm = green" must not be green for a tag nobody
        has read."""
        from epw_os.core.tag_manager import TagQuality

        def read(tag_name):
            tag = tag_manager.get_tag(tag_name)
            if tag is None or tag.quality != TagQuality.GOOD:
                return None
            return tag.value

        return read

    # --- EPW CONNECT / ENERGY MANAGER ----------------------------------------

    def _configure_connect(self):
        """(Re)builds the connected devices and the energy manager from the
        project's `connect` / `energy` sections or this controller's own
        files. Off, and creating nothing, when neither is configured. A
        fault here is a startup issue, never a controller that does not
        start."""
        from epw_os.connect.manager import ConnectManager
        from epw_os.energy.manager import EnergyManager
        if self.connect_manager is None:
            def audit(event_type, actor, detail, success=True):
                self.audit_logger.record(event_type, actor, detail, success=success)

            def has_level(level, required):
                return self.api_auth.has_access(level, required)

            def remote_allowed():
                manager = getattr(self, "operating_mode", None)
                return manager is None or manager.remote_allowed()

            def simulated():
                training = getattr(self, "training_mode", None)
                return self.tag_manager.mode == "SIMULATION MODE" or (training is not None and training.active)

            def busy_ports():
                # Every serial port a card bus occupies - bus A and bus B.
                ports = []
                for driver in self.modbus_drivers:
                    state = driver.bus_state()
                    if state["transport"] == "RTU" and state["port"]:
                        ports.append(state["port"])
                return ports

            def switch(target, on):
                record = self.command_manager.request_command_ex(target, "CLOSE" if on else "OPEN",
                                                                 user="ENERGY MANAGER", source="ENERGY")
                return record.state not in ("BLOCKED", "FAILED", "TIMEOUT"), record.reason or ""

            self.connect_manager = ConnectManager(self.tag_manager, audit, has_level, remote_allowed, simulated,
                                                  busy_ports=busy_ports, on_state=self._on_connect_state)
            self.energy_manager = EnergyManager(self.tag_manager, switch, self.connect_manager.commands.execute,
                                                audit, has_level, remote_allowed)
        self.energy_manager.stop()
        for name, manager in (("connect", self.connect_manager), ("energy", self.energy_manager)):
            try:
                manager.configure(self.project_manager.config.get(name))
            except Exception as e:  # noqa: BLE001 - an optional module must not keep the controller down
                log.error(f"{name} not configured: {e}", exc_info=True)
                manager.issues = [f"{type(e).__name__}: {e}"]
            for i, text in enumerate(manager.issues):
                self.alarm_manager.trigger_alarm(f"{name.upper()}_CONFIG.{i}", f"EPW {name.upper()}: {text}", priority=2)

    def _on_connect_state(self, device, previous):
        alarm_id = f"CONNECT_{device.id}"
        if device.state in ("OFFLINE", "WRONG_DEVICE"):
            self.alarm_manager.trigger_alarm(alarm_id, f"{device.name}: {device.state} - {device.last_error}",
                                             source_tag=f"Ext.{device.id}.ONLINE", priority=2)
        elif device.state == "ONLINE":
            self.alarm_manager.clear_alarm(alarm_id)

    def _driver_id_for_card(self, card_id, entry=None) -> str:
        if card_id in self._modbus_card_ids:
            from epw_os.drivers.modbus_driver import driver_id_for_bus
            return driver_id_for_bus(self._modbus_card_bus.get(card_id, "A"))
        return (entry or {}).get("driver", "SIM_DRIVER")

    def _permission_bit_for(self, target: str):
        """(bit id, description) of the apparatus's permission bit, or None
        (CommandManager.permission_bits)."""
        apparatus = self.apparatus_registry.get(target)
        bit_id = getattr(apparatus, "permission_bit", "") if apparatus is not None else ""
        if not bit_id:
            # A DO point commanded on its own (the per-channel CLOSE/OPEN
            # definitions) carries its own permission bit (owner 2026-09-24).
            for point in self.project_manager.get_point_registry():
                if point.get("address") == target and point.get("permission_bit"):
                    bit_id = point["permission_bit"]
                    break
        if not bit_id:
            return None
        entry = self.internal_bits.entry(bit_id) or {}
        return bit_id, entry.get("description") or ""

    def _driver_id_for_tag(self, tag_name) -> str:
        from epw_os.core.addressing import try_parse_address
        parsed = try_parse_address(tag_name)
        return self._driver_id_for_card(parsed[0]) if parsed else "SIM_DRIVER"

    def _set_simulated_analog_tags(self, tag_names):
        """The simulator produces values only for analog points on cards
        it serves - never for a card the Modbus driver reads."""
        self.sim_driver.set_analog_tags([t for t in tag_names if self._driver_id_for_tag(t) == "SIM_DRIVER"])

    def _bridge_driver_to_tag(self, tag_name, value, quality):
        from epw_os.core.tag_manager import TagQuality
        q = TagQuality(quality) if isinstance(quality, str) else quality
        self.tag_manager.update_tag(tag_name, value, q)

    def _handle_mode_request(self, new_mode: str):
        log.info(f"System mode transitioning to {new_mode}")
        self.tag_manager.set_mode(new_mode)

    def _on_login_attempt(self, level: str, success: bool):
        detail = f"Login attempt at {level} level" if success else f"Failed login attempt at {level} level"
        self.audit_logger.record("LOGIN", level, detail, success=success)

    def _on_pin_changed(self, level: str):
        self.audit_logger.record("PIN_CHANGE", level, f"{level} PIN changed", success=True)

    def _on_login_lockout(self, level: str, duration_seconds: float):
        self.audit_logger.record(
            "LOGIN_LOCKOUT", level,
            f"{level} locked out for {duration_seconds:.0f}s after repeated failed PIN attempts",
            success=False,
        )

    def _on_driver_comm_ok(self, device_id: str):
        """A driver reported a successful poll cycle for device_id - mark it
        alive and re-check every device's watchdog (cheap: a handful of
        devices) so a driver that later stalls still flips to COMM_FAILURE."""
        self.device_manager.update_comm(device_id)
        self.device_manager.check_watchdogs()

    def _on_device_status_changed(self, device_id: str, status: str):
        """Bridge DeviceManager's internal status to the GUI-facing
        Device.<id>.Status tag - created the first time this fires for a
        given device_id, updated on every later change. Also raises/
        clears a real AlarmManager alarm on COMM_FAILURE - the only
        device-status transition genuinely live in this system today
        (see SESSION_REPORT.md for why COMM_FAILURE and EMERGENCY_STOP
        were chosen as the alarm-acknowledgement feature's real triggers
        instead of inventing one).

        Bug fix (Task: "luka w blokadzie komend przy awarii komunikacji
        dla urzadzen skonfigurowanych w projekcie"): this tag used to
        exist ONLY for the four hardcoded default devices (registered
        directly in TagManager.init_default_tags()'s cabinet_tags) - any
        project-configured device (TagManager.configure()'s multi-device
        path) never got one at all, silently defeating
        SafetyKernel.validate_command_safety()'s per-device
        communication-health check for every such device. Now created
        lazily here instead, for ANY device_id (default or
        project-configured), the first time its status is actually
        known - the same "create on first real signal" pattern
        SafetyKernel._ensure_bool_tag() already uses for
        Safety.<id>.Healthy/.Fault."""
        tag_name = f"Device.{device_id}.Status"
        if self.tag_manager.get_tag(tag_name) is None:
            from epw_os.core.tag_manager import TagType
            self.tag_manager.add_tag(
                tag_name, status, TagType.STRING,
                description=f"Communication status (ONLINE/OFFLINE/COMM_FAILURE) of device '{device_id}', "
                            f"as tracked by DeviceManager's poll-cycle watchdog.",
                source="SYSTEM",
            )
        else:
            self.tag_manager.update_tag(tag_name, status)

        alarm_id = f"DEVICE_COMM_{device_id}"
        if status == "COMM_FAILURE":
            self.alarm_manager.trigger_alarm(
                alarm_id, f"{device_id} communication failure", source_tag=tag_name, priority=3
            )
        else:
            self.alarm_manager.clear_alarm(alarm_id)

    def _on_alarm_acknowledged(self, alarm):
        """Bridges AlarmManager's existing acknowledgement event to
        SafetyKernel's Fault-latch clearing - see
        SafetyKernel.on_alarm_acknowledged()'s docstring. A no-op for any
        alarm_id SafetyKernel didn't itself raise (DEVICE_COMM_*,
        EMERGENCY_STOP, or anything else - on_alarm_acknowledged() checks
        the id itself and ignores what it doesn't recognize)."""
        self.safety_kernel.on_alarm_acknowledged(alarm.id, alarm.ack_user)

    def _on_tag_changed_for_alarms(self, tag_name, value, quality):
        """EMERGENCY_STOP is a registered tag nothing currently writes in
        this simulated environment, but it's the one other genuinely
        safety-relevant real tag in the system (read by safety_kernel.py/
        interlock_engine.py, both untouched here) - alarming on it is
        purely observational, not a safety decision."""
        if tag_name == "EMERGENCY_STOP":
            if value:
                self.alarm_manager.trigger_alarm(
                    "EMERGENCY_STOP", "EMERGENCY STOP active", source_tag="EMERGENCY_STOP", priority=4
                )
            else:
                self.alarm_manager.clear_alarm("EMERGENCY_STOP")

    def startup(self):
        """
        Executes controlled startup lifecycle.
        """
        log.info("EPWCore Startup Sequence Initiated.")
        from epw_os.core.health_manager import SubsystemState
        self.lifecycle = "STARTING"

        # 0. Database first. *.db files are gitignored, so a fresh checkout
        # (or a clean CI runner) has no database at all until migrations
        # create it - and loading the project already writes audit entries
        # (IntrusionManager restoring the arming state, settings written
        # back to projekt.epw), so the tables must exist before step 1.
        from epw_os.db.database import run_migrations
        run_migrations()

        # 1. Initialize configuration / project
        self.startup_issues = []
        self.project_manager.set_audit_sink(self.audit_logger, lambda: self.access_manager.level)
        self.project_manager.load_project()
        self._report_project_load()
        from epw_os.core.operating_mode import OperatingModeManager
        self.operating_mode = OperatingModeManager(
            self.event_bus, self.audit_logger,
            load=self.project_manager.get_operating_mode, save=self.project_manager.set_operating_mode,
            load_place=self.project_manager.get_control_place, save_place=self.project_manager.set_control_place)

        # Apparatus register (task "runtime czyta projekt.epw", 3.2) - the
        # project's "devices", plus the Main View symbol bindings: from the
        # screens embedded in projekt.epw (each screen object's deviceId),
        # by designation for whatever the screens do not bind (see
        # apparatus.bind_roles_from_screens()).
        from epw_os.core.apparatus import (MAIN_VIEW_ROLE_DESIGNATIONS, apparatuses_from_records,
                                           bind_roles_from_screens)
        self.apparatus_registry.set_apparatuses(apparatuses_from_records(self.project_manager.get_apparatuses()))

        # Who may operate the alarm system (task "alarmówka: stopnie
        # dostępu"). The project says who exists and what they may do;
        # their codes stay in this controller's own access file, so a
        # user is known the moment the project lands and can sign in the
        # moment an Engineer sets their code on the panel.
        users = self.project_manager.get_intrusion_users()
        if users:
            count = self.access_manager.set_users(users)
            log.info(f"Alarm system users from the project: {count}.")
        else:
            self.access_manager.set_users([])
        self._configure_web_accounts()
        bind_roles_from_screens(self.apparatus_registry, self.project_manager.get_embedded_screens(),
                                MAIN_VIEW_ROLE_DESIGNATIONS)
        self._refresh_synoptic_status()
        # The simulated plant answers the project's own apparatuses (an
        # output written by the simulator driver closes/opens the CLOSED
        # contact a moment later), so the command loop and the screens
        # work end to end without hardware - see simulated_plant.py.
        from epw_os.simulation.simulated_plant import plant_mappings_from_apparatuses
        self.simulated_plant.add_mappings(plant_mappings_from_apparatuses(self.project_manager.get_apparatuses()))

        # Feature configuration (Task: "okno konfiguracji, w ktorym
        # wlacza i wylacza sie poszczegolne funkcje sterownika") - read
        # right after load_project() so every conditional construction
        # below (switching_counters/service_notes/intrusion/analog
        # inputs) already knows the real, persisted answer. GRANICE:
        # "Domyslnie WSZYSTKIE funkcje wlaczone... bez migracji" -
        # normalize_enabled_features() backfills a missing/old-format
        # section to all-True, so an existing project behaves exactly
        # as it always did.
        from epw_os.core.feature_config import normalize_enabled_features, is_feature_enabled
        self.enabled_features = normalize_enabled_features(self.project_manager.get_enabled_features())
        self._report_state_problem()

        # Switching counters (Task: liczba przelaczen i czas w stanie
        # zamknietym per aparat) - constructed here, not in __init__,
        # specifically because it must load persisted data
        # (project_manager.get_switching_counters()) AFTER
        # load_project() above has actually populated project_manager's
        # config, not before. Subscribes to tag_changed immediately on
        # construction, well before any DI tag can change below. Only
        # constructed at all when the feature is enabled - see
        # _start_switching_counters()/_stop_switching_counters() for the
        # same pair of steps run again later at runtime, from
        # set_feature_enabled().
        if is_feature_enabled(self.enabled_features, "switching_counters"):
            self._start_switching_counters()

        # Service notes (Task: historia serwisowa przypisana do aparatu)
        # - same "must load persisted data after load_project()" reason
        # as switching_counters above. No start()/stop() lifecycle at
        # all (unlike switching_counters/historian): notes are added one
        # at a time by a person, synchronously, and saved immediately -
        # there is no background thread or buffered state to run/flush.
        # Only constructed at all when the feature is enabled.
        if is_feature_enabled(self.enabled_features, "service_notes"):
            self._start_service_notes()

        # Configure dynamically from project config (task "migracja
        # adresacji" - configure() is now the ONLY path, called
        # unconditionally; an empty `devices` list correctly produces
        # zero DI/DO tags - see configure()'s own docstring).
        devices = self.project_manager.config.get("devices", [])
        self.tag_manager.configure(devices)
        self._configure_io_driver(devices)
        for dev in devices:
            self.device_manager.register_device(dev.get("id"), self._driver_id_for_card(dev.get("id"), dev),
                                                dev.get("timeout", 5.0))
        sim_device_ids = [dev.get("id") for dev in devices
                          if self._driver_id_for_card(dev.get("id"), dev) == "SIM_DRIVER"]

        # Main View's cabinet-status panel and electricity-simulation
        # tags (Device.*.Status, Sim.*, Meas.*) - unconditional,
        # same as before this task (previously bundled into
        # init_default_tags(), which only ran in the "no devices" branch
        # this if/else used to have - see tag_manager.py's own docstring
        # for why splitting them apart rather than also making them
        # conditional preserves EXACTLY the same behavior for both cases,
        # not a new one).
        self.tag_manager.init_simulation_and_cabinet_tags()
        # Before the logic program is loaded: it may read Ext.* / Energy.*.
        self._configure_connect()
        # The simulator's own demo devices (drivers/simulator_driver.py's
        # SIMULATED_DEMO_DEVICES) back the Device.*.Status tags seeded just
        # above, so the cabinet-status panel has something live behind it
        # on a bench with no hardware. Etap A: the list used to sit here,
        # twice, under the name `default_devices`, where it read like the
        # controller's own default hardware. It is the SIMULATOR's set and
        # now says so.
        # A real project device sharing one of these four ids is registered
        # twice (register_device()/set_devices() below are both idempotent
        # on id) - harmless, not a new collision this task introduces.
        from epw_os.drivers.simulator_driver import SIMULATED_DEMO_DEVICES
        for dev_id in SIMULATED_DEMO_DEVICES:
            self.device_manager.register_device(dev_id, "SIM_DRIVER", timeout=5.0)
        sim_device_ids = sim_device_ids + [d for d in SIMULATED_DEMO_DEVICES if d not in sim_device_ids]

        # SimulatorDriver polls these device IDs on its own cycle and reports
        # comm-ok heartbeats for each, which _on_driver_comm_ok() turns into
        # real ONLINE/OFFLINE transitions instead of a static default.
        self.sim_driver.set_devices(sim_device_ids)

        # Intrusion alarm system (Task: "system alarmowy") - constructed
        # here, not earlier: needs load_project() (above) to have
        # actually populated project_manager's config so
        # get_intrusion_zones()/get_intrusion_lines() return real
        # persisted data, AND needs the DI/device tags just registered
        # above to already exist so it can seed each supervision line's
        # live violated state right now instead of only from a future
        # tag_changed event (same "don't rely solely on a future signal"
        # reasoning as the time sync indicator / training mode / alarms
        # status-bar widgets). GRANICE: does not touch safety_kernel.py,
        # the permission matrix, Kiosk/Training Mode, or the API/auth -
        # see intrusion_manager.py's own module docstring for the full
        # scope boundary (never writes to any driver/output tag).
        # Only constructed at all when the feature is enabled.
        if is_feature_enabled(self.enabled_features, "intrusion"):
            self._start_intrusion()

        # Analog Inputs: a dynamic, operator-managed points collection, not
        # part of the devices/init_default_tags split above - registered
        # from ProjectManager's own persisted list regardless of which
        # device-config path was taken (a point isn't tied to a physical
        # device slot the way DI/DO are). See add_analog_point()/
        # remove_analog_point() for how the set changes at runtime, and
        # ProjectManager.get_analog_points() for the one-time migration
        # from the old fixed-AI1..AI16 format. Only registered at all
        # when the feature is enabled - the persisted points list itself
        # is untouched either way (Task: "wylaczenie nigdy nie kasuje
        # danych"), only whether their TAGS exist right now.
        if is_feature_enabled(self.enabled_features, "analog_inputs"):
            self._register_analog_input_tags()

        # Process protections (page-split task, part 1 - "Zabezpieczenia
        # procesowe") - constructed here, AFTER analog input tags are
        # registered just above, for the same "seed from a live tag,
        # not just a future event" reason intrusion is constructed after
        # DI/device tags exist. Independent of "protection_settings"
        # (Elektryczne) - see nav_model.py's own module docstring on why
        # this dependency is deliberately NOT wired the way engineer_mode/
        # protection_settings is. Only constructed at all when enabled.
        if is_feature_enabled(self.enabled_features, "protection_process"):
            self._start_process_protection()

        # System.Theme: writable, drives the GUI's visual theme (Task:
        # przelaczane motywy wizualne) - registered unconditionally here,
        # same reasoning as analog_points above (not tied to which
        # devices/init_default_tags branch ran). Always seeded to the
        # Industrial default: Core knows nothing about the GUI's
        # persisted, machine-local theme preference (epw_os/gui/
        # window_state.py, not project data) - the GUI applies the
        # operator's actual saved theme on startup by writing through
        # this exact same tag right after MainWindow exists (see
        # ThemeManager.bind_tag_manager()), so "restored on restart" and
        # "changed via logic" are provably the same code path.
        from epw_os.core.themes import DEFAULT_THEME_INDEX
        from epw_os.core.tag_manager import TagType
        self.tag_manager.add_tag(
            "System.Theme", DEFAULT_THEME_INDEX, TagType.INT,
            description="Active visual theme (0=Industrial, 1=Night, 2=High Contrast, "
                        "3=Cyberpunk, 4=SimCity 2000)",
            source="SYSTEM",
        )

        # Apply any persisted operator-edited tag descriptions on top of the
        # defaults (e.g. custom DI labels saved from the GUI).
        for tag_name, desc in self.project_manager.get_tag_descriptions().items():
            self.tag_manager.set_description(tag_name, desc)
        # Point registry (task "runtime czyta projekt.epw", 3.1): where each
        # terminal is and the technician's note for it, onto its tag.
        for point in self.project_manager.get_point_registry():
            self.tag_manager.set_point_info(point["address"], location=point.get("location", ""),
                                            technical_note=point.get("technical_note", ""))

        commands = self.project_manager.config.get("commands", {})
        # Task "wyłącznik jednocewkowy bistabilny": every SWITCHED
        # apparatus the project defines gets its own `<id>.CLOSE`/
        # `<id>.OPEN` definitions, built from its command_style
        # (apparatus.apparatus_command_definitions()) - on top of, never
        # instead of, the per-DO defaults below, which stay the raw
        # per-channel commands they always were.
        from epw_os.core.apparatus import apparatus_command_definitions
        apparatus_commands = apparatus_command_definitions(
            [self.apparatus_registry.get(i) for i in self.apparatus_registry.list_ids()],
            driver_for_tag=self._driver_id_for_tag,
        )
        if apparatus_commands:
            self.command_manager.load_definitions(apparatus_commands)
        if commands:
            self.command_manager.load_definitions(commands)
        else:
            # Task "migracja adresacji": the old DO01-DO04-wired-to-DI1-DI4
            # special case is GONE along with the flat scheme itself - it
            # had no natural generalization to a real, multi-device ADA
            # card (there is no structural "first four channels are
            # special" concept once channel numbers aren't project-wide
            # slots anymore, only per-card). Every real DO channel
            # configure() just created is now self-contained instead -
            # each tag is both the command output and its own feedback -
            # the same pattern the old flat scheme already used for its
            # OWN majority case (DO05-DO64). Built from whatever DO tags
            # actually exist (addressing.is_address(), not a range()), so
            # this scales to any number of ADA cards/channels a project
            # has, or none at all (an empty `devices` project correctly
            # gets zero default command definitions - nothing to route to).
            self.command_manager.load_definitions(self._default_do_commands())

        # Task "Studio osadza ekrany i logikę w projekt.epw": the compiled
        # logic comes out of projekt.epw itself (Studio embeds it on every
        # save); the .epwlogic.runtime.json path in controller.local.json
        # is only the fallback for a project saved before that task.
        embedded_logic = self.project_manager.get_embedded_logic_runtime()
        logic_file = self.project_manager.get_logic_file()

        # The scan needs a way to reach the plant before it can start:
        # inputs off the TagManager image, outputs through the driver
        # layer's own boundary (never around it), SYS.* signals off this
        # controller's real managers. Built here, not in __init__, because
        # the driver/force managers it routes through do not exist that
        # early.
        from epw_os.core.logic_runtime import SystemSignalSource, TagIOProvider
        from epw_os.core.security_signals import SecuritySignalSource
        self.logic_engine.attach_io(TagIOProvider(
            self.tag_manager,
            write_digital=self._logic_write_digital,
            write_analog=self._logic_write_analog,
            force_manager=self.force_manager,
            access_manager=self.access_manager,
            system_signals=SystemSignalSource(
                health_manager=self.health_manager,
                access_manager=self.access_manager,
                training_mode=self.training_mode,
                time_sync_monitor=self.time_sync_monitor,
                # None whenever the intrusion module is not in this
                # controller's composition - every SEC read then answers
                # the safe value and every SEC command is refused, which
                # is exactly right for logic that arms an alarm system
                # this controller does not have.
                security=SecuritySignalSource(lambda: self.intrusion_manager),
                sources=self._signal_sources(),
            ),
            audit_logger=self.audit_logger,
        ))
        # Where the program's retentive internal signals (MR./MWR.) live
        # between runs - the controller's own runtime state file.
        self.logic_engine.attach_retentive_store(
            self.project_manager.get_retentive_signals,
            self.project_manager.set_retentive_signals,
        )

        if embedded_logic:
            loaded = self.logic_engine.load_program_data(embedded_logic)
        elif logic_file:
            loaded = self.logic_engine.load_program(logic_file)
        else:
            loaded = None
        if loaded is None:
            self.health_manager.update_subsystem("LOGIC_RUNTIME", SubsystemState.DEGRADED)
        elif not loaded:
            self.health_manager.update_subsystem("LOGIC_RUNTIME", SubsystemState.FAULT)
            self._startup_issue("LOGIC_PROGRAM_REJECTED", "startup.logic_rejected",
                                {"reason": self.logic_engine.last_error},
                                f"The logic program was refused and is NOT running: "
                                f"{self.logic_engine.last_error} The controller runs without user logic.",
                                priority=4)
        # A loaded program is only STARTED once the drivers are up (step 3
        # below) - see there.

        # Composition vs. logic and screens (task "runtime czyta
        # projekt.epw", 3.3) - see composition_check.py for exactly which
        # files it reads today and what to change once screens and logic
        # live inside projekt.epw.
        self._report_composition()
        
        # 2. Historian (the database itself was migrated at the top of
        # startup(), step 0).
        # Deadband config (Task: ograniczenie zapisow na karcie SD) applied
        # before start() - see project_manager.py's get_deadband_config()/
        # historian.py's configure_deadband() for the optional
        # project.json section and the sensible built-in defaults used
        # when it's absent.
        self.historian.configure_deadband(self.project_manager.get_deadband_config())
        # Retention (Task: feature/retention-and-test-fix) - same "read
        # the persisted, optional section, apply before start()" pattern
        # as the deadband config just above. GRANICE: "Retencja domyslnie
        # WYLACZONA" - get_historian_retention_config() returns 0/0 (off)
        # for a project that never configured this, so this call is a
        # no-op for every existing installation until an Engineer
        # explicitly sets a limit.
        _hist_retention = self.project_manager.get_historian_retention_config()
        self.historian.configure_retention(
            max_days=_hist_retention.get("max_days", 0), max_rows=_hist_retention.get("max_rows", 0))
        # Same pattern for the audit log's own retention (B2) - archive_dir
        # left as "" (project has no override) falls back to
        # AuditLogger's own built-in default location.
        _audit_retention = self.project_manager.get_audit_retention_config()
        self.audit_logger.configure_retention(
            max_days=_audit_retention.get("max_days", 0), max_rows=_audit_retention.get("max_rows", 0),
            archive_dir=_audit_retention.get("archive_dir") or None)
        self.historian.start()
        self.health_manager.update_subsystem("HISTORIAN", SubsystemState.RUNNING)
        self.black_box.start()
        # Periodic background save only (GRANICE: "zapisuj okresowo oraz
        # przy zamykaniu programu", never on every state change) - the
        # manager itself has already been counting since it was
        # constructed above, immediately after load_project(). May be
        # None (feature disabled) - same tolerance shutdown()'s own
        # stop() call already has.
        if self.switching_counters is not None:
            self.switching_counters.start()
        # Same "periodic background save only" reasoning as
        # switching_counters.start() above - intrusion_manager.py's own
        # line-life supervision (part 3: violation counters/timestamps)
        # and silence/suspect check both run off this one periodic tick.
        if self.intrusion_manager is not None:
            self.intrusion_manager.start()
        self.health_manager.update_subsystem("DATABASE", SubsystemState.RUNNING)
        
        # 3. Initialize Drivers & Devices
        self.driver_manager.start_all()
        if not self.driver_manager.all_required_running():
            log.error("Required driver startup failed")
            
        self.health_manager.update_subsystem("DRIVERS", SubsystemState.RUNNING)

        # The logic scan starts HERE, not where the program was loaded a
        # few steps above: an output written by the very first scan has to
        # be able to reach the hardware, and SYS.COMMS_OK has to mean
        # something by the time the program first reads it. Both are true
        # only once the drivers are actually running.
        if loaded:
            if self.logic_engine.start():
                self.health_manager.update_subsystem("LOGIC_RUNTIME", SubsystemState.RUNNING)
            else:
                # Loaded, but the scan itself would not start - a fault,
                # not a degradation: the interlocks in that program are
                # not running.
                self.health_manager.update_subsystem("LOGIC_RUNTIME", SubsystemState.FAULT)
                self._startup_issue("LOGIC_SCAN_NOT_STARTED", "startup.logic_not_started",
                                    {"reason": self.logic_engine.last_error},
                                    f"The logic program was loaded but the scan did not start: "
                                    f"{self.logic_engine.last_error} The interlocks in that program are NOT "
                                    f"running.", priority=4)

        # 4. Time sync monitor - check once synchronously right away so the
        # status bar indicator has a real reading immediately, then keep
        # polling in the background.
        self.time_sync_monitor.check_once()
        self.time_sync_monitor.start()

        # 5. SafetyKernel health monitor - starts only after devices are
        # registered and drivers are running above, on its own background
        # thread (see safety_kernel.py) so the once-per-second check never
        # runs on, or blocks, the GUI thread.
        self.safety_kernel.start()

        # 6. MQTT integration - last, deliberately: publishes a full
        # retained snapshot of every tag registered above the moment it
        # connects (see MqttManager._publish_controller_status()), so
        # starting it only once everything else is fully configured
        # means that very first snapshot is already complete rather than
        # a partial one a moment before more tags get registered. A
        # no-op call when disabled/unavailable - see its own module
        # docstring (A2/A6: "brak biblioteki albo brak brokera NIE MOZE
        # uniemozliwic uruchomienia programu").
        # Commands from Home Assistant, over the same MQTT link that
        # already publishes state (owner's decision). The GATEWAY is what
        # decides whether a message is real, who sent it and whether they
        # may do it (core/remote_commands.py); MqttManager only carries
        # it there and publishes the answer back. Built before start() so
        # the command topic is subscribed to on the very first connect.
        #
        # Forcing is deliberately absent from the gateway's own action
        # table - a force is a tool for somebody standing at the cabinet.
        from epw_os.core.remote_commands import RemoteCommandGateway
        self.remote_commands = RemoteCommandGateway(
            internal_bits=self.internal_bits,
            operating_mode=lambda: self.operating_mode,
            access_manager=self.access_manager,
            intrusion_manager=self.intrusion_manager,
            command_manager=self.command_manager,
            project_manager=self.project_manager,
            process_protection_manager=self.process_protection_manager,
            alarm_manager=self.alarm_manager,
            audit_logger=self.audit_logger,
        )
        self.mqtt_manager.set_command_handler(self.remote_commands.handle)
        self.mqtt_manager.start()

        # 7. EPW CONNECT and ENERGY MANAGER: their tags exist since step 1,
        # polling and deciding begin only when everything above runs.
        self.connect_manager.start()
        self.energy_manager.start()

        self.is_running = True
        self.lifecycle = "RUNNING"
        # The CORE board last: its watchdog only kicks while the loops
        # above (safety kernel, logic, the bus drivers) are alive.
        self._configure_core_board()
        self.health_manager.update_subsystem("API", SubsystemState.RUNNING)
        log.info("EPWCore Startup Sequence Complete.")

    # --- Startup issues (task "runtime czyta projekt.epw") ---------------

    def _startup_issue(self, issue_id: str, key: str, params: dict, text: str, priority: int, detail=None):
        issue = {"id": issue_id, "key": key, "params": dict(params), "text": text}
        if detail is not None:
            issue["detail_key"], issue["detail_params"] = detail
        self.startup_issues.append(issue)
        (log.error if priority >= 3 else log.warning)(text)
        self.alarm_manager.trigger_alarm(issue_id, text, source_tag="", priority=priority)

    def _signal_sources(self) -> list:
        """The register's groups served by this controller, beyond SYS's
        own handlers and the alarm half: each one reads the core at every
        scan (nothing captured), so a manager replaced at runtime is
        simply read anew."""
        from epw_os.core.alarm_signals import AlarmSignals
        from epw_os.core.comm_signals import CommSignals
        from epw_os.core.device_signals import DeviceSignals
        from epw_os.core.point_role_signals import PointRoleSignals
        from epw_os.core.runtime_state_signals import RuntimeStateSignals
        # PointRoleSignals before DeviceSignals: a role the project gave a
        # DI contact wins over the device block for that one bit (etap 4).
        from epw_os.core.system_requests import SystemRequests
        return [RuntimeStateSignals(self), CommSignals(self), PointRoleSignals(self), DeviceSignals(self),
                AlarmSignals(self), SystemRequests(self)]

    def _refresh_synoptic_status(self):
        """RT.SYNOPTIC.* (core/synoptic_status.py): every screen of the
        project run through the panel's own reader, the verdict kept as
        facts for the logic and said out loud when it is bad."""
        from epw_os.core.synoptic_status import evaluate_screens
        self.synoptic_status = evaluate_screens(self.project_manager.get_embedded_screens(),
                                                self.apparatus_registry.list_ids())
        for problem in self.synoptic_status.get("problems", []):
            log.warning(f"Screens: {problem}")

    def _report_project_load(self):
        pm = self.project_manager
        if not pm.is_epw_project():
            return
        rolled_back = getattr(pm, "rolled_back", None)
        if rolled_back:
            self._startup_issue("PROJECT_ROLLED_BACK", "startup.project_rolled_back",
                                {"path": rolled_back["path"], "rejected": rolled_back["rejected"],
                                 "reason": rolled_back["reason"]},
                                f"The project installed at {rolled_back['path']} was refused at this start "
                                f"({rolled_back['reason']}); the previous project was put back from "
                                f"{rolled_back['backup']} and the refused file is kept as "
                                f"{rolled_back['rejected']}.", priority=4)
        if pm.load_error is not None:
            error = pm.load_error
            if error["key"] == "startup.project_missing":
                self._startup_issue("PROJECT_NOT_LOADED", "startup.project_missing", error["params"],
                                    f"{error['text']} The controller runs with an empty project.", priority=4)
            else:
                self._startup_issue("PROJECT_NOT_LOADED", "startup.project_refused", {"path": pm.project_file},
                                    f"Project {pm.project_file} was not loaded: {error['text']} "
                                    f"The controller runs with an empty project.",
                                    priority=4, detail=(error["key"], error["params"]))
        elif pm.load_warnings:
            self._startup_issue("PROJECT_LOAD_WARNINGS", "startup.project_warnings",
                                {"path": pm.project_file, "count": len(pm.load_warnings)},
                                f"Project {pm.project_file} loaded with {len(pm.load_warnings)} warning(s): "
                                + "; ".join(str(w) for w in pm.load_warnings), priority=2)

    def _report_state_problem(self):
        """SPEC_PROJEKT_EPW.md: losing runtime_state.json is harmless EXCEPT
        for the arming state. With intrusion zones in the project, a
        missing or damaged state file means the zones came up DISARMED
        whatever they were before - said out loud, as an alarm."""
        from epw_os.core.feature_config import is_feature_enabled
        pm = self.project_manager
        problem = pm.state_load_problem if pm.is_epw_project() else None
        if not problem or not is_feature_enabled(self.enabled_features, "intrusion") or not pm.get_intrusion_zones():
            return
        key = "startup.state_missing" if problem == "missing" else "startup.state_damaged"
        self._startup_issue("RUNTIME_STATE_LOST", key, {"path": pm.state_file},
                            f"Runtime state {pm.state_file} is {problem}: the intrusion arming state from before "
                            f"the restart is unknown - every zone started DISARMED.", priority=4)

    def _report_composition(self):
        from epw_os.core.composition_check import find_signals_outside_composition
        pm = self.project_manager
        for issue in find_signals_outside_composition(self.enabled_features, logic_file=pm.get_logic_file(),
                                                        synoptic_file=pm.get_synoptic_file(),
                                                        logic_data=pm.get_embedded_logic_runtime(),
                                                        screens_data=pm.get_embedded_screens()):
            shown = ", ".join(issue.signals[:10]) + (" ..." if len(issue.signals) > 10 else "")
            self._startup_issue(
                f"COMPOSITION_{issue.module.upper()}_{issue.source_kind.upper()}",
                f"startup.composition_{issue.source_kind}",
                {"path": issue.path, "module": issue.module, "count": len(issue.signals), "signals": shown},
                f"The {issue.source_kind} file {issue.path} refers to {len(issue.signals)} signal(s) of module "
                f"'{issue.module}', which is not part of this controller: {shown}. Those references cannot "
                f"work until the module is added to the device in Studio or the references are removed.",
                priority=3)

    # --- Analog Inputs: dynamic points -----------------------------
    # (see startup()'s registration above and page_analog_inputs.py's
    # Add Point / Remove Point buttons for the GUI side)

    def add_analog_point(self, point: dict) -> bool:
        """Registers a brand-new Analog Inputs point: a real TagManager
        tag (the live value source), persisted into project.json's
        analog_points list, and told to the simulator so it starts
        producing values for it on the next poll cycle. Returns False
        (no-op, nothing registered or persisted) if the tag name is
        already taken - by another analog point or any other tag
        (DI/DO/Cabinet/...) - tag names are a single flat namespace."""
        from epw_os.core.tag_manager import TagType
        tag_name = point["tag"]
        if not self.project_manager.structure_editable():
            log.warning(f"Refused to add analog point {tag_name!r}: points are defined in the project (Studio).")
            return False
        if self.tag_manager.get_tag(tag_name) is not None:
            return False
        self.tag_manager.add_tag(
            tag_name, 0.0, TagType.REAL,
            description=point.get("description", ""), source="HARDWARE"
        )
        points = self.project_manager.get_analog_points()
        points.append(dict(point))
        self.project_manager.save_project()
        self._set_simulated_analog_tags([p["tag"] for p in points])
        return True

    def remove_analog_point(self, tag_name: str) -> bool:
        """Unregisters an existing point - removes the live tag, drops
        its persisted record, and stops the simulator from producing
        values for it. Returns False if tag_name isn't a currently
        registered tag at all."""
        if not self.project_manager.structure_editable():
            log.warning(f"Refused to remove analog point {tag_name!r}: points are defined in the project (Studio).")
            return False
        if not self.tag_manager.remove_tag(tag_name):
            return False
        points = [p for p in self.project_manager.get_analog_points() if p["tag"] != tag_name]
        self.project_manager.set_analog_points(points)
        self.project_manager.save_project()
        self._set_simulated_analog_tags([p["tag"] for p in points])
        return True

    def update_analog_point(self, tag_name: str, point: dict):
        """Updates an existing point's description/signal config/
        technical note - not its tag name. Renaming a live tag isn't
        supported (same as every other tag in this system); remove and
        re-add under the new name instead. With projekt.epw the description
        and technical note are the point registry's (Studio) - only the
        scaling settings change here, and they go back into the project
        file (see ProjectManager._write_project_settings())."""
        points = self.project_manager.get_analog_points()
        if not self.project_manager.structure_editable():
            current = next((p for p in points if p["tag"] == tag_name), None)
            if current is None:
                return False
            for field in ("description", "technical_note"):
                if field in point and point[field] != current.get(field, ""):
                    log.warning(f"Refused to change {field} of analog point {tag_name!r}: it is defined in the "
                                f"project's point registry (Studio).")
                    return False
        self.tag_manager.set_description(tag_name, point.get("description", ""))
        for p in points:
            if p["tag"] == tag_name:
                p.update(point)
                p["tag"] = tag_name
                break
        self.project_manager.save_project()

    # --- Analog outputs (task punkt 2: AO w runtime) -----------------------

    # --- The logic program, live (task "co mamy do roboty", p. 1) ---------

    def reload_logic(self, actor: str = "", level: str = None) -> dict:
        """Re-reads the logic program from the project on disk and puts it
        into the scan, without restarting the controller.

        Everything else in projekt.epw still needs a restart (tags,
        modules and pages are built from it once, at startup - see
        shared/docs/PROJEKT_EPW_ZADANIA.md p. 3). The PROGRAM does not:
        the scan owns nothing but the program and its own thread, so
        stopping it (which drives every output it touched to its safe
        state), loading the new one and starting again is the whole
        operation - which is exactly why this is worth having before the
        bigger "reinstall the project live" is.

        Engineer level, audited: changing what the plant's interlocks do
        is at least as consequential as forcing one output. Returns
        {"success", "reason", "status"}.
        """
        from epw_os.core.access_manager import AccessLevel
        from epw_os.core.health_manager import SubsystemState
        if level is not None:
            order = AccessLevel._ORDER
            try:
                if order.index(level) < order.index(AccessLevel.ENGINEER):
                    log.warning(f"Refused to reload the logic program: level {level!r} is below Engineer.")
                    return {"success": False, "reason": "Access denied - Engineer level required.",
                            "status": self.logic_engine.get_status()}
            except ValueError:
                log.warning(f"Refused to reload the logic program: unrecognized level {level!r}.")
                return {"success": False, "reason": "Access denied - Engineer level required.",
                        "status": self.logic_engine.get_status()}

        # Straight from the file, not from the copy loaded at startup -
        # the point of this call is to pick up a project installed since.
        self.project_manager.load_project()
        embedded_logic = self.project_manager.get_embedded_logic_runtime()
        logic_file = self.project_manager.get_logic_file()

        self.logic_engine.stop()
        if embedded_logic:
            loaded = self.logic_engine.load_program_data(embedded_logic)
        elif logic_file:
            loaded = self.logic_engine.load_program(logic_file)
        else:
            loaded = None

        if loaded is None:
            self.health_manager.update_subsystem("LOGIC_RUNTIME", SubsystemState.DEGRADED)
            reason = "The project carries no logic program."
        elif not loaded:
            self.health_manager.update_subsystem("LOGIC_RUNTIME", SubsystemState.FAULT)
            reason = self.logic_engine.last_error
        elif not self.logic_engine.start():
            self.health_manager.update_subsystem("LOGIC_RUNTIME", SubsystemState.FAULT)
            reason = self.logic_engine.last_error
        else:
            self.health_manager.update_subsystem("LOGIC_RUNTIME", SubsystemState.RUNNING)
            reason = ""

        success = bool(loaded) and self.logic_engine.is_running
        if self.audit_logger is not None:
            detail = ("the logic program was reloaded and is running"
                      if success else f"the logic program was NOT reloaded: {reason}")
            self.audit_logger.record("LOGIC_PROGRAM_RELOADED", actor or "SYSTEM", detail, success=success)
        return {"success": success, "reason": reason, "status": self.logic_engine.get_status()}

    def reload_synoptic(self, actor: str = "", level: str = None) -> dict:
        """Re-reads the screens from projekt.epw and rebinds what the
        controller derives from them - the apparatus roles the Main View
        names and RT.SYNOPTIC.* - without touching the logic or the
        cards (REQ.SYSTEM.RELOAD_SYNOPTIC). The panel rebuilds its pages
        from the same event a full project reload emits, because pages
        are built from the screens and are not patchable in place.
        Engineer level, audited. Returns {"success", "reason", "problems"}."""
        from epw_os.core.apparatus import MAIN_VIEW_ROLE_DESIGNATIONS, bind_roles_from_screens
        if level is not None and not self._is_engineer(level):
            log.warning(f"Refused to reload the screens: level {level!r} is below Engineer.")
            return {"success": False, "reason": "Access denied - Engineer level required.", "problems": []}
        who = actor or "SYSTEM"
        try:
            self.project_manager.load_project()
            bind_roles_from_screens(self.apparatus_registry, self.project_manager.get_embedded_screens(),
                                    MAIN_VIEW_ROLE_DESIGNATIONS)
            self._refresh_synoptic_status()
        except Exception as e:  # noqa: BLE001 - reported, audited, never a scan crash
            reason = f"{type(e).__name__}: {e}"
            log.error(f"Screens NOT reloaded: {reason}")
            if self.audit_logger is not None:
                self.audit_logger.record("SYNOPTIC_RELOADED", who, f"the screens were NOT reloaded: {reason}",
                                         success=False)
            return {"success": False, "reason": reason, "problems": []}
        problems = list(self.synoptic_status.get("problems", []))
        if self.audit_logger is not None:
            self.audit_logger.record("SYNOPTIC_RELOADED", who, "the screens were reloaded"
                                     + (f" with {len(problems)} problem(s)" if problems else ""), success=True)
        self.event_bus.emit("project_reloaded", True)
        return {"success": True, "reason": "", "problems": problems}

    # --- reinstalling the project without a restart -------------------------

    def reload_project(self, actor: str = "", level: str = None) -> dict:
        """Re-reads projekt.epw and rebuilds everything this controller
        derives from it - cards, channel tags, apparatuses, commands,
        alarm system, protections, users, screens, logic - without
        restarting the process.

        Until now only the logic PROGRAM could be swapped live
        (reload_logic() above); everything else was built once, at
        startup, and installing a project meant a restart. Owner's
        instruction was to change that.

        What is rebuilt is exactly what startup() builds FROM THE
        PROJECT, in the same order and through the same helpers - the
        feature start/stop pair, the same _configure_io_driver(), the
        same command definitions - so there is one description of how a
        project becomes a running controller, not two that can drift.

        What is NOT touched is everything the project does not own: the
        database and the historian, the driver manager itself, the
        safety kernel, the MQTT link, the REST API, the audit log, the
        access level somebody is signed in at. Those outlive projects.

        Forces are released first, deliberately: a force pins a tag that
        the new project may not even have, and "a force survived a
        project change" is not a sentence anybody should have to say.

        The GUI is rebuilt by main.py, which listens for the
        "project_reloaded" event this emits - pages and nav entries are
        built from the project too, and neither is safely patchable in
        place (same reasoning as the language/feature-toggle rebuild).

        Engineer level, audited. Returns {"success", "reason",
        "removed_tags", "issues", "logic"}.
        """
        from epw_os.core.feature_config import is_feature_enabled, normalize_enabled_features

        if level is not None and not self._is_engineer(level):
            log.warning(f"Refused to reload the project: level {level!r} is below Engineer.")
            return {"success": False, "reason": "Access denied - Engineer level required.",
                    "removed_tags": [], "issues": [], "logic": {}}

        who = actor or "SYSTEM"
        log.warning("Reloading the project in place - the controller does NOT restart.")

        # 1. Put down everything that came from the OLD project, outputs
        # first. Stopping the scan drives every output it touched to its
        # safe state (see logic_engine.py), which is the right state to
        # be in while the plant's description is being replaced.
        self.logic_engine.stop()
        if self.force_manager is not None:
            self.force_manager.release_all(actor=who, reason="the project is being reloaded")
        old_devices = list(self.project_manager.config.get("devices", []))
        for feature, (_, stop_name) in self._FEATURE_START_STOP.items():
            if is_feature_enabled(self.enabled_features, feature):
                getattr(self, stop_name)()

        # 2. The new project itself. A refused file leaves the previous
        # one in place (ProjectManager rolls a failed install back), so
        # the controller comes back up on something valid either way -
        # but the caller is told, and so is the register.
        self.startup_issues = []
        loaded = self.project_manager.load_project()
        self._report_project_load()
        self.enabled_features = normalize_enabled_features(self.project_manager.get_enabled_features())

        # 3. Cards and their channels. reconfigure() (not configure())
        # because a card deleted in Studio has to take its DI/DO/AO tags
        # with it - configure() alone only ever adds.
        devices = self.project_manager.config.get("devices", [])
        removed_tags = self.tag_manager.reconfigure(devices)
        self._configure_io_driver(devices)
        # startup() starts the drivers in its own later step; here the
        # others are already running, so only the bus driver this call
        # may have just built needs starting. start_all() would spawn a
        # second polling thread in every driver already going.
        if self.driver_manager.is_running:
            for driver in self.modbus_drivers:
                driver.start()
        new_ids = {dev.get("id") for dev in devices}
        for dev in old_devices:
            if dev.get("id") not in new_ids:
                self.device_manager.unregister_device(dev.get("id"))
        for dev in devices:
            self.device_manager.register_device(dev.get("id"), self._driver_id_for_card(dev.get("id"), dev),
                                                dev.get("timeout", 5.0))
        sim_device_ids = [dev.get("id") for dev in devices
                          if self._driver_id_for_card(dev.get("id"), dev) == "SIM_DRIVER"]
        from epw_os.drivers.simulator_driver import SIMULATED_DEMO_DEVICES
        for dev_id in SIMULATED_DEMO_DEVICES:
            self.device_manager.register_device(dev_id, "SIM_DRIVER", timeout=5.0)
        self.sim_driver.set_devices(sim_device_ids + [d for d in SIMULATED_DEMO_DEVICES if d not in sim_device_ids])

        # 4. Apparatuses, their Main View bindings and the simulated
        # plant behind them - set_mappings(), not add_mappings(): an
        # apparatus the new project does not have must stop answering.
        from epw_os.core.apparatus import (MAIN_VIEW_ROLE_DESIGNATIONS, apparatus_command_definitions,
                                           apparatuses_from_records, bind_roles_from_screens)
        from epw_os.simulation.simulated_plant import plant_mappings_from_apparatuses
        self.apparatus_registry.set_apparatuses(apparatuses_from_records(self.project_manager.get_apparatuses()))
        bind_roles_from_screens(self.apparatus_registry, self.project_manager.get_embedded_screens(),
                                MAIN_VIEW_ROLE_DESIGNATIONS)
        self._refresh_synoptic_status()
        self.simulated_plant.set_mappings(plant_mappings_from_apparatuses(self.project_manager.get_apparatuses()))

        # Who may operate the alarm system. Their codes and remote
        # tokens are controller-local and are NOT touched: the project
        # says who exists, this machine says what their secrets are.
        self.access_manager.set_users(self.project_manager.get_intrusion_users())

        # 5. The modules the new project switches on. Same helpers
        # startup() and the feature-configuration dialog both use.
        for feature, (start_name, _) in self._FEATURE_START_STOP.items():
            if is_feature_enabled(self.enabled_features, feature):
                getattr(self, start_name)()

        # 6. Labels the operator or the project put on tags.
        for tag_name, desc in self.project_manager.get_tag_descriptions().items():
            self.tag_manager.set_description(tag_name, desc)
        for point in self.project_manager.get_point_registry():
            self.tag_manager.set_point_info(point["address"], location=point.get("location", ""),
                                            technical_note=point.get("technical_note", ""))

        # 7. Commands: cleared, then rebuilt, for the same reason
        # reconfigure() exists - a deleted apparatus must stop being
        # operable, and load_definitions() merges by key.
        self.command_manager.clear_definitions()
        apparatus_commands = apparatus_command_definitions(
            [self.apparatus_registry.get(i) for i in self.apparatus_registry.list_ids()],
            driver_for_tag=self._driver_id_for_tag,
        )
        if apparatus_commands:
            self.command_manager.load_definitions(apparatus_commands)
        commands = self.project_manager.config.get("commands", {})
        if commands:
            self.command_manager.load_definitions(commands)
        else:
            self.command_manager.load_definitions(self._default_do_commands())

        # 8. The gateway holds references to the managers just replaced
        # (the alarm system above is a NEW object), so it is rebuilt with
        # them - otherwise a command from Home Assistant would arm a
        # torn-down alarm system.
        if getattr(self, "remote_commands", None) is not None:
            from epw_os.core.remote_commands import RemoteCommandGateway
            self.remote_commands = RemoteCommandGateway(
                internal_bits=self.internal_bits,
                operating_mode=lambda: self.operating_mode,
                access_manager=self.access_manager,
                intrusion_manager=self.intrusion_manager,
                command_manager=self.command_manager,
                project_manager=self.project_manager,
                process_protection_manager=self.process_protection_manager,
                alarm_manager=self.alarm_manager,
                audit_logger=self.audit_logger,
            )
            if self.mqtt_manager is not None:
                self.mqtt_manager.set_command_handler(self.remote_commands.handle)

        # The project's connect/energy sections and the tags they create.
        self._configure_connect()
        self.connect_manager.start()
        self.energy_manager.start()
        self._configure_core_board()

        # 9. The logic program, last - it reads everything above.
        # reload_logic() re-reads the file itself, which is harmless
        # (the same file, already in hand) and keeps that method the one
        # description of how a program gets into the scan.
        logic = self.reload_logic(actor=who, level=None)
        self._report_composition()

        reason = "" if loaded is not False else "The project file was refused; the previous one is still running."
        success = loaded is not False
        if self.audit_logger is not None:
            detail = (f"the project was reloaded in place without a restart "
                      f"(revision {self.project_manager.get_project_header().get('revision')}, "
                      f"{len(removed_tags)} tag(s) removed)"
                      if success else f"the project was NOT reloaded: {reason}")
            self.audit_logger.record("PROJECT_RELOADED", who, detail, success=success)
        # main.py rebuilds the GUI on this - pages and nav entries come
        # from the project too.
        self.event_bus.emit("project_reloaded", success)
        return {"success": success, "reason": reason, "removed_tags": removed_tags,
                "issues": list(self.startup_issues), "logic": logic}

    # --- backup and restore of THIS controller ------------------------------

    def backup_bundle(self, actor: str = "", level: str = None) -> bytes:
        """This controller's own backup, as bytes ready to be written to
        a file or sent over REST.

        Engineer level, audited. Raises PermissionError below Engineer
        rather than returning an empty bundle - a caller that ignored
        the refusal would otherwise write a valid-looking file with
        nothing in it.

        What a bundle is, and why it carries no secrets, is
        core/controller_backup.py's own docstring.
        """
        from epw_os.core import controller_backup

        if level is not None and not self._is_engineer(level):
            raise PermissionError("Access denied - Engineer level required.")
        who = actor or "SYSTEM"
        data = controller_backup.build_backup(
            self.project_manager, self.access_manager, actor=who,
            api_auth=getattr(self, "api_auth", None), mqtt_manager=self.mqtt_manager)
        if self.audit_logger is not None:
            self.audit_logger.record("CONTROLLER_BACKUP_TAKEN", who,
                                     f"a backup of this controller was taken ({len(data)} bytes)",
                                     success=True)
        return data

    def restore_from_backup(self, data: bytes, actor: str = "", level: str = None,
                            restore_audit: bool = False) -> dict:
        """Puts a backup onto this controller and takes the restored
        project into service.

        Two steps, deliberately separate: controller_backup writes the
        files, and reload_project() rebuilds the running controller from
        them - the same one path every project install goes through, so
        a restore cannot invent a second way to start a project.

        A bundle that cannot be trusted is refused before anything is
        written (checksum, format, schema version); a restore is never
        half-applied.

        Returns the write report, the re-issue checklist, and what the
        reload did.
        """
        from epw_os.core import controller_backup

        if level is not None and not self._is_engineer(level):
            log.warning(f"Refused to restore a backup: level {level!r} is below Engineer.")
            return {"success": False, "reason": "Access denied - Engineer level required.",
                    "written": [], "skipped": [], "checklist": [], "reload": {}}
        who = actor or "SYSTEM"
        try:
            payload = controller_backup.read_backup(data)
        except controller_backup.BackupError as e:
            if self.audit_logger is not None:
                self.audit_logger.record("CONTROLLER_RESTORE_REFUSED", who, str(e), success=False)
            return {"success": False, "reason": str(e),
                    "written": [], "skipped": [], "checklist": [], "reload": {}}

        summary = controller_backup.describe_backup(payload)
        report = controller_backup.apply_backup(payload, self.project_manager, actor=who,
                                                 restore_audit=restore_audit)
        # The files are in place; this is what makes the controller
        # actually run them - cards, points, apparatus, the alarm
        # system's restored arming state, the logic, the panel.
        reload_result = self.reload_project(actor=who, level=None)

        if self.audit_logger is not None:
            self.audit_logger.record(
                "CONTROLLER_RESTORED", who,
                f"restored from a backup taken {summary.get('created_at')} by "
                f"{summary.get('created_by')} (project {summary.get('project_name')!r} "
                f"revision {summary.get('project_revision')}); "
                f"{len(report['checklist'])} secret(s) must be re-issued by hand",
                success=bool(reload_result.get("success")))
        return {"success": bool(reload_result.get("success")),
                "reason": reload_result.get("reason", ""),
                "summary": summary, "written": report["written"],
                "skipped": report["skipped"], "checklist": report["checklist"],
                "reload": reload_result}

    def _is_engineer(self, level) -> bool:
        from epw_os.core.access_manager import AccessLevel
        order = AccessLevel._ORDER
        try:
            return order.index(level) >= order.index(AccessLevel.ENGINEER)
        except ValueError:
            return False

    def _default_do_commands(self) -> dict:
        """The per-channel CLOSE/OPEN definitions every real DO tag gets
        when the project defines no `commands` section of its own - see
        startup()'s own long comment on why the old flat DO01-DO04
        special case is gone."""
        from epw_os.core.addressing import is_address
        definitions = {}
        for tag in self.tag_manager.list_tags():
            if not is_address(tag.name, "DO"):
                continue
            definitions[f"{tag.name}.CLOSE"] = {
                "driver_id": self._driver_id_for_tag(tag.name), "output_tag": tag.name, "output_value": True,
                "feedback_tag": tag.name, "feedback_value": True, "timeout_ms": 1500
            }
            definitions[f"{tag.name}.OPEN"] = {
                "driver_id": self._driver_id_for_tag(tag.name), "output_tag": tag.name, "output_value": False,
                "feedback_tag": tag.name, "feedback_value": False, "timeout_ms": 1500
            }
        return definitions

    def _analog_output_config(self, tag_name: str) -> dict:
        return next((point for point in self.project_manager.get_analog_output_points()
                     if point.get("tag") == tag_name), {})

    def _route_analog_output(self, tag_name: str, value) -> dict:
        """Engineering value -> raw register value -> the driver layer's
        own boundary. Everything an analog write DOES, with none of the
        gating around it: write_analog_output() adds the Engineer check
        and the audit record for an operator-initiated write, the logic
        scan (_logic_write_analog) adds neither, because a program
        writing its own output every cycle is not an operator action and
        must not fill the audit trail with one entry per scan."""
        from epw_os.core.analog_scaling import compute_raw_value
        config = self._analog_output_config(tag_name)
        raw = compute_raw_value(value, config)
        if raw is None:
            return {"success": False, "reason": f"{value!r} is not a number.", "raw": None}

        driver_id = self._driver_id_for_tag(tag_name)
        if not self.driver_manager.route_command(driver_id, tag_name, raw):
            log.error(f"Analog output {tag_name} = {value} ({raw} raw) was not written by driver {driver_id}.")
            return {"success": False, "reason": f"Driver {driver_id} did not write {tag_name}.", "raw": raw}
        return {"success": True, "reason": "", "raw": raw}

    def _logic_write_digital(self, tag_name: str, value: bool) -> bool:
        """What the logic scan calls for a DO block. Goes through
        DriverManager.route_command() - the same single boundary an
        operator command crosses, so Training Mode cuts a logic-driven
        output exactly as it cuts a commanded one."""
        return self.driver_manager.route_command(self._driver_id_for_tag(tag_name), tag_name, bool(value))

    def _logic_write_analog(self, tag_name: str, value) -> bool:
        """The AO counterpart of _logic_write_digital()."""
        return self._route_analog_output(tag_name, value)["success"]

    def write_analog_output(self, tag_name: str, value, actor: str = "", level: str = None) -> dict:
        """Sets one analog output. The caller gives the ENGINEERING value
        (42.0 °C, 65 %); the point's own scaling turns it into the raw
        register value the card expects (analog_scaling.compute_raw_value(),
        the way back from what an analog input is read through), and the
        write leaves through the driver layer's single boundary
        (DriverManager.route_command() - where Training Mode cuts, exactly
        as it does for a digital command).

        Engineer level, audited: the same bar as forcing a digital output,
        because this is the same thing on an analog channel. Returns
        {"success", "reason", "raw"}."""
        from epw_os.core.access_manager import AccessLevel
        from epw_os.core.analog_scaling import compute_raw_value
        if level is not None:
            order = AccessLevel._ORDER
            try:
                if order.index(level) < order.index(AccessLevel.ENGINEER):
                    log.warning(f"Refused to set analog output {tag_name!r}: level {level!r} is below Engineer.")
                    return {"success": False, "reason": "Access denied - Engineer level required.", "raw": None}
            except ValueError:
                log.warning(f"Refused to set analog output {tag_name!r}: unrecognized level {level!r}.")
                return {"success": False, "reason": "Access denied - Engineer level required.", "raw": None}

        from epw_os.core.addressing import is_address
        if not is_address(tag_name, "AO") or self.tag_manager.get_tag(tag_name) is None:
            log.warning(f"Refused to set {tag_name!r}: it is not an analog output of this project.")
            return {"success": False, "reason": f"{tag_name} is not an analog output of this project.", "raw": None}

        result = self._route_analog_output(tag_name, value)
        if not result["success"]:
            return result
        raw = result["raw"]

        unit = self._analog_output_config(tag_name).get("unit") or ""
        if self.audit_logger is not None:
            self.audit_logger.record("ANALOG_OUTPUT_SET", actor or "SYSTEM",
                                     f"{tag_name} set to {value}{(' ' + unit) if unit else ''} ({raw} raw)",
                                     success=True)
        return {"success": True, "reason": "", "raw": raw}

    # --- Feature configuration (Task: "okno konfiguracji funkcji") ---------
    #
    # Two kinds of helper below: a start_X()/stop_X() pair per feature that
    # actually HAS something to start/stop (switching_counters, service_notes,
    # intrusion, analog_inputs' tag registration), and set_feature_enabled()
    # itself, the one entry point that persists the change, audits it, and
    # calls the right pair - used both by startup() above (the initial
    # construction) and live, from the GUI's Feature Configuration dialog,
    # with no program restart either way (GRANICE: "zmiana ma dzialac BEZ
    # RESTARTU programu"). Features with nothing of their own to start/stop
    # (trends, power_quality, protection_settings, bus_diagnostics,
    # system_topology, engineer_mode - see SESSION_REPORT.md for the survey
    # behind that list) still go through set_feature_enabled() for the
    # persistence/audit step; there's just no corresponding helper pair to
    # call for them.

    def _start_switching_counters(self):
        from epw_os.core.switching_counters import SwitchingCounterManager
        self.switching_counters = SwitchingCounterManager(self.event_bus, self.project_manager)
        # Deferred wiring (Task: scenariusz 5 - zuzycie mechaniczne) -
        # presentation_mode already exists by the time this ever runs
        # (constructed in __init__(), before switching_counters could
        # exist even at startup) - see its own constructor comment.
        self.presentation_mode.switching_counter_manager = self.switching_counters
        if self.is_running:
            # A live (post-startup) enable - startup() itself calls
            # .start() once, later, alongside the historian/intrusion
            # start() calls, not here (self.is_running is only True
            # once startup() has already gotten that far).
            self.switching_counters.start()

    def _stop_switching_counters(self):
        if self.switching_counters is None:
            return
        self.switching_counters.stop()  # flushes pending counts, detaches from tag_changed - see its own docstring
        self.switching_counters = None
        if self.presentation_mode is not None:
            self.presentation_mode.switching_counter_manager = None

    def _start_service_notes(self):
        from epw_os.core.service_notes import ServiceNoteManager
        self.service_notes = ServiceNoteManager(self.project_manager)

    def _stop_service_notes(self):
        # No thread, no subscription, no tags - see the module survey in
        # SESSION_REPORT.md. Dropping the reference is the whole thing;
        # already-saved notes are untouched (ServiceNoteManager never
        # deletes anything it wrote).
        self.service_notes = None

    def _start_intrusion(self):
        from epw_os.core.intrusion_manager import IntrusionManager
        from epw_os.core.intrusion_history import IntrusionAlarmHistoryLogger
        self.intrusion_alarm_history = IntrusionAlarmHistoryLogger(self.project_manager, self.event_bus)
        self.intrusion_manager = IntrusionManager(self.event_bus, self.tag_manager, self.project_manager,
                                                   self.audit_logger, self.intrusion_alarm_history)
        self._start_sec_authority()
        if self.is_running:
            self.intrusion_manager.start()

    def _start_sec_authority(self):
        """Etap C, "pięć płytek": with an `ADA-SEC` card in the project the
        MODULE owns the alarm. One SecModuleAuthority per such card reads
        its reported state into tags and turns operator actions into
        requests through CommandManager; `intrusion_manager` then stores
        nothing of its own (see its module_is_authority()).

        Nothing happens for a project without that module - the software
        alarm keeps working exactly as it did."""
        from epw_os.core.sec_module_authority import SecModuleAuthority, sec_card_ids
        self.sec_authorities = {}
        card_ids = sec_card_ids(self.project_manager)
        if not card_ids:
            if self.intrusion_manager is not None:
                self.intrusion_manager.sec_authority = None
            return
        # The project's own zone/line names mapped onto the numbers the
        # module's registers hold - the same mapping the settings use, so
        # Studio, the controller and the simulator agree on which circuit
        # a number means.
        zones = [z.get("id") for z in (self.project_manager.get_intrusion_zones() or []) if z.get("id")]
        zone_numbers = {zone_id: index for index, zone_id in enumerate(zones, start=1)}
        for card_id in card_ids:
            line_numbers = self._sec_line_numbers(card_id)
            authority = SecModuleAuthority(
                self.tag_manager, card_id, command_manager=self.command_manager,
                audit_logger=self.audit_logger, alarm_manager=self.alarm_manager,
                zone_numbers=zone_numbers, line_numbers=line_numbers,
            )
            authority.register_tags()
            self.sec_authorities[card_id] = authority
        # Every alarm action is an ordinary command definition, so it goes
        # through the Safety Kernel, the logic interlock, LOCAL/REMOTE,
        # the permissions and training mode like any other command.
        from epw_os.core.sec_module_authority import sec_command_definitions
        # Etap F: the request tag is not a channel address, so the driver
        # is the one of the CARD the tag names - the bus the module is on.
        self.command_manager.load_definitions(
            sec_command_definitions(card_ids, driver_for_tag=lambda tag: self._driver_id_for_card(str(tag).split(".")[-2])))
        if self.intrusion_manager is not None:
            # One module is the ordinary case; with several, the first is
            # the one an unqualified operator action goes to. A site with
            # two panels needs the page to name which - that is a Studio
            # question, recorded rather than guessed at here.
            self.intrusion_manager.sec_authority = self.sec_authorities[card_ids[0]]
            if len(card_ids) > 1:
                log.warning(f"More than one ADA Secure module in this project ({', '.join(card_ids)}) - "
                            f"operator actions without a named module go to {card_ids[0]}.")

    def _sec_line_numbers(self, card_id: str) -> dict:
        """{line id: 1..24} for the project's lines bound to this card's DI
        terminals - the module's own line numbering, read from where the
        line says which terminal it watches."""
        prefix = f"{card_id}.DI."
        numbers = {}
        for line in self.project_manager.get_intrusion_lines() or []:
            tag = str(line.get("tag") or "")
            if not tag.startswith(prefix):
                continue
            try:
                numbers[line.get("id")] = int(tag[len(prefix):])
            except ValueError:
                continue
        return numbers

    def _stop_intrusion(self):
        if self.intrusion_manager is None:
            return
        self.intrusion_manager.teardown()  # stops its thread/timers, detaches from tag_changed, removes every Security.* tag
        self.intrusion_manager = None
        self.intrusion_alarm_history = None
        self.sec_authorities = {}

    def _start_process_protection(self):
        from epw_os.core.process_protection_manager import ProcessProtectionManager
        self.process_protection_manager = ProcessProtectionManager(
            self.event_bus, self.tag_manager, self.project_manager, self.audit_logger,
            alarm_manager=self.alarm_manager)
        # No is_running-gated .start() call, unlike switching_counters/
        # intrusion above - this module has no background thread of its
        # own (only short-lived per-protection threading.Timer delay
        # confirmations), so construction alone is already "running".

    def _stop_process_protection(self):
        if self.process_protection_manager is None:
            return
        self.process_protection_manager.teardown()  # cancels pending timers, detaches from tag_changed, removes tags
        self.process_protection_manager = None

    def _register_analog_input_tags(self):
        from epw_os.core.tag_manager import TagType
        analog_points = self.project_manager.get_analog_points()
        for point in analog_points:
            self.tag_manager.add_tag(
                point["tag"], 0.0, TagType.REAL,
                description=point.get("description", ""), source="HARDWARE"
            )
        self._set_simulated_analog_tags([p["tag"] for p in analog_points])

    def _unregister_analog_input_tags(self):
        # Deliberately does NOT touch project_manager's persisted points
        # list (unlike remove_analog_point() above, which is a real
        # delete) - only the live tags disappear; re-enabling replays
        # _register_analog_input_tags() against the same, untouched
        # list (Task: "wylaczenie nigdy nie kasuje danych").
        for point in self.project_manager.get_analog_points():
            self.tag_manager.remove_tag(point["tag"])
        self._set_simulated_analog_tags([])

    # Which feature each helper pair above belongs to - the only place
    # this mapping is spelled out, so set_feature_enabled() below stays
    # a plain lookup instead of a chain of if/elif.
    _FEATURE_START_STOP = {
        "switching_counters": ("_start_switching_counters", "_stop_switching_counters"),
        "service_notes": ("_start_service_notes", "_stop_service_notes"),
        "intrusion": ("_start_intrusion", "_stop_intrusion"),
        "analog_inputs": ("_register_analog_input_tags", "_unregister_analog_input_tags"),
        "protection_process": ("_start_process_protection", "_stop_process_protection"),
    }

    def get_feature_tag_names(self, feature: str) -> list:
        """Which TagManager tag names `feature` currently owns and would
        remove if disabled right now - used both to actually remove them
        (via the stop_X() helpers above, which recompute this
        themselves rather than trusting a possibly-stale list) and to
        warn beforehand if logic references any of them (see
        feature_referenced_by_logic()). Every feature not listed here
        owns no tags of its own (see the module survey in an earlier
        SESSION_REPORT.md revision) - trends/power_quality/
        protection_settings/bus_diagnostics/system_topology/
        engineer_mode all return []. "intrusion_history"/"intrusion_
        config" (page-split task) also return [] deliberately - they
        are pure page-visibility toggles for viewing/configuring
        "intrusion"'s OWN tags, not owners of any tag themselves."""
        if feature == "intrusion" and self.intrusion_manager is not None:
            names = []
            for zone in self.intrusion_manager.get_zones():
                for suffix in ("State", "ArmRequest", "CountdownRemaining", "AlarmMemoryActive",
                               "AlarmMemoryFirstCauseLine", "WalkTestActive"):
                    names.append(f"Security.Zone.{zone['id']}.{suffix}")
            for line in self.intrusion_manager.get_lines():
                for suffix in ("Violated", "Locked", "MultiplicityCounting", "State", "Fault", "Suspect"):
                    names.append(f"Security.Line.{line['id']}.{suffix}")
            names.extend([
                "Security.System.State", "Security.System.Alarm", "Security.System.EntryCountdownActive",
                "Security.System.ExitCountdownActive", "Security.Supervisory.Violated", "Security.System.LineFault",
                "Security.Power.MainsOk", "Security.Power.BatteryOk", "Security.System.TechnicalAlarm",
            ])
            return names
        if feature == "analog_inputs":
            return [p["tag"] for p in self.project_manager.get_analog_points()]
        if feature == "protection_process" and self.process_protection_manager is not None:
            return [f"Process.{p['id']}.Exceeded" for p in self.process_protection_manager.get_protections()]
        return []

    def feature_referenced_by_logic(self, feature: str) -> bool:
        """Best-effort check for the Task's own required warning ("jesli
        logika uzytkownika uzywa tagow tej funkcji"): True if any tag
        `feature` owns appears anywhere in the currently-loaded logic
        document - read as raw JSON, so it also covers a document that
        was REFUSED (a bad checksum, an unknown block type): a warning
        about a feature the logic references must not go quiet just
        because that logic is currently unrunnable. A tag name appearing
        as a substring of some unrelated JSON value would be a false
        positive; there are no false negatives, which is the direction
        that actually matters for a warning.

        (The engine is no longer a placeholder - it executes the program,
        so the RUNNING program's own blocks could answer this precisely.
        Deliberately not used here for the refused-document reason
        above.)"""
        tag_names = self.get_feature_tag_names(feature)
        if not tag_names:
            return False
        project = getattr(self.logic_engine, "_project", None)
        if not project:
            return False
        import json as _json
        text = _json.dumps(project)
        return any(name in text for name in tag_names)

    def set_feature_enabled(self, feature: str, enabled: bool, actor: str, level: str = None) -> dict:
        """The one entry point for turning a controller function on/off,
        used by both the GUI dialog and (for tests) direct calls. Always
        refuses for an ALWAYS_ON feature, REGARDLESS of level or of
        being called directly instead of through the dialog (Task's own
        DOWOD requirement: "funkcji z listy zabronionej NIE da sie
        wylaczyc, takze przez bezposrednie wywolanie z pominieciem
        interfejsu"). `level`, if given, must be Engineer - same
        defense-in-depth stance every other Engineer-gated core method
        in this codebase already has (e.g. IntrusionManager.add_zone()).
        Persists immediately, audits immediately, then runs the actual
        start/stop for features that have one - live, no restart.
        Returns {"success": bool, "reason": str}."""
        from epw_os.core.access_manager import AccessLevel
        from epw_os.core.feature_config import ALWAYS_ON_FEATURES, TOGGLABLE_FEATURES, is_feature_enabled
        if feature in ALWAYS_ON_FEATURES:
            log.warning(f"Refused to disable feature {feature!r}: it is always-on.")
            return {"success": False, "reason": f"'{feature}' cannot be disabled."}
        if feature not in TOGGLABLE_FEATURES:
            log.warning(f"Refused to change unknown feature {feature!r}.")
            return {"success": False, "reason": f"Unknown feature '{feature}'."}
        if not self.project_manager.structure_editable():
            log.warning(f"Refused to change feature {feature!r}: the device composition is defined in the project "
                        f"(Studio).")
            return {"success": False, "reason": "The device composition is defined in the project (Studio)."}
        if level is not None:
            order = AccessLevel._ORDER
            try:
                if order.index(level) < order.index(AccessLevel.ENGINEER):
                    log.warning(f"Refused to change feature {feature!r}: level {level!r} is below Engineer.")
                    return {"success": False, "reason": "Access denied - Engineer level required."}
            except ValueError:
                # `level` is caller-supplied; unrecognized -> denied (kept
                # unchanged), but worth a log line - same "polykane
                # wyjatki" pattern as System.Mode.
                log.warning(f"Refused to change feature {feature!r}: unrecognized level {level!r} - denying.")
                return {"success": False, "reason": "Access denied - Engineer level required."}

        enabled = bool(enabled)
        was_enabled = is_feature_enabled(self.enabled_features, feature)
        if was_enabled == enabled:
            return {"success": True, "reason": "unchanged"}  # idempotent, no duplicate audit entry

        self.enabled_features[feature] = enabled
        self.project_manager.set_enabled_features(self.enabled_features)
        self.project_manager.save_project()

        start_stop = self._FEATURE_START_STOP.get(feature)
        if start_stop is not None:
            start_name, stop_name = start_stop
            getattr(self, start_name if enabled else stop_name)()

        if self.audit_logger is not None:
            self.audit_logger.record(
                "FEATURE_ENABLED" if enabled else "FEATURE_DISABLED", actor,
                f"Feature '{feature}' {'enabled' if enabled else 'disabled'}", success=True,
            )
        return {"success": True, "reason": ""}

    # --- restart (task "wysyłanie projektu na sterownik przez REST") -------

    def request_restart(self, reason: str, actor: str = "SYSTEM"):
        """Asks the process to end with RESTART_EXIT_CODE so the service
        manager (systemd, Restart=on-failure) starts it again on the
        freshly installed project - main.py listens for the
        "restart_requested" event and closes the GUI/headless loop.
        Nothing here swaps the project under a running controller."""
        self.restart_requested = reason
        if self.audit_logger is not None:
            self.audit_logger.record("RESTART_REQUESTED", actor, reason, success=True)
        log.warning(f"Restart requested: {reason}")
        self.event_bus.emit("restart_requested", reason)

    def shutdown(self):
        """
        Executes controlled graceful shutdown.
        """
        log.info("EPWCore Shutdown Sequence Initiated.")
        self.is_running = False
        self.lifecycle = "STOPPING"

        # The CORE board first: its watchdog kicks stop with the loops it
        # supervises; LEDs off, pins released.
        if self.core_board is not None:
            self.core_board.stop()
            self.core_board = None

        # Publishes a clean, retained "offline" and joins its worker
        # thread before anything else stops - see MqttManager.stop()'s
        # own docstring. A no-op if it was never actually connected
        # (disabled/library missing/no broker configured).
        if self.mqtt_manager is not None:
            self.mqtt_manager.stop()

        # Before the drivers: the energy manager stops deciding while its
        # outputs can still be reached, then the connected devices close.
        if self.energy_manager is not None:
            self.energy_manager.stop()
        if self.connect_manager is not None:
            self.connect_manager.stop()

        # A running presentation leaves a threading.Timer scheduled for
        # its next step - stop() cancels it (and restores state) before
        # anything else shuts down, same "don't leave a dangling
        # background callback past process exit" concern as every other
        # explicit stop() in this method.
        if self.presentation_mode is not None:
            self.presentation_mode.stop(actor="System (shutdown)")
        # Forces never survive the process (SPEC: "automatycznie [...]
        # przy restarcie") - released, audited, before the drivers stop.
        force_manager = getattr(self, "force_manager", None)
        if force_manager is not None:
            force_manager.shutdown()

        # Same "don't leave a dangling background callback past process
        # exit" concern as Presentation Mode above - a zone mid-exit- or
        # entry-delay leaves its own threading.Timer scheduled.
        if self.intrusion_manager is not None:
            self.intrusion_manager.shutdown()

        # Same "don't leave a dangling background callback past process
        # exit" concern - a process protection mid-delay leaves its own
        # threading.Timer scheduled. teardown() is the same method
        # set_feature_enabled() uses to turn this module off live - this
        # module has no separate "leave tags in place, TagManager is
        # about to disappear anyway" shutdown() variant to bother with
        # (see process_protection_manager.py's own docstring on why one
        # method covers both cases here).
        if self.process_protection_manager is not None:
            self.process_protection_manager.teardown()

        # Stop runtimes
        from epw_os.core.health_manager import SubsystemState
        # stop() joins the scan thread and drives every output the program
        # ever touched to its safe state (see logic_engine.py) - the flag
        # this used to set by hand is now stop()"s own business.
        self.logic_engine.stop()
        self.health_manager.update_subsystem("LOGIC_RUNTIME", SubsystemState.STOPPING)
        
        # Flush Historian & Stop Drivers
        self.black_box.stop()
        self.historian.stop()
        if self.switching_counters is not None:
            # stop() itself does a final flush_to_project() (GRANICE:
            # "zapisuj... przy zamykaniu programu") - see
            # switching_counters.py.
            self.switching_counters.stop()
        self.driver_manager.stop_all()
        self.time_sync_monitor.stop()
        self.safety_kernel.stop()
        
        log.info("EPWCore Shutdown Sequence Complete.")

