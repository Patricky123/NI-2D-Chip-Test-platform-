"""Synthetic test double; never imports NI or opens a physical resource."""
from contextlib import nullcontext
from types import SimpleNamespace
from collections import defaultdict


class MockState:
    def __init__(self, config):
        self.config = config["instrument_config"]
        self.channels = {}
        self.events = []
        self.threshold = 0.5
        self.leakage = False

    def key(self, role):
        cfg = self.config[role]
        return cfg["resource"], str(cfg["channel"])


class Channel:
    def __init__(self, session, key):
        self.session, self.key = session, key
        self.voltage_level = 0.0
        self.output_enabled = False

    def abort(self):
        self.session.state.events.append(("channel_abort", self.key))

    def initiate(self):
        self.session.state.events.append(("channel_initiate", self.key))

    def measure(self, kind):
        state = self.session.state
        if self.key == state.key("drain_dcpower"):
            vg = state.channels[state.key("gate_dcpower")].voltage_level
            return max(1e-12, 1e-7 + (vg - state.threshold) * 2e-8)
        return 2e-5 if state.leakage and self.key == state.key("gate_dcpower") else 1e-10

    def configure_arb_waveform(self, waveform_handle, gain, offset):
        self.session.state.events.append(("waveform", self.key, gain, offset))


class Channels:
    def __init__(self, session):
        self.session = session

    def __getitem__(self, name):
        key = (self.session.resource, str(name))
        if key not in self.session.state.channels:
            self.session.state.channels[key] = Channel(self.session, key)
        return self.session.state.channels[key]


class Session:
    def __init__(self, resource, state, kind, channel_name=None):
        self.resource, self.state, self.kind = resource, state, kind
        self.channel_name = channel_name
        self.channels = Channels(self)
        self.output_enabled = False
        self.routes = set()
        self.closed = False
        self.state.events.append(("open", kind, resource))

    def connect(self, input_ch, output_ch):
        if any(out == output_ch and inp != input_ch for inp, out in self.routes):
            raise RuntimeError("Mock matrix output conflict")
        self.routes.add((input_ch, output_ch))
        self.state.events.append(("connect", self.resource, input_ch, output_ch))

    def disconnect_all(self):
        self.routes.clear()
        self.state.events.append(("disconnect", self.resource))

    def create_waveform(self, waveform_data_array):
        return tuple(waveform_data_array[:1])

    def initiate(self):
        self.state.events.append(("initiate", self.kind, self.resource))
        if self.kind == "awg" and len((self.channel_name or "").split(",")) > 1:
            self.state.threshold += 0.5
        return nullcontext()

    def send_software_edge_trigger(self, trigger):
        self.state.events.append(("trigger", self.resource))
        self.state.threshold += 0.5

    def abort(self):
        self.state.events.append(("abort", self.kind, self.resource))

    def close(self):
        self.closed = True
        self.state.events.append(("close", self.kind, self.resource))


def load_mock_drivers(config):
    state = MockState(config)
    def factory(kind):
        return lambda resource, **kw: Session(resource, state, kind, **kw)
    return SimpleNamespace(
        state=state,
        nidcpower=SimpleNamespace(Session=factory("smu"), SourceMode=SimpleNamespace(SINGLE_POINT="single"), MeasurementTypes=SimpleNamespace(CURRENT="current")),
        niswitch=SimpleNamespace(Session=factory("switch")),
        nifgen=SimpleNamespace(Session=factory("awg"), OutputMode=SimpleNamespace(ARB="arb"), StartTriggerType=SimpleNamespace(SOFTWARE_EDGE="software", DIGITAL_EDGE="digital"), StartTriggerDigitalEdgeEdge=SimpleNamespace(RISING="rising"), Trigger=SimpleNamespace(START="start")),
    )
