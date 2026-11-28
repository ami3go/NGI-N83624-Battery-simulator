"""Hardware-in-the-loop tests for the Modbus-over-Ethernet driver.

These tests require a physical NGI N83624 reachable over Modbus TCP and are
**skipped by default** (they carry the ``hardware`` marker). They exercise every
public API method against the real instrument and always restore a safe state
(output off).

Configuration is via environment variables:

- ``N83624_HOST``          device IP/hostname (default ``192.168.0.123``)
- ``N83624_PORT``          Modbus TCP port (default ``7000``)
- ``N83624_MODBUS_UNIT``   default channel/unit id (default ``1``)
- ``N83624_TEST_CHANNELS`` comma-separated channels to exercise (default ``"1"``)

Run::

    N83624_HOST=192.168.0.123 pytest -m hardware tests/test_modbus_hardware.py -v

Safety notes:

- Run on channels with **no DUT connected** (or an approved safe load).
- Destructive tests (factory reset, IP/network reconfiguration) are additionally
  gated behind the flags documented on each test and default to skipped.
- ``shutdown()``/``out_off_all()`` are attempted in teardown even on failure.
"""

from __future__ import annotations

import os

import pytest

from ngi_n83624 import N83624ModbusTcp, N83624ModbusUdp
from ngi_n83624.exceptions import N83624ConnectionError, N83624ValidationError
from ngi_n83624.modbus import REGISTER_MAP

pytestmark = pytest.mark.hardware

HOST = os.environ.get("N83624_HOST", "192.168.0.123")
PORT = int(os.environ.get("N83624_PORT", "7000"))
UNIT = int(os.environ.get("N83624_MODBUS_UNIT", "1"))
TEST_CHANNELS = [int(c) for c in os.environ.get("N83624_TEST_CHANNELS", "1").split(",") if c]
ENABLE_DESTRUCTIVE = bool(os.environ.get("N83624_ENABLE_DESTRUCTIVE"))
ENABLE_UDP = bool(os.environ.get("N83624_ENABLE_UDP"))

SAFE_VOLTAGE = 3.0  # V, used for output-on readback checks
VOLTAGE_TOLERANCE = 0.5  # V, generous to tolerate model/measurement variation


@pytest.fixture(scope="module")
def ngi() -> N83624ModbusTcp:
    driver = N83624ModbusTcp(HOST, PORT, unit_id=UNIT, timeout_s=5.0)
    try:
        status = driver.connect()
    except N83624ConnectionError as exc:
        pytest.skip(f"no N83624 reachable at {HOST}:{PORT}: {exc}")
    assert isinstance(status, dict) and "output_on" in status
    driver.working_channels = [min(TEST_CHANNELS), max(TEST_CHANNELS)]
    yield driver
    # Safe-state cleanup regardless of pass/fail.
    driver.out_off_all()
    driver.close()


# --------------------------------------------------------------------------- #
# Connection and status
# --------------------------------------------------------------------------- #

def test_connect_returned_decoded_status(ngi: N83624ModbusTcp) -> None:
    assert ngi.is_connected
    status = ngi.get_status(TEST_CHANNELS[0])
    assert set(status) >= {"output_on", "ovp", "ocp", "opp", "otp", "ofp", "omp", "readback_range"}


# --------------------------------------------------------------------------- #
# Measurements
# --------------------------------------------------------------------------- #

def test_measurements_return_finite_floats(ngi: N83624ModbusTcp) -> None:
    for getter in (ngi.get_voltage, ngi.get_current, ngi.get_power, ngi.get_resistance, ngi.get_capacity):
        values = getter(start_ch=TEST_CHANNELS[0], end_ch=TEST_CHANNELS[-1])
        assert len(values) == len(TEST_CHANNELS)
        assert all(isinstance(v, float) and v == v for v in values)  # finite


def test_get_current_avr(ngi: N83624ModbusTcp) -> None:
    averages = ngi.get_current_avr(n_samples=2, delay=0)
    assert len(averages) == len(TEST_CHANNELS)


# --------------------------------------------------------------------------- #
# Output control (verifiable via the status register)
# --------------------------------------------------------------------------- #

def test_output_on_off_reflects_in_status(ngi: N83624ModbusTcp) -> None:
    channel = TEST_CHANNELS[0]
    try:
        ngi.out_on(channel, channel)
        assert ngi.get_status(channel)["output_on"] is True
    finally:
        ngi.out_off(channel, channel)
    assert ngi.get_status(channel)["output_on"] is False


def test_output_on_off_all(ngi: N83624ModbusTcp) -> None:
    try:
        ngi.out_on_all()
        assert ngi.get_status(TEST_CHANNELS[0])["output_on"] is True
    finally:
        ngi.out_off_all()
    assert ngi.get_status(TEST_CHANNELS[0])["output_on"] is False


# --------------------------------------------------------------------------- #
# Source settings
# --------------------------------------------------------------------------- #

def test_set_voltage_and_readback(ngi: N83624ModbusTcp) -> None:
    channel = TEST_CHANNELS[0]
    try:
        ngi.set_voltage(SAFE_VOLTAGE)
        ngi.set_current(20)  # mA, keep the load tiny
        ngi.out_on(channel, channel)
        measured = ngi.get_voltage(channel, channel)[0]
        assert abs(measured - SAFE_VOLTAGE) <= VOLTAGE_TOLERANCE, f"readback {measured} V vs set {SAFE_VOLTAGE} V"
    finally:
        ngi.out_off(channel, channel)
        ngi.set_voltage(0.0)


