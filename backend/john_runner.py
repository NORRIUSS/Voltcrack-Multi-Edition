import asyncio
import re
from pathlib import Path
from typing import Callable, Dict, List, Optional, Any

ROOT = Path(__file__).parent.parent
JOHN_BIN = ROOT / "john" / "run" / "john.exe"
JOHN_POT = ROOT / "john.pot"
SESSIONS_DIR = ROOT / "sessions"
UPLOADS_HASHES = ROOT / "uploads" / "hashes"
UPLOADS_WORDLISTS = ROOT / "uploads" / "wordlists"

# Progress: "0g 0:00:00:02 0.04% (ETA: 2024-01-01 12:34:56) 0g/s 12345p/s"
_J_PROGRESS_RE = re.compile(r'^(\d+)g\s+0:\S+\s+([\d.]+)%\s+\(ETA:\s+(.+?)\)')
# Speed: capture the candidates/sec figure
_J_SPEED_RE    = re.compile(r'([\d.]+[KMGTkmgt]?)\s*[pP]/s')
# Cracked line printed to stdout in real time: "plaintext   (identifier)"
_J_CRACK_RE    = re.compile(r'^(.+?)\s{2,}\((.+?)\)\s*$')
# Session state lines
_J_SESSION_RE  = re.compile(r'Session\s+(\w+)', re.IGNORECASE)


