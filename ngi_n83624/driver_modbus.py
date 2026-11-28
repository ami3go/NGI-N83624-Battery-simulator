"""Modbus-over-socket driver for the NGI N83624 (Phases 2 + 3).

Transport (Phase 2): socket-based ``N83624ModbusTcp`` / ``N83624ModbusUdp`` that
carry the Modbus frames built by :mod:`ngi_n83624.modbus`. The default framing is
``RtuFraming`` (RTU PDU with CRC over the socket), matching the guide; inject
:class:`~ngi_n83624.modbus.MbapFraming` to speak standard Modbus TCP.

High-level API (Phase 3): ``_N83624ModbusBase`` exposes the same validated,
channel-oriented method surface as the SCPI drivers, mapped onto the Modbus
register model. A channel is addressed as the Modbus unit id (1..24).

Transport failures map to the existing exception hierarchy, and every transaction
has a finite timeout and retry budget.
"""

from __future__ import annotations

import contextlib
import logging
import math
import socket
import statistics
import threading
import time
from collections.abc import Callable, Sequence
from typing import Any

from .commands import (
    MAX_CHANNELS,
    MAX_SOURCE_CURRENT_MA,
    MAX_VOLTAGE_V,
    MIN_SOURCE_CURRENT_MA,
    MIN_VOLTAGE_V,
    range_check,
    validate_channel,
    validate_channel_range,
)
from .exceptions import (
    N83624CommunicationError,
    N83624ConnectionError,
    N83624Error,
    N83624ProtocolError,
    N83624TimeoutError,
    N83624ValidationError,
    ShortCircuitDetectedError,
)
from .modbus import (
    REGISTER_MAP,
    RtuFraming,
    build_read_request,
    build_write_request,
    pack_value,
    parse_exception,
    parse_read_response,
    parse_write_response,
    unpack_value,
)

logger = logging.getLogger(__name__)

__all__ = [
    "DEFAULT_MODBUS_HOST",
    "DEFAULT_MODBUS_PORT",
    "N83624ModbusTcp",
    "N83624ModbusUdp",
]

DEFAULT_MODBUS_HOST = "192.168.0.123"
DEFAULT_MODBUS_PORT = 7000

_MODE_VALUES = {"source": 0, "charge": 1, "soc": 3, "seq": 128}
_CURRENT_RANGE_VALUES = {"high": 0, "low": 2, "auto": 3}
_SAMPLING_RATE_VALUES = {"fast": 0, "medium": 1, "slow": 2}
_FAULT_VALUES = {"normal": 0, "open_pos": 1, "open_neg": 4, "out_short": 8, "reverse_pol": 96}
_NETWORK_VALUES = {"udp": 0, "tcp": 1}
_LANGUAGE_VALUES = {"chinese": 0, "english": 1}


