#!/usr/bin/env python3
"""dev — short commands for everyday development work.

It looks at the current folder, finds the project around it (a .NET
solution, a Node frontend, docker compose, git) and runs the long commands
for it: run, build, test, EF migrations, docker, git, new projects.
`dev help` lists everything; every real command is printed before it runs.
"""
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

HOME = Path.home()
CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config")) / "dev"
PROJECTS_DIR = Path(os.environ.get("DEV_PROJECTS", HOME / "project"))
SKIP_DIRS = {"bin", "obj", "node_modules", ".git", ".idea", ".vs", ".vscode", "dist", "build", "out"}


# ---- Language ---------------------------------------------------------------

def _load_lang():
    lang = os.environ.get("DEV_LANG", "")
    if not lang and (CONFIG_DIR / "lang").is_file():
        lang = (CONFIG_DIR / "lang").read_text().strip()
    if not lang:
        loc = os.environ.get("LANG", "")
        lang = "tj" if loc.startswith("tg") else "ru" if loc.startswith("ru") else "en"
    return lang if lang in ("tj", "ru", "en") else "en"


LANG = _load_lang()


def T(tj, ru, en):
    return {"tj": tj, "ru": ru}.get(LANG, en)


# ---- Output and running -------------------------------------------------------

TTY = sys.stdout.isatty()


def _c(code, text):
    return f"\033[{code}m{text}\033[0m" if TTY else text


def info(msg):
    print(_c("1;36", "›"), msg)


def ok(msg):
    print(_c("1;32", "✓"), msg)


def warn(msg):
    print(_c("1;33", "!"), msg, file=sys.stderr)


def die(msg, code=1):
    print(_c("1;31", "✗"), msg, file=sys.stderr)
    sys.exit(code)


def run(cmd, cwd=None, env=None, check=True):
    """Print the command (so it can be learned), run it, stop on failure."""
    where = f"  ({_short(cwd)})" if cwd and Path(cwd) != Path.cwd() else ""
    print(_c("2", "$ " + " ".join(shlex.quote(str(c)) for c in cmd) + where), flush=True)
    full_env = {**os.environ, **(env or {})}
    try:
        code = subprocess.call([str(c) for c in cmd], cwd=cwd, env=full_env)
    except FileNotFoundError:
        die(T(f"Фармон ёфт нашуд: {cmd[0]}", f"Команда не найдена: {cmd[0]}", f"Command not found: {cmd[0]}"))
    except KeyboardInterrupt:
        code = 130
    if check and code != 0:
        sys.exit(code)
    return code


def capture(cmd, cwd=None):
    try:
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True).stdout.strip()
    except FileNotFoundError:
        return ""


def _short(path):
    p = str(path)
    return "~" + p[len(str(HOME)):] if p.startswith(str(HOME)) else p


