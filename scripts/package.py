"""Build an offline skill archive from explicitly approved sources."""
import re
from pathlib import Path
from scripts import scenes
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ["learn-loop"] + ["learn-loop-" + suffix for suffix in
          "onboarding goals knowledge resources planning daily assessment review growth dashboard automation".split()]
FILES = ["references/protocol.md", "references/automation.md", "assets/templates/report.md",
         "scripts/__init__.py", "scripts/cli.py", "scripts/runtime.py"]
FILES += ["assets/dashboard/" + name for name in
          "index.html profile.html app.js theme.css".split()]
OPTIONAL = ["assets/dashboard/" + name for name in
            "overview.html overview.js profile.js dashboard.js common.js".split()]
OPTIONAL += ["config/" + name + ".json" for name in "xp achievements motivation".split()]
OPTIONAL += ["references/" + name + ".md" for name in
             "dashboard interview materials onboarding planning review permissions compatibility".split()]
EXTRAS = [f"domains/{domain}/{name}.md"
          for domain in ("_template",)
          for name in "DOMAIN knowledge resources assessment achievements".split()]
EXTRAS += [f"domains/types/{name}.md" for name in
           "exam career language practical knowledge project".split()]
EXTRAS += [f"adapters/{host}/automation.md" for host in ("codex", "claude-code")]
EXTRAS += ["domains/general/DOMAIN.md", "README.md", "README_EN.md", "CONTRIBUTING.md", "docs/acceptance.md",
           "docs/data-model.md", "scripts/__init__.py"]


def runtime_files():
    base = ROOT / "shared/scripts"
    for sub in ("", "services", "workspace", "engines", "storage", "storage/migrations", "server"):
        folder = base / sub
        if folder.resolve() != folder:
            raise ValueError(str(folder))
        if sub and not (folder / "__init__.py").is_file():
            continue
        for path in sorted(folder.glob("*.py")):
            if path.is_symlink():
                raise ValueError(str(path))
            if not path.is_file() or not re.fullmatch(r"__init__|[a-z][a-z0-9_]*", path.stem):
                continue
            if set(path.stem.split("_")) & set(
                    "test tests private local secret secrets credentials backup debug tmp sample demo scratch".split()):
                continue
            yield path.relative_to(ROOT / "shared").as_posix()


def build(output=None):
    if len(SKILLS) != 12 or len(set(SKILLS)) != 12 or "learn-loop" not in SKILLS:
        raise ValueError("入口清单异常")
    paths = {f"{skill}/SKILL.md": f"skills/{skill}/SKILL.md" for skill in SKILLS}
    files = set(FILES).union(runtime_files())
    files.update(name for name in OPTIONAL if (ROOT / "shared" / name).is_file())
    paths.update({f"learn-loop/shared/{name}": f"shared/{name}" for name in sorted(files)})
    paths.update({f"learn-loop/{name}": name for name in EXTRAS})
    packs, errors = scenes.discover(ROOT / "domains")
    if errors:
        raise ValueError(f"场景校验失败 {errors}")
    for key in packs:
        for name in scenes.FILES:
            relative = f"domains/{key}/{name}"
            paths["learn-loop/" + relative] = relative
    topics, errors = scenes.topics(ROOT / "knowledge-packs")
    if errors:
        raise ValueError(f"知识库校验失败 {errors}")
    for key in topics:
        for name in scenes.TOPIC_FILES:
            relative = f"knowledge-packs/{key}/{name}"
            paths["learn-loop/" + relative] = relative
    contents = {}
    for dest, name in paths.items():
        path = ROOT / name
        if path.resolve() != path or not path.is_file():
            raise ValueError(name)
        data = path.read_text(encoding="utf8")
        if re.search(r"(?i)/(users|home)/|[a-z]:\\users\\", data):
            raise ValueError("检查私人路径 " + name)
        if dest.endswith("/SKILL.md"):
            header = data.split("---", 2)
            if (len(header) != 3 or header[0] or
                    [line for line in header[1].splitlines() if line.startswith("name:")] !=
                    ["name: " + dest.split("/")[0]] or
                    not any(line.startswith("description: ") and line[13:].strip()
                            for line in header[1].splitlines())):
                raise ValueError("无效 Skill 入口 " + name)
        contents[dest] = data
    output = Path(output) if output is not None else ROOT / "dist/learn-loop.zip"
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        for name, data in contents.items():
            archive.writestr(name, data)
    return output


if __name__ == "__main__":
    print(build())
