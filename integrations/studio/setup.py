"""Configure skill packs and the local Paperclip process adapter."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from skills import ROLES, atomic_write, install


def request(base, path, data=None, method=None):
    req = Request(base + "/api" + path, method=method,
                  data=None if data is None else json.dumps(data).encode(),
                  headers={"Content-Type": "application/json", "Origin": base})
    with urlopen(req, timeout=30) as response:
        return json.load(response)


def connect(args, home):
    base = args.url.rstrip("/")
    if urlsplit(base).hostname not in ("127.0.0.1", "localhost", "::1"):
        raise SystemExit("Choose a loopback URL for a local-trusted Paperclip instance.")
    companies = request(base, "/companies")
    if not args.company:
        for item in companies:
            print(item["id"], item["name"])
        raise SystemExit("Choose a company with --company ID.")
    if args.company not in [item["id"] for item in companies]:
        raise SystemExit("Unknown company ID.")
    executable = shutil.which("dsh")
    if not executable:
        raise SystemExit("Install DSH and put dsh on PATH.")
    location = home / "integrations/studio"
    bridge = location / "reviewer.py"
    agents_path = "/companies/" + args.company + "/agents"
    agents = request(base, agents_path)
    if args.agent and args.agent not in [item["id"] for item in agents]:
        raise SystemExit("The selected agent does not belong to this company.")
    name = "DeepSeek Frontend Reviewer"
    if not args.agent and any(item["name"] == name for item in agents):
        raise SystemExit("Reviewer already exists. Select it with --agent ID.")
    workspace = (args.workspace or location / "workspace").resolve()
    workspace.mkdir(parents=True, exist_ok=True)
    install(home, ["frontend-developer"], True)
    atomic_write(bridge, Path(__file__).with_name("reviewer.py").read_bytes())
    config = {"adapterType": "process", "adapterConfig": {
        "command": sys.executable, "args": [str(bridge)], "cwd": str(workspace),
        "timeoutSec": 600, "env": {"DSH_EXECUTABLE": executable, "DSH_HOME": str(home)},
    }}
    if args.agent:
        agent = request(base, "/agents/" + args.agent, config, "PATCH")
    else:
        config.update(name=name, role="engineer",
                      runtimeConfig={"heartbeat": {"enabled": False, "wakeOnDemand": True}})
        agent = request(base, agents_path, config)
    print("Reviewer:", agent["id"])
    if args.test:
        smoke(base, args.company, agent["id"])


def smoke(base, company, agent):
    issue = request(base, "/companies/" + company + "/issues", {
        "title": "Test DeepSeek frontend review", "status": "todo", "assigneeAgentId": agent,
        "description": 'Review this HTML for accessibility: <button><img src="save.svg" alt=""></button>. Give one finding and fix.',
    })
    path = "/issues/" + issue["id"]
    print("Test issue:", issue["identifier"], flush=True)
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        issue = request(base, path)
        if issue["status"] == "blocked":
            raise SystemExit("Blocked: " + str(issue.get("unblockDescriptor")))
        if issue["status"] == "in_review":
            comments = request(base, path + "/comments")
            if any(c.get("authorAgentId") == agent and c.get("body", "").strip() for c in comments):
                print("Verified review posted to", issue["identifier"])
                return
        time.sleep(3)
    raise SystemExit("Review still unverified. Inspect the issue and its run log.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    packs = commands.add_parser("skills")
    packs.add_argument("--role", choices=ROLES, action="append", default=[])
    packs.add_argument("--superpowers", action="store_true")
    paperclip = commands.add_parser("paperclip")
    paperclip.add_argument("--url", default="http://127.0.0.1:3100")
    paperclip.add_argument("--company")
    paperclip.add_argument("--agent", help="Migrate an existing reviewer by ID")
    paperclip.add_argument("--workspace", type=Path)
    paperclip.add_argument("--test", action="store_true", help="Assign a real provider-backed test")
    args = parser.parse_args()
    home = Path(os.environ.get("DSH_HOME") or Path.home() / ".dsh").expanduser().resolve()
    if args.command == "paperclip":
        connect(args, home)
    elif args.role or args.superpowers:
        install(home, args.role, args.superpowers)
    else:
        packs.error("Select --role or --superpowers.")


if __name__ == "__main__":
    try:
        main()
    except HTTPError as error:
        raise SystemExit(f"{error.code} from {error.url}: {error.reason}")
