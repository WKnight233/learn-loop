from pathlib import Path
from scripts.store import connect

def initialize(path):
    root = Path(path).expanduser().resolve()
    repo = Path(__file__).resolve().parents[2]
    protected = [repo]
    if (repo / "SKILL.md").is_file():
        protected.extend(repo.parent.glob("learn-loop-*/SKILL.md"))
        protected = [p.parent if p.is_file() else p for p in protected]
    if any(root == base or base in root.parents for base in protected):
        raise ValueError("请选择 Skill 仓库外的个人目录")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    connect(root).close()
    return root
