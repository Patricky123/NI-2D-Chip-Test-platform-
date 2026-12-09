"""Logical checks only; this cannot verify physical wiring."""

def validate_config(config, *, programming=False):
    ports = config["test_port_config"]
    sl, bl, wl = (ports[k] for k in ("SL", "BL", "WL"))
    outputs = [(v["switch_resource"], v["output_channel"]) for v in ports.values()]
    outputs += [(resource, ch) for resource, group in config["off_wl_config"].items() for ch in group["output_channels"]]
    if len(set(outputs)) != len(outputs):
        raise ValueError("Multiple roles share a matrix output")
    routes = [(sl["switch_resource"], sl["input_channel"]),
              (bl["switch_resource"], bl["dcpower_input_channel"]),
              (wl["switch_resource"], wl["dcpower_input_channel"])]
    routes += [(resource, group["input_channel"]) for resource, group in config["off_wl_config"].items()]
    if len(set(routes)) != len(routes):
        raise ValueError("DC roles share a matrix input; review wiring")
    if programming:
        if not bl.get("waveform_drain_input") or not wl.get("waveform_gate_input"):
            raise ValueError("Missing independent BL/WL AWG routes")
        source = config["instrument_config"]["waveform"]["source"]
        pulse_inputs = [(source["switch_resource"], source["input_channel"]),
                        (bl["switch_resource"], bl["waveform_drain_input"]),
                        (wl["switch_resource"], wl["waveform_gate_input"])]
        if len(set(pulse_inputs)) != len(pulse_inputs):
            raise ValueError("Pulse roles share a matrix input")
    return config