def _validate_unit_id(unit_id: int) -> int:
    """Validate a unit id as a channel number (1..MAX_CHANNELS).

    The guide allows Modbus ids up to 248, but only 1..24 correspond to N83624
    channels, and this driver addresses a channel by its unit id.
    """
    if isinstance(unit_id, bool) or not isinstance(unit_id, int):
        raise N83624ValidationError(f"unit id must be an integer, got {type(unit_id).__name__}")
    if not 1 <= unit_id <= MAX_CHANNELS:
        raise N83624ValidationError(f"unit id must be in range [1, {MAX_CHANNELS}], got {unit_id}")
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
    """Shared transport behavior plus the validated high-level API."""

    _SOCK_TYPE: int

    def __init__(
        self,
        *,
        unit_id: int = 1,
        max_channels: int = MAX_CHANNELS,
        timeout_s: float = 5.0,
        send_delay_s: float = 0.0,
        query_attempts: int = 3,
        retry_delay_s: float = 1.0,
        framing: RtuFraming | None = None,
        socket_factory: Callable[..., Any] | None = None,
    ) -> None:
        self.unit_id = _validate_unit_id(unit_id)
        self._max_channels = self._validate_max_channels(max_channels)
        self._s_ch = 1
        self._e_ch = self._max_channels
        self._s_ch_all = 1
        self._e_ch_all = self._max_channels
        self.key_prefix = "NGI_"
        self.key_end_curr = "I"
        self.key_end_volt = "V"
        self.timeout_s = float(range_check(timeout_s, 0.001, 120.0, "timeout_s"))
        self.send_delay_s = float(range_check(send_delay_s, 0.0, 10.0, "send_delay_s"))
        self.query_attempts = int(range_check(query_attempts, 1, 10, "query_attempts"))
        self.retry_delay_s = float(range_check(retry_delay_s, 0.0, 30.0, "retry_delay_s"))
        self._framing = framing if framing is not None else RtuFraming()
        self._socket_factory = socket_factory or socket.socket
        self.inst: Any | None = None
        self._lock = threading.RLock()

    @staticmethod
    def _validate_max_channels(value: int) -> int:
        try:
            value = int(value)
        except (TypeError, ValueError) as exc:
            raise N83624ValidationError("max_channels must be an integer") from exc
        if not 1 <= value <= MAX_CHANNELS:
            raise N83624ValidationError(f"max_channels must be in range [1, {MAX_CHANNELS}], got {value}")
        return value

    # -- connection lifecycle ------------------------------------------------ #

    @property
    def is_connected(self) -> bool:
        return self.inst is not None

    @property
    def working_channels(self) -> tuple[int, int]:
        return self._s_ch, self._e_ch

    @working_channels.setter
    def working_channels(self, first_last_ch: Sequence[int] | None) -> None:
        if first_last_ch is None:
            self._s_ch, self._e_ch = 1, self._max_channels
            return
        if len(first_last_ch) != 2:
            raise N83624ValidationError("working_channels must contain [first_channel, last_channel]")
        self._s_ch, self._e_ch = validate_channel_range(
            first_last_ch[0],
            first_last_ch[1],
            max_channels=self._max_channels,
        )

    def _resolve_ch_range(
        self,
        start_ch: int | None,
        end_ch: int | None,
    ) -> tuple[int, int]:
        start = self._s_ch if start_ch is None else start_ch
        end = self._e_ch if end_ch is None else end_ch
        return validate_channel_range(start, end, max_channels=self._max_channels)

    def _require_connected(self) -> Any:
        if self.inst is None:
            raise N83624ConnectionError("Modbus transport is not connected")
        return self.inst

    def connect(self) -> dict[str, Any]:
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
            try:
                # Liveness check: read the status register for the default channel.
                return self._decode_status(int(self._read_reg(self.unit_id, "status", "u32")))
            except N83624Error as exc:
                with contextlib.suppress(N83624Error):
                    self.close()
                raise N83624ConnectionError(
                    f"connected to {self.host}:{self.port} but the status health check failed"
                ) from exc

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

    def _drain_input(self) -> None:
        """Discard pending input before a retry; TCP overrides to avoid stale-response desync."""

    # -- transaction engine -------------------------------------------------- #

    def _transact(self, frame: bytes) -> tuple[int, bytes]:
        with self._lock:
            self._require_connected()
            last_error: Exception | None = None
            for attempt in range(1, self.query_attempts + 1):
                if attempt > 1:
                    self._drain_input()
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
        with self._lock:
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
        with self._lock:
            frame = self._framing.build(unit_id, build_write_request(address, registers))
            unit, pdu = self._transact(frame)
        if unit != unit_id:
            raise N83624ProtocolError(f"response unit id {unit} != requested {unit_id}")
        self._raise_if_exception(pdu)
        echo = parse_write_response(pdu)
        if echo != (address, len(registers)):
            raise N83624ProtocolError(f"write echo mismatch: {echo} != {(address, len(registers))}")

    # -- typed register helpers ---------------------------------------------- #

    @staticmethod
    def _lookup_register(name: str) -> Any:
        try:
            return REGISTER_MAP[name]
        except KeyError as exc:
            raise N83624ValidationError(f"unknown Modbus register {name!r}") from exc

    def _write_reg(self, channel: int, name: str, dtype: str, value: float | int) -> None:
        register = self._lookup_register(name)
        self._write_registers(channel, register.address, pack_value(dtype, value))

    def _read_reg(self, channel: int, name: str, dtype: str) -> float | int:
        register = self._lookup_register(name)
        words = self._read_registers(channel, register.address, 2)
        return unpack_value(dtype, words)

    def _array_to_dict(self, values: Sequence[float], start_ch: int, suffix: str) -> dict[str, float]:
        return {f"{self.key_prefix}{start_ch + offset}{suffix}": value for offset, value in enumerate(values)}

    @staticmethod
    def _decode_status(value: int) -> dict[str, Any]:
        return {
            "output_on": bool(value & (1 << 0)),
            "ovp": bool(value & (1 << 1)),
            "ocp": bool(value & (1 << 2)),
            "opp": bool(value & (1 << 3)),
            "otp": bool(value & (1 << 4)),
            "ofp": bool(value & (1 << 5)),
            "omp": bool(value & (1 << 6)),
            "readback_range": (value >> 16) & 0x7,
        }

    # -- high-level API ------------------------------------------------------ #

    def set_voltage(self, cell_volt: float) -> None:
        """Set the source-mode constant voltage (V) for every working channel."""
        voltage = range_check(cell_volt, MIN_VOLTAGE_V, MAX_VOLTAGE_V, "set_voltage")
        start, end = self.working_channels
        for channel in range(start, end + 1):
            self._write_reg(channel, "source_voltage", "f32", voltage)

    def set_voltage_from_array(self, v_array: Sequence[float], start_ch: int = 1) -> None:
        if not v_array:
            return
        start, _ = validate_channel_range(start_ch, start_ch, max_channels=self._max_channels)
        last = start + len(v_array) - 1
        validate_channel_range(start, last, max_channels=self._max_channels)
        for offset, cell_volt in enumerate(v_array):
            voltage = range_check(
                cell_volt,
                MIN_VOLTAGE_V,
                MAX_VOLTAGE_V,
                f"set_voltage_from_array[{offset}]",
            )
            self._write_reg(start + offset, "source_voltage", "f32", voltage)

    def set_current(
        self,
        cell_current_mA: float,
        start_ch: int | None = None,
        end_ch: int | None = None,
    ) -> None:
        """Set the source-mode current limit (mA)."""
        start, end = self._resolve_ch_range(start_ch, end_ch)
        current = range_check(
            cell_current_mA,
            MIN_SOURCE_CURRENT_MA,
            MAX_SOURCE_CURRENT_MA,
            "set_current",
        )
        for channel in range(start, end + 1):
            self._write_reg(channel, "source_current_limit", "f32", current)

    def set_current_range(
        self,
        value: str = "auto",
        start_ch: int | None = None,
        end_ch: int | None = None,
    ) -> None:
        start, end = self._resolve_ch_range(start_ch, end_ch)
        normalized = value.lower()
        try:
            code = _CURRENT_RANGE_VALUES[normalized]
        except KeyError as exc:
            raise N83624ValidationError(
                f"current range must be one of {sorted(_CURRENT_RANGE_VALUES)}, got {value!r}"
            ) from exc
        for channel in range(start, end + 1):
            self._write_reg(channel, "source_current_range", "u32", code)

    def set_sampling_rate(
        self,
        value: str = "fast",
        start_ch: int | None = None,
        end_ch: int | None = None,
    ) -> None:
        start, end = self._resolve_ch_range(start_ch, end_ch)
        normalized = value.lower()
        try:
            code = _SAMPLING_RATE_VALUES[normalized]
        except KeyError as exc:
            raise N83624ValidationError(
                f"sampling rate must be one of {sorted(_SAMPLING_RATE_VALUES)}, got {value!r}"
            ) from exc
        for channel in range(start, end + 1):
            self._write_reg(channel, "can_sense_rate", "u32", code)

    def set_mode(
        self,
        mode: str,
        start_ch: int | None = None,
        end_ch: int | None = None,
    ) -> None:
        start, end = self._resolve_ch_range(start_ch, end_ch)
        normalized = mode.lower()
        try:
            code = _MODE_VALUES[normalized]
        except KeyError as exc:
            raise N83624ValidationError(
                f"mode must be one of {sorted(_MODE_VALUES)}, got {mode!r}"
            ) from exc
        for channel in range(start, end + 1):
            self._write_reg(channel, "function_mode", "u32", code)

    def out_on(self, start_ch: int | None = None, end_ch: int | None = None) -> None:
        start, end = self._resolve_ch_range(start_ch, end_ch)
        for channel in range(start, end + 1):
            self._write_reg(channel, "output_switch", "u32", 1)

    def out_off(self, start_ch: int | None = None, end_ch: int | None = None) -> None:
        start, end = self._resolve_ch_range(start_ch, end_ch)
        for channel in range(start, end + 1):
            self._write_reg(channel, "output_switch", "u32", 0)

    def out_on_all(self) -> None:
        for channel in range(self._s_ch_all, self._e_ch_all + 1):
            self._write_reg(channel, "output_switch", "u32", 1)

    def out_off_all(self) -> None:
        for channel in range(self._s_ch_all, self._e_ch_all + 1):
            self._write_reg(channel, "output_switch", "u32", 0)

    def _read_measurement(
        self,
        name: str,
        ret_as_dict: bool,
        start_ch: int | None,
        end_ch: int | None,
        suffix: str,
    ) -> list[float] | dict[str, float]:
        start, end = self._resolve_ch_range(start_ch, end_ch)
        values = [float(self._read_reg(channel, name, "f32")) for channel in range(start, end + 1)]
        if ret_as_dict:
            return self._array_to_dict(values, start, suffix)
        return values

    def get_voltage(
        self,
        ret_as_dict: bool = False,
        start_ch: int | None = None,
        end_ch: int | None = None,
    ) -> list[float] | dict[str, float]:
        return self._read_measurement("readback_voltage", ret_as_dict, start_ch, end_ch, self.key_end_volt)

    def get_current(
        self,
        ret_as_dict: bool = False,
        start_ch: int | None = None,
        end_ch: int | None = None,
    ) -> list[float] | dict[str, float]:
        return self._read_measurement("readback_current", ret_as_dict, start_ch, end_ch, self.key_end_curr)

    def get_power(
        self,
        ret_as_dict: bool = False,
        start_ch: int | None = None,
        end_ch: int | None = None,
    ) -> list[float] | dict[str, float]:
        return self._read_measurement("readback_power", ret_as_dict, start_ch, end_ch, "P")

    def get_resistance(
        self,
        ret_as_dict: bool = False,
        start_ch: int | None = None,
        end_ch: int | None = None,
    ) -> list[float] | dict[str, float]:
        return self._read_measurement("readback_resistance", ret_as_dict, start_ch, end_ch, "R")

    def get_capacity(
        self,
        ret_as_dict: bool = False,
        start_ch: int | None = None,
        end_ch: int | None = None,
    ) -> list[float] | dict[str, float]:
        return self._read_measurement("charging_capacity", ret_as_dict, start_ch, end_ch, "Q")

    def get_current_avr(
        self,
        ret_as_dict: bool = False,
        n_samples: int = 5,
        delay: float = 3,
    ) -> list[float] | dict[str, float]:
        samples = int(range_check(n_samples, 2, 16, "n_samples"))
        sample_delay = float(range_check(delay, 0.0, 60.0, "sample delay"))
        readings: list[list[float]] = []
        for index in range(samples):
            current = self.get_current()
            if not isinstance(current, list):
                raise N83624ProtocolError("unexpected dictionary response while averaging current")
            readings.append(current)
            if index + 1 < samples and sample_delay:
                time.sleep(sample_delay)
        width = len(readings[0])
        if any(len(reading) != width for reading in readings):
            raise N83624ProtocolError("current response length changed while averaging")
        averages = [statistics.fmean(reading[column] for reading in readings) for column in range(width)]
        if ret_as_dict:
            return self._array_to_dict(averages, self._s_ch, self.key_end_curr)
        return averages

    def get_status(self, channel: int | None = None) -> dict[str, Any]:
        """Read and decode the status register for one channel.

        ``channel`` defaults to ``self.unit_id`` (the default channel), not the
        working-channel range.
        """
        resolved = self.unit_id if channel is None else validate_channel(channel, max_channels=self._max_channels)
        value = int(self._read_reg(resolved, "status", "u32"))
        return self._decode_status(value)

    def fault_simulation(
        self,
        value: str = "normal",
        start_ch: int | None = None,
        end_ch: int | None = None,
    ) -> None:
        start, end = self._resolve_ch_range(start_ch, end_ch)
        normalized = value.lower()
        try:
            code = _FAULT_VALUES[normalized]
        except KeyError as exc:
            raise N83624ValidationError(
                f"fault simulation mode must be one of {sorted(_FAULT_VALUES)}, got {value!r}"
            ) from exc
        # Guide §7.10: turn the output off before operating the fault relay.
        self.out_off(start, end)
        for channel in range(start, end + 1):
            self._write_reg(channel, "fault_simulation", "u32", code)

    def set_protection(
        self,
        ovp: float | None = None,
        ocp: float | None = None,
        opp: float | None = None,
        start_ch: int | None = None,
        end_ch: int | None = None,
    ) -> None:
        start, end = self._resolve_ch_range(start_ch, end_ch)
        for channel in range(start, end + 1):
            if ovp is not None:
                self._write_reg(channel, "protection_ovp", "f32", self._validate_protection(ovp, "ovp"))
            if ocp is not None:
                self._write_reg(channel, "protection_ocp", "f32", self._validate_protection(ocp, "ocp"))
            if opp is not None:
                self._write_reg(channel, "protection_opp", "f32", self._validate_protection(opp, "opp"))

    @staticmethod
    def _validate_protection(value: float, name: str) -> float:
        # The guide does not specify protection limits; require finite and non-negative.
        checked = range_check(value, 0.0, math.inf, name)
        if not math.isfinite(checked):
            raise N83624ValidationError(f"{name} must be finite, got {value}")
        return float(checked)

    def factory_reset(self) -> None:
        """Write 1 to the factory-reset register (channel 1; takes ~10 s)."""
        self._write_reg(1, "factory_reset", "u32", 1)

    # -- system settings (channel 1 only) ------------------------------------ #

    @staticmethod
    def _parse_ipv4(address: str) -> int:
        try:
            octets = [int(part) for part in str(address).split(".")]
        except ValueError as exc:
            raise N83624ValidationError(f"invalid IP address {address!r}") from exc
        if len(octets) != 4 or any(not 0 <= octet <= 255 for octet in octets):
            raise N83624ValidationError(f"invalid IP address {address!r}")
        return (octets[0] << 24) | (octets[1] << 16) | (octets[2] << 8) | octets[3]

    def set_ip(self, address: str) -> None:
        self._write_reg(1, "system_ip", "u32", self._parse_ipv4(address))

    def set_network_connection(self, value: str) -> None:
        normalized = value.lower()
        try:
            code = _NETWORK_VALUES[normalized]
        except KeyError as exc:
            raise N83624ValidationError(
                f"network connection must be one of {sorted(_NETWORK_VALUES)}, got {value!r}"
            ) from exc
        self._write_reg(1, "system_network_connection", "u32", code)

    def set_beeper(self, on: bool) -> None:
        self._write_reg(1, "system_beeper", "u32", int(bool(on)))

    def set_language(self, value: str) -> None:
        normalized = value.lower()
        try:
            code = _LANGUAGE_VALUES[normalized]
        except KeyError as exc:
            raise N83624ValidationError(
                f"language must be one of {sorted(_LANGUAGE_VALUES)}, got {value!r}"
            ) from exc
        self._write_reg(1, "system_language", "u32", code)

    def set_power_off_memory(self, on: bool) -> None:
        self._write_reg(1, "system_power_off_memory", "u32", int(bool(on)))

    # -- raw access and composites ------------------------------------------- #

    def read_register(self, channel: int, address: int, count: int) -> list[int]:
        return self._read_registers(channel, address, count)

    def write_register(self, channel: int, address: int, words: Sequence[int]) -> None:
        self._write_registers(channel, address, words)

    def short_circuit_test(
        self,
        cell_volt: float = 4.3,
        start_ch: int | None = None,
        end_ch: int | None = None,
    ) -> None:
        voltage = float(range_check(cell_volt, 0.1, MAX_VOLTAGE_V, "short_circuit_test"))
        start, end = self._resolve_ch_range(start_ch, end_ch)
        try:
            self.out_off(start, end)
            for channel in range(start, end + 1):
                self._write_reg(channel, "source_current_limit", "f32", 20.0)
                self._write_reg(channel, "source_current_range", "u32", _CURRENT_RANGE_VALUES["high"])
                self._write_reg(channel, "source_voltage", "f32", voltage)
            self.out_on(start, end)
            values = self.get_voltage(start_ch=start, end_ch=end)
            if not isinstance(values, list):
                raise N83624ProtocolError("unexpected dictionary response during short-circuit test")
            suspicious = {
                channel: measured
                for channel, measured in zip(range(start, end + 1), values, strict=True)
                if measured < voltage - 0.1
            }
            if suspicious:
                raise ShortCircuitDetectedError(suspicious)
        finally:
            self.out_off(start, end)

    def get_idn(self) -> str:
        raise NotImplementedError("Modbus has no *IDN? equivalent; use get_status() instead")

    def shutdown(self) -> None:
        """Best-effort safe shutdown: output off, then release the transport."""
        output_error: Exception | None = None
        if self.is_connected:
            try:
                self.out_off_all()
            except Exception as exc:  # cleanup must still release the transport
                output_error = exc
                logger.exception("failed to turn all NGI outputs off during Modbus shutdown")
        try:
            self.close()
        finally:
            if output_error is not None:
                raise N83624CommunicationError(
                    "transport closed, but output-off failed during shutdown"
                ) from output_error


