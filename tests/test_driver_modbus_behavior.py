"""High-level behavior tests for the Modbus driver (Phase 3).

Uses a fake transport (subclass overriding ``_read_registers``/``_write_registers``)
so no socket or hardware is involved; asserts that each high-level call issues the
correct register address, word encoding, and channel (unit id) sequence.
"""

from __future__ import annotations

from collections.abc import Sequence

import pytest

from ngi_n83624.driver_modbus import _N83624ModbusBase
from ngi_n83624.exceptions import (
    N83624CommunicationError,
    N83624ValidationError,
    ShortCircuitDetectedError,
)
from ngi_n83624.modbus import REGISTER_MAP, pack_float32, pack_u32


class DummyModbusDriver(_N83624ModbusBase):
    """Records register I/O without a socket."""

    def __init__(self, *, max_channels: int = 8) -> None:
        super().__init__(max_channels=max_channels, send_delay_s=0, retry_delay_s=0, query_attempts=1)
        self.reads: list[tuple[int, int, int]] = []
        self.writes: list[tuple[int, int, list[int]]] = []
        self.responses: dict[int, list[int]] = {}
        self.closed = False

    def _read_registers(self, unit_id: int, address: int, count: int) -> list[int]:
        self.reads.append((unit_id, address, count))
        return list(self.responses.get(address, [0] * count))

    def _write_registers(self, unit_id: int, address: int, words: Sequence[int]) -> None:
        self.writes.append((unit_id, address, list(words)))

    def close(self) -> None:
        self.closed = True
        self.inst = None


def addr(name: str) -> int:
    return REGISTER_MAP[name].address


# --------------------------------------------------------------------------- #
# Channel configuration and validation
# --------------------------------------------------------------------------- #

def test_channel_configuration_and_validation() -> None:
    driver = DummyModbusDriver(max_channels=8)
    assert driver.working_channels == (1, 8)

    driver.working_channels = [2, 5]
    assert driver.working_channels == (2, 5)
    driver.working_channels = None
    assert driver.working_channels == (1, 8)

    with pytest.raises(N83624ValidationError):
        driver.working_channels = [1]
    with pytest.raises(N83624ValidationError):
        DummyModbusDriver(max_channels=0)
    with pytest.raises(N83624ValidationError):
        DummyModbusDriver(max_channels=25)


# --------------------------------------------------------------------------- #
# Source settings
# --------------------------------------------------------------------------- #

def test_set_voltage_writes_per_channel() -> None:
    driver = DummyModbusDriver()
    driver.working_channels = [2, 3]

    driver.set_voltage(3.7)

    assert driver.writes == [
        (2, addr("source_voltage"), list(pack_float32(3.7))),
        (3, addr("source_voltage"), list(pack_float32(3.7))),
    ]


def test_set_voltage_rejects_out_of_range() -> None:
    driver = DummyModbusDriver()
    with pytest.raises(N83624ValidationError):
        driver.set_voltage(7.0)
    assert driver.writes == []


def test_set_voltage_from_array() -> None:
    driver = DummyModbusDriver()

    driver.set_voltage_from_array([], start_ch=2)
    assert driver.writes == []

    driver.set_voltage_from_array([3.1, 3.2], start_ch=4)
    assert driver.writes == [
        (4, addr("source_voltage"), list(pack_float32(3.1))),
        (5, addr("source_voltage"), list(pack_float32(3.2))),
    ]


def test_set_current_uses_explicit_range() -> None:
    driver = DummyModbusDriver()

    driver.set_current(500, start_ch=2, end_ch=3)

    assert driver.writes == [
        (2, addr("source_current_limit"), list(pack_float32(500.0))),
        (3, addr("source_current_limit"), list(pack_float32(500.0))),
    ]


def test_set_current_range_values() -> None:
    driver = DummyModbusDriver()
    driver.working_channels = [1, 1]

    driver.set_current_range("high")
    driver.set_current_range("low")
    driver.set_current_range("auto")

    assert driver.writes == [
        (1, addr("source_current_range"), [0, 0]),
        (1, addr("source_current_range"), [2, 0]),
        (1, addr("source_current_range"), [3, 0]),
    ]


def test_set_sampling_rate_maps_to_sense_rate() -> None:
    driver = DummyModbusDriver()
    driver.working_channels = [1, 1]

    driver.set_sampling_rate("medium")

    assert driver.writes == [(1, addr("can_sense_rate"), [1, 0])]


def test_invalid_enum_is_rejected() -> None:
    driver = DummyModbusDriver()
    with pytest.raises(N83624ValidationError):
        driver.set_current_range("turbo")
    with pytest.raises(N83624ValidationError):
        driver.set_sampling_rate("turbo")
    with pytest.raises(N83624ValidationError):
        driver.set_mode("invalid")
    with pytest.raises(N83624ValidationError):
        driver.fault_simulation("unknown")
    assert driver.writes == []


