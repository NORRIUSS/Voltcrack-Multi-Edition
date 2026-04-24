
<div align="center">

```
⚡ Voltcrack Multi Edition
```

**A web UI for hashcat and John the Ripper that doesn't make you want to cry**

[![Status](https://img.shields.io/badge/status-testing%20phase-orange?style=flat-square)](https://github.com/NORRIUSS/Voltcrack)
[![Built with](https://img.shields.io/badge/built%20with-FastAPI%20%2B%20Vanilla%20JS-blue?style=flat-square)](https://github.com/NORRIUSS/Voltcrack)
[![Platform](https://img.shields.io/badge/platform-Windows%20only-lightgrey?style=flat-square&logo=windows)](https://github.com/NORRIUSS/Voltcrack)
[![Vibes](https://img.shields.io/badge/vibes-immaculate-purple?style=flat-square)](https://github.com/NORRIUSS/Voltcrack)

</div>

---

Look, running hashcat from the terminal is fine. Totally fine. Nobody said anything about it not being fine. But what if — hear me out — what if you could do it from a dark-mode web UI with live progress bars, GPU temperature readout, and support for **both hashcat and John the Ripper** in the same queue? Yeah. That's what we're doing here.

Voltcrack Multi Edition wraps hashcat and John the Ripper in a slick browser interface so you can queue jobs, monitor them in real time, and not have to remember a single flag ever again.

> ⚠️ **heads up** — this project is still in the **testing phase**. things work, but things also occasionally explode. you've been warned. use it, break it, tell me what broke.

---

## what it does

```
📋  job queue        →  create, queue, pause, resume, cancel jobs
⚡  dual cracker     →  choose between hashcat or John the Ripper per job
🔍  hash detection   →  auto-identifies hash types (+ hashes.com cross-check)
📡  live monitoring  →  real-time speed, progress, GPU temp via WebSocket
🖥️  device selector  →  pick which GPU/CPU devices hashcat should use
📁  file manager     →  upload wordlists and hash files through the browser
📜  history          →  full job history, clone to re-run with different settings
💾  log persistence  →  every job's output saved to disk, readable anytime
⚡  benchmark        →  live streaming benchmark across common hash modes
🔁  clone jobs       →  re-run any historical job with tweaked settings
```

---

## getting started

> 🪟 **Windows only.** the bundled hashcat binary is `hashcat.exe` and the whole thing is built and tested on Windows. linux/mac support is not planned right now.

clone it, run it, that's literally it:

```bash
git clone https://github.com/NORRIUSS/Voltcrack
cd Voltcrack
python start.py
```

then open **http://localhost:8000** in your browser.

`start.py` handles dependency installation on first run. hashcat is bundled — no separate install needed. GPU kernels get compiled automatically on first launch (so the first run takes a moment, don't panic).

**requirements:** Windows 10/11, Python 3.10+, a GPU or CPU that hashcat supports.

---

## John the Ripper support

Voltcrack Multi Edition ships with optional John the Ripper integration. To enable it:

1. Download the **Jumbo Windows build** from [openwall.com/john](https://www.openwall.com/john/)
2. Extract it so the layout is: `john/run/john.exe` inside the project root
3. Restart the server — the cracker toggle will appear automatically in New Job

When John is selected:
- Hash type uses John's own format names (e.g. `Raw-MD5`, `sha256crypt`, `bcrypt`)
- Attack modes: Dictionary (with optional rules) and Brute-Force / mask
- Sessions and restore files are handled the same way as hashcat jobs
- Cracked results are read directly from `john.pot`

If `john/run/john.exe` is not present, the UI shows hashcat only — no config needed.

---

## attack modes

| mode | name | hashcat | john |
|------|------|---------|------|
| 0 | Dictionary | ✅ | ✅ |
| 1 | Combinator | ✅ | — |
| 3 | Brute-Force / Mask | ✅ | ✅ |
| 6 | Hybrid WL+Mask | ✅ | — |
| 7 | Hybrid Mask+WL | ✅ | — |

---

## stack

- **backend** — FastAPI, SQLite (via SQLModel), asyncio subprocess for hashcat + john
- **frontend** — plain HTML/CSS/JS (no framework, no build step, no nonsense)
- **realtime** — WebSocket for live job updates, cracks, and hardware stats
- **benchmark** — Server-Sent Events (SSE) for live streaming benchmark results
- **hash id** — `name-that-hash` locally + optional hashes.com cross-check

---

## current state of affairs

it works! mostly! here's the honest breakdown:

- ✅ job creation, queue, history, results — solid
- ✅ real-time monitoring with per-device GPU stats — works great
- ✅ hash identification — pretty good, occasionally wrong (hash identification is hard, don't @ me)
- ✅ pause/resume — works, may lose a few seconds of progress on pause
- ✅ benchmark page — live streaming, cached between visits
- ✅ clone jobs — re-run any job from history with a different hash type
- ✅ log persistence — full stdout saved per job, viewable in history
- ✅ John the Ripper integration — dictionary and brute-force modes
- 🧪 edge cases — still being discovered daily
- 🧪 multi-GPU setups — works in theory, tested on potato hardware

if something breaks, open an issue. if something works really well, also open an issue (positive feedback is underrated).

---

## disclaimer

this tool is for **authorized testing only** — CTFs, your own systems, or environments you have explicit permission to test. don't be that person.

---

<div align="center">

made with too much coffee and a genuine hatred of terminal scrollback

⚡

</div>
