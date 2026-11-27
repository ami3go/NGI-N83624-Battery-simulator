"""Modbus-over-socket transports for the NGI N83624 (Phase 2).

Provides socket-based transports that carry the Modbus frames built by
:mod:`ngi_n83624.modbus`. The default framing is ``RtuFraming`` (RTU PDU with CRC
carried over the socket), matching the guide; inject :class:`~ngi_n83624.modbus.MbapFraming`
to speak standard Modbus TCP instead.

Transport failures are mapped to the existing exception hierarchy, and each
transaction has a finite timeout and retry budget.
"""

from __future__ import annotations

import contextlib
import socket
import threading
import time
from collections.abc import Callable, Sequence
from typing import Any

from .commands import range_check
from .exceptions import (
    N83624CommunicationError,
    N83624ConnectionError,
    N83624Error,
    N83624ProtocolError,
    N83624TimeoutError,
    N83624ValidationError,
)
from .modbus import (
    RtuFraming,
    build_read_request,
    build_write_request,
    parse_exception,
    parse_read_response,
    parse_write_response,
)

__all__ = [
    "DEFAULT_MODBUS_HOST",
    "DEFAULT_MODBUS_PORT",
    "N83624ModbusTcp",
    "N83624ModbusUdp",
]

DEFAULT_MODBUS_HOST = "192.168.0.123"
DEFAULT_MODBUS_PORT = 7000

_UNIT_ID_MAX = 248


def _validate_unit_id(unit_id: int) -> int:
    if isinstance(unit_id, bool) or not isinstance(unit_id, int):
        raise N83624ValidationError(f"unit id must be an integer, got {type(unit_id).__name__}")
    if not 1 <= unit_id <= _UNIT_ID_MAX:
        raise N83624ValidationError(f"unit id must be in range [1, {_UNIT_ID_MAX}], got {unit_id}")
    return unit_id


def _validate_address(address: int) -> int:
    if isinstance(address, bool) or not isinstance(address, int):
        raise N83624ValidationError(f"register address must be an integer, got {type(address).__name__}")
    if not 0 <= address <= 0xFFFF:
        raise N83624ValidationError(f"register address must be in range [0, 65535], got {address}")
    if address % 2:
        raise N83624ValidationError(f"register address must be even, got {address}")
    return address


class _N83624ModbusBase:
    """Shared transport behavior: framing, timeout/retry, locking, register I/O."""

    _SOCK_TYPE: int

    def __init__(
        self,
        *,
        unit_id: int = 1,
        timeout_s: float = 5.0,
        send_delay_s: float = 0.0,
        query_attempts: int = 3,
        retry_delay_s: float = 1.0,
        framing: RtuFraming | None = None,
        socket_factory: Callable[..., Any] | None = None,
    ) -> None:
        self.unit_id = _validate_unit_id(unit_id)
        self.timeout_s = float(range_check(timeout_s, 0.001, 120.0, "timeout_s"))
        self.send_delay_s = float(range_check(send_delay_s, 0.0, 10.0, "send_delay_s"))
        self.query_attempts = int(range_check(query_attempts, 1, 10, "query_attempts"))
        self.retry_delay_s = float(range_check(retry_delay_s, 0.0, 30.0, "retry_delay_s"))
        self._framing = framing if framing is not None else RtuFraming()
        self._socket_factory = socket_factory or socket.socket
        self.inst: Any | None = None
        self._lock = threading.RLock()

    @property
    def is_connected(self) -> bool:
        return self.inst is not None

    def _require_connected(self) -> Any:
        if self.inst is None:
            raise N83624ConnectionError("Modbus transport is not connected")
        return self.inst

    def connect(self) -> str:
        with self._lock:
            if self.is_connected:
                self.close()
            sock: Any | None = None
            try:
                sock = self._socket_factory(socket.AF_INET, self._SOCK_TYPE)
                sock.settimeout(self.timeout_s)
                sock.connect((self.host, self.port))
            except OSError as exc:
                if sock is not None:
                    with contextlib.suppress(OSError):
                        sock.close()
                raise N83624ConnectionError(
                    f"failed to connect to Modbus device {self.host}:{self.port}"
                ) from exc
            self.inst = sock
            return f"{self.host}:{self.port}"

    def close(self) -> None:
        with self._lock:
            sock, self.inst = self.inst, None
            if sock is None:
                return
            try:
                sock.close()
            except OSError as exc:
                raise N83624ConnectionError("failed to close Modbus socket cleanly") from exc

    def __enter__(self) -> _N83624ModbusBase:
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        self.close()

    # -- transport-specific I/O (implemented by subclasses) ----------------- #

    def _send_all(self, frame: bytes) -> None:
        self._require_connected().sendall(frame)

    def _read_response(self) -> tuple[int, bytes]:
        raise NotImplementedError

    # -- transaction engine -------------------------------------------------- #

    def _transact(self, frame: bytes) -> tuple[int, bytes]:
        self._require_connected()
        last_error: Exception | None = None
        for attempt in range(1, self.query_attempts + 1):
            if self.send_delay_s:
                time.sleep(self.send_delay_s)
            try:
                self._send_all(frame)
                return self._read_response()
            except N83624Error:
                raise
            except TimeoutError:
                last_error = N83624TimeoutError(
                    f"Modbus transaction timed out (attempt {attempt}/{self.query_attempts})"
                )
            except OSError as exc:
                last_error = N83624CommunicationError(
                    f"Modbus socket error (attempt {attempt}/{self.query_attempts}): {exc}"
                )
            except ValueError as exc:
                # Malformed frame / CRC / bad function code: not worth retrying.
                raise N83624ProtocolError(f"malformed Modbus response: {exc}") from exc
            if attempt < self.query_attempts and self.retry_delay_s:
                time.sleep(self.retry_delay_s)
        raise last_error  # type: ignore[misc]  # non-None: loop always sets it on failure

    # -- register primitives ------------------------------------------------- #

    @staticmethod
    def _raise_if_exception(pdu: bytes) -> None:
        if pdu and (pdu[0] & 0x80):
            function_code, exception_code = parse_exception(pdu)
            raise N83624ProtocolError(
                f"Modbus exception response: function {function_code}, exception code {exception_code}"
            )

    def _read_registers(self, unit_id: int, address: int, count: int) -> list[int]:
        unit_id = _validate_unit_id(unit_id)
        address = _validate_address(address)
        if count < 1:
            raise N83624ValidationError(f"read count must be >= 1, got {count}")
        frame = self._framing.build(unit_id, build_read_request(address, count))
        unit, pdu = self._transact(frame)
        if unit != unit_id:
            raise N83624ProtocolError(f"response unit id {unit} != requested {unit_id}")
        self._raise_if_exception(pdu)
        return parse_read_response(pdu)

    def _write_registers(self, unit_id: int, address: int, words: Sequence[int]) -> None:
        unit_id = _validate_unit_id(unit_id)
        address = _validate_address(address)
        registers = [int(word) & 0xFFFF for word in words]
        if not registers:
            raise N83624ValidationError("write requires at least one register")
        frame = self._framing.build(unit_id, build_write_request(address, registers))
        unit, pdu = self._transact(frame)
        if unit != unit_id:
            raise N83624ProtocolError(f"response unit id {unit} != requested {unit_id}")
        self._raise_if_exception(pdu)
        echo = parse_write_response(pdu)
        if echo != (address, len(registers)):
            raise N83624ProtocolError(f"write echo mismatch: {echo} != {(address, len(registers))}")


