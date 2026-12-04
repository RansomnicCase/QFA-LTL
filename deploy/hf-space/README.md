---
title: TempoQ
emoji: ⏱️
colorFrom: indigo
colorTo: yellow
sdk: docker
app_port: 8001
pinned: true
short_description: Noise-adaptive pass/fail checks for quantum circuits
---

# TempoQ Verification Console

TempoQ checks a quantum circuit against a simple temporal rule (QFA-LTL) and
gives a pass/fail verdict that adapts to hardware noise.

This public demo runs **only on the Aer simulator** with IBM fake-backend noise
models. Real IBM hardware is not available here and no credentials are stored.
Run history is shared by everyone using the demo and resets when the Space restarts.

Source code: https://github.com/RansomnicCase/QFA-LTL
