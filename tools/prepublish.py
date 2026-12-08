# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
# Required Notice: Original project: https://github.com/therudywolf/nocturne-watch
"""Проверка перед публикацией: в дерево, которое уйдёт в открытый репозиторий, не попало лишнее.

    python -X utf8 tools/prepublish.py                 # то же, что --check
    python -X utf8 tools/prepublish.py --check
    python -X utf8 tools/prepublish.py --export DIR    # выгрузить публикуемые файлы в DIR и проверить копию

Публикуемые файлы — то, что git видит как отслеживаемое и новое неигнорируемое
(git ls-files -co --exclude-standard), за вычетом путей с атрибутом export-ignore.

Проверки (код выхода 1 при любой находке):
  * на месте обязательные файлы: LICENSE, NOTICE, README.md и README.ru.md, SECURITY.md, CONTRIBUTING.md,
    CHANGELOG.md, docs/STATUS.md, .gitignore, .gitleaks.toml, .pre-commit-config.yaml;
  * в текстовых файлах (UTF-8 и UTF-16) нет адресов частных и локальных сетей (кроме диапазонов
    для документации), домашних каталогов настоящих пользователей и строк из .prepublish-denylist;
    тот же список сверяется с путями файлов;
  * в PNG есть только блоки, нужные картинке: нет текста, EXIF, времени правки, профиля, подписи
    C2PA (блок caBX) и данных после конца файла; в других картинках нет EXIF, комментария и профиля;
    в прочих бинарных файлах нет строк c2pa;
  * двоичный файл неизвестного типа — находка: его некому проверить;
  * в списке нет APK, хранилищ ключей и local.properties;
  * gitleaks (если он есть в PATH) не находит секретов.

.prepublish-denylist — по одному регулярному выражению в строке, # — комментарий. Файл необязательный
и лежит вне git: в нём собственные строки владельца (имена серверов, адреса, старые имена). Совпадения
по нему печатаются без самого текста, чтобы не вынести строку в журнал.

Скрипт ничего не публикует: не вызывает git init, commit, push и не ходит в сеть.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fsio  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DENYLIST = ROOT / ".prepublish-denylist"

REQUIRED = [
    "LICENSE", "NOTICE", "README.md", "README.ru.md", "SECURITY.md", "CONTRIBUTING.md", "CHANGELOG.md",
    "docs/STATUS.md", ".gitignore", ".gitleaks.toml", ".pre-commit-config.yaml",
]

# Файлы, которым нечего делать в публикации. Сравнение по имени (нижний регистр) и по расширению.
FORBIDDEN_NAMES = {"local.properties", "keystore.properties"}
FORBIDDEN_SUFFIXES = {".apk", ".aab", ".jks", ".keystore", ".p12", ".pfx"}

# Что читать как бинарное без разбора на строки
BINARY_SUFFIXES = {".png", ".ttf", ".jar", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".zip"}

# Адреса, которые не маршрутизируются в интернете: частные сети (RFC 1918), общий диапазон
# провайдеров и VPN (RFC 6598), адреса канала (RFC 3927). Диапазоны для документации
# (RFC 5737: 192.0.2.0/24, 198.51.100.0/24, 203.0.113.0/24) сюда не входят и под правило не попадают.
LAN_RE = re.compile(
    r"(?<![\d.])(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
    r"|192\.168\.\d{1,3}\.\d{1,3}"
    r"|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}"
    r"|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3}"
    r"|169\.254\.\d{1,3}\.\d{1,3})(?!\d|\.\d)"
)
# IPv6: уникальные локальные адреса (RFC 4193) и адреса канала (RFC 4291)
LAN6_RE = re.compile(r"(?<![\w:])(?:f[cd][0-9a-f]{2}|fe[89ab][0-9a-f])(?::[0-9a-f]{0,4}){2,7}(?![\w:])", re.IGNORECASE)

# Домашний каталог в Windows, в Unix и в записи Git Bash и WSL (диск как каталог: /c/…, /mnt/c/…);
# имя пользователя — первая группа.
HOME_WIN_RE = re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/]{1,2}Users[\\/]{1,2}([^\\/\s\"'<>:*?|]+)", re.IGNORECASE)
HOME_NIX_RE = re.compile(r"(?<![\w.~])/(?:home|Users)/([A-Za-z0-9._-]+)")
HOME_MSYS_RE = re.compile(r"(?<![\w.~])/(?:mnt/)?[A-Za-z]/Users/([^/\s\"'<>:*?|]+)", re.IGNORECASE)
C2PA_MARKS = (b"caBX", b"c2pa", b"C2PA", b"jumb")
# Блоки PNG, которые нужны картинке. Всё остальное (tEXt, iTXt, zTXt, eXIf, tIME, iCCP, caBX и
# любые незнакомые) — метаданные: время правки, имя программы, профиль устройства, подпись C2PA.
PNG_CHUNKS = {b"IHDR", b"PLTE", b"IDAT", b"IEND", b"tRNS", b"gAMA", b"sRGB", b"cHRM", b"pHYs", b"sBIT", b"bKGD"}
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
OTHER_IMAGES = {".jpg", ".jpeg", ".gif", ".webp", ".ico"}

# Имена-заглушки и служебные каталоги: это не «настоящий пользователь»
HOME_PLACEHOLDERS = {
    "user", "username", "you", "your", "yourname", "name", "me", "runner", "public", "default",
    "all", "shared", "example", "ci", "build", "<user>",
}


def git_lines(*args: str, stdin: bytes | None = None) -> list[str]:
    """Вывод git, разделённый NUL (аргумент -z), как список строк."""
    r = subprocess.run(["git", *args], cwd=ROOT, input=stdin, capture_output=True, check=False)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode('utf-8', 'replace').strip()}")
    return [p.decode("utf-8") for p in r.stdout.split(b"\0") if p]


def publishable_files() -> list[str]:
    """Пути (через /) файлов, которые git опубликовал бы, без export-ignore."""
    names = sorted(set(git_lines("ls-files", "-co", "--exclude-standard", "-z")))
    names = [n for n in names if (ROOT / n).is_file()]
    if not names:
        return []
    out = git_lines("check-attr", "-z", "--stdin", "export-ignore", stdin="\0".join(names).encode("utf-8") + b"\0")
    ignored = set()
    for i in range(0, len(out) - 2, 3):  # путь, атрибут, значение
        if out[i + 2] == "set":
            ignored.add(out[i])
    return [n for n in names if n not in ignored]


def load_denylist() -> list[tuple[int, re.Pattern[str]]]:
    if not DENYLIST.is_file():
        return []
    rules = []
    for no, line in enumerate(DENYLIST.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            rules.append((no, re.compile(line, re.IGNORECASE)))
        except re.error as e:
            sys.exit(f"{DENYLIST.name}:{no}: неверное регулярное выражение ({e})")
    return rules


def read_text(path: Path) -> str | None:
    """Текст файла или None, если это не текст. UTF-16 читается по метке порядка байтов: так пишет
    Out-File в Windows PowerShell 5, и без этого такой файл выглядел бы двоичным и не проверялся."""
    data = path.read_bytes()
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace")
    if b"\0" in data[:8192]:
        return None
    return data.decode("utf-8-sig", errors="replace")


class Report:
    def __init__(self) -> None:
        self.hits: list[str] = []

    def add(self, where: str, rule: str, text: str | None = None) -> None:
        # текст находки — только у общих правил; по denylist печатаем лишь имя правила
        self.hits.append(f"{where}  [{rule}]" + (f"  {text}" if text is not None else ""))


def check_text(rel: str, text: str, deny: list[tuple[int, re.Pattern[str]]], rep: Report) -> None:
    for no, line in enumerate(text.splitlines(), 1):
        for rx in (LAN_RE, LAN6_RE):
            for m in rx.finditer(line):
                rep.add(f"{rel}:{no}", "private-lan-ip", m.group(0))
        for rx in (HOME_WIN_RE, HOME_NIX_RE, HOME_MSYS_RE):
            for m in rx.finditer(line):
                if m.group(1).lower() not in HOME_PLACEHOLDERS and not m.group(1).startswith(("%", "$", "{")):
                    rep.add(f"{rel}:{no}", "home-dir", m.group(0))
        for rule_no, rx in deny:
            if rx.search(line):
                rep.add(f"{rel}:{no}", f"denylist:{rule_no}")


def check_png(rel: str, data: bytes, rep: Report) -> None:
    """Разбор блоков PNG: допускаются только нужные картинке, после IEND не должно быть ничего."""
    if not data.startswith(PNG_SIGNATURE):
        rep.add(rel, "png-unreadable", "нет подписи PNG")
        return
    pos, extra, ended = len(PNG_SIGNATURE), set(), False
    while pos + 12 <= len(data):
        length = int.from_bytes(data[pos:pos + 4], "big")
        kind = data[pos + 4:pos + 8]
        if kind not in PNG_CHUNKS:
            extra.add(kind.decode("latin-1"))
        pos += 12 + length
        if kind == b"IEND":
            ended = True
            break
    if extra:
        rep.add(rel, "png-metadata", "блоки: " + ", ".join(sorted(extra)))
    if not ended:
        rep.add(rel, "png-unreadable", "нет блока IEND")
    elif pos != len(data):
        rep.add(rel, "png-trailing-data", f"{len(data) - pos} байт после IEND")


def check_image(rel: str, path: Path, rep: Report) -> None:
    """JPEG, WebP, GIF, ICO: EXIF (в нём бывают координаты съёмки), комментарий, цветовой профиль."""
    try:
        from PIL import Image
    except ImportError:
        sys.exit("Нужен Pillow для проверки картинок: pip install -r requirements.txt")
    try:
        with Image.open(path) as im:
            found = [name for name, present in (
                ("EXIF", len(im.getexif()) or "exif" in im.info),
                ("комментарий", "comment" in im.info),
                ("цветовой профиль", "icc_profile" in im.info),
            ) if present]
            if found:
                rep.add(rel, "image-metadata", ", ".join(found))
    except Exception as e:  # noqa: BLE001 - битый файл тоже находка
        rep.add(rel, "image-unreadable", str(e))


def run_checks(base: Path, files: list[str]) -> Report:
    """Все проверки по списку файлов, лежащих под base (репозиторий или выгрузка)."""
    rep = Report()
    have = set(files)
    for name in REQUIRED:
        if name not in have:
            rep.add(name, "required-file-missing")
    deny = load_denylist()
    for rel in files:
        path = base / rel
        low = Path(rel).name.lower()
        if low in FORBIDDEN_NAMES or path.suffix.lower() in FORBIDDEN_SUFFIXES:
            rep.add(rel, "forbidden-file")
            continue
        for rule_no, rx in deny:
            if rx.search(rel):
                rep.add(rel, f"denylist:{rule_no}", "в пути файла")
        suffix = path.suffix.lower()
        if suffix == ".png":
            check_png(rel, path.read_bytes(), rep)    # подпись C2PA в PNG — блок caBX, его ловит разбор блоков
        elif suffix in BINARY_SUFFIXES:
            data = path.read_bytes()
            marks = [m.decode() for m in C2PA_MARKS if m in data]
            if marks:
                rep.add(rel, "c2pa", "метки: " + ", ".join(marks))
            if suffix in OTHER_IMAGES:
                check_image(rel, path, rep)
        else:
            text = read_text(path)
            if text is None:
                # не молчим: двоичный файл неизвестного типа никто не проверил
                rep.add(rel, "not-scanned", "двоичный файл неизвестного типа")
            else:
                check_text(rel, text, deny, rep)
    return rep


def run_gitleaks(directory: Path) -> tuple[bool, str]:
    """(чисто, вердикт). Без gitleaks в PATH проверка пропускается и чистой не считается проваленной."""
    exe = shutil.which("gitleaks")
    if not exe:
        return True, "gitleaks not found, skipped"
    cmd = [exe, "dir", str(directory), "--redact", "--no-banner"]
    if (ROOT / ".gitleaks.toml").is_file():
        cmd += ["--config", str(ROOT / ".gitleaks.toml")]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    tail = (r.stdout + r.stderr).strip().splitlines()
    if r.returncode == 0:
        return True, "gitleaks: секретов не найдено"
    verdict = "gitleaks: найдены секреты" if r.returncode == 1 else f"gitleaks: ошибка запуска (код {r.returncode})"
    return False, verdict + ("\n" + "\n".join("  " + t for t in tail[-30:]) if tail else "")


def copy_files(files: list[str], dest: Path) -> None:
    for rel in files:
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, target)


def report_and_exit_code(rep: Report, leaks_ok: bool, leaks_msg: str, count: int) -> int:
    print(f"Файлов к публикации: {count}")
    for hit in rep.hits:
        print(hit)
    print(leaks_msg)
    if rep.hits or not leaks_ok:
        print(f"\nНАХОДОК: {len(rep.hits)}" + ("" if leaks_ok else " (и gitleaks)") + ". Публиковать рано.")
        return 1
    print("\nНаходок нет.")
    return 0


def cmd_check() -> int:
    files = publishable_files()
    rep = run_checks(ROOT, files)
    with tempfile.TemporaryDirectory(prefix="prepublish-") as tmp:
        # gitleaks смотрит только публикуемые файлы, а не всё рабочее дерево (tools/out и прочее игнорируемое)
        copy_files(files, Path(tmp))
        leaks_ok, leaks_msg = run_gitleaks(Path(tmp))
    return report_and_exit_code(rep, leaks_ok, leaks_msg, len(files))


def cmd_export(dest: Path) -> int:
    dest = dest.resolve()
    if dest.exists() and (not dest.is_dir() or any(dest.iterdir())):
        print(f"{dest}: каталог должен не существовать или быть пустым", file=sys.stderr)
        return 2
    try:
        dest.relative_to(ROOT)
    except ValueError:
        pass
    else:
        rel = dest.relative_to(ROOT).as_posix()
        probe = subprocess.run(["git", "check-ignore", "-q", rel + "/x"], cwd=ROOT, check=False)
        if probe.returncode != 0:
            print(f"{dest}: каталог внутри репозитория и не игнорируется git; выберите другой", file=sys.stderr)
            return 2
    files = publishable_files()
    copy_files(files, dest)
    print(f"Скопировано файлов: {len(files)} -> {dest}")
    copied = sorted(p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file())
    rep = run_checks(dest, copied)
    leaks_ok, leaks_msg = run_gitleaks(dest)
    code = report_and_exit_code(rep, leaks_ok, leaks_msg, len(copied))
    print(
        "\nДальше руками (скрипт ничего из этого не запускает):\n"
        "  1. Создайте новый пустой репозиторий на GitHub (без README и лицензии).\n"
        f"  2. cd {dest}\n"
        "  3. git init -b main\n"
        "  4. git add . && git update-index --chmod=+x gradlew\n"
        "  5. git commit -m \"Initial public release\"\n"
        "  6. git remote add origin <URL нового репозитория> && git push -u origin main\n"
        "  7. В настройках репозитория: приватные сообщения об уязвимостях, secret scanning и push protection,\n"
        "     Dependabot."
    )
    if code:
        print("Выгрузка не прошла проверку: исправьте исходники и выгрузите заново в пустой каталог.")
    return code


def main() -> int:
    fsio.utf8_stdio()
    ap = argparse.ArgumentParser(description="Проверка дерева перед публикацией")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true", help="проверить публикуемые файлы (по умолчанию)")
    g.add_argument("--export", metavar="DIR", help="выгрузить публикуемые файлы в DIR и проверить копию")
    args = ap.parse_args()
    if args.export:
        return cmd_export(Path(args.export))
    return cmd_check()


if __name__ == "__main__":
    sys.exit(main())
