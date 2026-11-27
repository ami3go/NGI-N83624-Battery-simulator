# Task: Modbus-over-Ethernet support for NGI N83624

Status: **Specification / task list only — no code written yet.**

Source document: `Docs/Programming Guide/N83624 Series Programming Guide-Modbus V20240130.pdf`
(section numbers below refer to that guide).

---

## 1. Objective

Add a Modbus-over-Ethernet transport to the `ngi_n83624` driver so users can read and
control an N83624 battery simulator with the standard Modbus register model, in
addition to the existing SCPI drivers (`N83624Tcp` via PyVISA, `N83624Serial` via
pyserial).

Deliverables:

1. A Modbus register-map and frame codec (pure Python, stdlib only).
2. A Modbus-over-TCP driver (`N83624ModbusTcp`), plus a Modbus-over-UDP driver
   (`N83624ModbusUdp`) because the guide documents both (see §4).
3. A high-level API surface that mirrors the existing driver methods where the
   register map supports it (`set_voltage`, `set_current`, `out_on`, `get_voltage`,
   `get_current`, `fault_simulation`, protection settings, mode selection, …).
4. Hardware-free unit / property / fake-socket integration tests.
5. A separate, clearly-marked hardware (HIL) validation checklist.

The existing SCPI drivers, historical `N83624/` import shims, and public API must
remain intact.

---

## 2. Protocol facts extracted from the guide (verified)

These are the fixed, non-negotiable constraints the implementation must honor.

### 2.1 Transport and addressing

| Item | Value |
|------|-------|
| Physical/transport | LAN (UDP **and** TCP) and RS232 (RTU). This task covers the LAN side. |
| Default IP | `192.168.0.123` (adjustable; takes effect after restart). |
| Channel ID | `1 … 24` (one battery-simulator channel per ID). |
| TCP port range | `7000 … 7024` |
| UDP port range | `7000 … 7024` |
| Port 7000 | Communication board; can address all 24 channels by unit ID. |
| Ports 7001–7024 | One port per channel (1–24); for higher data-collection rates. |
| Default serial baud | `115200` (RS232 only, out of scope unless RTU-serial is added later). |
| Network Connection register | Address `17990`: `0` = UDP, `1` = TCP (see §7). |

### 2.2 Framing and function codes

- Function code `0x03` = read multiple registers.
- Function code `0x10` = write multiple registers.
- Other function codes are reserved.
- Unit/slave ID range `1 … 248`; `255` = broadcast (no reply). The per-channel
  addressing in §7 uses `ID == channel number` (1–24).
- The guide's framing examples are **Modbus RTU framing** (ID + FC + PDU + CRC16)
  even for the Ethernet description; no MBAP header is shown anywhere. This is the
  single most important thing to verify on hardware (see §10, R1).

Verified golden vector (§5.4 of guide): writing `0x12345678` to register address `2`
produces the frame

```text
01 10 00 02 00 02 04 56 78 12 34 EE 90
```

CRC-16/MODBUS (poly `0xA001`, init `0xFFFF`) over
`01 10 00 02 00 02 04 56 78 12 34` = `0x90EE`, transmitted low byte first
(`EE 90`). ✅ verified against the guide.

> **Stream-framing note (implementation).** RTU has no length field and no delimiter,
> so over a TCP stream the reader must consume the *exact* number of response bytes
> derived from the request (FC `0x03`: `3 + 2·count + 2` CRC; FC `0x10`: `8`) rather
> than waiting for a terminator. UDP needs no framing beyond the datagram boundary.

### 2.3 32-bit value encoding (critical)

- All register start addresses are **even**.
- Read/write lengths are always **even** register counts.
- Every value occupies **4 bytes = 2 registers**.
- Multiple bytes are **big-endian within each 16-bit word**, but the **low-order
  16-bit word is placed first (lower address), the high-order word second**. This is
  the classic "low-word-first / CDAB" order.

Verified examples:

```text
0x12345678  ->  low word 0x5678, high word 0x1234  ->  bytes 56 78 12 34
IP 192.168.0.123 (C0 A8 00 7B) ->  bytes 7B 00 A8 C0
```

