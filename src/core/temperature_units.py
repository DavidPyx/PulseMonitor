"""Temperature unit conversion helpers."""

from typing import Literal

TemperatureUnit = Literal["celsius", "fahrenheit"]


def celsius_to_fahrenheit(value: float) -> float:
    return value * 9 / 5 + 32


def fahrenheit_to_celsius(value: float) -> float:
    return (value - 32) * 5 / 9


def from_celsius(value: float, unit: TemperatureUnit) -> float:
    if unit == "celsius":
        return value
    return celsius_to_fahrenheit(value)


def to_celsius(value: float, unit: TemperatureUnit) -> float:
    if unit == "celsius":
        return value
    return fahrenheit_to_celsius(value)


def unit_symbol(unit: TemperatureUnit) -> str:
    return "°C" if unit == "celsius" else "°F"
