# OneTap: a competitive platform for Counter-Strike 2

An end-to-end product: matchmaking, ratings, rewards and an admin console, built with Claude Code in June and July 2026.

## What it does

- Steam login, a queue and a matchmaking loop that create matches on real game servers.
- Glicko-2 ratings, leaderboards per mode, player profiles and match history.
- An append-only wallet ledger with idempotent reward credits and payouts that need admin review.
- Player reports, bans that take effect immediately, a maintenance switch for the whole queue.
- Discord integration as a weak trust signal, with role sync through an HMAC-signed bot API.

## Architecture

A .NET 8 modular monolith (matchmaking, matches, rating, game servers, rewards, reports), PostgreSQL with EF Core, Redis for the queue and a deny-list, an outbox for "match ended" events, JWT with real permission claims, HMAC-signed traffic from the game servers. Next.js 15 front end with SignalR for live updates.

## Running it

It ran in production on its own domain behind Caddy with TLS, on Hetzner servers with Cloudflare DNS, with separate staging and production. When it was clear there were no paying users yet, I paused it on purpose: server cost went from about 55 to 1 euro per month, with snapshots kept to resume.

## Stack

C# / .NET 8, ASP.NET Core, EF Core, PostgreSQL, Redis, SignalR, Serilog, Next.js 15, React 19, TypeScript, Tailwind, Docker, Hetzner, Cloudflare, GitHub Actions.