Consequence for `Float` (IEEE-754) registers: pack to 4 big-endian bytes, then emit
`[b2 b3 b0 b1]` (i.e., swap the two 16-bit words). `Uint32`/`int` registers use the
same word swap.

### 2.4 Value units

| Quantity | Unit |
|----------|------|
| Voltage (set / readback / OVP) | V |
| Current (limit / readback / OCP) | mA |
| Resistance | mΩ |
| Capacity | mAh |
| Power | W (readback) |
| Dwell time | s |
| Active upload time | ms |

---

## 3. Register map (canonical target)

Compiled from §7. **Addresses are 4-byte values at even word addresses.**

Legend — Access: `RO` read-only, `WR` write-only, `OR` observe/read-only,
`RW` read+write. Type: `u32` unsigned 32-bit, `i32` signed 32-bit, `f32` IEEE-754.

### 3.1 Basic operation (§7.1)

| Addr | Access | Type | Name | Notes |
|------|--------|------|------|-------|
| 2 | RO | u32 | Status register | Bit0 ON/OFF, Bit1 OVP, Bit2 OCP, Bit3 OPP, Bit4 OTP, Bit5 OFP, Bit6 OMP, Bits16–18 readback range (0 high, 2 low) |
| 2 | WR | u32 | Event register | Same bit layout as status (write to clear/ack latched events — **verify semantics** R2) |
| 6 | RO | f32 | Readback voltage | |
| 8 | RO | f32 | Readback current | |
| 10 | RO | f32 | Readback power | |
| 12 | RO | f32 | Readback resistance | |
| 14 | RO | f32 | Charging capacity | |
| 20 | WR | u32 | Output switch | `0` off, `1` on |
| 22 | WR | u32 | Function mode | `0` source, `1` charge, `3` SOC test, `128` SEQ |

### 3.2 Source mode (§7.2)

| Addr | Access | Type | Name | Notes |
|------|--------|------|------|-------|
| 24 | WR | u32 | Current range | `0` high, `2` low, `3` auto |
| 40 | WR | f32 | Constant voltage | V |
| 42 | WR | f32 | Current limit | mA |

### 3.3 Charge mode (§7.3)

| Addr | Access | Type | Name | Notes |
|------|--------|------|------|-------|
| 60 | WR | f32 | Output voltage | V |
| 62 | WR | f32 | Output current limit | mA |
| 64 | WR | f32 | Resistance | mΩ |
| 66 | RO | f32 | Readback voltage | V |

### 3.4 SOC edit (§7.4)

| Addr | Access | Type | Name | Notes |
|------|--------|------|------|-------|
| 98 | WR | u32 | File No. | 1–8 |
| 100 | WR | u32 | Total steps | 0–200 |
| 104 | WR | u32 | Step No. | 1–200 |
| 106 | WR | f32 | Present step capacity | mAh |
| 108 | WR | f32 | Constant voltage | V |
| 110 | WR | f32 | Simulation internal resistance | mΩ |
| 116 | WR | f32 | Output current limit | mA |

### 3.5 SOC test (§7.5)

| Addr | Access | Type | Name | Notes |
|------|--------|------|------|-------|
| 92 | OR | f32 | Open-circuit voltage | |
| 96 | OR | f32 | Resistance for present step | |
| 102 | OR | f32 | Initial capacity | |
| 112 | OR | u32 | Present step | |
| 114 | OR | f32 | Present capacity | Appears in §7.4 example ("Obtain present capacity") |
| 118 | WR | f32 | Initial voltage / present-step capacity | **Guide is inconsistent** (see R3) |

### 3.6 SEQ edit (§7.6)

| Addr | Access | Type | Name | Notes |
|------|--------|------|------|-------|
| 120 | WR | u32 | SEQ file No. | 1–10 |
| 126 | WR | u32 | Total steps | 0–200 |
| 128 | WR | u32 | File cycle times | 0–100 |
| 130 | WR | u32 | Step No. | 1–200 |
| 132 | WR | f32 | Step constant voltage | V |
| 134 | WR | f32 | Step current limit | mA |
| 136 | WR | f32 | Step resistance | mΩ |
| 138 | WR | u32 | Step dwell time | s; guide's §7.6.8 types it `u32` but the example writes it as float — verify (R4) |
| 140 | WR | i32 | Link start step | −1 … 200 (`−1` = no link) |
| 142 | WR | i32 | Link stop step | −1 … 200 |
| 144 | WR | u32 | Link cycle times | 0–100 |

