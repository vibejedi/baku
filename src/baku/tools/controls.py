"""Switches and power settings: Wi-Fi, Bluetooth, camera and microphone access,
screen brightness, Windows power mode and a processor power cap.

Everything here uses per-user Windows settings, so none of it needs administrator
rights. Temperatures and wattage cannot be set directly on a laptop; the power mode
and the processor cap are the levers that bring them down.
"""
from __future__ import annotations

import base64
import ctypes
import json
import os
import re
import subprocess
import sys
import uuid

from . import tool

SWITCHES = ("wifi", "bluetooth", "camera", "microphone")
POWER_MODES = {
    "efficiency": "961cc777-2547-4f9d-8174-7d86181b8a7a",
    "balanced": "00000000-0000-0000-0000-000000000000",
    "performance": "ded574b5-45a0-4f42-8737-46345c09c238",
}
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _off(note: str) -> dict:
    return {"available": False, "note": note}


# --- Windows ----------------------------------------------------------------

# Talks to the same radio switches as the Windows quick-settings panel.
RADIO_PRELUDE = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, $type) {
    $task = $asTask.MakeGenericMethod($type).Invoke($null, @($op))
    $task.Wait(-1) | Out-Null
    $task.Result
}
[Windows.Devices.Radios.Radio, Windows.System.Devices, ContentType = WindowsRuntime] | Out-Null
[Windows.Devices.Radios.RadioAccessStatus, Windows.System.Devices, ContentType = WindowsRuntime] | Out-Null
[Windows.Devices.Radios.RadioState, Windows.System.Devices, ContentType = WindowsRuntime] | Out-Null
$radios = Await ([Windows.Devices.Radios.Radio]::GetRadiosAsync()) `
    ([System.Collections.Generic.IReadOnlyList[Windows.Devices.Radios.Radio]])
"""

STATE_SCRIPT = r"""
$out = @{ radios = @{}; radio_error = $null; brightness = $null }
try {
""" + RADIO_PRELUDE + r"""
    foreach ($r in $radios) { $out.radios[$r.Kind.ToString()] = $r.State.ToString() }
} catch { $out.radio_error = $_.Exception.Message }
try {
    $b = Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightness -ErrorAction Stop |
        Select-Object -First 1
    if ($b) { $out.brightness = [int]$b.CurrentBrightness }
} catch { }
$out | ConvertTo-Json -Compress
"""

SET_RADIO_SCRIPT = RADIO_PRELUDE + r"""
$access = Await ([Windows.Devices.Radios.Radio]::RequestAccessAsync()) ([Windows.Devices.Radios.RadioAccessStatus])
if ($access.ToString() -ne 'Allowed') { throw "Windows did not allow radio control ($access)." }
$target = @($radios | Where-Object { $_.Kind.ToString() -eq '%KIND%' })
if ($target.Count -eq 0) { throw 'This PC has no such radio.' }
foreach ($r in $target) {
    $result = Await ($r.SetStateAsync([Windows.Devices.Radios.RadioState]::%STATE%)) ([Windows.Devices.Radios.RadioAccessStatus])
    if ($result.ToString() -ne 'Allowed') { throw "Windows refused the change ($result)." }
}
"""

SET_BRIGHTNESS_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$m = Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightnessMethods | Select-Object -First 1
if (-not $m) { throw 'This screen does not support brightness control.' }
Invoke-CimMethod -InputObject $m -MethodName WmiSetBrightness -Arguments @{ Timeout = [uint32]1; Brightness = [byte]%VALUE% } | Out-Null
"""

RADIO_KINDS = {"wifi": "WiFi", "bluetooth": "Bluetooth"}
PRIVACY_KEYS = {"camera": "webcam", "microphone": "microphone"}
CONSENT = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore"


def _ps(script: str, timeout: int = 30) -> str:
    encoded = base64.b64encode(script.encode("utf-16-le")).decode()
    r = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
        capture_output=True, text=True, timeout=timeout, creationflags=NO_WINDOW,
    )
    if r.returncode != 0:
        lines = [l.strip() for l in r.stderr.splitlines() if l.strip()]
        raise RuntimeError(lines[0] if lines else "The Windows command failed.")
    return r.stdout


def _powercfg(*args: str) -> str:
    r = subprocess.run(["powercfg", *args], capture_output=True, text=True, timeout=15,
                       creationflags=NO_WINDOW)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip() or "powercfg failed")
    return r.stdout


class _GUID(ctypes.Structure):
    _fields_ = [("d1", ctypes.c_uint32), ("d2", ctypes.c_uint16), ("d3", ctypes.c_uint16),
                ("d4", ctypes.c_ubyte * 8)]

    @classmethod
    def parse(cls, text: str) -> "_GUID":
        u = uuid.UUID(text)
        return cls(u.time_low, u.time_mid, u.time_hi_version, (ctypes.c_ubyte * 8)(*u.bytes[8:]))

    def __str__(self) -> str:
        tail = bytes(self.d4)
        return str(uuid.UUID(bytes=self.d1.to_bytes(4, "big") + self.d2.to_bytes(2, "big")
                             + self.d3.to_bytes(2, "big") + tail))


class WindowsControls:
    def _privacy(self, name: str) -> dict:
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"{CONSENT}\{PRIVACY_KEYS[name]}") as key:
                value = winreg.QueryValueEx(key, "Value")[0]
        except FileNotFoundError:
            value = "Allow"  # Windows' default when the owner has never changed it
        return {"available": True, "on": value != "Deny"}

    def _set_privacy(self, name: str, on: bool) -> None:
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"{CONSENT}\{PRIVACY_KEYS[name]}") as key:
            winreg.SetValueEx(key, "Value", 0, winreg.REG_SZ, "Allow" if on else "Deny")

    def _power_mode(self) -> dict:
        guid = _GUID()
        if ctypes.WinDLL("powrprof.dll").PowerGetEffectiveOverlayScheme(ctypes.byref(guid)) != 0:
            return _off("This PC does not expose a power mode.")
        names = {v: k for k, v in POWER_MODES.items()}
        return {"available": True, "mode": names.get(str(guid), "custom")}

    def _cpu_limit(self) -> dict:
        out = _powercfg("/query", "scheme_current", "sub_processor", "PROCTHROTTLEMAX")
        values = re.findall(r"0x([0-9a-fA-F]{8})", out)
        if len(values) < 2:
            return _off("This PC does not expose a processor limit.")
        return {"available": True, "percent": int(values[-2], 16)}  # the plugged-in value

    def state(self) -> dict:
        out: dict = {}
        try:
            ps = json.loads(_ps(STATE_SCRIPT))
        except Exception as e:
            ps = {"radios": {}, "radio_error": str(e), "brightness": None}
        for name, kind in RADIO_KINDS.items():
            if kind in ps["radios"]:
                out[name] = {"available": True, "on": ps["radios"][kind] == "On"}
            else:
                out[name] = _off(ps.get("radio_error") or "This PC has no such radio.")
        for name in PRIVACY_KEYS:
            try:
                out[name] = self._privacy(name)
            except Exception as e:
                out[name] = _off(str(e))
        out["brightness"] = ({"available": True, "percent": ps["brightness"]}
                             if ps.get("brightness") is not None
                             else _off("This screen does not support brightness control."))
        for name, read in (("power_mode", self._power_mode), ("cpu_limit", self._cpu_limit)):
            try:
                out[name] = read()
            except Exception as e:
                out[name] = _off(str(e))
        return out

    def set(self, name: str, value) -> None:
        if name in RADIO_KINDS:
            _ps(SET_RADIO_SCRIPT.replace("%KIND%", RADIO_KINDS[name])
                .replace("%STATE%", "On" if value else "Off"))
        elif name in PRIVACY_KEYS:
            self._set_privacy(name, value)
        elif name == "brightness":
            _ps(SET_BRIGHTNESS_SCRIPT.replace("%VALUE%", str(value)))
        elif name == "power_mode":
            guid = _GUID.parse(POWER_MODES[value])
            if ctypes.WinDLL("powrprof.dll").PowerSetActiveOverlayScheme(ctypes.byref(guid)) != 0:
                raise RuntimeError("Windows refused to change the power mode.")
        elif name == "cpu_limit":
            for flag in ("/setacvalueindex", "/setdcvalueindex"):
                _powercfg(flag, "scheme_current", "sub_processor", "PROCTHROTTLEMAX", str(value))
            _powercfg("/setactive", "scheme_current")


# --- Other platforms --------------------------------------------------------

class DemoControls:
    """Pretend controls (BAKU_DEMO=1) so the app can be previewed on any machine."""

    def __init__(self):
        self.values = {"wifi": True, "bluetooth": False, "camera": True, "microphone": True,
                       "brightness": 70, "power_mode": "balanced", "cpu_limit": 100}

    def state(self) -> dict:
        v = self.values
        out = {name: {"available": True, "on": v[name]} for name in SWITCHES}
        out["brightness"] = {"available": True, "percent": v["brightness"]}
        out["power_mode"] = {"available": True, "mode": v["power_mode"]}
        out["cpu_limit"] = {"available": True, "percent": v["cpu_limit"]}
        return out

    def set(self, name: str, value) -> None:
        self.values[name] = value


class NoControls:
    def state(self) -> dict:
        names = (*SWITCHES, "brightness", "power_mode", "cpu_limit")
        return {name: _off("Only available on Windows.") for name in names}

    def set(self, name: str, value) -> None:
        raise RuntimeError("Only available on Windows.")


_backend = None


def backend():
    global _backend
    if _backend is None:
        if os.environ.get("BAKU_DEMO"):
            _backend = DemoControls()
        else:
            _backend = WindowsControls() if sys.platform == "win32" else NoControls()
    return _backend


def get_state() -> dict:
    return backend().state()


def _as_bool(value) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in ("true", "on", "yes", "1")
    return bool(value)


def apply(name: str, value) -> dict:
    """Validate and apply one change, then return the fresh state."""
    if name in SWITCHES:
        value = _as_bool(value)
    elif name == "brightness":
        value = min(max(int(float(value)), 5), 100)  # never fully black
    elif name == "cpu_limit":
        value = min(max(int(float(value)), 30), 100)  # below 30% the PC becomes unusable
    elif name == "power_mode":
        if value not in POWER_MODES:
            raise ValueError(f"power mode must be one of {', '.join(POWER_MODES)}")
    else:
        raise ValueError(f"Unknown control: {name}")
    backend().set(name, value)
    return get_state()


# --- Tools for Baku ---------------------------------------------------------

@tool("Current state of this PC's switches and power settings: Wi-Fi, Bluetooth, camera and "
      "microphone access, screen brightness, power mode and processor power limit. Read-only.")
def device_controls() -> dict:
    return get_state()


@tool(
    "Turn Wi-Fi, Bluetooth, camera access or microphone access on or off.",
    {"name": {"type": "string", "enum": list(SWITCHES)}, "on": {"type": "boolean"}},
    ["name", "on"],
    confirm=True,
)
def set_switch(name: str, on: bool) -> dict:
    if name not in SWITCHES:
        raise ValueError(f"name must be one of {', '.join(SWITCHES)}")
    return apply(name, on)[name]


@tool("Set the laptop screen brightness.",
      {"percent": {"type": "integer", "description": "5 to 100"}}, ["percent"], confirm=True)
def set_brightness(percent: int) -> dict:
    return apply("brightness", percent)["brightness"]


@tool(
    "Set the Windows power mode. 'efficiency' runs cooler and quieter and saves battery; "
    "'performance' is fastest but hotter and louder.",
    {"mode": {"type": "string", "enum": list(POWER_MODES)}}, ["mode"], confirm=True,
)
def set_power_mode(mode: str) -> dict:
    return apply("power_mode", mode)["power_mode"]


@tool(
    "Cap how hard the processor may run. Lower means less heat, fan noise and power use, "
    "but a slower PC. 100 removes the cap.",
    {"percent": {"type": "integer", "description": "30 to 100"}}, ["percent"], confirm=True,
)
def set_cpu_power_limit(percent: int) -> dict:
    return apply("cpu_limit", percent)["cpu_limit"]
