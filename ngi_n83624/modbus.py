"""Modbus register map and frame codec for the NGI N83624 battery simulator.

Implements the register model and the on-the-wire encoding described in
``Docs/Programming Guide/N83624 Series Programming Guide-Modbus V20240130.pdf``:

* function code ``0x03`` (read multiple registers) and ``0x10`` (write multiple
  registers) — all other function codes are reserved;
* every value spans 4 bytes = 2 registers, so register start addresses and read /
  write counts are always even;
* 32-bit values are transmitted as two 16-bit words, **low word first**, each word
  big-endian (the classic ``CDAB`` byte order), verified against the guide's
  ``0x12345678 -> 56 78 12 34`` example;
* Modbus CRC-16 for RTU framing, plus an optional 7-byte MBAP header for standard
  Modbus TCP.

This module is pure codec logic: it performs no I/O and has no external
dependencies. Socket transport lives in :mod:`ngi_n83624.driver_modbus` (Phase 2).
"""

from __future__ import annotations

import struct
from collections.abc import Callable, Sequence
from dataclasses import dataclass

__all__ = [
    "ModbusRegister",
    "REGISTER_MAP",
    "validate_register_map",
    "modbus_crc16",
    "pack_u32",
    "unpack_u32",
    "pack_i32",
    "unpack_i32",
    "pack_float32",
    "unpack_float32",
    "pack_value",
    "unpack_value",
    "build_read_request",
    "build_write_request",
    "parse_read_response",
    "parse_write_response",
    "parse_exception",
    "RtuFraming",
    "MbapFraming",
]


# --------------------------------------------------------------------------- #
# Register model
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class ModbusRegister:
    """One 4-byte register in the N83624 Modbus map.

    The register's unique name is the key in :data:`REGISTER_MAP`, so it is not
    duplicated as a field here.
    """

    address: int
    access: str  # "RO" read-only, "WR" write-only, "OR" observe/read-only
    dtype: str  # "u32", "i32", "f32"
    unit: str | None = None
    description: str = ""
    minimum: float | int | None = None
    maximum: float | int | None = None
    enum: dict[int, str] | None = None


_VALID_ACCESS = {"RO", "WR", "OR"}
_VALID_DTYPES = {"u32", "i32", "f32"}


def validate_register_map(register_map: dict[str, ModbusRegister]) -> None:
    """Raise ``ValueError`` if any register violates the map invariants.

    Invariants (from the guide, section 5):

    * all start addresses are even;
    * access is one of RO / WR / OR;
    * dtype is one of u32 / i32 / f32.
    """
    for name, reg in register_map.items():
        if not isinstance(reg, ModbusRegister):
            raise ValueError(f"register {name!r} is not a ModbusRegister")
        if reg.address < 0 or reg.address % 2:
            raise ValueError(f"register {name!r} has invalid/odd address {reg.address}")
        if reg.access not in _VALID_ACCESS:
            raise ValueError(f"register {name!r} has invalid access {reg.access!r}")
        if reg.dtype not in _VALID_DTYPES:
            raise ValueError(f"register {name!r} has invalid dtype {reg.dtype!r}")


# --------------------------------------------------------------------------- #
# 32-bit value codec (low word first, each word big-endian)
# --------------------------------------------------------------------------- #

def pack_u32(value: int) -> tuple[int, int]:
    """Pack an unsigned 32-bit integer into ``(low_word, high_word)``."""
    value = int(value)
    if not 0 <= value <= 0xFFFF_FFFF:
        raise ValueError(f"u32 out of range: {value}")
    return value & 0xFFFF, (value >> 16) & 0xFFFF


def unpack_u32(words: Sequence[int]) -> int:
    """Reassemble an unsigned 32-bit integer from ``(low_word, high_word)``."""
    low, high = words
    return (int(low) & 0xFFFF) | ((int(high) & 0xFFFF) << 16)


def pack_i32(value: int) -> tuple[int, int]:
    """Pack a signed 32-bit integer (two's complement) into two words."""
    value = int(value)
    if not -(1 << 31) <= value <= (1 << 31) - 1:
        raise ValueError(f"i32 out of range: {value}")
    return pack_u32(value & 0xFFFF_FFFF)


