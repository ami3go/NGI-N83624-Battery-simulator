# Modbus hardware-validation notes (N83624)

Status: **checklist — to be completed on a physical N83624.**

The Modbus codec and drivers are implemented and hardware-free tested against the
golden vectors in the vendor guide. The items below are the protocol details that a
real instrument must confirm before the codec's default framing and the SOC/SEQ
convenience methods are locked down.

Companion documents:

- `Docs/Programming Guide/N83624 Series Programming Guide-Modbus V20240130.pdf`
- [Modbus-over-Ethernet task specification](modbus_ethernet_task.md) (see §10, R1–R9)

## 1. Protocol facts to confirm

Each item lists the guide's ambiguity and what to record (raw hex please).

- [ ] **R1 — Ethernet framing.** Capture one FC `0x03` read and one FC `0x10` write
      exchange. Confirm whether the LAN interface uses the RTU frame with CRC over the
      socket (expected — the guide only ever shows RTU framing and documents a UDP mode),
      or standard Modbus TCP with an MBAP header and no CRC.
- [ ] **R2 — Event register (address 2 WR).** Determine whether writing address 2
      clears/acks latched protection events or sets them.
- [ ] **R3 — SOC registers.** Resolve the address-118 ambiguity ("present step capacity"
      vs "initial voltage") and the roles of 102/112/114/118.
- [ ] **R4 — SEQ dwell-time type.** Confirm whether address 138 is `u32` or `float`.
- [ ] **R5 — Unit id vs port.** Confirm port 7000 uses the per-request unit id = channel,
      and whether ports 7001–7024 fix/override the unit id.
- [ ] **R6 — Float word order.** Write a known non-zero value (e.g. 1.0 V) and read the
      raw 4 bytes; confirm `[low word][high word]` (expected) rather than plain big-endian.
- [ ] **R7 — Status readback-range bits.** Confirm the meaning of status bits 16–18 and
      whether readback floats at 6/8 already carry the corrected engineering value.
- [ ] **R8 — Broadcast/ID 255.** Confirm broadcast and unit-id > 24 behavior (driver
      restricts unit id to 1–24).

## 2. HIL validation checklist (`hardware` marker)

Run each step with outputs off and the bench in a safe state; always finish with a
safe shutdown. An automated HIL test suite covering the full public API lives in
`tests/test_modbus_hardware.py` (run with `pytest -m hardware`); the manual
checklist below complements it for register-level and restart-confirmation checks.

- [ ] Connect over TCP port 7000; read status (address 2).
- [ ] Read voltage (6) and current (8); confirm engineering values and units (V, mA).
- [ ] Set voltage/current, current range, output on/off; confirm with a DMM.
- [ ] Mode switch: source / charge / soc / seq (address 22).
- [ ] Fault simulation (address 180) with output off first; confirm OFP/OMP status bits.
- [ ] OVP/OCP/OPP set (200/202/204).
- [ ] Factory reset (382) — expect ~10 s save time.
- [ ] System settings: IP (61512), network connection (17990), baud (17996), beeper
      (24000), language (24002), power-off memory (62374) — channel 1 only.
- [ ] Confirm IP / network-connection changes take effect only after restart.
- [ ] `shutdown()` turns every configured channel off.

## 3. Safety notes

Software output-off is not a substitute for hardware interlocks, fusing, emergency
stop, or bench-specific safety validation. The fault-simulation relay must only be
operated with the output off and no voltage/current present at the port (guide §7.10).
