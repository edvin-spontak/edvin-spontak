# Ken: an autonomous agent on its own GPU infrastructure

A headless agent with a web UI that works through tasks on its own, built with Claude Code in October and November 2026.

## What it does

- About 47 tools, including a real Chrome browser driven through my own extension and the Chrome DevTools Protocol, because the Playwright browser kept getting blocked as a bot.
- Scheduled autonomous rounds every 20–40 minutes when I am away, with a hard time limit per round.
- Automatic context compaction: the full history stays on disk, the model sees a running summary plus the latest messages, and the UI shows what really goes to the model.

## Running the model myself

- An open-weight model (llama.cpp, 131k context) on rented RunPod GPUs.
- Model and server binaries live on a global volume; a fresh start went from about 20 minutes to 2.7 minutes.
- When GPUs are sold out, start-up keeps trying a priority list of GPU types instead of failing.
- The pod is deleted after 5 idle minutes, and a kill switch stops everything.

## Measuring cost instead of guessing

The model backend is switchable between the self-hosted model and an OpenAI-compatible API. I measured both: about 0.7 US cents per cached agent step on the API, and what a full day of autonomous use would cost on each.

## What went wrong and how it was fixed

- The model ran at a temperature without top-p/top-k settings and fell into repetition loops; sampling now follows the model vendor's recommendation per thinking level.
- Compaction kicked in just under the limit, so almost every message triggered a new summary; it now compacts once to half the budget.
- Reading the model from the global volume failed randomly under parallel load; downloads now go in 256 MB chunks with retries and can resume.

## Stack

Python (standard library + Playwright fallback), a custom Chrome extension (Manifest V3, CDP), llama.cpp, RunPod API, PowerShell start scripts.

*The source is private because it contains account access and personal integrations. Happy to walk through it in a call.*