def unpack_i32(words: Sequence[int]) -> int:
    """Reassemble a signed 32-bit integer from two words."""
    value = unpack_u32(words)
    return value - 0x1_0000_0000 if value >= 0x8000_0000 else value


def pack_float32(value: float) -> tuple[int, int]:
    """Pack an IEEE-754 single-precision float into ``(low_word, high_word)``."""
    bits = struct.unpack(">I", struct.pack(">f", float(value)))[0]
    return pack_u32(bits)


def unpack_float32(words: Sequence[int]) -> float:
    """Reassemble an IEEE-754 single-precision float from two words."""
    bits = unpack_u32(words)
    return struct.unpack(">f", struct.pack(">I", bits))[0]


def pack_value(dtype: str, value: float | int) -> tuple[int, int]:
    """Pack a value of the given dtype into ``(low_word, high_word)``."""
    if dtype == "u32":
        return pack_u32(int(value))
    if dtype == "i32":
        return pack_i32(int(value))
    if dtype == "f32":
        return pack_float32(float(value))
    raise ValueError(f"unsupported dtype {dtype!r}")


def unpack_value(dtype: str, words: Sequence[int]) -> float | int:
    """Reassemble a value of the given dtype from ``(low_word, high_word)``."""
    if dtype == "u32":
        return unpack_u32(words)
    if dtype == "i32":
        return unpack_i32(words)
    if dtype == "f32":
        return unpack_float32(words)
    raise ValueError(f"unsupported dtype {dtype!r}")


# --------------------------------------------------------------------------- #
# CRC-16/MODBUS
# --------------------------------------------------------------------------- #

def modbus_crc16(data: bytes) -> int:
    """Return the Modbus CRC-16 (poly ``0xA001``, init ``0xFFFF``).

    The two CRC bytes are transmitted low byte first (little-endian), matching the
    guide's golden vector ``01 10 00 02 00 02 04 56 78 12 34 -> EE 90``.
    """
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 0x0001:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
    return crc & 0xFFFF


# --------------------------------------------------------------------------- #
# PDU builders / parsers (function code + data, no unit id, no CRC)
# --------------------------------------------------------------------------- #

def build_read_request(address: int, count: int) -> bytes:
    """Build the FC ``0x03`` read-holding-registers PDU."""
    return bytes([0x03]) + struct.pack(">HH", address, count)


def build_write_request(address: int, words: Sequence[int]) -> bytes:
    """Build the FC ``0x10`` write-multiple-registers PDU.

    ``words`` are the 16-bit registers in wire order (for a 4-byte value: low word
    first, high word second). Each word is serialized big-endian.
    """
    registers = [int(word) & 0xFFFF for word in words]
    data = b"".join(struct.pack(">H", word) for word in registers)
    return (
        bytes([0x10])
        + struct.pack(">HHB", address, len(registers), len(registers) * 2)
        + data
    )


def parse_read_response(pdu: bytes) -> list[int]:
    """Parse an FC ``0x03`` response PDU into a list of 16-bit words (wire order)."""
    if not pdu or pdu[0] != 0x03:
        raise ValueError("not a read-holding-registers (0x03) response")
    if len(pdu) < 2:
        raise ValueError("read response too short")
    byte_count = pdu[1]
    data = pdu[2:]
    if len(data) != byte_count:
        raise ValueError(f"read response byte count mismatch: {len(data)} != {byte_count}")
    if byte_count % 2:
        raise ValueError(f"read response data length {byte_count} is not even")
    return list(struct.unpack(f">{byte_count // 2}H", data))


def parse_write_response(pdu: bytes) -> tuple[int, int]:
    """Parse an FC ``0x10`` response PDU into ``(start_address, register_count)``."""
    if not pdu or pdu[0] != 0x10:
        raise ValueError("not a write-multiple-registers (0x10) response")
    if len(pdu) < 5:
        raise ValueError("write response too short")
    return struct.unpack(">HH", pdu[1:5])


def parse_exception(pdu: bytes) -> tuple[int, int]:
    """Parse a Modbus exception PDU into ``(function_code, exception_code)``."""
    if len(pdu) < 2 or not (pdu[0] & 0x80):
        raise ValueError("not a Modbus exception response")
    return pdu[0] & 0x7F, pdu[1]


