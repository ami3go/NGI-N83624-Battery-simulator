"""Unit and property tests for the Modbus codec (Phase 1).

Golden vectors are taken from ``N83624 Series Programming Guide-Modbus V20240130``
and independently verified:

* CRC-16/MODBUS of ``01 10 00 02 00 02 04 56 78 12 34`` is ``0x90EE`` (wire: ``EE 90``);
* ``0x12345678`` serializes as ``56 78 12 34`` (low word first, each word big-endian);
* IP ``192.168.0.123`` (``C0 A8 00 7B``) serializes as ``7B 00 A8 C0``.
"""

from __future__ import annotations

import struct

import pytest
from hypothesis import given
from hypothesis import strategies as st

from ngi_n83624.modbus import (
    REGISTER_MAP,
    MbapFraming,
    ModbusRegister,
    RtuFraming,
    build_read_request,
    build_write_request,
    modbus_crc16,
    pack_float32,
    pack_i32,
    pack_u32,
    pack_value,
    parse_exception,
    parse_read_response,
    parse_write_response,
    unpack_float32,
    unpack_i32,
    unpack_u32,
    unpack_value,
    validate_register_map,
)

# --------------------------------------------------------------------------- #
# Golden vectors
# --------------------------------------------------------------------------- #

def test_crc16_golden_vector() -> None:
    frame = bytes.fromhex("01 10 00 02 00 02 04 56 78 12 34")
    assert modbus_crc16(frame) == 0x90EE


def test_u32_word_swap_golden_vector() -> None:
    assert pack_u32(0x12345678) == (0x5678, 0x1234)
    assert unpack_u32((0x5678, 0x1234)) == 0x12345678


def test_ip_word_swap_golden_vector() -> None:
    # 192.168.0.123 == C0 A8 00 7B -> stored 7B 00 A8 C0
    assert pack_u32(0xC0A8007B) == (0x007B, 0xC0A8)
    assert unpack_u32((0x007B, 0xC0A8)) == 0xC0A8007B


def test_write_frame_golden_vector() -> None:
    pdu = build_write_request(2, [0x5678, 0x1234])
    frame = RtuFraming().build(1, pdu)
    assert frame.hex(" ") == "01 10 00 02 00 02 04 56 78 12 34 ee 90"


def test_float_1_0_word_order() -> None:
    # 1.0f == 0x3F800000 -> low word 0x0000, high word 0x3F80
    assert pack_float32(1.0) == (0x0000, 0x3F80)


# --------------------------------------------------------------------------- #
# Value codec round-trips
# --------------------------------------------------------------------------- #

def test_float_round_trip_is_bit_exact() -> None:
    for value in [0.0, 1.0, 3.7, -1.0, 4.2, 6.0, 0.1, -0.5]:
        words = pack_float32(value)
        assert struct.pack(">f", unpack_float32(words)) == struct.pack(">f", value)


def test_i32_round_trip_handles_negatives() -> None:
    assert pack_i32(-1) == (0xFFFF, 0xFFFF)
    assert unpack_i32((0xFFFF, 0xFFFF)) == -1
    for value in [-200, -1, 0, 1, 200, (1 << 31) - 1, -(1 << 31)]:
        assert unpack_i32(pack_i32(value)) == value


def test_u32_out_of_range_is_rejected() -> None:
    with pytest.raises(ValueError):
        pack_u32(-1)
    with pytest.raises(ValueError):
        pack_u32(1 << 32)


def test_i32_out_of_range_is_rejected() -> None:
    with pytest.raises(ValueError):
        pack_i32(1 << 31)
    with pytest.raises(ValueError):
        pack_i32(-(1 << 31) - 1)


# --------------------------------------------------------------------------- #
# PDU build / parse
# --------------------------------------------------------------------------- #

def test_read_request_pdu() -> None:
    assert build_read_request(6, 2).hex(" ") == "03 00 06 00 02"


def test_write_response_parse() -> None:
    pdu = RtuFraming().build(1, build_write_request(20, [1, 0]))
    unit, response_pdu = RtuFraming().parse(pdu)
    assert unit == 1
    assert parse_write_response(response_pdu) == (20, 2)


