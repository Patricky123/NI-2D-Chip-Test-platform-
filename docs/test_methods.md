# Test methods

## V0.1 migrated methods
- IDVG single sweep and forward/backward dual sweep: use selected gate/drain SMU, set off WL bias, measure Id/Ig; dual sweep additionally measures two off-gate currents. Pre-ISPP default -4 to 4 V, 51 points in each direction, nominal Vd=0.5 V.
- Screening: absolute Id at the last forward point (4 V) must be at least 100 nA to continue. The runner records skipped cells rather than renaming the output directory.
- Threshold: legacy constant-current nearest sample + preceding-point interpolation, target 100 nA; forward part for dual sweep. Not yet scientifically revalidated for edge cases.
- ISPP: initial sweep, pulse, verify sweep, target tolerance and cycle limit. Defaults are retained from original code: initial nominal pulse amplitudes, 0.05 V tolerance, max one program cycle, separate raising/lowering rules; see device.py and measurements/ispp.py. Multi-target runs do not reset the cell between targets. AWG timing is not independently validated.

## Planned
Array read/write requires a verified read decision and state encoding. Vref optimization and RBER require known written bits, read bits and valid denominator. Read/program disturb require defined aggressor/victim selection and stress operation. Endurance and retention need explicit test schedules, limits and metadata. No future method is represented as an implemented measurement.
