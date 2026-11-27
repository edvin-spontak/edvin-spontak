# How I work with AI agents

I don't write code by hand. I decide what gets built, how it is structured and when it is done, and I make the agents prove it. These are the rules I work by, each one learned from a real mistake.

## 1. "Done" means a test or the real system says so

An agent reported that the cuts in a video edit were fixed. An automated check still found about 36 cuts in the middle of a sentence. Since then a script checks every cut against the transcript and also measures speech energy in the removed gaps, because the transcript itself can miss words.

## 2. Reviews are adversarial, and done by more than one agent

For substantial changes, parallel agents review from different roles: architecture, security, QA, domain. On my cleanroom app this found 15 real issues, including a password that leaked into error messages when a device write failed. Fixes come with regression tests.

## 3. Safety rules sit in the code, not in the prompt

Anything that can change a real device goes through an allow-list, runs as a dry run by default, needs an explicit arm step and has an emergency stop in a `finally` block. The proven proof-of-concept scripts are frozen; the product is a faithful port, never a rewrite from memory.

## 4. Decisions are written down, and agents read them

Architecture decision records also hold the small safety rules. An agent once broke one of them a day after it was written. Now the agent searches the ADRs before it changes behaviour.

## 5. Watch the plumbing

- A patch written through a shell heredoc silently turned `\b` in a regex into a backspace character. Four checks were dead for two weeks and still passed. Files are now written with the editor tool, and every regex patch is followed by a search for `\x08`.
- `pytest | tail && git commit` committed failing tests, because the pipe swallowed the exit code. Tests now run without a pipe.

## 6. Trust model output only where independent runs agree

A speech-recognition model once "heard" a sentence nobody said, because a word in my prompt had primed it. Corrections are now accepted only where prompt-free runs agree.

## 7. Measure cost and decide on purpose

Every model call is logged with its cost. Idle GPUs shut themselves down. A platform without paying users gets paused instead of running on hope.

## 8. Be honest about results

I backtested trading strategies over 2021–2026 with a success threshold fixed in advance. When the best one missed it (profit factor 1.20 against a required 1.30), I stopped tuning on the same data and moved it to a forward test instead of declaring victory.
