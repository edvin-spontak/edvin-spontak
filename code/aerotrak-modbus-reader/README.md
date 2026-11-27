# AeroTrak Modbus reader (read-only)

The first step of my cleanroom qualification app: a safe proof of concept that reads a TSI AeroTrak+ particle counter (model A100-31) over Modbus TCP, without the vendor software.

## Why read-only

The counter is an expensive lab instrument in use, holding up to 250,000 stored records. An uncontrolled write (clear data, reboot) could destroy them. So this script uses only Modbus function code 0x03 (read holding registers) and never writes.

## What it reads

Device identity (model, serial, firmware), status, flow rate, channel sizes and the record buffer, decoded per the TSI Modbus 2.x register map. It handles 32-bit values split over two registers and the device's ASCII byte order, and can save the result as JSON.

## Run

```
pip install -r requirements.txt
python aerotrak_read_test.py --ip <device-ip> --port 502 --unit-id 1 --json out.json
```

## What came next

A history reader that exports every stored record, then a guarded write path (allow-list, dry run, explicit arm, restore in `finally`), then the full [cleanroom qualification app](../../case-studies/cleanroom-qualification-app.md).

Built with Claude Code. pymodbus is pinned to 3.9.2 on purpose: 3.10 renamed a keyword argument.
