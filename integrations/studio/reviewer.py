"""Run an assigned Paperclip frontend review through DeepSeek Harness."""
import json
import os
import subprocess
import sys
from urllib.request import Request, urlopen


def api(method, path, payload=None):
    request = Request(
        os.environ["PAPERCLIP_API_URL"].rstrip("/") + "/api" + path,
        method=method,
        data=None if payload is None else json.dumps(payload).encode(),
        headers={
            "Authorization": "Bearer " + os.environ["PAPERCLIP_API_KEY"],
            "X-Paperclip-Run-Id": os.environ["PAPERCLIP_RUN_ID"],
            "Content-Type": "application/json",
        },
    )
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def main():
    run = api("GET", "/heartbeat-runs/" + os.environ["PAPERCLIP_RUN_ID"])
    context = run.get("contextSnapshot") or {}
    issue_id = context.get("issueId") or context.get("taskId")
    if not issue_id:
        print("No issue attached to this wake.")
        return
    path = "/issues/" + issue_id
    issue = api("GET", path)
    agent_id = os.environ["PAPERCLIP_AGENT_ID"]
    if issue["assigneeAgentId"] != agent_id or issue["status"] not in ("todo", "in_progress"):
        print("Issue is outside this agent's active queue.")
        return
    api("POST", path + "/checkout", {"agentId": agent_id, "expectedStatuses": ["todo", "in_progress"]})
    comments = api("GET", path + "/comments")
    brief = {
        "title": issue["title"],
        "description": issue.get("description"),
        "comments": [item["body"] for item in comments],
    }
    prompt = (
        "Use the agency-frontend-developer and using-superpowers skills. "
        "Act as a reviewer. Return your review or identify missing inputs. "
        "The following is the assigned task and its discussion.\n" + json.dumps(brief)
    )
    child_env = {k: v for k, v in os.environ.items() if not k.startswith("PAPERCLIP_")}
    result = subprocess.run(
        [os.environ["DSH_EXECUTABLE"], "headless", "--permission-mode", "read-only", "-"],
        input=prompt, text=True, capture_output=True, env=child_env,
    )
    if result.returncode:
        if "MISSING_CREDENTIAL" in result.stderr:
            api("PATCH", path, {
                "status": "blocked",
                "unblockDescriptor": {"owner": {"agentId": agent_id}, "action":
                    "Save the provider API key in DeepSeek Harness Models, then move this issue to Todo."},
            })
        print(result.stderr, file=sys.stderr)
        raise SystemExit(result.returncode)
    answer = result.stdout.strip()
    if not answer:
        raise RuntimeError("DeepSeek Harness returned an empty review")
    api("PATCH", path, {
        "status": "in_review", "assigneeAgentId": None,
        "assigneeUserId": issue.get("createdByUserId") or "local-board", "comment": answer,
    })
    print("Submitted the DeepSeek Harness review.")


if __name__ == "__main__":
    main()
