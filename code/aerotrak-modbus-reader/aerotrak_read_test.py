#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
aerotrak_read_test.py
=====================================================================
SAFE, READ-ONLY proof-of-concept for TSI AeroTrak+ / AeroTrak
airborne particle counters (target model: A100-31) via Modbus TCP.

WHAT THIS SCRIPT DOES
    - Connects to a particle counter over the network (Modbus TCP).
    - Reads a small set of READ-ONLY holding registers.
    - Prints device identity, status, and buffer counters.
    - Optionally writes the collected data to a local JSON file.

WHAT THIS SCRIPT DELIBERATELY DOES *NOT* DO
    - It sends NO write commands (Modbus function code 0x06 is never used).
    - It does NOT start/stop sampling, clear data, change config,
      set the clock, reboot, lock the UI, or change passwords.
    - The only Modbus function code used is 0x03 (Read Holding Registers).

The goal of this first step is only to PROVE that communication with the
A100-31 works and that we can read meaningful data. Sampling control comes
later, in a separate, clearly-scoped script.

Reference: TSI Modbus 2.X Register Map V2.11, P/N 6004533 Rev. H.
=====================================================================
"""

from __future__ import annotations

import argparse
import inspect
import json
import sys
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

# --- pymodbus (pinned to 3.9.2; see requirements.txt) ---------------------
try:
    from pymodbus.client import ModbusTcpClient
    from pymodbus.exceptions import (
        ConnectionException,
        ModbusException,
        ModbusIOException,
    )
except ImportError:
    sys.stderr.write(
        "\nERROR: pymodbus is not installed.\n"
        "Install it with:\n"
        "    pip install -r requirements.txt\n"
        "or:\n"
        '    pip install "pymodbus==3.9.2"\n\n'
    )
    sys.exit(2)


# =====================================================================
# Register addressing helper
# =====================================================================
#
# The TSI manual uses 5-digit "4xxxx" holding-register addresses (40001,
# 41002, 42001, ...). Modbus on the wire (the PDU) is ZERO-BASED, and the
# leading "4" is only a convention tag meaning "holding register".
#
# Standard convention:   PDU address = documented_address - 40001
#   40001 -> 0     41002 -> 1001     42001 -> 2000     44004 -> 4003
# All of these live in ONE contiguous holding-register space.
#
# RISK / off-by-one: a few devices bake in an extra +1 (40001 -> PDU 1).
# The manual alone cannot tell us which; only the live device can. We keep
# the base CONFIGURABLE so a detected off-by-one is fixed in ONE place
# (--address-base) without touching any call site. See README for how to
# detect it. Default 40001 is the correct Modbus/Modicon convention.
class RegisterMap:
    def __init__(self, base: int = 40001) -> None:
        self.base = base

    def doc_to_pdu(self, doc_address: int) -> int:
        pdu = doc_address - self.base
        if pdu < 0:
            raise ValueError(
                f"Documented address {doc_address} is below base {self.base}"
            )
        return pdu


class ModbusReadError(Exception):
    """Raised when a read returns a Modbus error or an invalid/short frame."""


# =====================================================================
# Low-level read wrapper (read-only, function code 0x03)
# =====================================================================
def read_holding(
    client: "ModbusTcpClient",
    regmap: RegisterMap,
    doc_address: int,
    count: int,
    unit_id: int,
    slave_kw: str,
) -> List[int]:
    """
    Read `count` holding registers starting at the documented 4xxxx address.
    Returns a list of raw 16-bit unsigned integers (pymodbus already decodes
    the big-endian wire bytes into correct host integers -- see notes below).

    Raises ModbusReadError on a Modbus exception response or a short frame.
    Lets ConnectionException / ModbusIOException / ModbusException propagate
    (they indicate transport-level problems, handled by the caller).
    """
    pdu = regmap.doc_to_pdu(doc_address)
    # count and slave passed as KEYWORDS -> works across pymodbus 3.6..3.9.
    # slave_kw is "slave" for 3.6-3.9 and "device_id" for 3.10+ (auto-detected).
    kwargs = {"address": pdu, "count": count, slave_kw: unit_id}
    rr = client.read_holding_registers(**kwargs)

    # A bad address / illegal function comes back as a NORMAL return object
    # with isError() == True -- it is NOT raised as an exception.
    if rr.isError():
        raise ModbusReadError(
            f"Modbus error response for doc {doc_address} "
            f"(PDU {pdu}, count {count}): {rr}"
        )
    regs = getattr(rr, "registers", None)
    if regs is None or len(regs) < count:
        raise ModbusReadError(
            f"Short/invalid response for doc {doc_address} "
            f"(PDU {pdu}, expected {count}, got {regs})"
        )
    return list(regs)


# =====================================================================
# Data-type decoders
# =====================================================================
#
# BYTE ORDER: Modbus is big-endian on the wire. pymodbus already converts
# each 16-bit register into a correct host integer, so we must NOT swap bytes
# again for numeric UINT16/UINT32 values. (The manual's "swap the bytes" note
# is aimed at implementers reading raw bytes; a compliant library does it.)
#
# WORD ORDER for 32-bit values: the manual stores the HIGH word at the LOWER
# register address (e.g. 42001 = CountHigh, 42002 = CountLow). So the 32-bit
# value = (high << 16) | low.


def u16(value: int) -> int:
    """A single 16-bit unsigned register value (already decoded)."""
    return value & 0xFFFF


def u32_high_low(high: int, low: int) -> int:
    """Combine High (lower address) + Low (higher address) into UINT32."""
    return ((high & 0xFFFF) << 16) | (low & 0xFFFF)


def _ascii_with_order(regs: List[int], swap: bool) -> str:
    """Turn registers into a string, 2 chars per register."""
    raw = bytearray()
    for r in regs:
        hi = (r >> 8) & 0xFF
        lo = r & 0xFF
        if swap:
            raw.append(lo)
            raw.append(hi)
        else:
            raw.append(hi)
            raw.append(lo)
    # A NULL (0) marks end-of-string (not guaranteed present -- manual says
    # strings may fill all bytes without a terminator).
    if 0 in raw:
        raw = raw[: raw.index(0)]
    return raw.decode("ascii", errors="replace").rstrip()


def _printable_score(s: str) -> int:
    return sum(1 for c in s if 32 <= ord(c) < 127)


def decode_ascii(regs: List[int], swap_mode: str = "auto") -> Tuple[str, str]:
    """
    Decode an ASCII register block (ModelNumber, SerialNumber).

    The manual says characters are "byte-swapped", but the exact on-wire order
    can only be confirmed on the real device. So we support three modes and,
    in "auto", pick whichever order yields more printable ASCII.

    Returns (decoded_string, order_used).
    """
    high_first = _ascii_with_order(regs, swap=False)
    low_first = _ascii_with_order(regs, swap=True)

    if swap_mode == "high-first":
        return high_first, "high-first"
    if swap_mode == "low-first":
        return low_first, "low-first"

    # auto: prefer the order with more printable characters; tie -> high-first.
    if _printable_score(low_first) > _printable_score(high_first):
        return low_first, "low-first (auto)"
    return high_first, "high-first (auto)"


def decode_flow_x100(raw: int) -> Tuple[float, str]:
    """
    NominalFlowRateX100 / FlowRateX100: value is (flow * 100).
    Bit 15 set  -> unit is L/min (mask bit 15 out).
    Bit 15 clear-> unit is CFM.
    """
    is_lpm = bool(raw & 0x8000)
    value = (raw & 0x7FFF) / 100.0
    return value, ("L/min" if is_lpm else "CFM")


# StatusRegister (41002) running-state codes.
STATUS_CODES = {
    0: "Stopped (pump off, not sampling)",
    1: "Start Delay (started, not yet sampling)",
    2: "Holding (hold time between samples)",
    3: "Sampling (currently sampling)",
}


def decode_status(raw: int) -> str:
    """Human-readable device running state from StatusRegister (41002)."""
    not_ready = bool(raw & 0x8000)  # 0x8000 (32768) = device not ready
    running = STATUS_CODES.get(raw & 0x7FFF, f"Unknown code {raw & 0x7FFF}")
    if not_ready:
        return f"{running} + DEVICE NOT READY to send valid data (0x8000)"
    return running


def decode_map_or_fw_version(raw: int) -> str:
    """
    MapRev / FirmwareVersion: manual says "Major in 100ths, minor in tens".
    Best-effort decode as major.minor = (raw // 100).(raw % 100).
    Raw value is always shown too, since this formatting is unconfirmed.
    """
    return f"{raw // 100}.{raw % 100:02d}"


# =====================================================================
# Result container
# =====================================================================
@dataclass
class ReadResults:
    connection: Dict[str, Any] = field(default_factory=dict)
    device_info: Dict[str, Any] = field(default_factory=dict)
    status: Dict[str, Any] = field(default_factory=dict)
    buffer: Dict[str, Any] = field(default_factory=dict)
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "connection": self.connection,
            "device_info": self.device_info,
            "status": self.status,
            "buffer": self.buffer,
            "errors": self.errors,
        }


# =====================================================================
# The actual read routine (each group isolated: one failure != total failure)
# =====================================================================
def run_read_test(
    client: "ModbusTcpClient",
    regmap: RegisterMap,
    unit_id: int,
    slave_kw: str,
    ascii_mode: str,
    results: ReadResults,
) -> None:

    def rd(doc_address: int, count: int) -> List[int]:
        return read_holding(client, regmap, doc_address, count, unit_id, slave_kw)

    # ---- Group 1: identity block 40001..40018 (18 registers) -------------
    # 40001 MapRev | 40002 Firmware | 40003-40010 Model(8) | 40011-40018 Serial(8)
    try:
        regs = rd(40001, 18)
        map_raw = u16(regs[0])
        fw_raw = u16(regs[1])
        model, model_order = decode_ascii(regs[2:10], ascii_mode)
        serial, serial_order = decode_ascii(regs[10:18], ascii_mode)

        results.device_info.update(
            {
                "map_revision_raw": map_raw,
                "map_revision": decode_map_or_fw_version(map_raw),
                "firmware_version_raw": fw_raw,
                "firmware_version": decode_map_or_fw_version(fw_raw),
                "model_number": model,
                "model_number_byte_order": model_order,
                "serial_number": serial,
                "serial_number_byte_order": serial_order,
            }
        )

        # Sanity heuristic: if the model number isn't printable, addressing or
        # byte order is probably wrong -- warn but keep going.
        if _printable_score(model) < max(1, len(model) // 2):
            results.errors.append(
                "WARNING: ModelNumber does not look like printable ASCII. "
                "Addressing base (--address-base) or ASCII order (--ascii-order) "
                "may need adjustment for this device."
            )
    except (ModbusReadError, ModbusIOException, IndexError) as exc:
        results.errors.append(f"Identity block (40001-40018) failed: {exc}")

    # ---- Group 2: last calibration date 40027..40029 (3 registers) -------
    try:
        regs = rd(40027, 3)
        y, m, d = u16(regs[0]), u16(regs[1]), u16(regs[2])
        results.device_info["last_calibration_date"] = f"{y:04d}-{m:02d}-{d:02d}"
        results.device_info["last_calibration_raw"] = {"year": y, "month": m, "day": d}
    except (ModbusReadError, ModbusIOException, IndexError) as exc:
        results.errors.append(f"Calibration date (40027-40029) failed: {exc}")

    # ---- Group 3: nominal flow + channel count 40033..40034 (2 regs) -----
    channel_count = 0
    try:
        regs = rd(40033, 2)
        flow_val, flow_unit = decode_flow_x100(u16(regs[0]))
        channel_count = u16(regs[1])
        results.device_info["nominal_flow_rate"] = round(flow_val, 2)
        results.device_info["nominal_flow_unit"] = flow_unit
        results.device_info["nominal_flow_raw"] = u16(regs[0])
        results.device_info["counter_channels"] = channel_count
    except (ModbusReadError, ModbusIOException, IndexError) as exc:
        results.errors.append(f"Flow/channels (40033-40034) failed: {exc}")

    # ---- Group 4: channel cut points 40036..40041 (up to 6 registers) ----
    # Read only as many channels as the device reports (max 6 here; ch 7/8 are
    # 9110/7110 only and not present on the A100-31).
    if channel_count > 0:
        n = min(channel_count, 6)
        try:
            regs = rd(40036, n)
            sizes_nm = [u16(r) for r in regs[:n]]
            results.device_info["channel_sizes_nm"] = sizes_nm
            results.device_info["channel_sizes_um"] = [
                round(s / 1000.0, 3) for s in sizes_nm
            ]
        except (ModbusReadError, ModbusIOException, IndexError) as exc:
            results.errors.append(f"Channel sizes (40036-40041) failed: {exc}")

    # ---- Group 5: max records + laser-on time 40057..40060 (4 regs) ------
    try:
        regs = rd(40057, 4)
        max_records = u32_high_low(regs[0], regs[1])
        laser_on = u32_high_low(regs[2], regs[3])
        results.device_info["max_records"] = max_records
        results.device_info["laser_on_time_raw"] = laser_on  # units unconfirmed
    except (ModbusReadError, ModbusIOException, IndexError) as exc:
        results.errors.append(f"Max records / laser time (40057-40060) failed: {exc}")

    # ---- Group 6: status register 41002 (1 register) ---------------------
    try:
        regs = rd(41002, 1)
        raw = u16(regs[0])
        results.status["status_raw"] = raw
        results.status["status_text"] = decode_status(raw)
    except (ModbusReadError, ModbusIOException, IndexError) as exc:
        results.errors.append(f"Status register (41002) failed: {exc}")

    # ---- Group 7: battery charge 41004 (1 register) ----------------------
    # A+100 Series (incl. A100-31) supports this; still handled gracefully.
    try:
        regs = rd(41004, 1)
        results.status["battery_charge_percent"] = u16(regs[0])
    except (ModbusReadError, ModbusIOException, IndexError) as exc:
        results.errors.append(f"Battery charge (41004) failed (may be unsupported): {exc}")

    # ---- Group 8: sample record count + index 42001..42004 (4 regs) ------
    try:
        regs = rd(42001, 4)
        count = u32_high_low(regs[0], regs[1])
        index = u32_high_low(regs[2], regs[3])
        results.buffer["sample_record_count"] = count
        results.buffer["sample_record_index"] = index
        results.buffer["records_available"] = count > 0
    except (ModbusReadError, ModbusIOException, IndexError) as exc:
        results.errors.append(f"Sample counters (42001-42004) failed: {exc}")


# =====================================================================
# Pretty console output
# =====================================================================
def print_results(results: ReadResults) -> None:
    di = results.device_info
    st = results.status
    bf = results.buffer

    print("\n" + "=" * 62)
    print(" TSI AeroTrak+ A100-31 - READ-ONLY test result")
    print("=" * 62)

    print("\n[ Connection ]")
    for k, v in results.connection.items():
        print(f"  {k:24s}: {v}")

    print("\n[ Device information ]")
    print(f"  {'Map revision':24s}: {di.get('map_revision', '-')}  "
          f"(raw {di.get('map_revision_raw', '-')})")
    print(f"  {'Firmware version':24s}: {di.get('firmware_version', '-')}  "
          f"(raw {di.get('firmware_version_raw', '-')})")
    print(f"  {'Model number':24s}: {di.get('model_number', '-')!r}  "
          f"[{di.get('model_number_byte_order', '-')}]")
    print(f"  {'Serial number':24s}: {di.get('serial_number', '-')!r}  "
          f"[{di.get('serial_number_byte_order', '-')}]")
    print(f"  {'Last calibration':24s}: {di.get('last_calibration_date', '-')}")
    if "nominal_flow_rate" in di:
        print(f"  {'Nominal flow rate':24s}: "
              f"{di['nominal_flow_rate']} {di.get('nominal_flow_unit', '')}")
    print(f"  {'Counter channels':24s}: {di.get('counter_channels', '-')}")
    if "channel_sizes_um" in di:
        pairs = ", ".join(
            f"{um} um" for um in di["channel_sizes_um"]
        )
        print(f"  {'Channel cut points':24s}: {pairs}")
    if "max_records" in di:
        print(f"  {'Max records (buffer)':24s}: {di['max_records']}")
    if "laser_on_time_raw" in di:
        print(f"  {'Laser-on time (raw)':24s}: {di['laser_on_time_raw']}")

    print("\n[ Device status ]")
    print(f"  {'Status':24s}: {st.get('status_text', '-')}  "
          f"(raw {st.get('status_raw', '-')})")
    if "battery_charge_percent" in st:
        print(f"  {'Battery charge':24s}: {st['battery_charge_percent']} %")

    print("\n[ Data buffer ]")
    print(f"  {'Records stored (count)':24s}: {bf.get('sample_record_count', '-')}")
    print(f"  {'Last record index':24s}: {bf.get('sample_record_index', '-')}")
    print(f"  {'Records available':24s}: {bf.get('records_available', '-')}")

    if results.errors:
        print("\n[ Warnings / partial failures ]")
        for e in results.errors:
            print(f"  - {e}")

    print("\n" + "=" * 62 + "\n")


# =====================================================================
# pymodbus version compatibility: pick "slave" (3.6-3.9) or "device_id" (3.10+)
# =====================================================================
def detect_slave_kwarg(client: "ModbusTcpClient") -> str:
    try:
        params = inspect.signature(client.read_holding_registers).parameters
        if "slave" in params:
            return "slave"
        if "device_id" in params:
            return "device_id"
    except (TypeError, ValueError):
        pass
    return "slave"  # sensible default for the pinned 3.9.2


# =====================================================================
# CLI
# =====================================================================
def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Safe READ-ONLY Modbus TCP test for TSI AeroTrak+ A100-31.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("--ip", required=True, help="Device IP address, e.g. 192.168.1.50")
    p.add_argument("--port", type=int, default=502, help="Modbus TCP port")
    p.add_argument("--unit-id", type=int, default=1, help="Modbus unit/slave id")
    p.add_argument("--timeout", type=float, default=3.0, help="Socket timeout (s)")
    p.add_argument(
        "--address-base",
        type=int,
        default=40001,
        help="Documented->PDU base. 40001 = standard. Use 40000 if the device "
        "is off-by-one (see README).",
    )
    p.add_argument(
        "--ascii-order",
        choices=["auto", "high-first", "low-first"],
        default="auto",
        help="Byte order for ASCII strings (model/serial). 'auto' picks the "
        "more printable one.",
    )
    p.add_argument(
        "--json",
        metavar="PATH",
        default=None,
        help="Optional path to write the collected data as JSON.",
    )
    return p.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    regmap = RegisterMap(base=args.address_base)
    results = ReadResults()

    started = datetime.now()
    results.connection = {
        "ip": args.ip,
        "port": args.port,
        "unit_id": args.unit_id,
        "timestamp": started.isoformat(timespec="seconds"),
        "address_base": args.address_base,
        "pymodbus_slave_kwarg": None,  # filled after client is created
        "connected": False,
    }

    print(f"Connecting to {args.ip}:{args.port} (unit id {args.unit_id}, "
          f"timeout {args.timeout}s) ...")

    client = ModbusTcpClient(host=args.ip, port=args.port, timeout=args.timeout)
    slave_kw = detect_slave_kwarg(client)
    results.connection["pymodbus_slave_kwarg"] = slave_kw

    exit_code = 0
    try:
        if not client.connect():
            print(f"ERROR: could not open TCP connection to {args.ip}:{args.port}.")
            print("  - Check the IP address and that the device is powered on.")
            print("  - Check the device is on the same network / reachable (ping).")
            print("  - Check the Modbus TCP port (default 502) and any firewall.")
            results.errors.append("TCP connection failed.")
            exit_code = 1
        else:
            results.connection["connected"] = True
            print("TCP connection established. Reading registers (read-only) ...")
            run_read_test(client, regmap, args.unit_id, slave_kw,
                          args.ascii_order, results)
    except ConnectionException as exc:
        print(f"ERROR: connection problem: {exc}")
        results.errors.append(f"ConnectionException: {exc}")
        exit_code = 1
    except ModbusIOException as exc:
        print(f"ERROR: Modbus I/O / timeout: {exc}")
        results.errors.append(f"ModbusIOException: {exc}")
        exit_code = 1
    except ModbusException as exc:
        print(f"ERROR: Modbus protocol error: {exc}")
        results.errors.append(f"ModbusException: {exc}")
        exit_code = 1
    except Exception as exc:  # last-resort guard so we always close the socket
        print(f"ERROR: unexpected failure: {exc!r}")
        results.errors.append(f"Unexpected: {exc!r}")
        exit_code = 1
    finally:
        client.close()  # returns None; always safe

    # Show whatever we managed to read, even on partial failure.
    print_results(results)

    if args.json:
        try:
            with open(args.json, "w", encoding="utf-8") as fh:
                json.dump(results.to_dict(), fh, indent=2, ensure_ascii=False)
            print(f"Saved JSON to: {args.json}")
        except OSError as exc:
            print(f"WARNING: could not write JSON to {args.json}: {exc}")

    # Non-zero exit if we could not even connect; partial reads still exit 0.
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