# --------------------------------------------------------------------------- #
# Framing
# --------------------------------------------------------------------------- #

class RtuFraming:
    """Modbus RTU framing: unit id + PDU + CRC-16 (low byte first)."""

    def build(self, unit_id: int, pdu: bytes) -> bytes:
        head = bytes([unit_id]) + pdu
        return head + struct.pack("<H", modbus_crc16(head))

    def parse(self, frame: bytes) -> tuple[int, bytes]:
        """Return ``(unit_id, pdu)`` after verifying the CRC."""
        if len(frame) < 5:
            raise ValueError("RTU frame too short")
        body = frame[:-2]
        crc = struct.unpack("<H", frame[-2:])[0]
        if crc != modbus_crc16(body):
            raise ValueError("RTU CRC mismatch")
        return body[0], body[1:]

    def read_frame(self, read_exact: Callable[[int], bytes]) -> tuple[int, bytes]:
        """Read and parse one RTU response frame from a byte stream.

        RTU has no length field, so the frame length is derived from the function
        code and, for ``0x03`` responses, the byte count:
        ``2 (unit+FC) + 1 (byte count) + byte_count + 2 (CRC)`` for reads, ``8``
        bytes for writes, and ``5`` bytes for an exception response.
        """
        head = read_exact(2)
        function_code = head[1]
        if function_code & 0x80:
            return self.parse(head + read_exact(3))  # exception code + CRC
        if function_code == 0x03:
            byte_count_byte = read_exact(1)
            tail = read_exact(byte_count_byte[0] + 2)  # data + CRC
            return self.parse(head + byte_count_byte + tail)
        if function_code == 0x10:
            return self.parse(head + read_exact(6))  # address + count + CRC
        raise ValueError(f"unexpected function code {function_code:#x}")


class MbapFraming:
    """Standard Modbus TCP framing: 7-byte MBAP header + PDU (no CRC)."""

    def __init__(self) -> None:
        self._transaction_id = 0

    def build(self, unit_id: int, pdu: bytes) -> bytes:
        transaction_id = self._transaction_id
        self._transaction_id = (self._transaction_id + 1) & 0xFFFF
        length = 1 + len(pdu)
        return struct.pack(">HHHB", transaction_id, 0x0000, length, unit_id) + pdu

    def parse(self, frame: bytes) -> tuple[int, bytes]:
        """Return ``(unit_id, pdu)`` after validating the MBAP header."""
        if len(frame) < 8:
            raise ValueError("MBAP frame too short")
        transaction_id, protocol_id, length, unit_id = struct.unpack(">HHHB", frame[:7])
        del transaction_id  # echo/verification of the transaction id is the transport's job
        if protocol_id != 0:
            raise ValueError(f"MBAP protocol id must be 0, got {protocol_id}")
        if length != 1 + len(frame) - 7:
            raise ValueError("MBAP length mismatch")
        return unit_id, frame[7:]

    def read_frame(self, read_exact: Callable[[int], bytes]) -> tuple[int, bytes]:
        """Read and parse one Modbus TCP frame from a byte stream.

        The 7-byte MBAP header carries the length of the remaining bytes
        (unit id + PDU), so ``length - 1`` PDU bytes follow the header.
        """
        header = read_exact(7)
        protocol_id = struct.unpack(">H", header[2:4])[0]
        if protocol_id != 0:
            raise ValueError(f"MBAP protocol id must be 0, got {protocol_id}")
        length = struct.unpack(">H", header[4:6])[0]
        pdu = read_exact(length - 1)
        return self.parse(header + pdu)


# --------------------------------------------------------------------------- #
# Register map (populated from the Modbus guide, section 7)
# --------------------------------------------------------------------------- #