def test_read_response_parse() -> None:
    pdu = bytes([0x03, 0x04]) + bytes.fromhex("56 78 12 34")
    assert parse_read_response(pdu) == [0x5678, 0x1234]


def test_read_response_rejects_odd_byte_count() -> None:
    with pytest.raises(ValueError):
        parse_read_response(bytes([0x03, 0x01, 0x00]))


def test_exception_parse() -> None:
    assert parse_exception(bytes([0x83, 0x02])) == (0x03, 0x02)
    with pytest.raises(ValueError):
        parse_exception(bytes([0x03, 0x02]))


def test_rtu_crc_mismatch_is_rejected() -> None:
    frame = bytearray(RtuFraming().build(1, build_read_request(6, 2)))
    frame[-1] ^= 0xFF
    with pytest.raises(ValueError, match="CRC mismatch"):
        RtuFraming().parse(bytes(frame))


def test_mbap_round_trip() -> None:
    framing = MbapFraming()
    unit, pdu = framing.parse(framing.build(3, build_read_request(6, 2)))
    assert unit == 3
    assert pdu.hex(" ") == "03 00 06 00 02"


def test_mbap_rejects_nonzero_protocol_id() -> None:
    framing = MbapFraming()
    frame = framing.build(3, build_read_request(6, 2))
    frame = frame[:2] + b"\x00\x01" + frame[4:]
    with pytest.raises(ValueError, match="protocol id"):
        framing.parse(frame)


# --------------------------------------------------------------------------- #
# Register map
# --------------------------------------------------------------------------- #

def test_register_map_entry_count() -> None:
    assert len(REGISTER_MAP) == 60


def test_register_map_invariants_hold() -> None:
    validate_register_map(REGISTER_MAP)  # raises on any violation


def test_all_register_addresses_are_even() -> None:
    for name, reg in REGISTER_MAP.items():
        assert reg.address % 2 == 0, f"{name} has odd address {reg.address}"


def test_register_map_spot_checks() -> None:
    assert REGISTER_MAP["function_mode"].enum == {0: "source", 1: "charge", 3: "soc", 128: "seq"}
    assert REGISTER_MAP["source_voltage"].minimum == 0
    assert REGISTER_MAP["source_voltage"].maximum == 6
    assert REGISTER_MAP["fault_simulation"].enum == {
        0: "normal",
        1: "open_positive",
        4: "open_negative",
        8: "output_short",
        96: "reverse_polarity",
    }
    link_start = REGISTER_MAP["seq_edit_link_start"]
    assert link_start.dtype == "i32"
    assert link_start.minimum == -1
    assert REGISTER_MAP["system_ip"].address == 61512
    assert REGISTER_MAP["system_network_connection"].enum == {0: "udp", 1: "tcp"}


# --------------------------------------------------------------------------- #
# Hypothesis property tests
# --------------------------------------------------------------------------- #

@pytest.mark.property
@given(st.integers(min_value=0, max_value=0xFFFF_FFFF))
def test_u32_pack_unpack_identity(value: int) -> None:
    low, high = pack_u32(value)
    assert 0 <= low <= 0xFFFF
    assert 0 <= high <= 0xFFFF
    assert unpack_u32((low, high)) == value


@pytest.mark.property
@given(st.integers(min_value=-(1 << 31), max_value=(1 << 31) - 1))
def test_i32_pack_unpack_identity(value: int) -> None:
    assert unpack_i32(pack_i32(value)) == value


@pytest.mark.property
@given(st.floats(min_value=-3.0e38, max_value=3.0e38, allow_nan=False, allow_infinity=False))
def test_f32_pack_unpack_is_bit_exact(value: float) -> None:
    words = pack_float32(value)
    low, high = words
    assert 0 <= low <= 0xFFFF
    assert 0 <= high <= 0xFFFF
    assert struct.pack(">f", unpack_float32(words)) == struct.pack(">f", value)


