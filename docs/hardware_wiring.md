# Hardware wiring and acceptance (未实机验收)

Original code imports nidcpower, niswitch, nifgen (comment: 1.4.8). It maps chip SL/BL/WL to switch resource and output, and instrument channels to switch resource/input. The same instrument channel can be wired to more than one matrix: preserve `(channel, switch_resource)` as the joint key. Physical wiring must be verified independently of CSVs.

## Three input files
`device_info.csv`: device_id, SL, BL, WL, all_WL, source_channel, drain_dcpower_channel, gate_dcpower_channel, off_gate_dcpower_channel1, off_gate_dcpower_channel2, waveform_source, waveform_gate, waveform_drain, off_gate_voltage.
`port_switch_map.csv`: port_type, port_number, switch_resource, output_channel.
`instrument_switch_map.csv`: channel, switch_resource, input_channel.
`all_WL` is a Python list literal inside a CSV field, e.g. `"[0, 1]"`. Actual mapping CSVs are not supplied. Example configs use synthetic IDs only. Never use them for real hardware.

## Review checklist (operator, before any real run)
- Confirm NI runtime, module versions, physical switch topology, instrument aliases and channel numbering, including source-bias channel PXIe-4163:19 and actual SL route. Code sets 0.1 V, despite GND comments; determine physical Vgs/Vds definitions.
- Compare generated paths against actual cables; verify source, gate, drain, every selected/unselected WL and off-gate resource. Check DC/AWG mode transition order, relay settling, output states and compliance. No cross-matrix borrowing.
- Verify AWG BL/WL independence, trigger line and source, load impedance/gain, actual waveform amplitude and sample clock/width with suitable equipment and safe dummy load. Python sleep is not timing certification.
- Determine unselected-WL policy during programming (not reconnected in legacy programming route). Confirm actual pulse and source bias with supervisor.
- Review voltage/current limits, manual abort, independent hardware interlocks and emergency shutdown. Confirm all outputs are disabled before switching/closing. Best-effort software cleanup is not a physical interlock.
- First test offline, then supervised low-risk hardware acceptance with a vetted fixture, one selected cell; expand only after approval. Record results separately from CI. No hardware acceptance is claimed in V0.1.