REGISTER_MAP: dict[str, ModbusRegister] = {
    "status": ModbusRegister(address=2, access="RO", dtype="u32", description="Status register: Bit0 ON/OFF, Bit1 OVP, Bit2 OCP, Bit3 OPP, Bit4 OTP, Bit5 OFP, Bit6 OMP, Bits16-18 readback range (0 high, 2 low)"),
    "event": ModbusRegister(address=2, access="WR", dtype="u32", description="Event register; same bit layout as status"),
    "readback_voltage": ModbusRegister(address=6, access="RO", dtype="f32", unit="V", description="Readback voltage"),
    "readback_current": ModbusRegister(address=8, access="RO", dtype="f32", unit="mA", description="Readback current"),
    "readback_power": ModbusRegister(address=10, access="RO", dtype="f32", unit="W", description="Readback power"),
    "readback_resistance": ModbusRegister(address=12, access="RO", dtype="f32", unit="mOhm", description="Readback resistance"),
    "charging_capacity": ModbusRegister(address=14, access="RO", dtype="f32", unit="mAh", description="Charging capacity"),
    "output_switch": ModbusRegister(address=20, access="WR", dtype="u32", description="Output switch", enum={0: "off", 1: "on"}),
    "function_mode": ModbusRegister(address=22, access="WR", dtype="u32", description="Function mode", enum={0: "source", 1: "charge", 3: "soc", 128: "seq"}),
    "source_current_range": ModbusRegister(address=24, access="WR", dtype="u32", description="Source-mode current range", enum={0: "high", 2: "low", 3: "auto"}),
    "source_voltage": ModbusRegister(address=40, access="WR", dtype="f32", unit="V", description="Source constant voltage", minimum=0, maximum=6),
    "source_current_limit": ModbusRegister(address=42, access="WR", dtype="f32", unit="mA", description="Source current limit", minimum=0, maximum=5000),
    "charge_voltage": ModbusRegister(address=60, access="WR", dtype="f32", unit="V", description="Charge output voltage", minimum=0, maximum=6),
    "charge_current_limit": ModbusRegister(address=62, access="WR", dtype="f32", unit="mA", description="Charge output current limit", minimum=0, maximum=5000),
    "charge_resistance": ModbusRegister(address=64, access="WR", dtype="f32", unit="mOhm", description="Charge resistance", minimum=0, maximum=100),
    "charge_readback_voltage": ModbusRegister(address=66, access="RO", dtype="f32", unit="V", description="Charge readback voltage"),
    "soc_file_no": ModbusRegister(address=98, access="WR", dtype="u32", description="SOC file number", minimum=1, maximum=8),
    "soc_total_steps": ModbusRegister(address=100, access="WR", dtype="u32", description="SOC total steps", minimum=0, maximum=200),
    "soc_step_no": ModbusRegister(address=104, access="WR", dtype="u32", description="SOC step number", minimum=1, maximum=200),
    "soc_step_capacity": ModbusRegister(address=106, access="WR", dtype="f32", unit="mAh", description="SOC present step capacity"),
    "soc_voltage": ModbusRegister(address=108, access="WR", dtype="f32", unit="V", description="SOC constant voltage"),
    "soc_resistance": ModbusRegister(address=110, access="WR", dtype="f32", unit="mOhm", description="SOC simulation internal resistance"),
    "soc_current_limit": ModbusRegister(address=116, access="WR", dtype="f32", unit="mA", description="SOC output current limit"),
    "soc_open_circuit_voltage": ModbusRegister(address=92, access="OR", dtype="f32", unit="V", description="SOC open-circuit voltage"),
    "soc_present_resistance": ModbusRegister(address=96, access="OR", dtype="f32", unit="mOhm", description="SOC resistance for present step"),
    "soc_initial_capacity": ModbusRegister(address=102, access="OR", dtype="f32", unit="mAh", description="SOC initial capacity"),
    "soc_present_step": ModbusRegister(address=112, access="OR", dtype="u32", description="SOC present step"),
    "soc_present_capacity": ModbusRegister(address=114, access="OR", dtype="f32", unit="mAh", description="SOC present capacity"),
    "soc_initial_voltage": ModbusRegister(address=118, access="WR", dtype="f32", unit="V", description="SOC initial voltage (guide also labels this present-step capacity)"),
    "seq_edit_file_no": ModbusRegister(address=120, access="WR", dtype="u32", description="SEQ edit file number", minimum=1, maximum=10),
    "seq_edit_total_steps": ModbusRegister(address=126, access="WR", dtype="u32", description="SEQ edit total steps", minimum=0, maximum=200),
    "seq_edit_cycle_times": ModbusRegister(address=128, access="WR", dtype="u32", description="SEQ edit file cycle times", minimum=0, maximum=100),
    "seq_edit_step_no": ModbusRegister(address=130, access="WR", dtype="u32", description="SEQ edit step number", minimum=1, maximum=200),
    "seq_edit_voltage": ModbusRegister(address=132, access="WR", dtype="f32", unit="V", description="SEQ edit step constant voltage"),
    "seq_edit_current_limit": ModbusRegister(address=134, access="WR", dtype="f32", unit="mA", description="SEQ edit step current limit"),
    "seq_edit_resistance": ModbusRegister(address=136, access="WR", dtype="f32", unit="mOhm", description="SEQ edit step resistance"),
    "seq_edit_dwell_time": ModbusRegister(address=138, access="WR", dtype="u32", unit="s", description="SEQ edit step dwell time"),
    "seq_edit_link_start": ModbusRegister(address=140, access="WR", dtype="i32", description="SEQ edit link start step (-1 = no link)", minimum=-1, maximum=200),
    "seq_edit_link_stop": ModbusRegister(address=142, access="WR", dtype="i32", description="SEQ edit link stop step (-1 = no link)", minimum=-1, maximum=200),
    "seq_edit_link_cycle": ModbusRegister(address=144, access="WR", dtype="u32", description="SEQ edit link cycle times", minimum=0, maximum=100),
    "seq_run_file_no": ModbusRegister(address=122, access="WR", dtype="u32", description="SEQ run file number", minimum=1, maximum=10),
    "seq_run_present_step": ModbusRegister(address=124, access="RO", dtype="u32", description="SEQ run present step number"),
    "seq_run_dwell_time": ModbusRegister(address=146, access="RO", dtype="f32", unit="s", description="SEQ run present step dwell time"),
    "seq_run_cycle_times": ModbusRegister(address=148, access="RO", dtype="u32", description="SEQ run present file cycle times"),
    "can_id": ModbusRegister(address=210, access="RO", dtype="u32", description="CAN ID"),
    "can_active_upload_time": ModbusRegister(address=212, access="WR", dtype="u32", unit="ms", description="CAN active upload time (0 off, else >= 60)"),
    "can_baud_rate": ModbusRegister(address=214, access="WR", dtype="u32", description="CAN baud rate"),
    "can_extension_id": ModbusRegister(address=216, access="RO", dtype="u32", description="CAN extension ID address"),
    "can_sense_rate": ModbusRegister(address=228, access="WR", dtype="u32", description="Sense/sampling rate", enum={0: "10ms", 1: "120ms", 2: "480ms"}),
    "protection_ovp": ModbusRegister(address=200, access="WR", dtype="f32", unit="V", description="Over-voltage protection"),
    "protection_ocp": ModbusRegister(address=202, access="WR", dtype="f32", unit="mA", description="Over-current protection"),
    "protection_opp": ModbusRegister(address=204, access="WR", dtype="f32", unit="W", description="Over-power protection"),
    "fault_simulation": ModbusRegister(address=180, access="WR", dtype="u32", description="Fault simulation (power mode only; turn output off first)", enum={0: "normal", 1: "open_positive", 4: "open_negative", 8: "output_short", 96: "reverse_polarity"}),
    "factory_reset": ModbusRegister(address=382, access="WR", dtype="u32", description="Factory reset (write 1)"),
    "system_ip": ModbusRegister(address=61512, access="WR", dtype="u32", description="IP address (word-swapped), channel 1 only"),
    "system_network_connection": ModbusRegister(address=17990, access="WR", dtype="u32", description="Network connection, channel 1 only", enum={0: "udp", 1: "tcp"}),
    "system_baud_rate": ModbusRegister(address=17996, access="WR", dtype="u32", description="Serial baud rate, channel 1 only", enum={9600: "9600", 19200: "19200", 38400: "38400", 57600: "57600", 115200: "115200"}),
    "system_beeper": ModbusRegister(address=24000, access="WR", dtype="u32", description="Beeper, channel 1 only", enum={0: "off", 1: "on"}),
    "system_language": ModbusRegister(address=24002, access="WR", dtype="u32", description="Language, channel 1 only", enum={0: "chinese", 1: "english"}),
    "system_power_off_memory": ModbusRegister(address=62374, access="WR", dtype="u32", description="Power-off memory, channel 1 only", enum={0: "unsave", 1: "save"}),
}

validate_register_map(REGISTER_MAP)