@pytest.mark.property
@given(
    st.lists(
        st.integers(min_value=0, max_value=0xFFFF),
        min_size=1,
        max_size=8,
    )
)
def test_write_pdu_round_trips_through_rtu(words: list[int]) -> None:
    address = 20
    frame = RtuFraming().build(1, build_write_request(address, words))
    unit, pdu = RtuFraming().parse(frame)
    assert unit == 1
    assert parse_write_response(pdu) == (address, len(words))


# --------------------------------------------------------------------------- #
# dtype dispatch + validation error paths
# --------------------------------------------------------------------------- #

def test_pack_value_dispatches_by_dtype() -> None:
    assert pack_value("u32", 5) == (5, 0)
    assert pack_value("i32", -1) == (0xFFFF, 0xFFFF)
    assert pack_value("f32", 1.0) == (0x0000, 0x3F80)
    assert unpack_value("u32", (5, 0)) == 5
    assert unpack_value("i32", (0xFFFF, 0xFFFF)) == -1
    assert unpack_value("f32", (0x0000, 0x3F80)) == 1.0


def test_pack_value_rejects_unknown_dtype() -> None:
    with pytest.raises(ValueError, match="unsupported dtype"):
        pack_value("bogus", 1)
    with pytest.raises(ValueError, match="unsupported dtype"):
        unpack_value("bogus", (1, 0))


def test_register_map_validation_rejects_bad_entries() -> None:
    with pytest.raises(ValueError, match="not a ModbusRegister"):
        validate_register_map({"x": "nope"})  # type: ignore[dict-item]
    with pytest.raises(ValueError, match="odd address"):
        validate_register_map({"odd": ModbusRegister(address=1, access="RO", dtype="u32")})
    with pytest.raises(ValueError, match="access"):
        validate_register_map({"bad": ModbusRegister(address=2, access="XX", dtype="u32")})
    with pytest.raises(ValueError, match="dtype"):
        validate_register_map({"bad": ModbusRegister(address=2, access="RO", dtype="zzz")})


def test_parse_read_response_rejects_bad_frames() -> None:
    with pytest.raises(ValueError, match="0x03"):
        parse_read_response(bytes([0x04, 0x00]))
    with pytest.raises(ValueError, match="too short"):
        parse_read_response(bytes([0x03]))
    with pytest.raises(ValueError, match="byte count mismatch"):
        parse_read_response(bytes([0x03, 0x04, 0x00, 0x00]))


def test_parse_write_response_rejects_bad_frames() -> None:
    with pytest.raises(ValueError, match="0x10"):
        parse_write_response(bytes([0x03, 0x00, 0x00, 0x00, 0x00]))
    with pytest.raises(ValueError, match="too short"):
        parse_write_response(bytes([0x10, 0x00]))


def test_parse_exception_rejects_short_frame() -> None:
    with pytest.raises(ValueError, match="exception response"):
        parse_exception(bytes([0x83]))


def test_rtu_parse_rejects_short_frame() -> None:
    with pytest.raises(ValueError, match="too short"):
        RtuFraming().parse(b"\x01\x03\x00")


def test_mbap_parse_rejects_short_frame_and_length_mismatch() -> None:
    with pytest.raises(ValueError, match="too short"):
        MbapFraming().parse(b"\x00" * 7)
    frame = struct.pack(">HHHB", 0, 0, 99, 1) + b"\x03"
    with pytest.raises(ValueError, match="length mismatch"):
        MbapFraming().parse(frame)


def test_rtu_read_frame_rejects_unexpected_function_code() -> None:
    def read_exact(n: int) -> bytes:
        return b"\x05" * n

    with pytest.raises(ValueError, match="unexpected function code"):
        RtuFraming().read_frame(read_exact)


def test_mbap_read_frame_rejects_nonzero_protocol_id() -> None:
    header = struct.pack(">HHHB", 1, 9, 2, 1)  # protocol id 9 (invalid)
    with pytest.raises(ValueError, match="protocol id"):
        MbapFraming().read_frame(lambda n: header)
