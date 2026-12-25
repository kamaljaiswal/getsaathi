"""The rules in docs/CONTRACT.md, checked by reading the code."""
import ast
import re
from pathlib import Path

SRC = Path(__file__).parent.parent / "src"
FILES = sorted(SRC.rglob("*.py"))
INDUSTRY = re.compile(r"\b(gym|treadmill|dumbbell|laptop|purifier|apartment)s?\b", re.I)


def imports(path: Path) -> set[str]:
    out = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            out |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            out |= {node.module} | {f"{node.module}.{a.name}" for a in node.names}
    return out


def test_agentkit_knows_nothing_of_saathi():
    assert not [f for f in FILES if "agentkit" in f.parts and any(i.split(".")[0] == "saathi" for i in imports(f))]


def test_modules_use_only_the_front_door_of_modules_they_need():
    from saathi.app.wiring import MODULES
    needs, wrong = {m.name: m.needs for m in MODULES}, []
    for f in (SRC / "saathi" / "modules").rglob("*.py"):
        own = f.relative_to(SRC / "saathi" / "modules").parts[0]
        for i in imports(f):
            parts = i.split(".")
            if i.startswith("saathi.app"):
                wrong.append(f"{f.name}: {i}")
            if i.startswith("saathi.modules.") and parts[2] != own:
                inner = len(parts) > 3 and (SRC / "saathi" / "modules" / parts[2] / f"{parts[3]}.py").exists()
                if parts[2] not in needs[own] or inner:
                    wrong.append(f"{own}/{f.name}: {i}")
    assert not wrong


def test_sql_touches_only_its_own_tables():
    tables = {t: m.parent.parent.name for m in (SRC / "saathi" / "modules").rglob("schema/*.sql")
              for t in re.findall(r"create table (\w+)", m.read_text())}
    wrong = []
    for f in (SRC / "saathi" / "modules").rglob("*.py"):
        own = f.relative_to(SRC / "saathi" / "modules").parts[0]
        for t in re.findall(r"\b(?:from|join|update|into)\s+(\w+)\s", f.read_text()):
            if t in tables and tables[t] != own and re.search(rf"(select|insert|update)[^\"]*\b{t}\b", f.read_text()):
                wrong.append(f"{own}/{f.name}: {t}")
    assert not wrong


def test_rules_are_plain_python():
    heavy = {"psycopg", "fastapi", "fastmcp", "langchain", "langgraph", "httpx"}
    assert not [f for f in FILES if f.name == "rules.py" and heavy & {i.split(".")[0] for i in imports(f)}]


def test_only_settings_reads_the_environment():
    assert not [f for f in FILES if re.search(r"os\.(environ|getenv)", f.read_text()) and f.name != "settings.py" and "sarvam" not in f.parts]


def test_files_stay_small():
    assert not [f"{f.name}: {n}" for f in FILES if (n := len(f.read_text().splitlines())) > 250]


def test_no_industry_and_no_phone_number_in_the_code():
    wrong = []
    for f in [*FILES, *SRC.rglob("*.html"), *SRC.rglob("*.js"), *SRC.rglob("*.yaml"), *SRC.rglob("*.md"), *SRC.rglob("*.sql")]:
        text = f.read_text()
        wrong += [f"{f.name}: {m}" for m in INDUSTRY.findall(text)] + [f"{f.name}: a number" for _ in re.findall(r"\d{10,}", text)]
    assert not wrong


def test_the_image_installs_what_the_project_needs():
    """The server installs requirements.txt, not pyproject.toml: a library left out breaks only there."""
    import re
    import tomllib
    root = Path(__file__).parent.parent
    name = lambda line: re.split(r"[<>=\[ ;]", line, maxsplit=1)[0].lower()  # noqa: E731
    pinned = {name(x) for x in (root / "requirements.txt").read_text().split()}
    assert {name(x) for x in tomllib.loads((root / "pyproject.toml").read_text())["project"]["dependencies"]} <= pinned
