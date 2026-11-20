"""⭐4: перевірка, що sluzhba_trivala.py переживає перезапуск (kill -9).

Сценарій:
  1. службу піднято з порожнім файлом; клієнт шле 5 записів із ключами k0..k4
     (пізніше кожен запис шлеться ще раз із тим самим ключем);
  2. після 3-го запису службу вбито `kill -9` (посеред роботи, без прощання);
  3. службу піднято знову з тим самим файлом;
  4. клієнт повторює ТІ САМІ 5 запитів із ТИМИ САМИМИ ключами.
Очікування: у журналі рівно 5 записів; перші три повернулись із povtor=True (старі не зникли,
дублікатів немає); два останні нові.

    python3 test_perezapusk.py
"""
import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time

DIR = os.path.dirname(os.path.abspath(__file__))
PORT = 50007


def poslaty(zapyt):
    s = socket.create_connection(("127.0.0.1", PORT), timeout=3)
    f = s.makefile("rwb")
    f.write((json.dumps(zapyt) + "\n").encode())
    f.flush()
    r = json.loads(f.readline())
    s.close()
    return r


def pidniaty(fail):
    p = subprocess.Popen([sys.executable, os.path.join(DIR, "sluzhba_trivala.py"), "--fail", fail],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for _ in range(50):
        try:
            socket.create_connection(("127.0.0.1", PORT), timeout=0.2).close()
            return p
        except OSError:
            time.sleep(0.1)
    raise SystemExit("служба не піднялась")


if __name__ == "__main__":
    fail = os.path.join(tempfile.mkdtemp(), "zhurnal.jsonl")
    zapyty = [{"dia": "dodaty", "zapys": {"n": i}, "kliuch": "k%d" % i} for i in range(5)]

    print("== 1. перший запуск, надсилаємо 3 записи з 5")
    p = pidniaty(fail)
    for z in zapyty[:3]:
        print("  ", poslaty(z))
    print("== 2. kill -9 посеред роботи")
    p.send_signal(signal.SIGKILL)
    p.wait()

    print("== 3. другий запуск з тим самим файлом")
    p = pidniaty(fail)
    print("   стан після старту:", poslaty({"dia": "stan"}))
    print("== 4. повторюємо ті самі 5 запитів із тими самими ключами")
    vidpovidi = [poslaty(z) for z in zapyty]
    for z, v in zip(zapyty, vidpovidi):
        print("  ", z["kliuch"], v)
    stan = poslaty({"dia": "stan"})
    print("   стан наприкінці:", stan)
    p.send_signal(signal.SIGKILL)
    p.wait()

    povtory = [v.get("povtor") for v in vidpovidi]
    ok = stan["vsogo"] == 5 and stan["unikalnyh_kliuchiv"] == 5 and povtory == [True, True, True, False, False]
    print("\nРЕЗУЛЬТАТ:", "✔ дублікатів немає, старі записи не зникли" if ok else "❌ щось не так")
    print("рядків у файлі:", sum(1 for _ in open(fail, "rb")))
    sys.exit(0 if ok else 1)
