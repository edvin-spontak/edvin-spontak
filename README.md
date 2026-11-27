# Edvin Spontak

**Cleanroom & GMP qualification × AI agents.** I qualify cleanrooms and operating-theatre ventilation for a living (ISO 14644, GMP), and I build software with AI coding agents.

Zurich area, Switzerland · [LinkedIn](https://www.linkedin.com/in/edvin-spontak-658396342/) · edwin.spontak@gmail.com

## How I build

I specify, review and verify; the agents (mainly Claude Code) write the code. What I bring is the field knowledge, the architecture decisions and the discipline around them: tests, architecture decision records, adversarial reviews by parallel agents, and hard safety rules before anything touches a real device. More in [How I work with AI agents](case-studies/how-i-work-with-agents.md).

## Projects

| Project | What it is | Evidence |
| --- | --- | --- |
| [Cleanroom qualification app](case-studies/cleanroom-qualification-app.md) | Field software for GMP cleanroom and OR qualification: drives TSI AeroTrak+ particle counters over Modbus TCP, evaluates to ISO 14644-1, writes formal test reports | 4,196 device records exported error-free, 612 automated tests |
| [Jarvis](case-studies/jarvis.md) | Voice assistant on a Raspberry Pi 5: wake word, several rooms, alarms, mail sorting, own web app | About 20 ADRs, acceptance suite of 106 language-understanding cases, public build log |
| [Ken](case-studies/ken-agent.md) | Autonomous agent with about 47 tools that drives a real Chrome browser, on a self-hosted open-weight model | GPU cold start cut from about 20 to 2.7 minutes, cost per step measured |
| [OneTap](case-studies/onetap.md) | Competitive Counter-Strike 2 platform: .NET 8, PostgreSQL, Redis, Glicko-2, Next.js | Ran in production on its own domain, then paused to cut cost |
| [AeroTrak Modbus reader](code/aerotrak-modbus-reader/) | Read-only proof of concept that talks to a particle counter without the vendor software | Code you can read |

## Background

- Measurement technician, cleanroom and OR qualification, Switzerland (since 2024) and Germany (2021–2024)
- Languages: Ukrainian (native), German, English, Russian, Slovak
- Building with AI agents since June 2026; documenting it in a public [LinkedIn build log](https://www.linkedin.com/in/edvin-spontak-658396342/)
