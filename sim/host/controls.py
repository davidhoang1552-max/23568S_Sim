"""Controller mapping for keyboard remaps and optional gamepad input.

Mappings are pure functions converted from the `controls:` block of
calibration.yaml (or an override YAML file). They only affect operator input
delivered to the brain; physics and the command log format are unchanged.
The gamepad reader uses the Windows joystick API when available and degrades
to a zero reading when no device is present.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import yaml

ANALOG_ACTIONS = {
    "forward": (0, 127),
    "backward": (0, -127),
    "left": (2, -127),
    "right": (2, 127),
}
DIGITAL_ACTIONS = {
    "digital_l1": 1 << 6,
    "digital_l2": 1 << 7,
    "digital_r1": 1 << 8,
    "digital_r2": 1 << 9,
}
DEFAULT_KEYBOARD = {
    "forward": ["w"],
    "backward": ["s"],
    "left": ["a"],
    "right": ["d"],
    "digital_l1": ["j"],
    "digital_l2": ["l"],
    "digital_r1": ["i"],
    "digital_r2": ["k"],
}
DEFAULT_GAMEPAD = {
    "enabled": False,
    "deadzone": 0.15,
    "analog": {
        "0": {"axis": 1, "invert": True},
        "1": {"axis": 0, "invert": False},
        "2": {"axis": 2, "invert": False},
        "3": {"axis": 3, "invert": False},
    },
    "buttons": {
        "digital_l1": 4,
        "digital_l2": 5,
        "digital_r1": 6,
        "digital_r2": 7,
    },
}


def _validate_keyboard(raw) -> dict[str, tuple[str, ...]]:
    if raw is None:
        raw = DEFAULT_KEYBOARD
    if not isinstance(raw, dict):
        raise ValueError("controls.keyboard must be a mapping of actions to key lists")
    unknown = sorted(set(raw) - set(ANALOG_ACTIONS) - set(DIGITAL_ACTIONS))
    if unknown:
        raise ValueError(f"controls.keyboard has unknown actions: {', '.join(unknown)}")
    merged = {}
    for action in list(ANALOG_ACTIONS) + list(DIGITAL_ACTIONS):
        keys = raw.get(action, DEFAULT_KEYBOARD[action])
        if isinstance(keys, str):
            keys = [keys]
        if not isinstance(keys, (list, tuple)) or not keys:
            raise ValueError(f"controls.keyboard.{action} must be a non-empty list of keys")
        normalized = []
        for key in keys:
            if not isinstance(key, str) or len(key) != 1:
                raise ValueError(f"controls.keyboard.{action} key {key!r} must be a single character")
            normalized.append(key.lower())
        merged[action] = tuple(normalized)
    return merged


def _validate_gamepad(raw) -> dict:
    merged = {
        "enabled": DEFAULT_GAMEPAD["enabled"],
        "deadzone": DEFAULT_GAMEPAD["deadzone"],
        "analog": {key: dict(value) for key, value in DEFAULT_GAMEPAD["analog"].items()},
        "buttons": dict(DEFAULT_GAMEPAD["buttons"]),
    }
    if raw is None:
        return merged
    if not isinstance(raw, dict):
        raise ValueError("controls.gamepad must be a mapping")
    if "enabled" in raw:
        merged["enabled"] = bool(raw["enabled"])
    deadzone = raw.get("deadzone", merged["deadzone"])
    if not isinstance(deadzone, (int, float)) or not 0.0 <= float(deadzone) < 1.0:
        raise ValueError("controls.gamepad.deadzone must be in [0, 1)")
    merged["deadzone"] = float(deadzone)
    analog_raw = raw.get("analog")
    if analog_raw is not None:
        if not isinstance(analog_raw, dict):
            raise ValueError("controls.gamepad.analog must be a mapping")
        for raw_channel, entry in analog_raw.items():
            try:
                channel = int(raw_channel)
            except (TypeError, ValueError):
                raise ValueError(f"controls.gamepad analog channel {raw_channel!r} must be 0-3") from None
            if not 0 <= channel <= 3:
                raise ValueError(f"controls.gamepad analog channel {channel} out of range 0-3")
            if not isinstance(entry, dict) or "axis" not in entry:
                raise ValueError(f"controls.gamepad.analog.{channel} needs an axis entry")
            axis = entry.get("axis")
            if not isinstance(axis, int) or not 0 <= axis <= 3:
                raise ValueError(f"controls.gamepad.analog.{channel}.axis must be 0-3")
            merged["analog"][str(channel)] = {"axis": axis, "invert": bool(entry.get("invert", False))}
    buttons_raw = raw.get("buttons")
    if buttons_raw is not None:
        if not isinstance(buttons_raw, dict):
            raise ValueError("controls.gamepad.buttons must be a mapping")
        unknown = sorted(set(buttons_raw) - set(DIGITAL_ACTIONS))
        if unknown:
            raise ValueError(f"controls.gamepad.buttons has unknown actions: {', '.join(unknown)}")
        for action, index in buttons_raw.items():
            if not isinstance(index, int) or not 0 <= index <= 31:
                raise ValueError(f"controls.gamepad.buttons.{action} must be an index 0-31")
        merged["buttons"].update(buttons_raw)
    return merged


class ControlsConfig:
    def __init__(self, keyboard: dict[str, tuple[str, ...]], gamepad: dict):
        self.keyboard = keyboard
        self.gamepad = gamepad

    @classmethod
    def from_config(cls, config: dict | None) -> "ControlsConfig":
        raw = (config or {}).get("controls") if isinstance(config, dict) else None
        if raw is None:
            raw = {}
        if not isinstance(raw, dict):
            raise ValueError("controls must be a mapping")
        return cls(_validate_keyboard(raw.get("keyboard")), _validate_gamepad(raw.get("gamepad")))

    @classmethod
    def from_yaml(cls, path: Path) -> "ControlsConfig":
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        if not isinstance(data, dict):
            raise ValueError(f"{path}: controls YAML must be a mapping")
        if "controls" in data:
            data = {"controls": data["controls"]}
        return cls.from_config(data)

    def key_lookup(self) -> dict[str, tuple[str, int] | tuple[str, int, int]]:
        lookup: dict[str, tuple] = {}
        for action, keys in self.keyboard.items():
            if action in ANALOG_ACTIONS:
                channel, value = ANALOG_ACTIONS[action]
                for key in keys:
                    lookup[key] = ("analog", channel, value)
            else:
                bit = DIGITAL_ACTIONS[action]
                for key in keys:
                    lookup[key] = ("digital", bit)
        return lookup


def parse_keyboard_keys(keys: str, config: ControlsConfig | None = None) -> tuple[int, tuple[int, int, int, int]]:
    cfg = config or ControlsConfig.from_config({})
    lookup = cfg.key_lookup()
    digital = 0
    analog = [0, 0, 0, 0]
    for raw in keys:
        binding = lookup.get(raw.lower())
        if not binding:
            continue
        if binding[0] == "analog":
            analog[binding[1]] = binding[2]
        else:
            digital |= binding[1]
    return digital, tuple(analog)


def apply_gamepad_state(
    config: ControlsConfig,
    axes,
    buttons,
    *,
    deadzone: float | None = None,
) -> tuple[int, tuple[int, int, int, int]]:
    gp = config.gamepad
    zone = gp["deadzone"] if deadzone is None else float(deadzone)
    if not 0.0 <= zone < 1.0:
        raise ValueError("deadzone must be in [0, 1)")
    analog = [0, 0, 0, 0]
    for raw_channel, entry in gp["analog"].items():
        channel = int(raw_channel)
        axis_index = int(entry["axis"])
        if axis_index >= len(axes):
            continue
        value = float(axes[axis_index])
        if entry.get("invert"):
            value = -value
        value = max(-1.0, min(1.0, value))
        if abs(value) < zone:
            value = 0.0
        analog[channel] = int(round(value * 127.0))
    digital = 0
    button_count = len(buttons)
    for action, index in gp["buttons"].items():
        if index < button_count and buttons[index]:
            digital |= DIGITAL_ACTIONS[action]
    return digital, tuple(analog)


class GamepadReader:
    def __init__(self, device_id: int = 0):
        self.device_id = int(device_id)
        self.available = False
        self._winmm = None
        self._info = None
        if sys.platform == "win32":
            try:
                import ctypes
                from ctypes import wintypes

                class JoyInfoEx(ctypes.Structure):
                    _fields_ = [
                        ("dwSize", wintypes.DWORD),
                        ("dwFlags", wintypes.DWORD),
                        ("dwXpos", wintypes.DWORD),
                        ("dwYpos", wintypes.DWORD),
                        ("dwZpos", wintypes.DWORD),
                        ("dwRpos", wintypes.DWORD),
                        ("dwUpos", wintypes.DWORD),
                        ("dwVpos", wintypes.DWORD),
                        ("dwButtons", wintypes.DWORD),
                        ("dwButtonNumber", wintypes.DWORD),
                        ("dwPOV", wintypes.DWORD),
                        ("dwReserved1", wintypes.DWORD),
                        ("dwReserved2", wintypes.DWORD),
                    ]

                winmm = ctypes.windll.winmm
                info = JoyInfoEx()
                info.dwSize = ctypes.sizeof(JoyInfoEx)
                info.dwFlags = 0xFF
                if winmm.joyGetPosEx(self.device_id, ctypes.byref(info)) == 0:
                    self._winmm = winmm
                    self._info = info
                    self.available = True
            except Exception:
                self.available = False

    def poll(self) -> tuple[list[float], list[bool]] | None:
        if not self.available:
            return None
        info = self._info
        info.dwFlags = 0xFF
        if self._winmm.joyGetPosEx(self.device_id, self._info) != 0:
            return None

        def normalize(raw: int) -> float:
            return max(-1.0, min(1.0, (float(raw) - 32767.5) / 32767.5))

        axes = [normalize(info.dwXpos), normalize(info.dwYpos), normalize(info.dwZpos), normalize(info.dwRpos)]
        mask = int(info.dwButtons)
        buttons = [bool(mask & (1 << index)) for index in range(32)]
        return axes, buttons


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="validate and summarize a controls mapping")
    parser.add_argument("path", nargs="?", help="optional controls YAML path")
    args = parser.parse_args(argv)
    config = ControlsConfig.from_yaml(Path(args.path)) if args.path else ControlsConfig.from_config({})
    print("keyboard actions=" + ",".join(config.keyboard))
    print("gamepad enabled=" + str(config.gamepad["enabled"]) + " deadzone=" + str(config.gamepad["deadzone"]))
    reader = GamepadReader()
    print("gamepad device available=" + str(reader.available))
    return 0


if __name__ == "__main__":
    sys.exit(main())
