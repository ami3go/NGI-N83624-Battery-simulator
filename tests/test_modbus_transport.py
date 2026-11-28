"""Transport tests for the Modbus TCP/UDP drivers (Phase 2).

Uses fake in-memory sockets so no network is required. Response frames are built
with the already-tested codec from :mod:`ngi_n83624.modbus`.
"""

from __future__ import annotations

import socket
import struct
from typing import Any

import pytest

from ngi_n83624.driver_modbus import N83624ModbusTcp, N83624ModbusUdp
from ngi_n83624.exceptions import (
    N83624CommunicationError,
    N83624ConnectionError,
    N83624ProtocolError,
    N83624TimeoutError,
    N83624ValidationError,
)
from ngi_n83624.modbus import MbapFraming, RtuFraming, build_read_request, build_write_request

# --------------------------------------------------------------------------- #
# Fake sockets
# --------------------------------------------------------------------------- #

class FakeStreamSocket:
    """Fake TCP socket: records sendall, returns scripted recv chunks (≤ n bytes)."""

    def __init__(self, responses: list[bytes] | None = None) -> None:
        self.sent: list[bytes] = []
        self.responses: list[bytes] = list(responses or [])
        self.closed = False
        self.timeout: float | None = None
        self.peer: Any = None
        self.timeout_on_recv = False

    def settimeout(self, value: float) -> None:
        self.timeout = value

    def connect(self, address: Any) -> None:
        self.peer = address

    def sendall(self, data: bytes) -> None:
        self.sent.append(data)

    def recv(self, count: int) -> bytes:
        if self.timeout_on_recv:
            raise TimeoutError()
        if not self.responses:
            return b""
        buffer = self.responses[0]
        chunk = buffer[:count]
        self.responses[0] = buffer[count:]
        if not self.responses[0]:
            self.responses.pop(0)
        return chunk

    def close(self) -> None:
        self.closed = True


class FakeDatagramSocket:
    """Fake UDP socket: sendall records the datagram, recv pops a whole datagram."""

    def __init__(self, responses: list[bytes] | None = None) -> None:
        self.sent: list[bytes] = []
        self.responses: list[bytes] = list(responses or [])
        self.closed = False
        self.timeout: float | None = None
        self.peer: Any = None
        self.timeout_on_recv = False

    def settimeout(self, value: float) -> None:
        self.timeout = value

    def connect(self, address: Any) -> None:
        self.peer = address

    def sendall(self, data: bytes) -> None:
        self.sent.append(data)

    def recv(self, count: int) -> bytes:
        del count  # datagrams are returned whole
        if self.timeout_on_recv:
            raise TimeoutError()
        if not self.responses:
            return b""
        return self.responses.pop(0)

    def close(self) -> None:
        self.closed = True


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

def rtu_read_response(unit: int, words: list[int]) -> bytes:
    pdu = bytes([0x03, len(words) * 2]) + b"".join(struct.pack(">H", w) for w in words)
    return RtuFraming().build(unit, pdu)


def rtu_write_response(unit: int, address: int, count: int) -> bytes:
    return RtuFraming().build(unit, bytes([0x10]) + struct.pack(">HH", address, count))


def rtu_exception(unit: int, function_code: int, exception_code: int) -> bytes:
    return RtuFraming().build(unit, bytes([function_code | 0x80, exception_code]))


def mbap_read_response(unit: int, words: list[int]) -> bytes:
    pdu = bytes([0x03, len(words) * 2]) + b"".join(struct.pack(">H", w) for w in words)
    return MbapFraming().build(unit, pdu)


def make_tcp(*, responses=None, attempts=3, framing=None) -> tuple[N83624ModbusTcp, dict[str, Any]]:
    holder: dict[str, Any] = {}

    # connect() performs a status health check on the default channel (unit 1).
    health = rtu_read_response(1, [0, 0]) if framing is None else mbap_read_response(1, [0, 0])
    all_responses = [health] + list(responses or [])

    def factory(*args: Any, **kwargs: Any) -> FakeStreamSocket:
        del kwargs
        instance = FakeStreamSocket(all_responses)
        holder["socket"] = instance
        holder["args"] = args
        return instance

    driver = N83624ModbusTcp(
        "127.0.0.1",
        7000,
        send_delay_s=0,
        retry_delay_s=0,
        query_attempts=attempts,
        framing=framing,
        socket_factory=factory,
    )
    return driver, holder


def make_udp(*, responses=None, attempts=3) -> tuple[N83624ModbusUdp, dict[str, Any]]:
    holder: dict[str, Any] = {}

    health = rtu_read_response(1, [0, 0])
    all_responses = [health] + list(responses or [])

    def factory(*args: Any, **kwargs: Any) -> FakeDatagramSocket:
        del kwargs
        instance = FakeDatagramSocket(all_responses)
        holder["socket"] = instance
        holder["args"] = args
        return instance

    driver = N83624ModbusUdp(
        "127.0.0.1",
        7000,
        send_delay_s=0,
        retry_delay_s=0,
        query_attempts=attempts,
        socket_factory=factory,
    )
    return driver, holder


