"""Generate a macOS LaunchAgent; credentials remain in the local .env file."""
import argparse
from pathlib import Path
import plistlib
import sys

LABEL = "local.benefits-manager.digest"


def launch_agent(project, interpreter):
    project = Path(project).resolve()
    return {
        "Label": LABEL,
        "ProgramArguments": [str(Path(interpreter).resolve()), str(project / "digest.py"),
                             "--send-due", "--database", str(project / "data/benefits.sqlite3")],
        "WorkingDirectory": str(project),
        # Check hourly for Monday morning or catch-up after downtime. The Python
        # job owns timezone and weekly deduplication, not launchd's local clock.
        "StartCalendarInterval": {"Minute": 0},
        "RunAtLoad": False,
        "ProcessType": "Background",
        "StandardOutPath": str(project / "data/digest-status.log"),
        "StandardErrorPath": str(project / "data/digest-error.log"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="data/local.benefits-manager.digest.plist")
    args = parser.parse_args()
    project = Path(__file__).resolve().parent
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    output.write_bytes(plistlib.dumps(launch_agent(project, sys.executable)))
    output.chmod(0o600)
    print("Digest LaunchAgent generated. It has not been installed or activated.")


if __name__ == "__main__":
    main()