### 3.7 SEQ run (§7.7)

| Addr | Access | Type | Name | Notes |
|------|--------|------|------|-------|
| 122 | WR | u32 | SEQ file No. | 1–10 |
| 124 | RO | u32 | Present step No. | |
| 146 | RO | f32 | Present step dwell time | |
| 148 | RO | u32 | Present file cycle times | |

### 3.8 CAN setting (§7.8)

| Addr | Access | Type | Name | Notes |
|------|--------|------|------|-------|
| 210 | RO | u32 | CAN ID | |
| 212 | WR | u32 | Active upload time | ms; `0` off, otherwise ≥ 60 |
| 214 | WR | u32 | CAN baud rate | |
| 216 | RO | u32 | Extension ID address | |
| 228 | WR | u32 | Sense rate | `0` 10 ms, `1` 120 ms, `2` 480 ms |

### 3.9 Protection (§7.9)

| Addr | Access | Type | Name | Notes |
|------|--------|------|------|-------|
| 200 | WR | f32 | OVP | V |
| 202 | WR | f32 | OCP | mA |
| 204 | WR | f32 | OPP | W |

### 3.10 Fault simulation (§7.10, optional)

| Addr | Access | Type | Name | Notes |
|------|--------|------|------|-------|
| 180 | WR | u32 | Fault simulation | `0` normal, `1` open positive, `4` open negative, `8` output short, `96` reverse polarity. Only in power mode; turn output off first. |

### 3.11 Factory reset (§7.11)

| Addr | Access | Type | Name | Notes |
|------|--------|------|------|-------|
| 382 | WR | u32 | Factory reset | Write `1`. Takes ~10 s. Resets IP to `192.168.0.123`, ID to 1, baud to 115200, power-off memory off. |

### 3.12 System setting (§7.12) — **channel 1 only**

| Addr | Access | Type | Name | Notes |
|------|--------|------|------|-------|
| 61512 | WR | u32 | IP address | Word-swapped (see §2.3); effective for channel 1 write only |
| 17990 | WR | u32 | Network connection | `0` UDP, `1` TCP; channel 1 only |
| 17996 | WR | u32 | Serial baud rate | 9600/19200/38400/57600/115200; channel 1 only |
| 24000 | WR | u32 | Beeper | `0` off, `1` on; channel 1 only |
| 24002 | WR | u32 | Language | `0` Chinese, `1` English; channel 1 only |
| 62374 | WR | u32 | Power-off memory | `0` unsave, `1` save |

---

## 4. Design decisions and assumptions

| # | Decision | Rationale |
|---|----------|-----------|
| D1 | Implement the Modbus frame codec in-repo (CRC16, FC 0x03/0x10, RTU + optional MBAP). Do **not** add a hard dependency on `pymodbus`. | The guide shows RTU framing over the socket, which `pymodbus`'s TCP client (MBAP, no CRC) would not reproduce directly. The codec is ~100 lines and keeps the repo's "minimal deps" stance. |
| D2 | Primary deliverable is **TCP** (`N83624ModbusTcp`); **UDP** (`N83624ModbusUdp`) is a second deliverable sharing the same codec. | Both are explicitly documented; TCP is the natural "over Ethernet" default. |
| D3 | Default framing = **Modbus RTU frame (with CRC16) carried over the TCP/UDP socket**, mirroring the guide. Make the framing a small strategy object so standard MBAP (no CRC) can be selected without touching the register logic. | See R1 — the guide never shows MBAP. |
| D4 | A single driver instance talks to **one host:port**. Channel selection is expressed by the Modbus **unit ID** (= channel number), matching the guide's "ID is the same as the selected channel." | Ports 7001–7024 are exposed as an optional per-channel fast-path connection mode. |
| D5 | Reuse the existing validation helpers (`range_check`, `validate_channel`, `validate_channel_range`), exception hierarchy, and the "explicit validation, no silent clamping" philosophy. | Consistency with v0.2.0. |
| D6 | Do **not** force the Modbus driver through the SCPI `_N83624Base` string command/`storage()` path. Build a parallel `_N83624ModbusBase` that exposes the same high-level method names, implemented on top of a small register primitive layer. | Modbus is register/binary, not SCPI text. Reusing the SCPI `cmd.*` builders directly would be artificial and would entangle the reviewed code. |
| D7 | Keep the public method surface for the operations the register map actually supports; do not fabricate SCPI-only features (e.g., temperature readback, arbitrary SCPI passthrough). | Fidelity to the Modbus guide. |