class N83624ModbusTcp(_N83624ModbusBase):
    """NGI N83624 over Modbus (RTU or MBAP framing) carried on a TCP socket."""

    _SOCK_TYPE = socket.SOCK_STREAM

    def __init__(
        self,
        host: str = DEFAULT_MODBUS_HOST,
        port: int = DEFAULT_MODBUS_PORT,
        *,
        unit_id: int = 1,
        timeout_s: float = 5.0,
        send_delay_s: float = 0.0,
        query_attempts: int = 3,
        retry_delay_s: float = 1.0,
        framing: RtuFraming | None = None,
        socket_factory: Callable[..., Any] | None = None,
    ) -> None:
        super().__init__(
            unit_id=unit_id,
            timeout_s=timeout_s,
            send_delay_s=send_delay_s,
            query_attempts=query_attempts,
            retry_delay_s=retry_delay_s,
            framing=framing,
            socket_factory=socket_factory,
        )
        self.host = str(host)
        self.port = int(port)

    def _read_response(self) -> tuple[int, bytes]:
        return self._framing.read_frame(self._recv_exact)

    def _recv_exact(self, count: int) -> bytes:
        chunks: list[bytes] = []
        remaining = count
        while remaining > 0:
            data = self._require_connected().recv(remaining)
            if not data:
                raise ConnectionError("connection closed by peer before the full Modbus response")
            chunks.append(data)
            remaining -= len(data)
        return b"".join(chunks)


class N83624ModbusUdp(_N83624ModbusBase):
    """NGI N83624 over Modbus (RTU or MBAP framing) carried on a UDP socket."""

    _SOCK_TYPE = socket.SOCK_DGRAM

    def __init__(
        self,
        host: str = DEFAULT_MODBUS_HOST,
        port: int = DEFAULT_MODBUS_PORT,
        *,
        unit_id: int = 1,
        timeout_s: float = 5.0,
        send_delay_s: float = 0.0,
        query_attempts: int = 3,
        retry_delay_s: float = 1.0,
        framing: RtuFraming | None = None,
        socket_factory: Callable[..., Any] | None = None,
    ) -> None:
        super().__init__(
            unit_id=unit_id,
            timeout_s=timeout_s,
            send_delay_s=send_delay_s,
            query_attempts=query_attempts,
            retry_delay_s=retry_delay_s,
            framing=framing,
            socket_factory=socket_factory,
        )
        self.host = str(host)
        self.port = int(port)

    def _read_response(self) -> tuple[int, bytes]:
        datagram = self._require_connected().recv(65535)
        if not datagram:
            raise ConnectionError("received an empty UDP datagram")
        return self._framing.parse(datagram)