class JohnRunner:
    def __init__(self):
        self._processes: Dict[int, asyncio.subprocess.Process] = {}

    def build_command(self, job) -> list:
        cmd = [str(JOHN_BIN)]

        if job.john_format:
            cmd.append(f"--format={job.john_format}")

        cmd.append(f"--session={job.session_name}")
        cmd.append(f"--pot={JOHN_POT}")
        cmd.append("--progress-every=2")

        mode = job.attack_mode
        if mode == 0:  # dictionary
            if job.wordlist:
                cmd.append(f"--wordlist={UPLOADS_WORDLISTS / job.wordlist}")
            if job.rules:
                # rules is a single rule section name (e.g. "Wordlist", "NT")
                cmd.append(f"--rules={job.rules.split(',')[0].strip()}")
        elif mode == 3:  # brute force / mask
            if job.mask:
                cmd.append(f"--mask={job.mask}")
            else:
                cmd.append("--incremental")

        if job.extra_args:
            cmd += job.extra_args.split()

        hash_path = UPLOADS_HASHES / job.hash_file
        cmd.append(str(hash_path))
        return cmd

    def is_success(self, returncode: int) -> bool:
        return returncode == 0

    async def run_job(self, job_id: int, on_update: Callable, on_crack: Callable) -> int:
        from .db import engine
        from .models import Job
        from sqlmodel import Session

        with Session(engine) as db:
            job = db.get(Job, job_id)
            if not job:
                return 1

        cmd = self.build_command(job)
        hash_path = UPLOADS_HASHES / job.hash_file

        await on_update({"type": "log", "line": f"[CMD] {' '.join(str(a) for a in cmd)}"})

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                cwd=str(SESSIONS_DIR),
            )
        except Exception as e:
            await on_update({"type": "log", "line": f"[ERROR] Failed to start john: {e}"})
            return 1

        self._processes[job_id] = proc

        try:
            async for raw in proc.stdout:
                line = raw.decode("utf-8", errors="replace").rstrip()
                await on_update({"type": "log", "line": line})
                parsed = self._parse_line(line)
                if parsed:
                    if "crack" in parsed:
                        crack = parsed.pop("crack")
                        if crack.get("hash") != "?":
                            await on_crack(crack)
                    if parsed:
                        await on_update({"type": "status", **parsed})
        except Exception:
            pass

        await proc.wait()
        self._processes.pop(job_id, None)

        cracked = await self._show_cracked(job.john_format, hash_path)
        for h, p in cracked:
            await on_crack({"hash": h, "plaintext": p})

        return proc.returncode if proc.returncode is not None else 0

    async def restore_job(self, job_id: int, on_update: Callable, on_crack: Callable) -> int:
        from .db import engine
        from .models import Job
        from sqlmodel import Session

        with Session(engine) as db:
            job = db.get(Job, job_id)
            if not job:
                return 1
            session_name = job.session_name
            john_format = job.john_format
            hash_path = UPLOADS_HASHES / job.hash_file

        rec_file = SESSIONS_DIR / f"{session_name}.rec"
        if not rec_file.exists():
            return await self.run_job(job_id, on_update, on_crack)

        cmd = [str(JOHN_BIN), f"--restore={session_name}", f"--pot={JOHN_POT}"]

        await on_update({"type": "log", "line": f"[CMD] {' '.join(cmd)}"})

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                cwd=str(SESSIONS_DIR),
            )
        except Exception as e:
            await on_update({"type": "log", "line": f"[ERROR] {e}"})
            return 1

        self._processes[job_id] = proc

        try:
            async for raw in proc.stdout:
                line = raw.decode("utf-8", errors="replace").rstrip()
                await on_update({"type": "log", "line": line})
                parsed = self._parse_line(line)
                if parsed:
                    if "crack" in parsed:
                        crack = parsed.pop("crack")
                        if crack.get("hash") != "?":
                            await on_crack(crack)
                    if parsed:
                        await on_update({"type": "status", **parsed})
        except Exception:
            pass

        await proc.wait()
        self._processes.pop(job_id, None)

        cracked = await self._show_cracked(john_format, hash_path)
        for h, p in cracked:
            await on_crack({"hash": h, "plaintext": p})

        return proc.returncode or 0

    async def kill(self, job_id: int):
        proc = self._processes.get(job_id)
        if proc:
            try:
                proc.terminate()
            except Exception:
                pass

    async def get_devices(self) -> list:
        # John doesn't expose granular device info the way hashcat does
        return []

    async def get_hash_types(self) -> list:
        try:
            proc = await asyncio.create_subprocess_exec(
                str(JOHN_BIN), "--list=formats",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
                cwd=str(JOHN_BIN.parent),
            )
            stdout, _ = await proc.communicate()
            return self._parse_hash_types(stdout.decode("utf-8", errors="replace"))
        except Exception:
            return []

    def _parse_hash_types(self, output: str) -> list:
        results = []
        seen: set = set()
        # John outputs formats comma-separated across multiple lines
        for line in output.splitlines():
            line = line.strip()
            if not line:
                continue
            for fmt in line.split(","):
                fmt = fmt.strip()
                if fmt and fmt not in seen:
                    seen.add(fmt)
                    # Rough category grouping
                    lower = fmt.lower()
                    if lower.startswith("dynamic_"):
                        cat = "Dynamic"
                    elif any(x in lower for x in ("crypt", "sha", "blake")):
                        cat = "Hash"
                    elif any(x in lower for x in ("md4", "md5", "ntlm", "lm")):
                        cat = "Hash"
                    elif any(x in lower for x in ("wpa", "wpapsk", "pmkid")):
                        cat = "Wireless"
                    elif any(x in lower for x in ("zip", "7z", "rar", "pdf", "office")):
                        cat = "Archive / Document"
                    else:
                        cat = "Other"
                    results.append({"id": fmt, "name": fmt, "category": cat})
        return results

    async def run_benchmark(self, _modes: list):
        # Not implemented for John in this phase
        return None

    def _parse_line(self, line: str) -> Optional[Dict[str, Any]]:
        # Progress line: "0g 0:00:00:02 0.04% (ETA: 2024-01-01 12:34:56) 0g/s ..."
        m = _J_PROGRESS_RE.match(line)
        if m:
            result: Dict[str, Any] = {
                "recovered": int(m.group(1)),
                "progress":  float(m.group(2)),
                "eta":       m.group(3).strip(),
            }
            sm = _J_SPEED_RE.search(line)
            if sm:
                result["speed"] = sm.group(0).strip()
            return result

        # Cracked hash: "plaintext   (hash_or_user)"
        m = _J_CRACK_RE.match(line)
        if m:
            plaintext = m.group(1).strip()
            identifier = m.group(2).strip()
            # Return as a special "crack" key so run_job can handle it
            return {"crack": {"hash": identifier, "plaintext": plaintext}}

        # Session status lines
        m = _J_SESSION_RE.search(line)
        if m:
            return {"hashcat_status": m.group(1)}

        return None

    async def _show_cracked(self, _john_format: Optional[str], hash_path) -> List[tuple]:
        """Match hashes from hash_path against john.pot and return [(hash, plaintext), ...]."""
        try:
            if not hash_path.exists() or not JOHN_POT.exists():
                return []
            hashes = {
                line.strip()
                for line in hash_path.read_text(errors="replace").splitlines()
                if line.strip()
            }
            results = []
            for line in JOHN_POT.read_text(errors="replace").splitlines():
                line = line.strip()
                if ":" not in line:
                    continue
                h, _, p = line.partition(":")
                if h in hashes:
                    results.append((h, p))
            return results
        except Exception:
            return []
