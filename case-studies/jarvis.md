# Jarvis: a voice assistant on a Raspberry Pi 5

A personal assistant I talk to at home, built with Claude Code since September 2026 and documented in a public [LinkedIn build log](https://www.linkedin.com/in/edvin-spontak-658396342/).

## What it does

- Wake word, several rooms, alarms and reminders, a mail sorter, a calendar, weather and travel questions.
- Its own web app for the phone, reachable from outside through a Cloudflare tunnel.
- Runs 24/7 on a Raspberry Pi 5 as user-level systemd services; the PC is only the workbench.

## Architecture in one paragraph

A central orchestrator routes each request to specialist agents instead of one agent with everything in its prompt. Long-term memory is its own store with namespaces and provenance, so the language model can be swapped without the assistant losing its identity. Only one module may import a model provider; everything else talks to an abstraction. A deterministic offline provider lets the whole system run and be tested without an API key.

## Decisions, written down

About 20 architecture decision records, for example:

- Cloud-first core with a local gateway only for the home network.
- Provider abstraction from day one.
- Room satellites: wake word and audio in the room, thinking on the main machine over WebSocket.
- "The Pi is the machine": never two machines running the assistant at the same time, because two alarm clocks and two mail sorters are the one way to do real damage.
- Small safety rules inside the ADRs, such as "a false wake word in the living room must not stop the morning alarm".

## Testing

- An acceptance suite of 106 language-understanding cases.
- A cost ledger for every model call, so I know what a day of use costs.
- Tests run without an API key and cost nothing.

## A lesson worth sharing

An agent once made "stop" work across all rooms. An ADR written the day before had excluded exactly that. Since then the agent searches the ADRs before it changes behaviour. More stories like this in [How I work with AI agents](how-i-work-with-agents.md).

## Stack

Python 3.12, FastAPI, uv, pytest, ruff, WebSocket satellites, Raspberry Pi 5, systemd, Cloudflare tunnel, Claude API behind a provider abstraction.

*The source is private because its test data contains real conversations and mail. Happy to walk through it in a call.*