# --------------------------------------------------------------------------- #
# Output and mode
# --------------------------------------------------------------------------- #

def test_output_on_off_and_all() -> None:
    driver = DummyModbusDriver(max_channels=3)
    driver.working_channels = [2, 3]

    driver.out_on()
    driver.out_off()
    driver.out_on_all()
    driver.out_off_all()

    assert driver.writes == [
        (2, addr("output_switch"), [1, 0]),
        (3, addr("output_switch"), [1, 0]),
        (2, addr("output_switch"), [0, 0]),
        (3, addr("output_switch"), [0, 0]),
        (1, addr("output_switch"), [1, 0]),
        (2, addr("output_switch"), [1, 0]),
        (3, addr("output_switch"), [1, 0]),
        (1, addr("output_switch"), [0, 0]),
        (2, addr("output_switch"), [0, 0]),
        (3, addr("output_switch"), [0, 0]),
    ]


def test_set_mode_maps_values() -> None:
    driver = DummyModbusDriver()
    driver.working_channels = [1, 1]

    driver.set_mode("source")
    driver.set_mode("charge")
    driver.set_mode("soc")
    driver.set_mode("seq")

    assert driver.writes == [
        (1, addr("function_mode"), [0, 0]),
        (1, addr("function_mode"), [1, 0]),
        (1, addr("function_mode"), [3, 0]),
        (1, addr("function_mode"), [128, 0]),
    ]


# --------------------------------------------------------------------------- #
# Measurements
# --------------------------------------------------------------------------- #

def test_get_voltage_reads_per_channel_and_decodes() -> None:
    driver = DummyModbusDriver()
    driver.working_channels = [2, 3]
    driver.responses[addr("readback_voltage")] = list(pack_float32(4.0))

    assert driver.get_voltage() == [4.0, 4.0]
    assert driver.reads == [(2, addr("readback_voltage"), 2), (3, addr("readback_voltage"), 2)]


def test_get_voltage_ret_as_dict() -> None:
    driver = DummyModbusDriver()
    driver.working_channels = [2, 3]
    driver.responses[addr("readback_voltage")] = list(pack_float32(4.0))

    assert driver.get_voltage(ret_as_dict=True) == {"NGI_2V": 4.0, "NGI_3V": 4.0}


def test_other_measurements_use_correct_registers() -> None:
    driver = DummyModbusDriver()
    driver.working_channels = [1, 1]
    for name, method in [
        ("readback_current", driver.get_current),
        ("readback_power", driver.get_power),
        ("readback_resistance", driver.get_resistance),
        ("charging_capacity", driver.get_capacity),
    ]:
        driver.responses[addr(name)] = list(pack_float32(2.5))
        assert method() == [2.5]
        assert driver.reads[-1] == (1, addr(name), 2)


def test_get_current_avr() -> None:
    driver = DummyModbusDriver()
    driver.working_channels = [1, 2]
    driver.responses[addr("readback_current")] = list(pack_float32(10.0))

    assert driver.get_current_avr(n_samples=2, delay=0) == [10.0, 10.0]
    assert driver.get_current_avr(ret_as_dict=True, n_samples=2, delay=0) == {
        "NGI_1I": 10.0,
        "NGI_2I": 10.0,
    }


def test_get_status_decodes_bitfield() -> None:
    driver = DummyModbusDriver()
    value = (1 << 0) | (1 << 6) | (2 << 16)  # output on, omp, readback range low
    driver.responses[addr("status")] = list(pack_u32(value))

    status = driver.get_status(channel=3)

    assert status["output_on"] is True
    assert status["omp"] is True
    assert status["ovp"] is False
    assert status["readback_range"] == 2
    assert driver.reads == [(3, addr("status"), 2)]


# --------------------------------------------------------------------------- #
# Fault, protection, factory reset, system settings
# --------------------------------------------------------------------------- #

def test_fault_simulation_turns_output_off_first() -> None:
    driver = DummyModbusDriver()
    driver.working_channels = [3, 4]

    driver.fault_simulation("open_pos")

    assert driver.writes == [
        (3, addr("output_switch"), [0, 0]),
        (4, addr("output_switch"), [0, 0]),
        (3, addr("fault_simulation"), [1, 0]),
        (4, addr("fault_simulation"), [1, 0]),
    ]


def test_set_protection_writes_provided_values() -> None:
    driver = DummyModbusDriver()
    driver.working_channels = [1, 1]

    driver.set_protection(ovp=4.2, ocp=3000, opp=100)

    assert driver.writes == [
        (1, addr("protection_ovp"), list(pack_float32(4.2))),
        (1, addr("protection_ocp"), list(pack_float32(3000.0))),
        (1, addr("protection_opp"), list(pack_float32(100.0))),
    ]