class N83624ModbusTcp(_N83624ModbusBase):
    """NGI N83624 over Modbus (RTU or MBAP framing) carried on a TCP socket."""

    _SOCK_TYPE = socket.SOCK_STREAM

    def __init__(
        self,
        host: str = DEFAULT_MODBUS_HOST,
        port: int = DEFAULT_MODBUS_PORT,
        *,
        unit_id: int = 1,
        max_channels: int = MAX_CHANNELS,
        timeout_s: float = 5.0,
        send_delay_s: float = 0.0,
        query_attempts: int = 3,
        retry_delay_s: float = 1.0,
        framing: RtuFraming | None = None,
        socket_factory: Callable[..., Any] | None = None,
    ) -> None:
        super().__init__(
            unit_id=unit_id,
            max_channels=max_channels,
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

    def _drain_input(self) -> None:
        sock = self._require_connected()
        try:
            original_timeout = sock.gettimeout()
        except (AttributeError, OSError):
            return
        try:
            sock.settimeout(0.0)
            while True:
                try:
                    if not sock.recv(4096):
                        return  # peer closed
                except BlockingIOError:
                    return
        finally:
            sock.settimeout(original_timeout)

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
        max_channels: int = MAX_CHANNELS,
        timeout_s: float = 5.0,
        send_delay_s: float = 0.0,
        query_attempts: int = 3,
        retry_delay_s: float = 1.0,
        framing: RtuFraming | None = None,
        socket_factory: Callable[..., Any] | None = None,
    ) -> None:
        super().__init__(
            unit_id=unit_id,
            max_channels=max_channels,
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