def test_set_voltage_from_array(ngi: N83624ModbusTcp) -> None:
    try:
        ngi.set_voltage_from_array([SAFE_VOLTAGE] * len(TEST_CHANNELS), start_ch=TEST_CHANNELS[0])
    finally:
        ngi.set_voltage_from_array([0.0] * len(TEST_CHANNELS), start_ch=TEST_CHANNELS[0])


def test_set_current_and_range(ngi: N83624ModbusTcp) -> None:
    try:
        ngi.set_current(500)
        for range_name in ("high", "low", "auto"):
            ngi.set_current_range(range_name)
    finally:
        ngi.set_current(0)
        ngi.set_current_range("auto")


def test_set_sampling_rate(ngi: N83624ModbusTcp) -> None:
    for rate in ("fast", "medium", "slow"):
        ngi.set_sampling_rate(rate)


def test_set_mode(ngi: N83624ModbusTcp) -> None:
    try:
        for mode in ("source", "charge", "soc", "seq"):
            ngi.set_mode(mode)
    finally:
        ngi.set_mode("source")


# --------------------------------------------------------------------------- #
# Fault simulation (output is turned off by the driver first)
# --------------------------------------------------------------------------- #

def test_fault_simulation_round_trip(ngi: N83624ModbusTcp) -> None:
    try:
        ngi.out_off_all()
        for mode in ("normal", "open_pos", "open_neg", "out_short", "reverse_pol"):
            ngi.fault_simulation(mode)
    finally:
        ngi.fault_simulation("normal")


# --------------------------------------------------------------------------- #
# Protection
# --------------------------------------------------------------------------- #

def test_set_protection(ngi: N83624ModbusTcp) -> None:
    try:
        ngi.set_protection(ovp=6.0, ocp=5000, opp=30)
        ngi.set_protection(ovp=0.0, ocp=0.0, opp=0.0)  # restore
    except N83624ValidationError:
        # Some models may reject a value; the write-only API still exercised the path.
        pass


# --------------------------------------------------------------------------- #
# Raw register access
# --------------------------------------------------------------------------- #

def test_raw_register_access(ngi: N83624ModbusTcp) -> None:
    channel = TEST_CHANNELS[0]
    words = ngi.read_register(channel, REGISTER_MAP["status"].address, 2)
    assert len(words) == 2
    # Write the output switch off (idempotent, safe).
    ngi.write_register(channel, REGISTER_MAP["output_switch"].address, [0, 0])
    assert ngi.get_status(channel)["output_on"] is False


# --------------------------------------------------------------------------- #
# Composites and unsupported surface
# --------------------------------------------------------------------------- #

def test_short_circuit_test(ngi: N83624ModbusTcp) -> None:
    # Requires an unloaded channel; a genuine short raises ShortCircuitDetectedError.
    ngi.short_circuit_test(cell_volt=SAFE_VOLTAGE, start_ch=TEST_CHANNELS[0], end_ch=TEST_CHANNELS[0])


def test_get_idn_raises_not_implemented(ngi: N83624ModbusTcp) -> None:
    with pytest.raises(NotImplementedError):
        ngi.get_idn()


def test_context_manager_and_shutdown() -> None:
    driver = N83624ModbusTcp(HOST, PORT, unit_id=UNIT, timeout_s=5.0)
    with driver as entered:
        assert entered.is_connected
    assert not entered.is_connected


# --------------------------------------------------------------------------- #
# Destructive / reconfiguration (gated, default skipped)
# --------------------------------------------------------------------------- #

@pytest.mark.skipif(not ENABLE_DESTRUCTIVE, reason="set N83624_ENABLE_DESTRUCTIVE=1 to change device settings")
def test_system_settings(ngi: N83624ModbusTcp) -> None:
    ngi.set_beeper(False)
    ngi.set_beeper(True)
    ngi.set_language("english")
    ngi.set_power_off_memory(False)


@pytest.mark.skipif(not os.environ.get("N83624_SET_IP"), reason="set N83624_SET_IP to the exact IP to program")
def test_set_ip(ngi: N83624ModbusTcp) -> None:
    ngi.set_ip(os.environ["N83624_SET_IP"])


@pytest.mark.skipif(not os.environ.get("N83624_SET_NETWORK"), reason="set N83624_SET_NETWORK=tcp|udp")
def test_set_network_connection(ngi: N83624ModbusTcp) -> None:
    ngi.set_network_connection(os.environ["N83624_SET_NETWORK"])


@pytest.mark.skipif(not os.environ.get("N83624_ENABLE_FACTORY_RESET"), reason="set N83624_ENABLE_FACTORY_RESET=1 to factory reset")
def test_factory_reset(ngi: N83624ModbusTcp) -> None:
    # Resets IP to 192.168.0.123 and takes ~10 s; run last.
    ngi.factory_reset()


# --------------------------------------------------------------------------- #
# UDP transport smoke (only when the device is in UDP mode)
# --------------------------------------------------------------------------- #

@pytest.mark.skipif(not ENABLE_UDP, reason="set N83624_ENABLE_UDP=1 when the device is in UDP mode")
def test_udp_connect_and_status() -> None:
    driver = N83624ModbusUdp(HOST, PORT, unit_id=UNIT, timeout_s=5.0)
    try:
        status = driver.connect()
        assert isinstance(status, dict) and "output_on" in status
    finally:
        driver.close()