---

## 5. Proposed architecture

```
ngi_n83624/modbus.py          # register map, value pack/unpack, CRC16, frame codec
ngi_n83624/driver_modbus.py   # _N83624ModbusBase + N83624ModbusTcp + N83624ModbusUdp
```

### 5.1 `ngi_n83624/modbus.py`

- `ModbusRegister` dataclass: `address`, `name`, `access`, `dtype` (`u32`/`i32`/`f32`),
  `unit`, `description`, `min`, `max`, `enum` (optional value labels).
- `REGISTER_MAP`: frozen mapping `name -> ModbusRegister` (single source of truth;
  generated from the tables in §3).
- Codec helpers:
  - `pack_value(dtype, value) -> tuple[int, int]` (two 16-bit words, low word first).
  - `unpack_value(dtype, words: tuple[int, int]) -> int | float`.
  - `pack_float32(value) -> tuple[int, int]`, `unpack_float32(words) -> float`.
  - `modbus_crc16(data: bytes) -> int`.
  - `build_read_request(unit, address, count) -> bytes`.
  - `build_write_request(unit, address, words) -> bytes`.
  - `parse_read_response(data) -> list[int]` (16-bit words).
  - `parse_write_response(data) -> tuple[int, int]` (address, count).
  - `parse_exception(data) -> (function_code, exception_code)` → maps to a typed error.
- Frame strategy: `RtuFraming` (adds CRC, parses CRC) and `MbapFraming` (7-byte MBAP
  header, no CRC) behind one `build_frame`/`parse_frame` interface.

### 5.2 `ngi_n83624/driver_modbus.py`

- `_N83624ModbusBase` (parallel to `_N83624Base`):
  - transport-agnostic high-level methods mapped to register primitives;
  - same `working_channels`, `max_channels`, `send_delay`, locking, `is_connected`,
    context-manager, and `shutdown()` conventions;
  - private primitives the transports implement:
    `_read_registers(channel, address, count) -> list[int]`,
    `_write_registers(channel, address, words) -> None`;
  - convenience wrappers `_read_u32/_read_i32/_read_f32/_write_u32/_write_i32/_write_f32`;
  - high-level API (see §6).
- `N83624ModbusTcp(_N83624ModbusBase)` — `socket`-based, with timeout, retry budget,
  reconnect, frame/CRC validation, and deterministic close.
- `N83624ModbusUdp(_N83624ModbusBase)` — `socket`-based datagram variant, same API.

### 5.3 Wiring

- `ngi_n83624/__init__.py`: export `N83624ModbusTcp`, `N83624ModbusUdp`.
- `ngi_n83624/legacy.py` and `N83624/` shims: add `n83624_06_05_class_modbus_tcp`
  (and `_modbus_udp`) aliases, mirroring the existing naming pattern.
- `pyproject.toml`: no new runtime dependency (stdlib `socket` only); update keywords
  to include `Modbus`.

---

## 6. Public API surface

Mirror the existing high-level names, mapped to registers:

```python
from ngi_n83624 import N83624ModbusTcp

ngi = N83624ModbusTcp("192.168.0.123", port=7000, unit_id=1, timeout_s=5.0)
try:
    print(ngi.connect())          # open socket; health-check = read status reg (addr 2)
    ngi.working_channels = [1, 16]
    ngi.set_current(500)
    ngi.set_voltage(3.7)
    ngi.out_on()
    print(ngi.get_voltage())
finally:
    ngi.shutdown()                # output off (register 20=0) then close socket
```

