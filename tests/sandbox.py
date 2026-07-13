"""git sandbox fixture: build 1 parent + 3 sub-repos + bare remotes in a tmpdir.

Layout:
  <base>/remotes/{core,svc-a,svc-b}.git   bare remotes
  <base>/ws                                parent repo (3 submodules + manifest/repos.yaml)
    modules/core   (layer foundation, entry README.md)
    modules/svc-a  (layer business)
    modules/svc-b  (layer business)

All commits use local user config; submodule add needs protocol.file.allow=always
(git >=2.38 forbids the file protocol by default).
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from pathlib import Path

_GIT_ENV_ARGS = ["-c", "init.defaultBranch=master", "-c", "protocol.file.allow=always"]


def _git(cwd: Path, *args: str) -> str:
    p = subprocess.run(["git", *_GIT_ENV_ARGS, *args], cwd=str(cwd),
                       capture_output=True, text=True, timeout=60)
    if p.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} @ {cwd} failed:\n{p.stderr}")
    return p.stdout.strip()


def _configure_user(repo: Path) -> None:
    _git(repo, "config", "user.name", "sandbox")
    _git(repo, "config", "user.email", "sandbox@test.local")


MANIFEST_TMPL = """\
system_name: sandbox-ws

layer_order:
  - foundation
  - business

workspaces:
  - name: modules
    purpose: all modules

repositories:
  - name: core
    purpose: core library
    workspace: modules
    git_url: {remotes}/core.git
    local_path: modules/core
    branch: master
    layer: foundation
    deployable: false
    entry: README.md

  - name: svc-a
    purpose: service A
    workspace: modules
    git_url: {remotes}/svc-a.git
    local_path: modules/svc-a
    branch: master
    layer: business
    deployable: true

  - name: svc-b
    purpose: service B
    workspace: modules
    git_url: {remotes}/svc-b.git
    local_path: modules/svc-b
    branch: master
    layer: business
    deployable: true
"""


@dataclass
class Sandbox:
    base: Path
    ws: Path
    remotes: dict = field(default_factory=dict)   # name -> bare repo path

    def repo(self, name: str) -> Path:
        return self.ws / "modules" / name


def make_sandbox(base: Path) -> Sandbox:
    base = Path(base)
    remotes_dir = base / "remotes"
    remotes_dir.mkdir(parents=True)
    sb = Sandbox(base=base, ws=base / "ws")

    # 1) three sub-repos: seed a working repo → clone --bare into a remote
    for name in ("core", "svc-a", "svc-b"):
        seed = base / "seed" / name
        seed.mkdir(parents=True)
        _git(seed, "init")
        _configure_user(seed)
        (seed / "README.md").write_text(f"# {name}\n", encoding="utf-8")
        _git(seed, "add", "README.md")
        _git(seed, "commit", "-m", f"init {name}")
        bare = remotes_dir / f"{name}.git"
        _git(base, "clone", "--bare", str(seed), str(bare))
        sb.remotes[name] = bare

    # 2) parent repo + submodule wiring + manifest
    sb.ws.mkdir()
    _git(sb.ws, "init")
    _configure_user(sb.ws)
    (sb.ws / "README.md").write_text("# sandbox workspace\n", encoding="utf-8")
    for name, bare in sb.remotes.items():
        _git(sb.ws, "submodule", "add", str(bare), f"modules/{name}")
        _git(sb.ws, "config", "-f", ".gitmodules",
             f"submodule.modules/{name}.branch", "master")
        _configure_user(sb.repo(name))
    manifest_dir = sb.ws / "manifest"
    manifest_dir.mkdir()
    (manifest_dir / "repos.yaml").write_text(
        MANIFEST_TMPL.format(remotes=remotes_dir), encoding="utf-8")
    _git(sb.ws, "add", "-A")
    _git(sb.ws, "commit", "-m", "init workspace")
    return sb


def commit_in_remote(sb: Sandbox, name: str, filename: str, content: str,
                     message: str = "update") -> str:
    """append a commit to a sub-repo remote (via a temp clone), return the new sha. Used to build behind scenarios."""
    work = sb.base / "tmp-push" / name
    if work.exists():
        raise RuntimeError(f"{work} already exists")
    work.parent.mkdir(exist_ok=True)
    _git(sb.base, "clone", str(sb.remotes[name]), str(work))
    _configure_user(work)
    (work / filename).write_text(content, encoding="utf-8")
    _git(work, "add", filename)
    _git(work, "commit", "-m", message)
    # the sandbox's only push: send the commit back to the bare remote (fixture setup, not subfleet behavior)
    subprocess.run(["git", "push", "origin", "master"], cwd=str(work),
                   capture_output=True, text=True, timeout=60, check=True)
    sha = _git(work, "rev-parse", "HEAD")
    import shutil
    shutil.rmtree(work)
    return sha