# --------------------------------------------------------------------------- #
# TCP
# --------------------------------------------------------------------------- #

def test_tcp_connect_configures_socket() -> None:
    driver, holder = make_tcp()

    status = driver.connect()

    assert status["output_on"] is False  # status register read back 0
    sock = holder["socket"]
    assert holder["args"] == (socket.AF_INET, socket.SOCK_STREAM)
    assert sock.timeout == 5.0
    assert sock.peer == ("127.0.0.1", 7000)
    assert driver.is_connected


def test_tcp_read_registers_sends_frame_and_returns_words() -> None:
    words = [0x1234, 0x5678]
    driver, holder = make_tcp(responses=[rtu_read_response(2, words)])
    driver.connect()
    holder["socket"].sent.clear()

    result = driver._read_registers(2, 6, 2)

    assert result == words
    expected = RtuFraming().build(2, build_read_request(6, 2))
    assert holder["socket"].sent == [expected]


def test_tcp_write_registers_sends_frame() -> None:
    driver, holder = make_tcp(responses=[rtu_write_response(1, 20, 2)])
    driver.connect()
    holder["socket"].sent.clear()

    driver._write_registers(1, 20, [1, 0])

    expected = RtuFraming().build(1, build_write_request(20, [1, 0]))
    assert holder["socket"].sent == [expected]


def test_tcp_partial_reads_are_reassembled() -> None:
    words = [0x1234, 0x5678]
    response = rtu_read_response(1, words)
    chunks = [response[i : i + 1] for i in range(len(response))]  # one byte at a time
    driver, holder = make_tcp(responses=chunks)
    driver.connect()

    assert driver._read_registers(1, 6, 2) == words
    assert holder["socket"].sent  # sanity: a request was sent


def test_tcp_query_retries_then_raises_timeout() -> None:
    driver, holder = make_tcp(attempts=3)
    driver.connect()
    holder["socket"].sent.clear()
    holder["socket"].timeout_on_recv = True

    with pytest.raises(N83624TimeoutError):
        driver._read_registers(1, 6, 2)

    assert len(holder["socket"].sent) == 3


def test_tcp_malformed_crc_raises_protocol_error() -> None:
    response = bytearray(rtu_read_response(1, [0x1234, 0x5678]))
    response[-1] ^= 0xFF
    driver, holder = make_tcp(responses=[bytes(response)])
    driver.connect()

    with pytest.raises(N83624ProtocolError, match="CRC mismatch"):
        driver._read_registers(1, 6, 2)


def test_tcp_exception_response_raises_protocol_error() -> None:
    driver, holder = make_tcp(responses=[rtu_exception(1, 0x03, 0x02)])
    driver.connect()

    with pytest.raises(N83624ProtocolError, match="exception"):
        driver._read_registers(1, 6, 2)


def test_tcp_response_unit_mismatch_raises() -> None:
    driver, holder = make_tcp(responses=[rtu_read_response(9, [0x1234, 0x5678])])
    driver.connect()

    with pytest.raises(N83624ProtocolError, match="unit id"):
        driver._read_registers(1, 6, 2)


def test_tcp_write_echo_mismatch_raises() -> None:
    driver, holder = make_tcp(responses=[rtu_write_response(1, 99, 2)])
    driver.connect()

    with pytest.raises(N83624ProtocolError, match="echo mismatch"):
        driver._write_registers(1, 20, [1, 0])


def test_tcp_close_is_idempotent() -> None:
    driver, holder = make_tcp()
    driver.connect()

    driver.close()
    driver.close()

    assert holder["socket"].closed
    assert not driver.is_connected


def test_tcp_connect_failure_raises_connection_error() -> None:
    class FailingSocket:
        def settimeout(self, value: float) -> None:
            del value

        def connect(self, address: Any) -> None:
            del address
            raise OSError("connection refused")

        def close(self) -> None:
            pass

    driver = N83624ModbusTcp(
        "127.0.0.1",
        7000,
        socket_factory=lambda *a, **k: FailingSocket(),
    )

    with pytest.raises(N83624ConnectionError):
        driver.connect()
    assert not driver.is_connected


def test_tcp_mbap_framing_round_trip() -> None:
    words = [0x1234, 0x5678]
    driver, holder = make_tcp(responses=[mbap_read_response(2, words)], framing=MbapFraming())
    driver.connect()

    assert driver._read_registers(2, 6, 2) == words
    assert holder["args"] == (socket.AF_INET, socket.SOCK_STREAM)


# --------------------------------------------------------------------------- #
# UDP
# --------------------------------------------------------------------------- #

def test_udp_connect_and_read() -> None:
    words = [0x1234, 0x5678]
    driver, holder = make_udp(responses=[rtu_read_response(3, words)])

    status = driver.connect()
    assert status["output_on"] is False

    sock = holder["socket"]
    assert holder["args"] == (socket.AF_INET, socket.SOCK_DGRAM)
    assert sock.peer == ("127.0.0.1", 7000)
    assert driver._read_registers(3, 6, 2) == words


