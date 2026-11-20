"""⭐4: копія sluzhba.py, яка ПЕРЕЖИВАЄ ПЕРЕЗАПУСК. Оригінал sluzhba.py не чіпаю.

Що додано: кожен новий запис (разом з ключем) дописується у файл --fail (по рядку JSON)
і скидається на диск (flush + fsync) ДО того, як служба відповість клієнту. На старті файл
зчитується назад: так відновлюються і журнал, і запам'ятовані ключі. Недописаний останній
рядок (убили посеред запису) відкидається й відрізається від файлу.

    python sluzhba_trivala.py --fail zhurnal.jsonl

Служба «журнал замірів» — приймає заміри по мережі й веде лічильник.

Каркас той самий, що в прикладі 04-19 підручника Tanenbaum & van Steen
(сокет, `recv`, `send`), тільки повідомлення — рядки JSON, по одному на рядок.

Запуск:
    python sluzhba.py                 # слухає 127.0.0.1:50007
    python sluzhba.py --port 50008

Служба навмисно написана **чесно**: вона не втрачає й не дублює нічого сама.
Усе, що зламається на практичній, зламається в мережі між клієнтом і нею.
"""

import argparse
import json
import os
import socket
import threading
import time

HOST = "127.0.0.1"
PORT = 50007


class Zhurnal:
    """Те, що службі треба зберігати. Захищено замком — тема тижня 5."""

    def __init__(self, shliakh=None):
        self.zamiry = []
        self.bacheni_kliuchi = {}          # ключ ідемпотентності -> відповідь
        self.zamok = threading.Lock()
        self.fail = None
        if shliakh:
            self._zchytaty(shliakh)
            self.fail = open(shliakh, "ab")

    def _zchytaty(self, shliakh):
        """Відновити журнал і ключі з файлу; недописаний хвіст відкинути."""
        if not os.path.exists(shliakh):
            return
        with open(shliakh, "rb") as f:
            vmist = f.read()
        dobri = 0                           # скільки байтів файлу цілі
        for ryadok in vmist.splitlines(keepends=True):
            try:
                z = json.loads(ryadok)
            except json.JSONDecodeError:
                break
            if not ryadok.endswith(b"\n"):
                break
            self.zamiry.append(z["zapys"])
            if z["kliuch"] is not None:
                self.bacheni_kliuchi[z["kliuch"]] = {"status": "ok", "vsogo": len(self.zamiry)}
            dobri += len(ryadok)
        if dobri != len(vmist):
            with open(shliakh, "r+b") as f:
                f.truncate(dobri)
            print(f"[служба] відкинуто недописаний хвіст файлу: {len(vmist) - dobri} Б")
        print(f"[служба] відновлено з файлу: {len(self.zamiry)} записів, "
              f"{len(self.bacheni_kliuchi)} ключів")

    def _zapysaty(self, zapys, kliuch):
        if self.fail:
            rjadok = json.dumps({"zapys": zapys, "kliuch": kliuch}, ensure_ascii=False) + "\n"
            self.fail.write(rjadok.encode())
            self.fail.flush()
            os.fsync(self.fail.fileno())

    def dodaty(self, zapys, kliuch=None):
        with self.zamok:
            if kliuch is not None and kliuch in self.bacheni_kliuchi:
                # цей самий запис уже приймали — повертаємо ту саму відповідь
                vidpovid = dict(self.bacheni_kliuchi[kliuch])
                vidpovid["povtor"] = True
                return vidpovid
            self._zapysaty(zapys, kliuch)       # спершу на диск, потім у пам'ять і відповідь
            self.zamiry.append(zapys)
            vidpovid = {"status": "ok", "vsogo": len(self.zamiry), "povtor": False}
            if kliuch is not None:
                self.bacheni_kliuchi[kliuch] = {"status": "ok", "vsogo": len(self.zamiry)}
            return vidpovid

    def stan(self):
        with self.zamok:
            return {"status": "ok", "vsogo": len(self.zamiry),
                    "unikalnyh_kliuchiv": len(self.bacheni_kliuchi)}


def obrobyty_kliyenta(conn, addr, zhurnal, robota_ms):
    conn_file = conn.makefile("rwb")
    try:
        for ryadok in conn_file:
            ryadok = ryadok.strip()
            if not ryadok:
                break
            try:
                zapyt = json.loads(ryadok)
            except json.JSONDecodeError:
                vidpovid = {"status": "pomylka", "chomu": "не JSON"}
            else:
                if zapyt.get("dia") == "stan":
                    vidpovid = zhurnal.stan()
                else:
                    if robota_ms:
                        time.sleep(robota_ms / 1000)      # імітація корисної роботи
                    vidpovid = zhurnal.dodaty(zapyt.get("zapys"), zapyt.get("kliuch"))
            conn_file.write((json.dumps(vidpovid, ensure_ascii=False) + "\n").encode())
            conn_file.flush()
    except (ConnectionResetError, ConnectionAbortedError):
        print(f"[служба] клієнт {addr} обірвав з'єднання")
    finally:
        conn_file.close()
        conn.close()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=PORT)
    p.add_argument("--fail", default=None,
                   help="файл, куди дописувати записи й ключі (без нього — як sluzhba.py)")
    p.add_argument("--robota-ms", type=int, default=0,
                   help="скільки мілісекунд служба «працює» над кожним записом")
    args = p.parse_args()

    zhurnal = Zhurnal(args.fail)
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((HOST, args.port))
    s.listen(8)
    print(f"[служба] слухаю {HOST}:{args.port} — Ctrl+C щоб зупинити")
    try:
        while True:
            conn, addr = s.accept()
            threading.Thread(target=obrobyty_kliyenta,
                             args=(conn, addr, zhurnal, args.robota_ms),
                             daemon=True).start()
    except KeyboardInterrupt:
        print(f"\n[служба] зупинено. Прийнято записів: {zhurnal.stan()['vsogo']}")
    finally:
        s.close()


if __name__ == "__main__":
    main()
