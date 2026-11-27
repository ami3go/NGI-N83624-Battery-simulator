"""Backward-compatible import for the Modbus-over-socket driver classes."""

# ruff: noqa: I001

from ngi_n83624.driver_modbus import DEFAULT_MODBUS_HOST as default_modbus_host
from ngi_n83624.driver_modbus import DEFAULT_MODBUS_PORT as default_modbus_port
from ngi_n83624.driver_modbus import N83624ModbusTcp, N83624ModbusUdp

n83624_06_05_class_modbus_tcp = N83624ModbusTcp
n83624_06_05_class_modbus_udp = N83624ModbusUdp

__all__ = [
    "n83624_06_05_class_modbus_tcp",
    "n83624_06_05_class_modbus_udp",
    "N83624ModbusTcp",
    "N83624ModbusUdp",
    "default_modbus_host",
    "default_modbus_port",
]