def test_udp_write_registers_sends_datagram() -> None:
    driver, holder = make_udp(responses=[rtu_write_response(1, 20, 2)])
    driver.connect()
    holder["socket"].sent.clear()

    driver._write_registers(1, 20, [1, 0])

    assert holder["socket"].sent == [RtuFraming().build(1, build_write_request(20, [1, 0]))]


def test_udp_close_is_idempotent() -> None:
    driver, holder = make_udp()
    driver.connect()

    driver.close()
    driver.close()

    assert holder["socket"].closed
    assert not driver.is_connected


# --------------------------------------------------------------------------- #
# Validation
# --------------------------------------------------------------------------- #

def test_unit_id_is_validated() -> None:
    driver, _ = make_tcp()
    driver.connect()
    with pytest.raises(N83624ValidationError):
        driver._read_registers(0, 6, 2)
    with pytest.raises(N83624ValidationError):
        driver._read_registers(25, 6, 2)


def test_register_address_must_be_even() -> None:
    driver, _ = make_tcp()
    driver.connect()
    with pytest.raises(N83624ValidationError, match="even"):
        driver._read_registers(1, 7, 2)


def test_read_count_must_be_positive() -> None:
    driver, _ = make_tcp()
    driver.connect()
    with pytest.raises(N83624ValidationError):
        driver._read_registers(1, 6, 0)


def test_write_requires_at_least_one_register() -> None:
    driver, _ = make_tcp()
    driver.connect()
    with pytest.raises(N83624ValidationError):
        driver._write_registers(1, 6, [])


# --------------------------------------------------------------------------- #
# Additional edge paths
# --------------------------------------------------------------------------- #

def test_read_before_connect_raises_connection_error() -> None:
    driver, _ = make_tcp()
    with pytest.raises(N83624ConnectionError):
        driver._read_registers(1, 6, 2)


def test_unit_id_rejects_bool_and_non_integer() -> None:
    driver, _ = make_tcp()
    driver.connect()
    with pytest.raises(N83624ValidationError):
        driver._read_registers(True, 6, 2)  # type: ignore[arg-type]
    with pytest.raises(N83624ValidationError):
        driver._read_registers("1", 6, 2)  # type: ignore[arg-type]


def test_register_address_rejects_non_integer_and_out_of_range() -> None:
    driver, _ = make_tcp()
    driver.connect()
    with pytest.raises(N83624ValidationError):
        driver._read_registers(1, 65536, 2)
    with pytest.raises(N83624ValidationError):
        driver._read_registers(1, "6", 2)  # type: ignore[arg-type]


def test_tcp_write_exception_response_raises() -> None:
    driver, holder = make_tcp(responses=[rtu_exception(1, 0x10, 0x02)])
    driver.connect()

    with pytest.raises(N83624ProtocolError, match="exception"):
        driver._write_registers(1, 20, [1, 0])


def test_udp_empty_datagram_raises_communication_error() -> None:
    driver, holder = make_udp(responses=[b""])
    driver.connect()

    with pytest.raises(N83624CommunicationError):
        driver._read_registers(1, 6, 2)


def test_close_error_raises_connection_error() -> None:
    class ClosingSocket(FakeStreamSocket):
        def close(self) -> None:
            raise OSError("boom")

    driver = N83624ModbusTcp(
        "127.0.0.1",
        7000,
        send_delay_s=0,
        retry_delay_s=0,
        socket_factory=lambda *a, **k: ClosingSocket([rtu_read_response(1, [0, 0])]),
    )
    driver.connect()

    with pytest.raises(N83624ConnectionError):
        driver.close()
    assert not driver.is_connected


def test_connect_health_check_failure_raises_connection_error() -> None:
    # Socket connects but never answers, so the status health check fails.
    driver = N83624ModbusTcp(
        "127.0.0.1",
        7000,
        send_delay_s=0,
        retry_delay_s=0,
        query_attempts=1,
        socket_factory=lambda *a, **k: FakeStreamSocket([]),
    )

    with pytest.raises(N83624ConnectionError, match="health check"):
        driver.connect()
    assert not driver.is_connected


class DrainableSocket:
    """Fake socket with gettimeout/settimeout so _drain_input can be exercised."""

    def __init__(self) -> None:
        self.buffer: list[bytes] = [b"stale"]
        self.timeout: float = 5.0
        self.recv_count = 0

    def gettimeout(self) -> float:
        return self.timeout

    def settimeout(self, value: float) -> None:
        self.timeout = value

    def recv(self, count: int) -> bytes:
        del count
        self.recv_count += 1
        if self.timeout == 0.0:  # non-blocking drain mode
            if self.buffer:
                return self.buffer.pop(0)
            raise BlockingIOError()
        return b""


def test_tcp_drain_input_discards_pending_bytes() -> None:
    sock = DrainableSocket()
    driver = N83624ModbusTcp(
        "127.0.0.1",
        7000,
        send_delay_s=0,
        retry_delay_s=0,
        socket_factory=lambda *a, **k: sock,
    )
    driver.inst = sock  # mark connected directly

    driver._drain_input()

    assert sock.buffer == []
    assert sock.timeout == 5.0  # original timeout restored
