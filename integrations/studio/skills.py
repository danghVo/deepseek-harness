"""Install pinned, opt-in skill packs into the DSH user catalog."""
import hashlib
import io
import json
from pathlib import Path
import re
import tarfile
import tempfile
from urllib.request import urlopen

AGENCY = "dca2ec4dfad654e7e0b355786aa79566ecdeb7d1"
SUPERPOWERS = "522986dabe61efd8bee711a6ffe30df679cf6195"
ROLES = {
    "frontend-developer": "engineering/engineering-frontend-developer.md",
    "backend-architect": "engineering/engineering-backend-architect.md",
    "ui-designer": "design/design-ui-designer.md",
}


def atomic_write(path, content, executable=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        stream.write(content)
    tmp.chmod(0o755 if executable else 0o644)
    tmp.replace(path)


def pack_files(roles, superpowers):
    for role in roles:
        url = f"https://raw.githubusercontent.com/msitarzewski/agency-agents/{AGENCY}/{ROLES[role]}"
        with urlopen(url, timeout=60) as response:
            text = response.read().decode()
        text = re.sub(r"(?m)^name: [^\n]+", "name: agency-" + role, text, count=1)
        yield f"agency-{role}/SKILL.md", text.encode(), False, AGENCY
    if superpowers:
        with urlopen(f"https://codeload.github.com/obra/superpowers/tar.gz/{SUPERPOWERS}", timeout=90) as response:
            blob = io.BytesIO(response.read())
        with tarfile.open(fileobj=blob, mode="r:gz") as archive:
            for item in archive:
                parts = Path(item.name).parts
                if len(parts) >= 4 and parts[1] == "skills" and ".." not in parts and item.isfile():
                    yield "/".join(parts[2:]), archive.extractfile(item).read(), bool(item.mode & 0o111), SUPERPOWERS


def install(home, roles, superpowers):
    manifest = home / "integrations/studio/skills.json"
    state = json.loads(manifest.read_text()) if manifest.exists() else {}
    for name, content, executable, revision in pack_files(roles, superpowers):
        target = home / "skills" / name
        digest = hashlib.sha256(content).hexdigest()
        if target.exists():
            current = hashlib.sha256(target.read_bytes()).hexdigest()
            if current != digest and current != state.get(name, {}).get("sha256"):
                print("Preserved local file:", target)
                continue
        if not target.exists() or current != digest:
            atomic_write(target, content, executable)
        state[name] = {"revision": revision, "sha256": digest}
    atomic_write(manifest, json.dumps(state, indent=2, sort_keys=True).encode())
    print("Installed skill metadata:", manifest)