def test_set_protection_skips_none_values() -> None:
    driver = DummyModbusDriver()
    driver.working_channels = [1, 1]

    driver.set_protection(ocp=1000)

    assert driver.writes == [(1, addr("protection_ocp"), list(pack_float32(1000.0)))]


def test_set_protection_rejects_negative_and_non_finite() -> None:
    driver = DummyModbusDriver()
    driver.working_channels = [1, 1]

    with pytest.raises(N83624ValidationError):
        driver.set_protection(ovp=-1.0)
    with pytest.raises(N83624ValidationError):
        driver.set_protection(ocp=float("inf"))
    with pytest.raises(N83624ValidationError):
        driver.set_protection(opp=float("nan"))
    assert driver.writes == []


def test_factory_reset_writes_channel_1() -> None:
    driver = DummyModbusDriver()

    driver.factory_reset()

    assert driver.writes == [(1, addr("factory_reset"), [1, 0])]


def test_set_ip_word_swaps() -> None:
    driver = DummyModbusDriver()

    driver.set_ip("192.168.0.123")

    assert driver.writes == [(1, addr("system_ip"), list(pack_u32(0xC0A8007B)))]


def test_system_settings_channel_1() -> None:
    driver = DummyModbusDriver()

    driver.set_network_connection("tcp")
    driver.set_beeper(True)
    driver.set_language("english")
    driver.set_power_off_memory(True)

    assert driver.writes == [
        (1, addr("system_network_connection"), [1, 0]),
        (1, addr("system_beeper"), [1, 0]),
        (1, addr("system_language"), [1, 0]),
        (1, addr("system_power_off_memory"), [1, 0]),
    ]


def test_invalid_system_setting_is_rejected() -> None:
    driver = DummyModbusDriver()
    with pytest.raises(N83624ValidationError):
        driver.set_ip("999.1.1.1")
    with pytest.raises(N83624ValidationError):
        driver.set_ip("1.2.3")
    with pytest.raises(N83624ValidationError):
        driver.set_network_connection("invalid")
    with pytest.raises(N83624ValidationError):
        driver.set_language("invalid")
    assert driver.writes == []


# --------------------------------------------------------------------------- #
# Raw access and composites
# --------------------------------------------------------------------------- #

def test_raw_register_access() -> None:
    driver = DummyModbusDriver()

    driver.write_register(5, 40, [1, 2])
    driver.responses[40] = [3, 4]
    assert driver.read_register(5, 40, 2) == [3, 4]

    assert driver.writes == [(5, 40, [1, 2])]
    assert driver.reads == [(5, 40, 2)]


def test_short_circuit_test_success(monkeypatch: pytest.MonkeyPatch) -> None:
    driver = DummyModbusDriver()
    driver.working_channels = [1, 2]
    driver.responses[addr("readback_voltage")] = list(pack_float32(4.5))
    monkeypatch.setattr("ngi_n83624.driver_modbus.time.sleep", lambda _: None)

    driver.short_circuit_test(cell_volt=4.5, start_ch=1, end_ch=2)

    assert driver.writes[-1] == (2, addr("output_switch"), [0, 0])


def test_short_circuit_test_turns_output_off_on_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    driver = DummyModbusDriver()
    driver.working_channels = [1, 2]
    driver.responses[addr("readback_voltage")] = list(pack_float32(0.5))
    monkeypatch.setattr("ngi_n83624.driver_modbus.time.sleep", lambda _: None)

    with pytest.raises(ShortCircuitDetectedError) as exc_info:
        driver.short_circuit_test(cell_volt=4.5, start_ch=1, end_ch=2)

    assert exc_info.value.channels == {1: 0.5, 2: 0.5}
    assert driver.writes[-1] == (2, addr("output_switch"), [0, 0])


def test_get_idn_raises_not_implemented() -> None:
    driver = DummyModbusDriver()
    with pytest.raises(NotImplementedError):
        driver.get_idn()


# --------------------------------------------------------------------------- #
# Shutdown
# --------------------------------------------------------------------------- #

def test_shutdown_turns_output_off_and_closes() -> None:
    driver = DummyModbusDriver(max_channels=2)
    driver.inst = object()

    driver.shutdown()

    assert driver.writes == [(1, addr("output_switch"), [0, 0]), (2, addr("output_switch"), [0, 0])]
    assert driver.closed
    assert not driver.is_connected


def test_shutdown_still_closes_when_output_off_fails() -> None:
    class OutputFailDriver(DummyModbusDriver):
        def _write_registers(self, unit_id: int, address: int, words: Sequence[int]) -> None:
            del unit_id, address, words
            raise OSError("write failed")

    driver = OutputFailDriver(max_channels=2)
    driver.inst = object()

    with pytest.raises(N83624CommunicationError, match="output-off failed"):
        driver.shutdown()

    assert driver.closed


def test_context_manager_cleanup() -> None:
    driver = DummyModbusDriver()
    with driver as entered:
        assert entered is driver
    assert driver.closed
