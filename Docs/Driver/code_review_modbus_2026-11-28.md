# Modbus-over-Ethernet implementation review (0.3.0)

- **Date:** 2026-11-28
- **Scope:** `ngi_n83624/modbus.py`, `ngi_n83624/driver_modbus.py`, the Modbus tests,
  and the public/legacy wiring added in Phases 1–4.
- **Source of truth:** `N83624 Series Programming Guide-Modbus V20240130.pdf` and
  the task spec in `Docs/Driver/modbus_ethernet_task.md`.

## Verdict

Solid and release-ready. No critical or high-severity defects were found. The
implementation is well-factored, heavily tested, and its correctness-critical parts
(CRC-16, 32-bit word order, frame parsing) are pinned by golden vectors reproduced
from the vendor guide. The findings below are low-severity improvements and nits;
none block use.

## What was verified correct

- **CRC-16/MODBUS** matches the guide's `01 10 00 02 00 02 04 56 78 12 34 -> EE 90`.
- **32-bit encoding** is the low-word-first "CDAB" order, verified with
  `0x12345678 -> 56 78 12 34` and IP `192.168.0.123 -> 7B 00 A8 C0`.
- **Register map** (60 entries) cross-checked address-by-address against guide §7,
  including the odd system-setting addresses (61512, 17990, 17996, 24000, 24002,
  62374); all even as the guide requires.
- **Framing** — RTU `read_frame` correctly delimits variable-length responses
  (unit+FC, byte-count for `0x03`, fixed lengths for `0x10`/exception); MBAP
  validates protocol id and length.
- **Transport** — bounded timeout/retry, exact-byte stream reassembly, exception
  mapping to the typed hierarchy, and idempotent close.
- **High-level API** — every method maps to the correct register address, word
  encoding, and per-channel unit-id sequence (asserted by the behavior tests).
- **Public surface** — `ngi_n83624` exports and `N83624/` legacy shims resolve, and
  `__version__`/`pyproject.toml` are consistently 0.3.0.

## Findings

| # | Severity | Location | Finding | Recommendation |
|---|----------|----------|---------|----------------|
| 1 | Low | `driver_modbus.py: connect()` | `connect()` opens the socket and returns `"host:port"` but performs no liveness check (no status read). The SCPI `N83624Tcp.connect()` does `get_idn()`; the task spec (§6 note) intended a status-register read. A wrong/unresponsive host connects silently and only fails on the first register access. | Read the status register (addr 2) in `connect()` as a health check, or document that `connect()` is transport-only. |
| 2 | Low | `driver_modbus.py: _transact()` | Retry re-sends the identical frame with no response correlation. RTU framing has no transaction id, so a late response after a timeout can be consumed as the reply to the retry (stale read data; benign for idempotent writes). Low probability (fast device, 5 s default timeout) but real. | On TCP, discard pending input before retrying; or validate the MBAP transaction id when using MBAP framing. |
| 3 | Low | `set_protection()` | OVP/OCP/OPP validated with `range_check(v, 0.0, 1e9)`. The `1e9` bound is a placeholder (the guide omits limits) and under-validates — e.g. `ovp=1000 V` passes client-side and is sent to hardware. | Once hardware limits are known (see `modbus_hw_notes.md`), tighten the bounds. |
| 4 | Low | `_validate_unit_id()` vs channel validation | Raw `read_register`/`write_register` accept unit ids 1–248 (`_validate_unit_id`), while high-level methods cap at `max_channels` (≤24) via `validate_channel`. Task R8 said the driver should restrict unit id to 1–24. `read_register(25, …)` is currently accepted. | Align the raw-path bound to `max_channels`, or document the distinction explicitly. |
| 5 | Nit | `short_circuit_test()` | Hardcodes `0` for the high current range instead of `_CURRENT_RANGE_VALUES["high"]`. | Use the named constant. |
| 6 | Nit | `MbapFraming.parse()` | Discards the transaction id (`del transaction_id`) rather than echoing/validating it. Fine single-request-at-a-time, but ties into finding 2. | Echo/validate the transaction id for robustness. |
| 7 | Nit | high-level channel loops | Multi-channel operations issue one locked transaction per channel, so the range-wide write is not atomic; another thread can interleave. The SCPI driver groups channels into a single command. Each transaction is still individually safe. | Optionally wrap range loops in the lock for atomicity, or document the behavior. |
| 8 | Nit | `get_status(channel=None)` | Defaults to `self.unit_id` (constructor default 1), not the `working_channels` range. | Document, or default to the first working channel. |
| 9 | Nit | `_write_reg`/`_read_reg` | Index `REGISTER_MAP[name]` directly; a typo raises a bare `KeyError` instead of a domain error. Internal-only, so not user-facing. | Use an explicit lookup error. |

## Test assessment

- **124 hardware-free tests**, total coverage **89.35%** (gate 80%); `modbus.py` is
  **100%** covered, `driver_modbus.py` **95%**.
- Golden-vector tests lock the CRC, word order, and write-frame bytes; Hypothesis
  property tests cover u32/i32/f32 round-trips and PDU round-trips.
- Fake-socket tests cover TCP partial reads, retry-on-timeout, malformed CRC,
  exception responses, echo/unit mismatch, MBAP round-trip, and UDP datagrams.
- Behavior tests assert the register-address/word/channel sequence for every
  high-level method.

Gaps worth closing (not blocking):

- No `hardware`-marked test module was created; the HIL checklist was consolidated
  into `Docs/Driver/modbus_hw_notes.md`. This is a reasonable choice, but it is a
  deviation from the task spec's `tests/test_modbus_hardware.py` entry.
- `max_channels` passthrough to the real `N83624ModbusTcp`/`Udp` constructors is not
  directly asserted (the behavior tests exercise it via the fake base).
- The retry-success-after-timeout path (attempt 1 times out, attempt 2 succeeds) is
  not tested; only the always-timeout path is.

## Recommendations

1. Do findings 1 and 4 before advertising the driver as "hardware-ready"; they are
   the two most user-visible.
2. After first hardware validation, tighten the protection bounds (finding 3) and
   resolve the SOC/SEQ register ambiguities flagged in `modbus_hw_notes.md`.
3. Keep the free-model + human-verified split used here (mechanical transcription to
   a cheap model, correctness-critical codec in-repo with golden vectors).

---

## Follow-up resolution (2026-11-28)

- **Critical (found during the fix, not in the original review):** `_transact()` did
  not hold `self._lock`, so concurrent register reads/writes could interleave on the
  shared socket stream. Fixed by wrapping the frame build + transaction in the lock.
- **#1** `connect()` now performs a status-register liveness check and returns the
  decoded status; a failed health check raises `N83624ConnectionError`.
- **#2** added `_drain_input()` (TCP) to discard pending bytes before a retry.
- **#3** protection values now require finite, non-negative numbers.
- **#4** unit id is now validated to `1..MAX_CHANNELS` (24), matching channel semantics.
- **#5** `short_circuit_test()` uses the named high-range constant.
- **#8** `get_status()` documents its default channel.
- **#9** `_write_reg`/`_read_reg` use an explicit register lookup error.

Not implemented (documented):

- **#6** MBAP transaction-id validation — superseded by the retry drain (#2).
- **#7** range-wide atomicity across multi-channel operations — each transaction is
  atomic under the lock; the channel loop itself is not a single critical section.
