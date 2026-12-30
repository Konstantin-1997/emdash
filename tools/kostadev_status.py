"""Show service state in the Emdash Run terminal. Stop following with Ctrl+C."""
import argparse
import datetime
import os
from pathlib import Path
import platform
import subprocess
import sys
import time


def show(title, command):
    print(f"\n{title}", flush=True)
    try:
        result = subprocess.run(command, capture_output=True, text=True,
                                errors="replace", timeout=10)
    except (OSError, subprocess.TimeoutExpired) as error:
        print(f"Unavailable: {error}")
        return
    if result.returncode:
        print(f"Unavailable ({result.returncode}): {result.stderr.strip()[:160]}")
    else:
        print(result.stdout.strip() or "No matching services")


def snapshot():
    print(f"{platform.node()}  {datetime.datetime.now().astimezone():%Y-%m-%d %H:%M:%S %Z}")
    print("System load:", " ".join(f"{n:.2f}" for n in os.getloadavg()))
    for scope, args in [("User services", ["--user"]), ("System services", [])]:
        show(scope, ["systemctl", *args, "list-units", "--type=service", "--all",
                     "--no-pager", "--plain", "--no-legend", "--state=running,failed"])
    probe = Path.home() / "monitoring/textfile/komsa_watchdog.prom"
    if probe.is_file():
        try:
            values = dict(line.split() for line in probe.read_text().splitlines()
                          if line.startswith(("komsa_watchdog_last_check_timestamp_seconds ",
                                              "komsa_ssh_reachable ", "komsa_tailscale_reachable ")))
            age = int(time.time() - float(values["komsa_watchdog_last_check_timestamp_seconds"]))
            print(f"\nKomsa watchdog (last sample {age}s ago)")
            if 0 <= age <= 300:
                for key in ("komsa_ssh_reachable", "komsa_tailscale_reachable"):
                    print(key, {"1": "up", "0": "down"}.get(values.get(key), "unknown"))
            else:
                print("Stale sample: current status unknown")
        except (OSError, ValueError, KeyError) as error:
            print(f"Komsa watchdog unavailable: {error}")
    if "microsoft" in platform.release().lower():
        powershell = Path("/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe")
        show("Komsa Windows services", [str(powershell), "-NoProfile", "-NonInteractive",
             "-Command", "Get-Service -Name sshd,Tailscale,RustDesk -ErrorAction SilentlyContinue | Format-Table Name,Status -AutoSize | Out-String"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    try:
        while True:
            if sys.stdout.isatty() and not args.once:
                print("\033[2J\033[H", end="")
            snapshot()
            if args.once:
                break
            time.sleep(20)
    except KeyboardInterrupt:
        pass