| Method | Modbus mapping |
|--------|----------------|
| `connect()`, `close()`, `is_connected`, `__enter__/__exit__` | socket lifecycle |
| `working_channels` (property) | unit-ID range selector |
| `set_voltage(v)` | write 40 (source) / 60 (charge, when mode set) per channel |
| `set_current(ma)` | write 42 (source) / 62 (charge) |
| `set_current_range("high"/"low"/"auto")` | write 24 (0/2/3) |
| `set_sampling_rate("fast"/"medium"/"slow")` | write 228 (0/1/2) — sense rate 10/120/480 ms |
| `out_on()` / `out_off()` / `out_on_all()` / `out_off_all()` | write 20 (1/0) per channel |
| `get_voltage()` / `get_current()` | read 6 / 8 per channel |
| `get_power()` / `get_resistance()` / `get_capacity()` | read 10 / 12 / 14 |
| `get_status()` | read 2 (decode bitfield to a dataclass/dict) |
| `set_mode("source"/"charge"/"soc"/"seq")` | write 22 (0/1/3/128) |
| `fault_simulation("normal"/"open_pos"/"open_neg"/"out_short"/"reverse_pol")` | write 180 (0/1/4/8/96) with output-off precondition |
| `set_protection(ovp=None, ocp=None, opp=None)` | write 200 / 202 / 204 |
| `factory_reset()` | write 382 = 1 (warn + safe-state) |
| `set_ip(...)`, `set_network_connection("udp"/"tcp")`, `set_beeper(...)`, `set_language(...)`, `set_power_off_memory(...)` | §3.12, channel 1 only |
| `read_register(ch, addr, count)` / `write_register(ch, addr, words)` | raw access for power users |
| `shutdown()` | out_off_all() then close() |

**No `*IDN?` equivalent exists in Modbus.** `connect()` opens the socket and uses a
read of the status register (address 2) as the liveness/health check; it returns the
decoded status, not an IDN string. `get_idn()` raises `NotImplementedError` (or a
documented `N83624ProtocolError`) rather than fabricating an identity.

Composite methods from the SCPI base are in scope where the register map supports
them: `set_voltage_from_array`, `get_current_avr`, and `short_circuit_test` are
composed from the primitives. `get_csv_keys` is SCPI-key-name specific and is **out
of scope**; `cmc_set_voltage` can be added later if needed.

SOC/SEQ edit and run remain **lower-level register helpers** first (expose
`read_register`/`write_register` plus named `REGISTER_MAP` constants), then add
convenience methods (`soc_*`, `seq_edit_*`, `seq_run_*`) as a follow-up once the
guide's inconsistencies are resolved on hardware. They are listed in §8 phase 6.

---

## 7. Detailed task breakdown

Each subtask is independent where possible and ends with an acceptance criterion.

### Phase 0 — Protocol confirmation (do before/alongside phase 1; see §10)

- [ ] **T0.1** Confirm transport mode(s): does the unit's "Network Connection"
  default to UDP or TCP, and is the other mode selectable at runtime?
- [ ] **T0.2** Confirm Ethernet framing (R1): RTU frame with CRC over the socket, or
  standard Modbus TCP MBAP without CRC? Capture one read (FC 0x03) and one write
  (FC 0x10) exchange (e.g., Modbus Poll / Wireshark).
- [ ] **T0.3** Confirm float word order against a **known nonzero value** (e.g., write
  1.0 V and read back the raw 4 bytes) — validate `[low word][high word]` vs plain
  big-endian.
- [ ] **T0.4** Confirm the port-7000 unit-ID mapping and whether ports 7001–7024 fix
  the unit ID to their channel.

> Acceptance: a short `Docs/Driver/modbus_hw_notes.md` capturing each answer with the
> raw hex evidence. These answers lock down D3/R1–R4.

### Phase 1 — Register map and codec (pure, no I/O)

- [ ] **T1.1** Create `ngi_n83624/modbus.py` with `ModbusRegister`, `REGISTER_MAP`,
  and the value codec (`pack_value`/`unpack_value`, float pack/unpack).
  - [ ] even-address invariant checked at import/test time;
  - [ ] every entry typed (`u32`/`i32`/`f32`), with unit and documented range/enum.
- [ ] **T1.2** Implement `modbus_crc16` and verify against the golden vector
  `01 10 00 02 00 02 04 56 78 12 34 -> EE 90`.
- [ ] **T1.3** Implement `build_read_request` / `build_write_request` /
  `parse_read_response` / `parse_write_response` / `parse_exception`.
