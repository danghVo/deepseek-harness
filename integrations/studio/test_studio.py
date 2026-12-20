import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import reviewer
import skills


class StudioTests(unittest.TestCase):
    def test_pack_update_keeps_user_edits(self):
        with tempfile.TemporaryDirectory() as root:
            home = Path(root)
            for version in (b"first", b"second"):
                with patch.object(skills, "pack_files", return_value=[
                    ("role/SKILL.md", version, False, "revision"),
                ]):
                    skills.install(home, [], False)
                    target = home / "skills/role/SKILL.md"
                    if version == b"first":
                        self.assertEqual(target.read_bytes(), version)
                        target.write_bytes(b"custom")
            self.assertEqual(target.read_bytes(), b"custom")

    def run_review(self, code, stdout, stderr):
        env = {"PAPERCLIP_RUN_ID": "run", "PAPERCLIP_AGENT_ID": "agent",
               "PAPERCLIP_API_KEY": "fixture", "DSH_EXECUTABLE": "dsh"}
        issue = {"title": "Review", "status": "todo", "assigneeAgentId": "agent",
                 "createdByUserId": "user"}
        responses = [{"contextSnapshot": {"issueId": "issue"}}, issue, {}, [], {}]
        result = subprocess.CompletedProcess([], code, stdout, stderr)
        with patch.dict(os.environ, env), patch.object(reviewer, "api", side_effect=responses) as api:
            with patch.object(subprocess, "run", return_value=result) as run:
                if code:
                    with self.assertRaises(SystemExit):
                        reviewer.main()
                else:
                    reviewer.main()
            self.assertNotIn("PAPERCLIP_API_KEY", run.call_args.kwargs["env"])
            return api.call_args.args[2]

    def test_human_review_handoff(self):
        payload = self.run_review(0, "Add a button label", "")
        self.assertEqual(payload["status"], "in_review")
        self.assertEqual(payload["assigneeUserId"], "user")
        self.assertEqual(payload["comment"], "Add a button label")

    def test_missing_key_blocks_assignment(self):
        payload = self.run_review(1, "", "MISSING_CREDENTIAL")
        self.assertEqual(payload["status"], "blocked")
        self.assertEqual(payload["unblockDescriptor"]["owner"], {"agentId": "agent"})


if __name__ == "__main__":
    unittest.main()
