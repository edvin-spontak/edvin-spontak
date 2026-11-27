# Cleanroom qualification app

Field software for qualifying cleanrooms and operating-theatre ventilation in GMP and hospital settings. Personal project, built with Claude Code since July 2026. Shown here without employer or customer data.

## The problem

Cleanroom qualification still runs through vendor tools, spreadsheet templates and numbers typed by hand from one place into another. Every retyped number is a data-integrity risk (ALCOA+), and every report takes hours to assemble.

## What the app does

- **Talks to the instrument directly.** Reads and controls TSI AeroTrak+ A100-31 particle counters over Modbus TCP, without the vendor software. The first full export pulled 4,196 records, complete and error-free.
- **Reads the customer's requirements.** Requirement spreadsheets are mapped into a data model through YAML templates; the right template is detected automatically. A new customer format is a new file, not a code change.
- **Evaluates to ISO 14644-1** and produces a formal GMP test report: cover sheet with a four-role approval matrix, measurement plan, results per room and test, list of test equipment.
- **Knows its instruments.** Equipment and calibration management for about 165 instruments (imported from screenshots with an AI-assisted OCR workflow). A measurement cannot start if an instrument is not validly calibrated.

## Safety and traceability

- Reading is free; writing to the device is allowed only through an allow-list, with dry-run as the default and an explicit arm step. An emergency stop runs in a `finally` block.
- The device password lives only in an environment variable. A review found one path where a failed write echoed password bytes into an error message; it was fixed with a regression test.
- Role-based access on every endpoint, HttpOnly cookie sessions, CSRF protection, an audit hash chain, frozen snapshots of the instruments used for each measurement.
- Known gap, documented on purpose: the audit chain is not yet keyed, so truncating the newest events would not be detected. HMAC and an external anchor are planned for the 21 CFR Part 11 phase.

## How it was built

- The proven proof-of-concept scripts were frozen and ported behaviour-identical into the app; the port map is part of the docs.
- A multi-agent adversarial review (architecture, backend, industrial automation, QA, security, GMP) found 15 real issues; 14 were fixed with regression tests, one was deferred with a reason.
- 612 automated tests; tests never touch the real device (a fake transport stands in).

## Stack

Python, FastAPI, SQLAlchemy 2, Pydantic v2, Alembic, SQLite → PostgreSQL, pymodbus, openpyxl, React front end, pytest.

## See also

The [read-only Modbus reader](../code/aerotrak-modbus-reader/) where it all started.