- [ ] **T1.4** Implement framing strategies `RtuFraming` and `MbapFraming` behind a
  common interface.

> Acceptance: `test_modbus_codec.py` passes — golden CRC vector, `0x12345678` and
> `192.168.0.123` word-swap round-trips, float round-trips (0.0, 1.0, 3.7, −1.0),
> and exception-code parsing.

### Phase 2 — TCP/UDP transports

- [ ] **T2.1** Create `N83624ModbusTcp` with `socket` connect/send/recv-all, finite
  read timeout, bounded retry, response length/CRC validation, and idempotent close.
- [ ] **T2.2** Create `N83624ModbusUdp` sharing the codec and retry logic.
- [ ] **T2.3** Map transport failures to the existing exceptions
  (`N83624ConnectionError`, `N83624TimeoutError`, `N83624CommunicationError`,
  `N83624ProtocolError`).
- [ ] **T2.4** Implement `_read_registers` / `_write_registers` primitives in both.

> Acceptance: `test_modbus_transport.py` using fake in-memory TCP/UDP sockets passes
> — connect, write frame bytes, read frame bytes, retry exhaustion, timeout, partial
> read, malformed CRC, and close idempotence.

### Phase 3 — High-level API

- [ ] **T3.1** Create `_N83624ModbusBase` with the same validation/locking/cleanup
  conventions and the method surface in §6.
- [ ] **T3.2** Map core methods: voltage/current set+get, current range, output
  on/off/all, power/resistance/capacity/status read, mode, fault simulation,
  protection, factory reset, system settings.
- [ ] **T3.3** `shutdown()` = output-off (register 20) then transport close, matching
  the SCPI driver's safety behavior.

> Acceptance: `test_driver_modbus_behavior.py` mirrors `test_driver_behavior.py`
  against a fake transport (no real sockets) and asserts the register primitives
  called with correct address/words per high-level call, plus validation errors.

### Phase 4 — Public surface and compatibility

- [ ] **T4.1** Export `N83624ModbusTcp` / `N83624ModbusUdp` from `ngi_n83624`.
- [ ] **T4.2** Add `n83624_06_05_class_modbus_tcp` / `_modbus_udp` aliases in
  `legacy.py` and the `N83624/` shims.
- [ ] **T4.3** Bump version and update `pyproject.toml` keywords.

> Acceptance: `test_package_import.py` extended; `python -c "from ngi_n83624 import
> N83624ModbusTcp, N83624ModbusUdp"` succeeds; legacy imports resolve.

### Phase 5 — Tests (hardware-free)

- [ ] **T5.1** Codec unit tests (golden vectors, round-trips, address invariants).
- [ ] **T5.2** Hypothesis property tests: `u32`/`i32`/`f32` pack→unpack identity;
  channel-range validation; even-address/even-count rules.
- [ ] **T5.3** Fake-socket integration tests (TCP + UDP): connect/query/write/retry/
  timeout/cleanup.
- [ ] **T5.4** High-level behavior tests against a fake transport.
- [ ] **T5.5** Ensure the full suite runs under the existing `pytest` config and the
  `coverage fail_under = 80` gate still holds for `ngi_n83624` (new modules must be
  covered).

> Acceptance: `pytest -m "not hardware"` and `ruff`/compile/build CI jobs pass on
> Python 3.10–3.13.

### Phase 6 — SOC / SEQ convenience methods (follow-up, after R3/R4 resolved)

- [ ] **T6.1** `soc_*` and `seq_edit_*` / `seq_run_*` helpers over the primitives.
- [ ] **T6.2** Example scripts under `Example/` (e.g., `Example/modbus_set_voltage.py`,
  `Example/modbus_seq_test.py`).

### Phase 7 — Documentation and release

- [ ] **T7.1** Update `README.md` (usage, architecture mermaid, layout), add a
  `Modbus usage` section.
- [ ] **T7.2** Update `Docs/Driver/software_architecture.md` (add the Modbus branch).
- [ ] **T7.3** Update `CHANGELOG.md` (0.3.0 entry).
- [ ] **T7.4** Add `Docs/Driver/modbus_hw_notes.md` from Phase 0.

