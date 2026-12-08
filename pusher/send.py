# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
"""Отправляет свежий циферблат на часы по Wi-Fi — для кнопки «Обновить с ПК».

    python -X utf8 pusher/send.py [--watch 192.0.2.10] [--broadcast 192.0.2.255] [--wait 180]

Обычно запускается из push.ps1. На часах: Nocturne Push → «Обновить с ПК» —
часы до двух минут слушают сеть. Скрипт ищет их широковещательным
«NOCTURNE?» (UDP 47613), подключается к порту из ответа и отправляет строку
JSON (пакет, версия, размер, SHA-256, токен) и nocturne.apk из pusher/build/wfp
(их пишет ./gradlew :pusher:validateWatchFace). Часы отвечают «OK …» или «ERR …».

ПК ничего не слушает: всё исходящее, а ответ на широковещательный запрос
брандмауэр Windows пропускает сам — настраивать его не нужно.
Порядок не важен: можно сначала запустить скрипт, потом нажать кнопку на часах.
Широковещательные адреса сети берутся из адресов ПК по правилу /24 (a.b.c.255):
в сети с другой маской (/16, /23) укажи --broadcast явно или --watch <IP часов>.
Ответ принимается только с порта 1024..65535, а при --watch — только с адреса часов.
Только стандартная библиотека.
"""
import argparse
import hashlib
import json
import re
import socket
import sys
import time
from pathlib import Path

PORT = 47613
BUNDLE = Path(__file__).resolve().parent / "build" / "wfp"
REPLY = re.compile(rb"NOCTURNE (\d{1,5})")


def destinations(watch, broadcast=()):
    """Адрес часов, если указан, иначе 255.255.255.255, заданные --broadcast и /24 всех сетей ПК.

    Широковещательный адрес выводится как <ip>.255 — это верно только для маски /24.
    """
    if watch:
        return [watch]
    out = {"255.255.255.255", *broadcast}
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith(("127.", "169.254.")):
                out.add(ip.rsplit(".", 1)[0] + ".255")
    except OSError:
        pass
    return sorted(out)


def find_watch(watch, wait, broadcast=()):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    sock.settimeout(1.0)
    dests = destinations(watch, broadcast)
    expect = None
    if watch:
        try:
            expect = socket.gethostbyname(watch)
        except OSError:
            expect = watch
    deadline = time.monotonic() + wait
    with sock:
        while time.monotonic() < deadline:
            for dest in dests:
                try:
                    sock.sendto(b"NOCTURNE?", (dest, PORT))
                except OSError:
                    pass
            try:
                data, addr = sock.recvfrom(64)
            except socket.timeout:
                continue
            except OSError:
                # Windows: ICMP «порт недоступен» на прошлый sendto приходит как ConnectionResetError
                time.sleep(0.2)
                continue
            m = REPLY.fullmatch(data.strip())
            if not m or not 1024 <= int(m.group(1)) <= 65535:
                continue
            if expect and addr[0] != expect:      # с --watch слушаем только указанные часы
                continue
            return addr[0], int(m.group(1))
    return None


def send(addr, info, apk):
    header = {k: info[k] for k in ("package", "versionCode", "size", "sha256", "token")}
    with socket.create_connection(addr, timeout=10) as conn:
        try:
            conn.sendall(json.dumps(header).encode("utf-8") + b"\n")
            conn.sendall(apk)
        except OSError as e:
            # часы отклонили заголовок и закрыли соединение раньше времени — их ответ
            # «ERR …» всё равно читаем ниже (на Windows он может не дойти)
            print(f"Часы закрыли соединение, не дождавшись конца передачи ({e.__class__.__name__}).")
        conn.settimeout(120)  # часы ставят циферблат и только потом отвечают
        try:
            reply = conn.makefile("r", encoding="utf-8", errors="replace").readline().strip()
        except OSError:
            reply = ""
    if reply.startswith("OK"):
        print(f"Часы: {reply[2:].strip()}")
        return True
    if reply.startswith("ERR"):
        # приложение присылает текст только для своих ошибок; у системных причина — на экране часов
        print(f"Часы: {reply[3:].strip() or 'ошибка, причина — на экране часов'}")
    else:
        print(f"Часы: {reply or 'нет ответа'}")
    return False


def main():
    # stdlib-only: без tools/fsio.py — вывод в UTF-8 независимо от локали консоли
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--watch", help="IP часов — если широковещательные пакеты в сети не ходят")
    ap.add_argument("--broadcast", action="append", default=[], metavar="IP",
                    help="широковещательный адрес сети (например 192.0.2.255), если маска не /24; "
                         "можно повторять")
    ap.add_argument("--wait", type=int, default=180, help="сколько секунд искать часы")
    ap.add_argument("--dir", type=Path, default=BUNDLE, help="каталог с nocturne.json и nocturne.apk")
    args = ap.parse_args()

    manifest = args.dir / "nocturne.json"
    if not manifest.is_file():
        sys.exit(f"Нет {manifest} — сначала: .\\gradlew.bat :pusher:assembleRelease")
    info = json.loads(manifest.read_text(encoding="utf-8"))
    apk = (args.dir / info["apk"]).read_bytes()
    if len(apk) != info["size"] or hashlib.sha256(apk).hexdigest() != str(info["sha256"]).lower():
        sys.exit("nocturne.apk не совпадает с nocturne.json (размер или SHA-256) — пересобери")

    print(f"NOCTURNE // PUSH: {info['package']} v{info['versionCode']} ({len(apk) // 1024} КБ)")
    print("Ищу часы… На часах: Nocturne Push → «Обновить с ПК». Ctrl+C — стоп.")
    try:
        found = find_watch(args.watch, args.wait, args.broadcast)
    except KeyboardInterrupt:
        sys.exit("Стоп.")
    if not found:
        sys.exit("Часы не ответили. Нажми на часах «Обновить с ПК»; часы и ПК должны быть "
                 "в одной сети Wi-Fi (или укажи --watch <IP часов>).")
    print(f"Нашёл часы: {found[0]} — отправляю…")
    try:
        ok = send(found, info, apk)
    except KeyboardInterrupt:
        sys.exit("Стоп.")
    except OSError as e:
        sys.exit(f"Не удалось связаться с часами {found[0]}:{found[1]}: {e}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("Стоп.")