def ask(question, default=False):
    # No one to answer (a pipe, a script): never act on a guess.
    if not sys.stdin.isatty():
        return False
    hint = T("[ҳа/не]", "[да/нет]", "[y/n]")
    try:
        answer = input(f"{_c('1;33', '?')} {question} {hint} ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return False
    if not answer:
        return default
    return answer in ("y", "yes", "ҳ", "ҳа", "бале", "д", "да")


def choose(title, items, label=str):
    """Numbered menu; returns the chosen item (the only one without asking)."""
    if len(items) == 1:
        return items[0]
    if not sys.stdin.isatty():
        die(T(f"{title}: якчанд вариант ҳаст, номашро нависед.",
              f"{title}: несколько вариантов, укажите имя.",
              f"{title}: several choices, give the name."))
    print(_c("1", title))
    for i, item in enumerate(items, 1):
        print(f"  {i}) {label(item)}")
    try:
        answer = input("  > ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        sys.exit(130)
    if answer.isdigit() and 1 <= int(answer) <= len(items):
        return items[int(answer) - 1]
    die(T("Интихоб нодуруст.", "Неверный выбор.", "Invalid choice."))


# ---- Project detection --------------------------------------------------------

def walk_files(root, patterns, max_depth=5):
    """Files under root matching any glob pattern, skipping build folders."""
    found = []
    root = Path(root)

    def visit(d, depth):
        try:
            entries = sorted(d.iterdir())
        except OSError:
            return
        for e in entries:
            if e.is_dir():
                if e.name not in SKIP_DIRS and not e.name.startswith(".") and depth < max_depth:
                    visit(e, depth + 1)
            elif any(e.match(p) for p in patterns):
                found.append(e)

    visit(root, 0)
    return found


def _has(d, *patterns):
    return any(next(d.glob(p), None) for p in patterns)


COMPOSE_NAMES = ("docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml")


def find_root(start=None):
    """The project folder: the nearest one up with git, a solution or compose;
    otherwise the nearest with a .csproj or package.json."""
    start = Path(start or Path.cwd()).resolve()
    candidate = None
    for d in [start, *start.parents]:
        if d == HOME or d == Path("/"):
            break
        if (d / ".git").exists() or _has(d, "*.sln", "*.slnx") or any((d / n).is_file() for n in COMPOSE_NAMES):
            return d
        if candidate is None and (_has(d, "*.csproj", "*.fsproj") or (d / "package.json").is_file()):
            candidate = d
    return candidate


class Project:
    def __init__(self, root):
        self.root = root
        self.slns = sorted([*root.glob("*.sln"), *root.glob("*.slnx")])
        self.csprojs = walk_files(root, ["*.csproj", "*.fsproj"])
        self.node_dirs = self._node_dirs()
        self.compose = [root / n for n in COMPOSE_NAMES if (root / n).is_file()]
        self.compose_dev = [p for p in root.glob("*compose*.dev.y*ml")] + [p for p in root.glob("*compose.override.y*ml")]
        self.git = (root / ".git").exists()

    def _node_dirs(self):
        dirs = []
        if (self.root / "package.json").is_file():
            dirs.append(self.root)
        for d in sorted(self.root.iterdir()):
            if d.is_dir() and d.name not in SKIP_DIRS and (d / "package.json").is_file():
                dirs.append(d)
        return dirs

    @property
    def dotnet(self):
        return bool(self.slns or self.csprojs)

    @property
    def node(self):
        return bool(self.node_dirs)

    # .NET

    def sln(self):
        if self.slns:
            return choose(T("Кадом solution?", "Какой solution?", "Which solution?"), self.slns, lambda p: p.name)
        return None

    def build_target(self):
        """What to build/test: the solution, else the only/closest project."""
        sln = self.sln()
        if sln:
            return sln
        return self.pick_csproj(self.csprojs, T("Кадом лоиҳа?", "Какой проект?", "Which project?"))

    def pick_csproj(self, projects, title, name=None):
        if name:
            match = [p for p in projects if name.lower() in p.stem.lower()]
            if not match:
                die(T(f"Лоиҳаи «{name}» ёфт нашуд.", f"Проект «{name}» не найден.", f"No project matching '{name}'."))
            projects = match
        # Inside a project folder: that one.
        cwd = Path.cwd().resolve()
        for p in projects:
            if p.parent == cwd or p.parent in cwd.parents:
                return p
        if not projects:
            die(T("Лоиҳаи .NET ёфт нашуд.", "Проект .NET не найден.", "No .NET project found."))
        return choose(title, projects, lambda p: str(p.relative_to(self.root)))

    def web_projects(self):
        webs = [p for p in self.csprojs if 'Sdk="Microsoft.NET.Sdk.Web"' in _read(p)
                or "<OutputType>Exe</OutputType>" in _read(p)]
        webs = [p for p in webs if not _is_test(p)]
        # Put the usual entry projects first.
        order = (".web", ".api", ".host", ".server", ".app")
        return sorted(webs, key=lambda p: (not p.stem.lower().endswith(order), "Sdk.Web" not in _read(p), p.stem))

    def startup(self, name=None):
        webs = self.web_projects()
        if not webs:
            die(T("Лоиҳаи иҷрошаванда (Web/Exe) ёфт нашуд.", "Нет запускаемого проекта (Web/Exe).",
                  "No runnable (Web/Exe) project found."))
        if not name:
            # Several, but one is clearly the entry point (Farmoish.Web …).
            cwd = Path.cwd().resolve()
            inside = [p for p in webs if p.parent == cwd or p.parent in cwd.parents]
            if inside:
                return inside[0]
            primary = [p for p in webs if p.stem.lower().endswith((".web", ".api", ".host"))]
            if len(primary) == 1:
                return primary[0]
        return self.pick_csproj(webs, T("Кадом лоиҳаро иҷро кунам?", "Какой проект запустить?", "Which project to run?"), name)

    def migrations(self):
        """[(project, context)] from the EF model snapshots."""
        result = []
        for snap in walk_files(self.root, ["*ModelSnapshot.cs"], max_depth=7):
            m = re.search(r"\[DbContext\(typeof\(([\w.]+)\)\)\]", _read(snap))
            proj = _owning_csproj(snap, self.csprojs)
            if proj:
                ctx = m.group(1).split(".")[-1] if m else None
                if (proj, ctx) not in result:
                    result.append((proj, ctx))
        return result

    # Node

    def node_dir(self, name=None):
        dirs = self.node_dirs
        if name:
            dirs = [d for d in dirs if name.lower() in d.name.lower()] or dirs
        cwd = Path.cwd().resolve()
        for d in dirs:
            if d != self.root and (d == cwd or d in cwd.parents):
                return d
        return choose(T("Кадом frontend?", "Какой frontend?", "Which frontend?"), dirs,
                      lambda d: str(d.relative_to(self.root)) if d != self.root else ".")


def _read(path):
    try:
        return Path(path).read_text(errors="ignore")
    except OSError:
        return ""


def _is_test(csproj):
    text = _read(csproj)
    return "Microsoft.NET.Test.Sdk" in text or "<IsTestProject>true" in text


def _owning_csproj(path, csprojs):
    for d in Path(path).parents:
        for p in csprojs:
            if p.parent == d:
                return p
    return None


def project_or_die():
    root = find_root()
    if not root:
        die(T("Дар ин папка лоиҳа ёфт нашуд (.sln, .csproj, package.json, docker compose).",
              "В этой папке нет проекта (.sln, .csproj, package.json, docker compose).",
              "No project here (.sln, .csproj, package.json, docker compose)."))
    return Project(root)


def package_manager(d):
    if (d / "pnpm-lock.yaml").exists() and shutil.which("pnpm"):
        return "pnpm"
    if (d / "yarn.lock").exists() and shutil.which("yarn"):
        return "yarn"
    if ((d / "bun.lockb").exists() or (d / "bun.lock").exists()) and shutil.which("bun"):
        return "bun"
    return "npm"


def node_scripts(d):
    try:
        return json.loads((d / "package.json").read_text()).get("scripts", {})
    except (OSError, ValueError):
        return {}


def node_run(d, *names, extra=()):
    """Run the first package.json script that exists."""
    scripts = node_scripts(d)
    for name in names:
        if name in scripts:
            pm = package_manager(d)
            if not (d / "node_modules").exists():
                node_install(d)
            return run([pm, "run", name, *extra], cwd=d)
    die(T(f"Дар package.json скрипт нест: {' / '.join(names)}",
          f"В package.json нет скрипта: {' / '.join(names)}",
          f"No package.json script: {' / '.join(names)}"))


def node_install(d):
    pm = package_manager(d)
    if pm == "npm":
        run(["npm", "ci" if (d / "package-lock.json").exists() else "install"], cwd=d)
    else:
        run([pm, "install"], cwd=d)


# ---- .NET helpers -------------------------------------------------------------

def aspnet_env():
    return os.environ.get("ASPNETCORE_ENVIRONMENT", "Development")


def check_app_config(startup):
    """Apps that read config.<env>.yaml next to them (like Farmoish) do not
    start without it: offer to create it from config.example.*."""
    d = startup.parent
    examples = sorted(d.glob("config.example.*"))
    if not examples:
        return
    short = {"development": "dev", "production": "prod"}.get(aspnet_env().lower(), aspnet_env().lower())
    example = examples[0]
    target = d / f"config.{short}{example.suffix}"
    if target.exists():
        return
    warn(T(f"{target.name} нест; барнома бе он оғоз намешавад.",
           f"Нет {target.name}; без него приложение не запустится.",
           f"{target.name} is missing; the app will not start without it."))
    if ask(T(f"Аз {example.name} нусха гирам? (баъд қиматҳоро пур кунед)",
             f"Скопировать из {example.name}? (затем заполните значения)",
             f"Copy it from {example.name}? (then fill in the values)")):
        shutil.copyfile(example, target)
        ok(T(f"Сохта шуд: {_short(target)} — пайвасти база ва калидҳоро дар он нависед.",
             f"Создан: {_short(target)} — впишите в него подключение к базе и ключи.",
             f"Created: {_short(target)} — put the database connection and keys in it."))
        if ask(T("Ҳозир дар nvim кушоям?", "Открыть сейчас в nvim?", "Open it in nvim now?"), True):
            run(["nvim", target], check=False)


def target_major(csproj):
    """The .NET major version a project targets (9 for net9.0), also when it
    is set in a Directory.Build.props above it."""
    for f in [csproj, *[d / "Directory.Build.props" for d in csproj.parents]]:
        m = re.search(r"<TargetFrameworks?>\s*net(\d+)\.\d", _read(f))
        if m:
            return int(m.group(1))
        if Path(f).parent == HOME:
            break
    return None


def ensure_runtime(csproj):
    """`dotnet run` builds with the newest SDK but runs on the runtime the
    project targets: install that runtime (and ASP.NET Core for web apps)
    when it is missing, instead of failing after the build."""
    major = target_major(csproj)
    if not major:
        return
    have = set()
    for line in capture(["dotnet", "--list-runtimes"]).splitlines():
        m = re.match(r"(\S+) (\d+)\.", line)
        if m:
            have.add((m.group(1), int(m.group(2))))
    needed = [("Microsoft.NETCore.App", "dotnet-runtime")]
    if 'Sdk="Microsoft.NET.Sdk.Web"' in _read(csproj) or "Microsoft.AspNetCore.App" in _read(csproj):
        needed.append(("Microsoft.AspNetCore.App", "aspnet-runtime"))
    missing = [base for name, base in needed if (name, major) not in have]
    if not missing:
        return
    # The current version is in the Arch repos; older ones are in the AUR.
    repo = re.search(r"Version\s*:\s*(\d+)\.", capture(["pacman", "-Si", "dotnet-runtime"]))
    in_repo = repo and int(repo.group(1)) == major
    pkgs = [base if in_repo else f"{base}-{major}.0-bin" for base in missing]
    warn(T(f"{csproj.stem} ба .NET {major} ниёз дорад, вале он насб нест: {' '.join(pkgs)}",
           f"{csproj.stem} нужен .NET {major}, но он не установлен: {' '.join(pkgs)}",
           f"{csproj.stem} needs .NET {major}, which is not installed: {' '.join(pkgs)}"))
    helper = next((h for h in ("yay", "paru") if shutil.which(h)), None)
    if helper:
        cmd = [helper, "-S", "--needed", *pkgs]
    elif in_repo:
        cmd = ["sudo", "pacman", "-S", "--needed", *pkgs]
    else:
        die(T(f"Аз AUR насб кунед (yay лозим): {' '.join(pkgs)}", f"Установите из AUR (нужен yay): {' '.join(pkgs)}",
              f"Install from the AUR (needs yay): {' '.join(pkgs)}"))
    if ask(T("Ҳозир насб кунам?", "Установить сейчас?", "Install it now?"), True):
        run(cmd)
    else:
        sys.exit(1)


def ef_command(startup):
    """`dotnet ef` from the startup folder: the local tool manifest
    (dotnet-tools.json) above it is used, else a global dotnet-ef."""
    d = startup.parent
    manifest = None
    for p in [d, *d.parents]:
        for f in (p / "dotnet-tools.json", p / ".config" / "dotnet-tools.json"):
            if f.is_file() and "dotnet-ef" in _read(f):
                manifest = f
                break
        if manifest or p == HOME:
            break
    if manifest:
        if capture(["dotnet", "ef", "--version"], cwd=d) == "":
            run(["dotnet", "tool", "restore"], cwd=d)
        return ["dotnet", "ef"]
    if shutil.which("dotnet-ef") or (HOME / ".dotnet/tools/dotnet-ef").exists():
        return ["dotnet", "ef"]
    if ask(T("dotnet-ef насб нест. Глобалӣ насб кунам?", "dotnet-ef не установлен. Установить глобально?",
             "dotnet-ef is not installed. Install it globally?"), True):
        run(["dotnet", "tool", "install", "--global", "dotnet-ef"])
        os.environ["PATH"] += os.pathsep + str(HOME / ".dotnet/tools")
        return ["dotnet", "ef"]
    sys.exit(1)


# ---- Commands -----------------------------------------------------------------

def cmd_info(args):
    root = find_root()
    if not root:
        info(T("Ин ҷо лоиҳа нест. Лоиҳаҳои шумо:", "Здесь нет проекта. Ваши проекты:", "No project here. Your projects:"))
        return cmd_ls([])
    p = Project(root)
    print(_c("1", f"{root.name}") + _c("2", f"  {_short(root)}"))
    if p.git:
        branch = capture(["git", "branch", "--show-current"], cwd=root)
        changes = len([l for l in capture(["git", "status", "--porcelain"], cwd=root).splitlines() if l])
        print(f"  git      {branch}" + (_c("33", f"  ({changes} " + T("тағйир", "изменений", "changes") + ")") if changes else ""))
    if p.slns:
        print(f"  .NET     {', '.join(s.name for s in p.slns)} · {len(p.csprojs)} " + T("лоиҳа", "проектов", "projects"))
    elif p.csprojs:
        print(f"  .NET     {', '.join(c.name for c in p.csprojs[:4])}")
    if p.dotnet:
        webs = p.web_projects()
        if webs:
            print("  run      " + ", ".join(w.stem for w in webs[:3]))
        for proj, ctx in p.migrations():
            print(f"  EF       {proj.stem}" + (f" ({ctx})" if ctx else ""))
    for d in p.node_dirs:
        rel = "." if d == root else d.name
        print(f"  node     {rel} ({package_manager(d)}): " + ", ".join(list(node_scripts(d))[:6]))
    if p.compose or p.compose_dev:
        print("  docker   " + ", ".join(f.name for f in [*p.compose, *p.compose_dev]))
    print()
    print(_c("2", T("Фармонҳо: dev run · build · test · db · up · push · help",
                    "Команды: dev run · build · test · db · up · push · help",
                    "Commands: dev run · build · test · db · up · push · help")))


def cmd_run(args, watch=False):
    p = project_or_die()
    name = args[0] if args else None
    if p.dotnet and not (p.node and name and any(name.lower() in d.name.lower() for d in p.node_dirs)):
        startup = p.startup(name)
        ensure_runtime(startup)
        check_app_config(startup)
        verb = ["watch", "run"] if watch else ["run"]
        # From the project folder, as Rider does: the app finds its config files there.
        return run(["dotnet", *verb, "--project", startup], cwd=startup.parent,
                   env={"ASPNETCORE_ENVIRONMENT": aspnet_env()}, check=False)
    if p.node:
        return node_run(p.node_dir(name), "dev", "start", "serve")
    if p.compose or p.compose_dev:
        return cmd_up(args)
    die(T("Чизи иҷрошаванда ёфт нашуд.", "Нечего запускать.", "Nothing to run here."))


def cmd_build(args):
    p = project_or_die()
    if p.dotnet:
        run(["dotnet", "build", p.build_target()])
    for d in p.node_dirs if not p.dotnet else []:
        node_run(d, "build")


def cmd_test(args):
    p = project_or_die()
    if p.dotnet:
        target = p.build_target()
        for proj in [c for c in p.csprojs if _is_test(c)]:
            ensure_runtime(proj)
        extra = ["--filter", args[0]] if args else []
        run(["dotnet", "test", target, *extra])
    for d in p.node_dirs if not p.dotnet else []:
        node_run(d, "test")


def cmd_setup(args):
    """Restore everything: .NET tools and packages, node_modules."""
    p = project_or_die()
    if p.dotnet:
        for f in walk_files(p.root, ["dotnet-tools.json"], max_depth=3):
            run(["dotnet", "tool", "restore"], cwd=f.parent if f.parent.name != ".config" else f.parent.parent)
        run(["dotnet", "restore", p.build_target()])
    for d in p.node_dirs:
        node_install(d)
    ok(T("Тайёр.", "Готово.", "Done."))


def cmd_clean(args):
    p = project_or_die()
    if p.dotnet:
        run(["dotnet", "clean", p.build_target()])
    for d in p.node_dirs:
        for sub in ("dist", ".vite"):
            if (d / sub).is_dir():
                run(["rm", "-rf", d / sub])


def cmd_format(args):
    p = project_or_die()
    if p.dotnet:
        run(["dotnet", "format", p.build_target()])
    for d in p.node_dirs:
        if "format" in node_scripts(d):
            node_run(d, "format")


def cmd_lint(args):
    p = project_or_die()
    if p.dotnet:
        run(["dotnet", "format", p.build_target(), "--verify-no-changes"], check=False)
    for d in p.node_dirs:
        node_run(d, "lint", "typecheck")


def cmd_outdated(args):
    p = project_or_die()
    if p.dotnet:
        run(["dotnet", "list", p.build_target(), "package", "--outdated"], check=False)
    for d in p.node_dirs:
        run([package_manager(d), "outdated"], cwd=d, check=False)


def cmd_update(args):
    """Get the latest code and everything it needs."""
    p = project_or_die()
    if p.git:
        run(["git", "pull", "--rebase", "--autostash"], cwd=p.root)
    cmd_setup([])
    if p.dotnet and p.migrations() and ask(T("Базаро ҳам то миграцияи охирин нав кунам?",
                                            "Обновить и базу до последней миграции?",
                                            "Also update the database to the latest migration?")):
        cmd_db(["update"])


DB_HELP = T(
    """dev db                 базаро то миграцияи охирин нав кун (ef database update)
dev db add <Ном>       миграцияи нав
dev db remove          миграцияи охиринро бекор кун (агар ба база нарафта бошад)
dev db list            рӯйхати миграцияҳо
dev db to <Ном>        базаро ба миграцияи муайян баргардон / бирасон
dev db sql             скрипти SQL-и ҳамаи миграцияҳо → migrations.sql
dev db drop            базаро нест кун (тасдиқ мепурсад)
dev db new <ном>       базаи нави PostgreSQL сохтан
dev db shell [ном]     psql
dev db ls              рӯйхати базаҳои PostgreSQL""",
    """dev db                 обновить базу до последней миграции (ef database update)
dev db add <Имя>       новая миграция
dev db remove          отменить последнюю миграцию (если не применена)
dev db list            список миграций
dev db to <Имя>        откатить / применить до указанной миграции
dev db sql             SQL-скрипт всех миграций → migrations.sql
dev db drop            удалить базу (с подтверждением)
dev db new <имя>       создать новую базу PostgreSQL
dev db shell [имя]     psql
dev db ls              список баз PostgreSQL""",
    """dev db                 update the database to the latest migration (ef database update)
dev db add <Name>      new migration
dev db remove          undo the last migration (if not applied)
dev db list            list migrations
dev db to <Name>       roll the database back / forward to a migration
dev db sql             SQL script of all migrations → migrations.sql
dev db drop            drop the database (asks first)
dev db new <name>      create a new PostgreSQL database
dev db shell [name]    psql
dev db ls              list PostgreSQL databases""")


def cmd_db(args):
    sub = args[0] if args else "update"
    rest = args[1:]
    # PostgreSQL itself, anywhere.
    if sub in ("shell", "psql"):
        return run(["psql", *(rest[:1])], check=False)
    if sub == "ls":
        return run(["psql", "-l"], check=False)
    if sub == "new":
        if not rest:
            die("dev db new <name>")
        run(["createdb", rest[0]])
        return ok(T(f"База сохта шуд: {rest[0]}  (postgresql:///{rest[0]})",
                    f"База создана: {rest[0]}  (postgresql:///{rest[0]})",
                    f"Database created: {rest[0]}  (postgresql:///{rest[0]})"))
    if sub in ("help", "-h", "--help"):
        return print(DB_HELP)

    # EF Core migrations.
    p = project_or_die()
    if not p.dotnet:
        die(T("Миграцияҳо танҳо барои лоиҳаи .NET (EF Core).", "Миграции только для проекта .NET (EF Core).",
              "Migrations need a .NET (EF Core) project."))
    contexts = p.migrations()
    context_arg = None
    if "--context" in rest:
        i = rest.index("--context")
        context_arg = rest[i + 1] if i + 1 < len(rest) else None
        rest = rest[:i] + rest[i + 2:]
    if context_arg:
        contexts = [c for c in contexts if c[1] and c[1].lower() == context_arg.lower()] or [(None, context_arg)]
    if contexts:
        mproj, ctx = choose(T("Кадом DbContext?", "Какой DbContext?", "Which DbContext?"), contexts,
                            lambda c: f"{c[1]} ({c[0].stem})" if c[0] else c[1])
    else:
        # No migrations yet: the project that defines the DbContext.
        defining = [c for c in p.csprojs if any("DbContext" in _read(f) and ": DbContext" in _read(f)
                                               for f in walk_files(c.parent, ["*.cs"], max_depth=4))]
        mproj, ctx = p.pick_csproj(defining or p.csprojs, T("Миграцияҳо дар кадом лоиҳа?",
                                                             "В каком проекте миграции?",
                                                             "Which project holds the migrations?")), context_arg
    startup = p.startup()
    ensure_runtime(startup)
    check_app_config(startup)
    ef = ef_command(startup)
    common = ["--project", mproj, "--startup-project", startup] + (["--context", ctx] if ctx else [])
    env = {"ASPNETCORE_ENVIRONMENT": aspnet_env()}

    def ef_run(*a):
        return run([*ef, *a, *common], cwd=startup.parent, env=env)

    if sub == "update":
        ef_run("database", "update", *rest[:1])
    elif sub == "to":
        if not rest:
            die("dev db to <Migration>  (0 = " + T("ҳамаашро бекор кун", "откатить всё", "undo all") + ")")
        ef_run("database", "update", rest[0])
    elif sub == "add":
        if not rest:
            die("dev db add <Name>")
        ef_run("migrations", "add", rest[0])
    elif sub == "remove":
        ef_run("migrations", "remove")
    elif sub == "list":
        ef_run("migrations", "list")
    elif sub == "sql":
        out = p.root / "migrations.sql"
        ef_run("migrations", "script", "--idempotent", "--output", out)
        ok(_short(out))
    elif sub == "drop":
        ef_run("database", "drop")
    else:
        print(DB_HELP)
        sys.exit(2)


def _compose_files(p, args):
    """dev up → the dev compose file when there is one; dev up prod → the main one."""
    prod = bool(args) and args[0] in ("prod", "main", "all")
    files = p.compose if (prod or not p.compose_dev) else p.compose_dev
    if not files:
        die(T("docker compose ёфт нашуд.", "docker compose не найден.", "No docker compose file."))
    flags = []
    for f in files:
        flags += ["-f", f.name]
    return flags, (args[1:] if prod else args)


def _docker_ready():
    if capture(["docker", "info", "--format", "{{.ServerVersion}}"]):
        return
    warn(T("Docker кор намекунад. Оғоз: sudo systemctl start docker",
           "Docker не запущен. Запуск: sudo systemctl start docker",
           "Docker is not running. Start it: sudo systemctl start docker"))
    sys.exit(1)


def cmd_up(args):
    p = project_or_die()
    _docker_ready()
    flags, rest = _compose_files(p, args)
    run(["docker", "compose", *flags, "up", "-d", "--build", *rest], cwd=p.root)
    run(["docker", "compose", *flags, "ps"], cwd=p.root, check=False)


def cmd_down(args):
    p = project_or_die()
    _docker_ready()
    flags, rest = _compose_files(p, args)
    run(["docker", "compose", *flags, "down", *rest], cwd=p.root)


def cmd_logs(args):
    p = project_or_die()
    _docker_ready()
    flags, rest = _compose_files(p, args)
    run(["docker", "compose", *flags, "logs", "-f", "--tail", "200", *rest], cwd=p.root, check=False)


def cmd_ps(args):
    p = project_or_die()
    _docker_ready()
    flags, rest = _compose_files(p, args)
    run(["docker", "compose", *flags, "ps", *rest], cwd=p.root, check=False)


# ---- Git ----------------------------------------------------------------------

def git_root():
    root = capture(["git", "rev-parse", "--show-toplevel"])
    if not root:
        die(T("Ин ҷо репозиторияи git нест (git init ё dev clone).",
              "Здесь нет git-репозитория (git init или dev clone).",
              "Not a git repository (git init or dev clone)."))
    return Path(root)


SECRET_RE = re.compile(r"(^|/)(\.env(\..*)?|.*\.pem|.*\.key|id_rsa.*|.*credentials.*\.json|.*service-account.*\.json|"
                       r"config\.(dev|prod|local)\.ya?ml|appsettings\.(Development|Production)\.json)$", re.I)


def _commit_all(root, message):
    status = capture(["git", "status", "--porcelain"], cwd=root)
    if not status:
        return False
    run(["git", "status", "--short"], cwd=root)
    files = [l[3:].split(" -> ")[-1].strip('"') for l in status.splitlines()]
    secrets = [f for f in files if SECRET_RE.search(f)]
    if secrets:
        warn(T("Ин файлҳо монанди сирр (парол/калид) ҳастанд:", "Эти файлы похожи на секреты (пароли/ключи):",
               "These files look like secrets (passwords/keys):") + " " + ", ".join(secrets))
        if not ask(T("Онҳоро ҳам коммит кунам?", "Всё равно закоммитить их?", "Commit them anyway?")):
            die(T("Онҳоро ба .gitignore илова кунед ва боз кӯшиш кунед.",
                  "Добавьте их в .gitignore и повторите.", "Add them to .gitignore and retry."))
    if not message:
        if not sys.stdin.isatty():
            die('dev push "message"')
        try:
            message = input(_c("1;33", "? ") + T("Паёми коммит: ", "Сообщение коммита: ", "Commit message: ")).strip()
        except (EOFError, KeyboardInterrupt):
            print()
            sys.exit(130)
        if not message:
            die(T("Паём холӣ аст.", "Пустое сообщение.", "Empty message."))
    run(["git", "add", "-A"], cwd=root)
    run(["git", "commit", "-m", message], cwd=root)
    return True


def cmd_save(args):
    root = git_root()
    if not _commit_all(root, " ".join(args)):
        info(T("Тағйирот нест.", "Нет изменений.", "Nothing to commit."))


def cmd_push(args):
    root = git_root()
    _commit_all(root, " ".join(args))
    branch = capture(["git", "branch", "--show-current"], cwd=root)
    if not capture(["git", "remote"], cwd=root):
        die(T("Remote нест. Илова кунед: git remote add origin <url>",
              "Нет remote. Добавьте: git remote add origin <url>",
              "No remote. Add one: git remote add origin <url>"))
    upstream = capture(["git", "rev-parse", "--abbrev-ref", "@{u}"], cwd=root)
    if upstream:
        # Bring in teammates' commits first, so the push is not rejected.
        run(["git", "pull", "--rebase", "--autostash"], cwd=root)
        run(["git", "push"], cwd=root)
    else:
        run(["git", "push", "-u", "origin", branch], cwd=root)
    ok(T(f"Фиристода шуд: {branch}", f"Отправлено: {branch}", f"Pushed: {branch}"))


def cmd_pull(args):
    run(["git", "pull", "--rebase", "--autostash"], cwd=git_root())


def cmd_status(args):
    root = git_root()
    run(["git", "status", "-sb"], cwd=root, check=False)
    print()
    run(["git", "log", "--oneline", "--decorate", "-8"], cwd=root, check=False)


def cmd_branch(args):
    root = git_root()
    if not args:
        return run(["git", "branch", "-vv"], cwd=root, check=False)
    exists = capture(["git", "branch", "--list", args[0]], cwd=root) or \
        capture(["git", "ls-remote", "--heads", "origin", args[0]], cwd=root)
    run(["git", "switch", args[0]] if exists else ["git", "switch", "-c", args[0]], cwd=root)


def cmd_log(args):
    run(["git", "log", "--oneline", "--graph", "--decorate", "-20", *args], cwd=git_root(), check=False)


def cmd_clone(args):
    if not args:
        die("dev clone <url | owner/repo> [folder]")
    url = args[0]
    if re.fullmatch(r"[\w.-]+/[\w.-]+", url):
        url = f"https://github.com/{url}.git"
    name = args[1] if len(args) > 1 else re.sub(r"\.git$", "", url.rstrip("/").split("/")[-1].split(":")[-1])
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    dest = PROJECTS_DIR / name
    if dest.exists():
        die(T(f"Аллакай ҳаст: {_short(dest)}", f"Уже есть: {_short(dest)}", f"Already exists: {_short(dest)}"))
    run(["git", "clone", url, dest])
    os.chdir(dest)
    if ask(T("Пакетҳоро ҳозир барқарор кунам (dotnet restore / npm install)?",
             "Восстановить пакеты сейчас (dotnet restore / npm install)?",
             "Restore packages now (dotnet restore / npm install)?"), True):
        cmd_setup([])
    ok(T(f"Тайёр. Гузаштан: p {name}", f"Готово. Перейти: p {name}", f"Ready. Go there: p {name}"))


# ---- New projects -------------------------------------------------------------

NEW_HELP = T(
    """dev new sln <Ном>      solution: src/<Ном>.Api, .Core, .Infrastructure (EF + PostgreSQL), tests
dev new api <Ном>      ASP.NET Core Web API (controllers, Swagger)
dev new lib <Ном>      class library (дар solution бошед → src/ ва ба .sln илова мешавад)
dev new console <Ном>  барномаи console
dev new test <Ном>     лоиҳаи тестҳо (xUnit)
dev new react <Ном>    React + TypeScript (Vite)
dev new vue <Ном>      Vue + TypeScript (Vite)
dev new next <Ном>     Next.js
dev new db <ном>       базаи PostgreSQL""",
    """dev new sln <Имя>      solution: src/<Имя>.Api, .Core, .Infrastructure (EF + PostgreSQL), tests
dev new api <Имя>      ASP.NET Core Web API (контроллеры, Swagger)
dev new lib <Имя>      class library (внутри solution → в src/ и в .sln)
dev new console <Имя>  консольное приложение
dev new test <Имя>     проект тестов (xUnit)
dev new react <Имя>    React + TypeScript (Vite)
dev new vue <Имя>      Vue + TypeScript (Vite)
dev new next <Имя>     Next.js
dev new db <имя>       база PostgreSQL""",
    """dev new sln <Name>     solution: src/<Name>.Api, .Core, .Infrastructure (EF + PostgreSQL), tests
dev new api <Name>     ASP.NET Core Web API (controllers, Swagger)
dev new lib <Name>     class library (inside a solution → src/ and added to the .sln)
dev new console <Name> console app
dev new test <Name>    test project (xUnit)
dev new react <Name>   React + TypeScript (Vite)
dev new vue <Name>     Vue + TypeScript (Vite)
dev new next <Name>    Next.js
dev new db <name>      PostgreSQL database""")


def _new_base():
    """New top-level projects go here; from ~ they go to ~/project."""
    cwd = Path.cwd()
    if cwd == HOME:
        PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
        return PROJECTS_DIR
    return cwd


def _git_init(d):
    if not (d / ".git").exists() and not capture(["git", "rev-parse", "--show-toplevel"], cwd=d):
        run(["git", "init", "-q"], cwd=d)


def cmd_new(args):
    if len(args) < 2:
        print(NEW_HELP)
        sys.exit(0 if args[:1] in (["help"], []) else 2)
    kind, name = args[0], args[1]
    if not re.fullmatch(r"[A-Za-z_][\w.-]*", name):
        die(T("Ном бояд бо ҳарф сар шавад (ҳарф, рақам, . _ -).", "Имя должно начинаться с буквы (буквы, цифры, . _ -).",
              "The name must start with a letter (letters, digits, . _ -)."))
    if kind == "db":
        return cmd_db(["new", name])
    if kind in ("lib", "classlib", "test", "xunit", "console") and find_root() and Project(find_root()).slns:
        return _new_in_solution(kind, name)
    base = _new_base()
    dest = base / name
    if dest.exists():
        die(T(f"Аллакай ҳаст: {_short(dest)}", f"Уже есть: {_short(dest)}", f"Already exists: {_short(dest)}"))

    if kind == "sln":
        _new_solution(dest, name)
    elif kind == "api":
        run(["dotnet", "new", "webapi", "--use-controllers", "-n", name, "-o", dest])
        run(["dotnet", "new", "gitignore"], cwd=dest)
        _git_init(dest)
    elif kind in ("lib", "classlib", "console", "test", "xunit"):
        template = {"lib": "classlib", "test": "xunit"}.get(kind, kind)
        run(["dotnet", "new", template, "-n", name, "-o", dest])
    elif kind in ("react", "vue"):
        run(["npm", "create", "vite@latest", name, "--", "--template", f"{kind}-ts", "--no-interactive"], cwd=base)
        run(["npm", "install"], cwd=dest)
        _git_init(dest)
    elif kind == "next":
        run(["npx", "--yes", "create-next-app@latest", name, "--ts", "--eslint", "--app", "--src-dir",
             "--use-npm", "--yes"], cwd=base)
    else:
        print(NEW_HELP)
        sys.exit(2)
    ok(T(f"Сохта шуд: {_short(dest)}  →  p {name} && dev run",
         f"Создано: {_short(dest)}  →  p {name} && dev run",
         f"Created: {_short(dest)}  →  p {name} && dev run"))


def _new_in_solution(kind, name):
    p = Project(find_root())
    sln = p.sln()
    folder = "tests" if kind in ("test", "xunit") else "src"
    dest = p.root / folder / name
    template = {"lib": "classlib", "test": "xunit"}.get(kind, kind)
    run(["dotnet", "new", template, "-n", name, "-o", dest])
    run(["dotnet", "sln", sln, "add", dest / f"{name}.csproj"])
    ok(T(f"Илова шуд ба {sln.name}: {folder}/{name}", f"Добавлено в {sln.name}: {folder}/{name}",
         f"Added to {sln.name}: {folder}/{name}"))


def _new_solution(dest, name):
    """A clean layered solution: Api → Infrastructure → Core, plus tests."""
    api, core, infra, tests = (f"{name}.Api", f"{name}.Core", f"{name}.Infrastructure", f"{name}.Tests")
    dest.mkdir(parents=True)
    run(["dotnet", "new", "sln", "-n", name], cwd=dest)
    sln = next(iter([*dest.glob("*.slnx"), *dest.glob("*.sln")]))
    run(["dotnet", "new", "webapi", "--use-controllers", "-n", api, "-o", f"src/{api}"], cwd=dest)
    run(["dotnet", "new", "classlib", "-n", core, "-o", f"src/{core}"], cwd=dest)
    run(["dotnet", "new", "classlib", "-n", infra, "-o", f"src/{infra}"], cwd=dest)
    run(["dotnet", "new", "xunit", "-n", tests, "-o", f"tests/{tests}"], cwd=dest)
    for proj in (f"src/{api}/{api}.csproj", f"src/{core}/{core}.csproj", f"src/{infra}/{infra}.csproj",
                 f"tests/{tests}/{tests}.csproj"):
        run(["dotnet", "sln", sln.name, "add", proj], cwd=dest)
    run(["dotnet", "add", f"src/{infra}", "reference", f"src/{core}"], cwd=dest)
    run(["dotnet", "add", f"src/{api}", "reference", f"src/{infra}", f"src/{core}"], cwd=dest)
    run(["dotnet", "add", f"tests/{tests}", "reference", f"src/{core}"], cwd=dest)
    # EF Core + PostgreSQL in Infrastructure, design tools in the Api.
    run(["dotnet", "add", f"src/{infra}", "package", "Npgsql.EntityFrameworkCore.PostgreSQL"], cwd=dest)
    run(["dotnet", "add", f"src/{api}", "package", "Microsoft.EntityFrameworkCore.Design"], cwd=dest)
    run(["dotnet", "new", "tool-manifest"], cwd=dest)
    run(["dotnet", "tool", "install", "dotnet-ef"], cwd=dest)
    run(["dotnet", "new", "gitignore"], cwd=dest)
    run(["dotnet", "new", "editorconfig"], cwd=dest, check=False)
    _git_init(dest)


# ---- Projects list / jump -----------------------------------------------------

def _all_projects():
    if not PROJECTS_DIR.is_dir():
        return []
    return sorted(d for d in PROJECTS_DIR.iterdir() if d.is_dir() and not d.name.startswith("."))


def _kind(d):
    kinds = []
    if _has(d, "*.sln", "*.slnx", "*.csproj", "src/*/*.csproj"):
        kinds.append(".NET")
    if (d / "package.json").is_file():
        kinds.append("node")
    if any((d / n).is_file() for n in COMPOSE_NAMES):
        kinds.append("docker")
    return " ".join(kinds)


def cmd_ls(args):
    projects = _all_projects()
    if not projects:
        info(T(f"Дар {_short(PROJECTS_DIR)} лоиҳа нест. dev clone ё dev new.",
               f"В {_short(PROJECTS_DIR)} нет проектов. dev clone или dev new.",
               f"No projects in {_short(PROJECTS_DIR)}. Use dev clone or dev new."))
        return
    width = max(len(d.name) for d in projects)
    for d in projects:
        branch = capture(["git", "branch", "--show-current"], cwd=d) if (d / ".git").exists() else ""
        print(f"  {d.name.ljust(width)}  {_c('36', _kind(d).ljust(16))} {_c('2', branch)}")


def cmd_path(args):
    """Print a project's folder (the shell function `p` cds into it)."""
    projects = _all_projects()
    if not args:
        print(PROJECTS_DIR)
        return
    q = args[0].lower()
    exact = [d for d in projects if d.name.lower() == q]
    match = exact or [d for d in projects if d.name.lower().startswith(q)] or [d for d in projects if q in d.name.lower()]
    if not match:
        die(T(f"Лоиҳа ёфт нашуд: {args[0]}", f"Проект не найден: {args[0]}", f"No project: {args[0]}"))
    # The menu goes to stderr: stdout is the path the shell function reads.
    if len(match) > 1:
        sys.stdout, real = sys.stderr, sys.stdout
        try:
            chosen = choose(T("Кадом лоиҳа?", "Какой проект?", "Which project?"), match, lambda d: d.name)
        finally:
            sys.stdout = real
    else:
        chosen = match[0]
    print(chosen)


def cmd_open(args):
    p = find_root() or Path.cwd()
    os.chdir(p)
    os.execvp("nvim", ["nvim", "."])


def cmd_lang(args):
    if not args or args[0] not in ("tj", "ru", "en"):
        die("dev lang tj|ru|en")
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    (CONFIG_DIR / "lang").write_text(args[0] + "\n")
    ok(args[0])


HELP = T(
    """dev — фармонҳои кӯтоҳ барои барномасозӣ. Лоиҳаро худаш меёбад (.NET, Node, docker, git).

Лоиҳа
  dev                    чӣ лоиҳа аст ва чӣ дорад
  dev run [ном]          иҷро кун (dotnet run / npm run dev); бисёр бошад, мепурсад
  dev watch [ном]        иҷро бо hot reload (dotnet watch)
  dev build · test       build / тестҳо (dev test <филтр>)
  dev setup              ҳамаи пакетҳо ва асбобҳоро барқарор кун (restore / npm install)
  dev update             git pull + setup (+ база, агар хоҳед)
  dev format · lint      формат / санҷиши код
  dev outdated           пакетҳои кӯҳна
  dev clean              тоза кардани build
  dev open               лоиҳаро дар nvim кушо

База (EF Core / PostgreSQL) — dev db help
  dev db                 базаро нав кун        dev db add <Ном>   миграцияи нав
  dev db remove · list   бекор / рӯйхат        dev db shell       psql

Docker compose
  dev up [prod]          оғоз (dev-файл, агар бошад)   dev down · logs · ps

Git
  dev clone <url|owner/repo>   ба ~/project гирифтан ва setup
  dev push ["паём"]      commit + pull --rebase + push   dev save ["паём"]  танҳо commit
  dev pull · st · log    нав кардан / ҳолат / таърих     dev br [ном]       branch

Нав
  dev new sln|api|lib|console|test|react|vue|next|db <Ном>   — dev new help

Дигар
  dev ls                 ҳамаи лоиҳаҳо дар ~/project
  p <ном>                ба папкаи лоиҳа гузаштан (p core → ~/project/core-v2-main)
  dev lang tj|ru|en      забон""",
    """dev — короткие команды для разработки. Сам находит проект (.NET, Node, docker, git).

Проект
  dev                    что за проект и что в нём есть
  dev run [имя]          запустить (dotnet run / npm run dev); если несколько — спросит
  dev watch [имя]        запуск с hot reload (dotnet watch)
  dev build · test       сборка / тесты (dev test <фильтр>)
  dev setup              восстановить все пакеты и инструменты (restore / npm install)
  dev update             git pull + setup (+ база, если нужно)
  dev format · lint      форматирование / проверка кода
  dev outdated           устаревшие пакеты
  dev clean              очистить сборку
  dev open               открыть проект в nvim

База (EF Core / PostgreSQL) — dev db help
  dev db                 обновить базу        dev db add <Имя>   новая миграция
  dev db remove · list   отменить / список    dev db shell       psql

Docker compose
  dev up [prod]          запуск (dev-файл, если есть)   dev down · logs · ps

Git
  dev clone <url|owner/repo>   склонировать в ~/project и setup
  dev push ["сообщение"] commit + pull --rebase + push   dev save ["сообщение"]  только commit
  dev pull · st · log    обновить / статус / история     dev br [имя]  ветка

Новое
  dev new sln|api|lib|console|test|react|vue|next|db <Имя>   — dev new help

Другое
  dev ls                 все проекты в ~/project
  p <имя>                перейти в папку проекта (p core → ~/project/core-v2-main)
  dev lang tj|ru|en      язык""",
    """dev — short commands for development. It finds the project itself (.NET, Node, docker, git).

Project
  dev                    what this project is and what it has
  dev run [name]         run it (dotnet run / npm run dev); asks when there are several
  dev watch [name]       run with hot reload (dotnet watch)
  dev build · test       build / tests (dev test <filter>)
  dev setup              restore all packages and tools (restore / npm install)
  dev update             git pull + setup (+ the database, if you want)
  dev format · lint      format / check the code
  dev outdated           outdated packages
  dev clean              clean the build
  dev open               open the project in nvim

Database (EF Core / PostgreSQL) — dev db help
  dev db                 update the database   dev db add <Name>  new migration
  dev db remove · list   undo / list           dev db shell       psql

Docker compose
  dev up [prod]          start (the dev file, if any)   dev down · logs · ps

Git
  dev clone <url|owner/repo>   clone into ~/project and set up
  dev push ["message"]   commit + pull --rebase + push   dev save ["message"]  commit only
  dev pull · st · log    update / status / history       dev br [name]  branch

New
  dev new sln|api|lib|console|test|react|vue|next|db <Name>   — dev new help

Other
  dev ls                 all projects in ~/project
  p <name>               go to a project folder (p core → ~/project/core-v2-main)
  dev lang tj|ru|en      language""")


COMMANDS = {
    "info": cmd_info, "run": cmd_run, "watch": lambda a: cmd_run(a, watch=True),
    "build": cmd_build, "b": cmd_build, "test": cmd_test, "t": cmd_test,
    "setup": cmd_setup, "restore": cmd_setup, "install": cmd_setup, "update": cmd_update,
    "clean": cmd_clean, "format": cmd_format, "fmt": cmd_format, "lint": cmd_lint, "outdated": cmd_outdated,
    "db": cmd_db, "up": cmd_up, "down": cmd_down, "logs": cmd_logs, "ps": cmd_ps,
    "clone": cmd_clone, "push": cmd_push, "save": cmd_save, "commit": cmd_save, "pull": cmd_pull,
    "st": cmd_status, "status": cmd_status, "br": cmd_branch, "branch": cmd_branch, "log": cmd_log,
    "new": cmd_new, "ls": cmd_ls, "path": cmd_path, "open": cmd_open, "o": cmd_open, "lang": cmd_lang,
}


def main(argv):
    if not argv:
        return cmd_info([])
    cmd, args = argv[0], argv[1:]
    if cmd in ("help", "-h", "--help"):
        print(HELP)
        return 0
    if cmd == "commands":  # for bash completion
        print(" ".join(sorted(COMMANDS)))
        return 0
    fn = COMMANDS.get(cmd)
    if not fn:
        die(T(f"Фармони номаълум: {cmd}  (dev help)", f"Неизвестная команда: {cmd}  (dev help)",
              f"Unknown command: {cmd}  (dev help)"), 2)
    result = fn(args)
    return result if isinstance(result, int) else 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        print()
        sys.exit(130)
