# DeepSeek Studio setup

From the repository root, use Python 3.9+ to install optional skills into your DSH user catalog. Select any combination of frontend-developer, backend-architect and ui-designer.

```sh
python3 integrations/studio/setup.py skills --role frontend-developer --role ui-designer --superpowers
```

The installer fetches pinned Agency Agents and Superpowers sources, records file hashes and revisions in `$DSH_HOME/integrations/studio/skills.json`, and preserves local edits. DSH_HOME defaults to ~/.dsh.

## Paperclip frontend reviews

Install DSH and Paperclip on the same machine, start a local-trusted Paperclip instance, and configure the headless provider credential in DSH Models. List the local companies, then select a company and a workspace.

```sh
python3 integrations/studio/setup.py paperclip
python3 integrations/studio/setup.py paperclip --company COMPANY_ID --workspace /path/to/project --test
```

For another loopback port pass `--url`. To migrate a reviewer, add `--agent AGENT_ID`. This replaces its adapter configuration. Setup installs the frontend role and Superpowers and copies the reviewer into DSH_HOME. The process adapter calls the installed DSH binary in read-only mode. The workspace applies to every review by that agent.

Assign a Todo issue to the reviewer. It reads the issue and discussion, submits the model's response as a comment, and returns the issue to its human creator for review. The optional connection test creates one real task and checks for that comment. If the model credential is missing, save it in DSH Models and return the blocked issue to Todo.