### Phase 8 — Hardware validation (separate `hardware` marker)

- [ ] **T8.1** A manual HIL checklist (do not run in default CI): connect, read
  status/voltage/current, set voltage/current, on/off, current range, mode switch,
  fault simulation (with output off), OVP/OCP/OPP set, factory reset, safe shutdown.
- [ ] **T8.2** Confirm IP/network-connection changes take effect after restart.

---

## 8. Testing strategy summary

| Layer | Technique | Files |
|-------|-----------|-------|
| Codec | unit + golden vectors | `tests/test_modbus_codec.py` |
| Value codec | Hypothesis property (round-trip) | `tests/test_modbus_codec.py` |
| Transport | fake TCP/UDP sockets | `tests/test_modbus_transport.py` |
| High-level API | fake transport, no real sockets | `tests/test_driver_modbus_behavior.py` |
| Imports/compat | unit | `tests/test_package_import.py` |
| Hardware | `hardware` marker, manual | `tests/test_modbus_hardware.py` (skipped by default) |

---

## 9. Definition of done

- Modbus TCP and UDP drivers are importable from `ngi_n83624` and the legacy shims.
- All §6 high-level methods work over a fake transport and are covered by tests.
- Golden vectors (`EE 90` CRC, `0x12345678` and `192.168.0.123` word swap) pass.
- No new runtime dependency; existing SCPI drivers and imports unaffected.
- README, architecture doc, CHANGELOG, and `modbus_hw_notes.md` updated.
- Hardware checklist exists and is gated behind the `hardware` marker.

---

## 10. Risks and open questions (resolve in Phase 0)

- **R1 — Ethernet framing.** The guide documents only RTU framing (with CRC) but calls
  the LAN interface "Modbus TCP/UDP". The presence of a **UDP option** (register 17990
  = 0) is strong evidence the LAN is *not* standard Modbus TCP (which is TCP-only): it
  is almost certainly the same RTU PDU (with CRC) carried over a UDP datagram or TCP
  stream. If the unit nonetheless speaks standard Modbus TCP (MBAP, no CRC), the codec's
  default must flip. Mitigation: framing is a strategy object (D3); Phase 0 confirms on
  hardware. Confidence: high that RTU-over-socket is correct.
- **R2 — Event register (address 2 WR).** Same address as the RO status register;
  write semantics (clear-latched vs. set) are not stated. Treat as write-to-ack until
  confirmed.
- **R3 — SOC register ambiguity.** Address 118 is "Present Step Capacity" (§7.5.3) but
  the §7.4 example writes "initial voltage 4.8 V"; address 114 ("present capacity")
  and 102 ("initial capacity") also overlap conceptually. Lock the canonical map on
  hardware before SOC convenience methods (Phase 6).
- **R4 — SEQ dwell-time type.** §7.6.8 types address 138 as `u32`; the example writes
  it as float. Verify on hardware.
- **R5 — Unit-ID vs port.** Whether port 7000 requires per-request unit ID = channel
  and whether ports 7001–7024 override/fix the unit ID.
- **R6 — Float word order.** Strongly implied as `[low word][high word]` (§2.3), but
  confirm with a known nonzero float (e.g., 1.0 V) because float endianness is the most
  common source of silent measurement corruption.
- **R7 — Address 2 readback range bits 16–18.** Only "0 high, 2 low" are documented;
  capture the full bitfield meaning on hardware.
- **R8 — Broadcast/ID 255 and ID > 24.** Out of scope for channel control; document
  that the driver restricts unit ID to 1–24 (channel semantics).
- **R9 — Readback range scaling.** Status bits 16–18 report the active readback range
  (high/low). Confirm whether the raw float at addresses 6/8 already carries the
  corrected engineering value or must be scaled for the active range; this affects
  `get_voltage()` / `get_current()` correctness.

---

## 11. Out of scope (this task)

- Modbus **RTU over RS232** (serial) transport. The register map/codec in Phase 1 is
  shared and reusable, but serial RTU is a separate follow-on unless requested.
- CAN/CANopen/CANDBC support.
- Changing the existing SCPI `N83624Tcp` / `N83624Serial` behavior.
- SOC/SEQ convenience methods beyond raw register access until Phase 6 (gated on R3/R4).
