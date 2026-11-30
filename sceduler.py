"""Implementasi dan Analisis Algoritma CPU Scheduling FCFS, SJF, dan Round Robin pada Sistem Operasi Linux."""

import argparse
import json
import re
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from statistics import mean

SCENARIOS = {
    "A": [("P1", 0, 7), ("P2", 0, 4), ("P3", 0, 1), ("P4", 0, 3)],
    "B": [("P1", 0, 7), ("P2", 1, 4), ("P3", 2, 1), ("P4", 3, 3)],
    "C": [("P1", 2, 3), ("P2", 8, 2), ("P3", 8, 1)],
}

POLICIES = ("FCFS", "SJF", "RR")
MAX_PROCESSES = 24
MAX_TIME = 10000
MAX_SEGMENTS = 2000


def simulate(processes, policy, quantum):
    arrival_order = iter(sorted(processes, key=lambda row: row[1]))
    pending = next(arrival_order, None)
    ready = deque()
    remaining = {pid: burst for pid, _, burst in processes}
    first, finish, timeline = {}, {}, []
    clock = 0

    while pending is not None or ready:
        if not ready and pending is not None and clock < pending[1]:
            timeline.append(("IDLE", clock, pending[1]))
            clock = pending[1]
        while pending is not None and pending[1] <= clock:
            ready.append(pending)
            pending = next(arrival_order, None)

        if policy == "SJF":
            chosen = min(ready, key=lambda row: row[2])
            ready.remove(chosen)
        else:
            chosen = ready.popleft()

        pid, _, _ = chosen
        first.setdefault(pid, clock)
        duration = remaining[pid]
        if policy == "RR":
            duration = min(duration, quantum)
        timeline.append((pid, clock, clock + duration))
        clock += duration
        remaining[pid] -= duration

        # Masukkan proses yang baru tiba sebelum mengantrekan ulang giliran RR.
        while pending is not None and pending[1] <= clock:
            ready.append(pending)
            pending = next(arrival_order, None)
        if remaining[pid]:
            ready.append(chosen)
        else:
            finish[pid] = clock

    metrics = []
    for pid, arrival, burst in processes:
        turnaround = finish[pid] - arrival
        waiting = turnaround - burst
        response = first[pid] - arrival
        metrics.append((pid, waiting, turnaround, response))
    return timeline, metrics


def compare(processes, quantum):
    results = {}
    for policy in POLICIES:
        timeline, metrics = simulate(processes, policy, quantum)
        averages = [mean(row[column] for row in metrics) for column in (1, 2, 3)]
        results[policy] = {
            "timeline": timeline,
            "metrics": metrics,
            "averages": averages,
        }
    return results


def validate(payload):
    if not isinstance(payload, dict):
        raise ValueError("Masukan simulasi harus berupa objek.")
    quantum = payload.get("quantum")
    if type(quantum) is not int or not 1 <= quantum <= MAX_TIME:
        raise ValueError(f"Kuantum RR harus bilangan bulat 1–{MAX_TIME}.")
    rows = payload.get("processes")
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_PROCESSES:
        raise ValueError(f"Masukkan 1–{MAX_PROCESSES} proses.")
    processes = []
    seen = set()
    for index, row in enumerate(rows, 1):
        if not isinstance(row, list) or len(row) != 3:
            raise ValueError(f"Data proses pada baris {index} belum lengkap.")
        pid, arrival, burst = row
        if not isinstance(pid, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,12}", pid):
            raise ValueError(f"ID pada baris {index} harus terdiri dari 1–12 huruf, angka, - atau _.")
        key = pid.upper()
        if key == "IDLE" or key in seen:
            raise ValueError(f"ID {pid} harus unik dan IDLE dicadangkan.")
        if type(arrival) is not int or not 0 <= arrival <= MAX_TIME:
            raise ValueError(f"Waktu tiba {pid} harus bilangan bulat 0–{MAX_TIME}.")
        if type(burst) is not int or not 1 <= burst <= MAX_TIME:
            raise ValueError(f"Durasi CPU {pid} harus bilangan bulat 1–{MAX_TIME}.")
        seen.add(key)
        processes.append((pid, arrival, burst))
    if sum((burst + quantum - 1) // quantum for _, _, burst in processes) > MAX_SEGMENTS:
        raise ValueError("Terlalu banyak giliran RR untuk ditampilkan. Naikkan kuantum atau kurangi durasi CPU.")
    return processes, quantum


def print_comparison(scenario, quantum):
    print(f"Skenario {scenario}, kuantum RR = {quantum}")
    for policy, result in compare(SCENARIOS[scenario], quantum).items():
        timeline, metrics = result["timeline"], result["metrics"]
        spans = (f"{pid}[{a}-{b}]" for pid, a, b in timeline)
        print(f"\n{policy}: " + " | ".join(spans))
        print("PID   Waiting   Turnaround   Response")
        for pid, waiting, turnaround, response in metrics:
            print(f"{pid:4} {waiting:8} {turnaround:12} {response:10}")
        for label, average in zip(("W", "T", "R"), result["averages"]):
            print(f"Rata-rata {label} = {average:.2f}")


PAGE = r"""<!doctype html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Simulasi Penjadwalan CPU</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Outfit:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<style>
:root { font: 15px/1.55 "Outfit", Inter, system-ui, -apple-system, sans-serif; color: #14163c; background: #fcebe0; color-scheme: light;
  --navy: #14163c; --soft: #5b5f7d; --blue: #2f55e0; --orange: #f26a1b; --line: #f1ded0; --peach: #fff7f0; --lav: #dfe4ff; }
* { box-sizing: border-box; }
[hidden] { display: none !important; }
body { margin: 0; min-height: 100vh; }
body::before, body::after { content: ""; position: fixed; z-index: -1; border-radius: 50%; pointer-events: none; }
body::before { width: 420px; height: 420px; right: -130px; top: -140px; background: #ffd5bb; opacity: .65; }
body::after { width: 340px; height: 340px; left: -120px; bottom: -120px; background: #dcd9ff; opacity: .7; }
h1, h2, h3, p { margin: 0; }
h2 { display: flex; align-items: center; gap: 12px; font-size: 1.3rem; font-weight: 700; letter-spacing: -.01em; color: var(--navy); }
h2::before { content: ""; width: 12px; height: 12px; border-radius: 50%; background: var(--orange); box-shadow: 0 0 0 4px #ffe3d1; flex-shrink: 0; }
h3 { font-size: .95rem; font-weight: 600; }
button, input { font: inherit; }
button { cursor: pointer; min-height: 44px; padding: 8px 20px; border: 1px solid #ecd9ca; border-radius: 999px; background: #fff; color: var(--navy); font-weight: 600; box-shadow: 0 4px 12px -6px #5b3a2a33; transition: background-color .15s, border-color .15s, color .15s, box-shadow .15s, transform .15s; }
button:hover:enabled { background: var(--peach); border-color: #e6c3a8; box-shadow: 0 8px 18px -8px #5b3a2a4d; transform: translateY(-1px); }
button:active:enabled { transform: none; }
button:disabled { opacity: .45; cursor: default; box-shadow: none; }
input { width: 100%; min-width: 0; min-height: 42px; padding: 6px 14px; border: 1px solid #ecd9ca; border-radius: 14px; background: #fff; color: inherit; transition: border-color .15s, box-shadow .15s; }
input:focus { border-color: var(--blue); box-shadow: 0 0 0 4px #2f55e022; outline: none; }
input[type=range] { min-height: 28px; padding: 0; margin: 14px 0 4px; border: 0; background: none; accent-color: var(--orange); cursor: pointer; box-shadow: none; }
:focus-visible { outline: 2px solid var(--blue); outline-offset: 2px; }

/* Hero */
header { position: relative; padding: 28px 28px 0; }
.head { position: relative; overflow: hidden; max-width: 1120px; margin: 0 auto; padding: 44px 48px; border-radius: 32px; background: #fff; border: 1px solid #f6e4d6; box-shadow: 0 30px 60px -30px #b4531a40; }
.head::before, .head::after { content: ""; position: absolute; border-radius: 50%; pointer-events: none; }
.head::before { width: 240px; height: 240px; right: -50px; top: -70px; background: linear-gradient(135deg, #ffb27d, #ff7a2f); opacity: .9; }
.head::after { width: 130px; height: 130px; right: 150px; bottom: -60px; background: #dcd9ff; }
.head > * { position: relative; z-index: 1; }
h1 { max-width: 640px; font-size: clamp(2rem, 4.4vw, 3.1rem); font-weight: 700; line-height: 1.12; letter-spacing: -.025em; color: var(--navy); }
.hl { color: var(--orange); }
header p { max-width: 560px; color: var(--soft); margin-top: 12px; font-size: 1.02rem; }
main { position: relative; max-width: 1176px; margin: 28px auto 0; padding: 0 28px 72px; display: flex; flex-direction: column; gap: 28px; }
.card { position: relative; background: #fff; border: 1px solid #f6e4d6; border-radius: 28px; padding: 30px 32px; box-shadow: 0 24px 50px -28px #b4531a45; min-width: 0; }
.card::before, .card::after { content: ""; position: absolute; width: 56px; height: 56px; pointer-events: none; border: 3px solid; }
.card::before { top: -1px; left: -1px; border-color: var(--blue) transparent transparent var(--blue); border-radius: 28px 0 0 0; }
.card::after { right: -1px; bottom: -1px; border-color: transparent var(--orange) var(--orange) transparent; border-radius: 0 0 28px 0; }
.stack { display: flex; flex-direction: column; gap: 28px; min-width: 0; }
.muted { color: var(--soft); font-size: .88rem; line-height: 1.5; }
h2 + .muted { margin-top: 6px; }

/* Data proses */
#form { display: grid; grid-template-columns: minmax(0, 1fr) 308px; grid-template-rows: auto auto auto auto 1fr; column-gap: 32px; row-gap: 14px; margin-top: 20px; align-items: start; }
.presets { grid-column: 1 / -1; grid-row: 1; display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; padding-bottom: 20px; border-bottom: 1px solid var(--line); }
.presets button { position: relative; display: flex; flex-direction: column; justify-content: flex-start; text-align: left; border: 1px solid transparent; border-radius: 20px; padding: 14px 18px; line-height: 1.35; box-shadow: none; }
.presets button:nth-child(1) { background: #eef1ff; }
.presets button:nth-child(2) { background: #fff0e3; }
.presets button:nth-child(3) { background: #e8f7ee; }
.presets button:nth-child(4) { background: #fdebf3; }
.presets button:hover:enabled { border-color: #14163c26; }
.presets small { display: block; margin-top: 3px; font-weight: 400; color: var(--soft); font-size: .8rem; }
.presets button[aria-pressed=true] { border-color: var(--blue); box-shadow: 0 0 0 2px var(--blue), 0 14px 26px -14px #2f55e08c; }
.presets button[aria-pressed=true] small { color: var(--blue); }
.row { display: grid; grid-template-columns: minmax(88px, 1.1fr) repeat(2, minmax(0, 1fr)) 40px; gap: 10px; align-items: center; }
.row.labels { grid-column: 1; grid-row: 2; margin: 0 0 -6px; padding: 0 9px 0 19px; font-size: .76rem; font-weight: 700; text-transform: uppercase; letter-spacing: .05em; color: var(--soft); }
#processes { grid-column: 1; grid-row: 3 / 6; display: flex; flex-direction: column; gap: 10px; }
#processes .row { padding: 8px 10px 8px 14px; border: 1px solid var(--line); border-left: 6px solid var(--c); border-radius: 18px; background: var(--peach); transition: border-color .15s, background-color .15s; }
#processes .row:focus-within { background: #fff; border-color: #e6c3a8; border-left-color: var(--c); }
#processes .row input:first-child { font-weight: 700; color: var(--navy); }
.row button { min-height: 38px; height: 38px; width: 38px; padding: 0; border: 1px solid var(--line); border-radius: 50%; background: #fff; color: var(--soft); font-size: 1.15rem; box-shadow: none; transform: none; }
.row button:hover:enabled { background: #ffe5e5; border-color: #f5a5a5; color: #b91c1c; transform: none; }
.quantum { grid-column: 2; grid-row: 3; display: flex; justify-content: space-between; align-items: center; gap: 12px; padding: 14px 18px; border: 1px solid #ffd9bd; border-radius: 22px; background: linear-gradient(135deg, #fff1e6, #ffe6d3); font-weight: 600; font-size: .92rem; color: var(--navy); }
.quantum input { width: 92px; background: #fff; font-weight: 700; text-align: center; }
.actions { grid-column: 2; grid-row: 4; display: flex; flex-direction: column; gap: 10px; }
.primary { background: linear-gradient(180deg, #4a6cf0 0%, var(--blue) 100%); color: #fff; border-color: var(--blue); box-shadow: 0 14px 24px -10px #2f55e0b3; }
.primary:hover:enabled { background: linear-gradient(180deg, #3f62ea 0%, #2546c9 100%); border-color: #2546c9; box-shadow: 0 18px 28px -10px #2f55e0cc; }
#form > .muted { grid-column: 2; grid-row: 5; margin-top: 0 !important; padding: 12px 16px; border-radius: 18px; background: #f4f6ff; border: 1px dashed #b9c4ff; font-size: .82rem; color: var(--soft); }
#status { margin-top: 16px; }
#status:empty { display: none; }
#status.error { padding: 12px 18px; border-radius: 16px; border: 1px solid #fecaca; background: #fff1f1; color: #991b1b; font-weight: 600; font-size: .875rem; }

/* Simulator */
.player { background: linear-gradient(160deg, #f4f6ff 0%, #fff7f0 100%); border-color: var(--lav); }
.player::before { border-color: var(--orange) transparent transparent var(--orange); }
.player::after { border-color: transparent var(--blue) var(--blue) transparent; }
.top { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 16px; }
.tabs { display: flex; flex-wrap: wrap; gap: 4px; padding: 5px; border-radius: 999px; background: #fff; border: 1px solid var(--lav); box-shadow: 0 8px 20px -12px #2f55e04d; }
.tabs button { min-height: 38px; padding: 6px 20px; border: 0; border-radius: 999px; background: transparent; color: var(--soft); font-size: .92rem; box-shadow: none; transform: none; }
.tabs button:hover:enabled { background: #eef1ff; color: var(--navy); transform: none; box-shadow: none; }
.tabs button[aria-pressed=true] { background: var(--blue); color: #fff; box-shadow: 0 8px 16px -8px #2f55e0b3; }
.clock { padding: 6px 18px; border-radius: 999px; background: #fff; border: 1px solid var(--lav); color: var(--soft); font-variant-numeric: tabular-nums; font-size: .9rem; }
.clock strong { font: 700 1.65rem ui-monospace, SFMono-Regular, monospace; color: var(--orange); margin: 0 3px; }
.rule { margin-top: 16px; padding-bottom: 18px; border-bottom: 1px solid var(--lav); color: var(--soft); font-size: .93rem; }
.stage { display: grid; grid-template-columns: 184px minmax(0, 1fr); gap: 24px; padding: 22px 0; border-bottom: 1px solid var(--lav); align-items: center; }
.panel { min-width: 0; }
.cpu { display: grid; justify-items: center; gap: 8px; text-align: center; padding-right: 24px; border-right: 1px solid var(--lav); }
.cpu small { color: var(--soft); font-size: .82rem; font-weight: 500; }
.ring { position: relative; width: 92px; height: 92px; display: grid; place-items: center; }
.ring::before { content: ""; position: absolute; inset: 0; border-radius: 50%; border: 6px solid #e3e7ff; border-top-color: var(--c); border-right-color: var(--c); }
.playing .ring::before { animation: spin 1.1s linear infinite; }
.core { width: 66px; height: 66px; border-radius: 50%; display: grid; place-items: center; overflow: hidden; background: var(--c); color: var(--navy); font-weight: 800; font-size: 1rem; box-shadow: inset 0 2px 3px #ffffff99, 0 10px 22px -8px var(--c); transition: background-color .2s, box-shadow .2s; }
.panel h3 { color: var(--blue); font-size: .78rem; text-transform: uppercase; letter-spacing: .07em; }
.queue { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; min-height: 58px; margin-top: 10px; }
.queue > span { color: var(--soft); font-style: italic; font-size: .9rem; }
.chip { display: grid; justify-items: center; min-width: 72px; padding: 8px 14px; border-radius: 16px; background: var(--c); color: var(--navy); line-height: 1.3; border: 1px solid #14163c14; box-shadow: 0 10px 18px -10px #14163c4d; }
.chip small { font-size: .72rem; font-weight: 600; opacity: .8; }
.why { margin-top: 20px; padding: 15px 20px; border: 1px solid var(--lav); border-left: 5px solid var(--orange); background: #fff; border-radius: 20px; min-height: 78px; box-shadow: 0 12px 24px -18px #2f55e066; }
.why strong { color: #d9540a; font-size: .95rem; }
.why p { margin-top: 4px; color: var(--navy); font-size: .93rem; line-height: 1.5; }
.why.flash { animation: fade .25s ease-out; }
.gantt { position: relative; height: 58px; margin-top: 22px; border-radius: 18px; overflow: hidden; background: #fff; border: 1px solid var(--lav); box-shadow: inset 0 2px 6px #2f55e014; }
.gantt button { position: absolute; top: 0; bottom: 0; min-height: 0; padding: 0; border: 0; border-radius: 0; overflow: hidden; color: var(--navy); font-size: .82rem; background: transparent; box-shadow: none; transform: none; }
.gantt button:hover:enabled { filter: brightness(1.05); background: transparent; box-shadow: none; transform: none; }
.gantt button:focus-visible { outline-offset: -3px; }
.fill { position: absolute; inset: 0 auto 0 0; background: var(--c); box-shadow: inset 0 1px 0 #ffffff80, inset -2px 0 #fff; }
.gantt .idle .fill { background: repeating-linear-gradient(135deg, #e9ebf7 0 6px, #f6f7fd 6px 12px); box-shadow: inset -2px 0 #fff; }
.gantt .idle { color: var(--soft); }
.gantt span:last-child { position: relative; z-index: 1; }
.cursor { position: absolute; top: 0; bottom: 0; width: 3px; margin-left: -1px; background: var(--orange); box-shadow: 0 0 10px #f26a1bb3; pointer-events: none; }
.ticks { position: relative; height: 22px; margin: 6px 0 0; font: .76rem ui-monospace, SFMono-Regular, monospace; color: var(--soft); }
.ticks span { position: absolute; transform: translateX(-50%); }
.ticks span:first-child { transform: translateX(0); }
.ticks span:last-child { transform: translateX(-100%); }
.controls { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 10px; }
.controls #play { min-width: 128px; background: linear-gradient(180deg, #ff8a3d 0%, #ea580c 100%); border-color: #ea580c; color: #fff; font-weight: 700; box-shadow: 0 14px 24px -10px #ea580cb3; }
.controls #play:hover:enabled { background: linear-gradient(180deg, #ff7d2a 0%, #d94e08 100%); border-color: #d94e08; }
.hint { margin-top: 12px; font-size: .84rem; color: var(--soft); }
.progress { display: flex; flex-direction: column; margin-top: 22px; border-top: 1px solid var(--lav); padding-top: 6px; }
.progress > div { display: grid; grid-template-columns: 220px minmax(0, 1fr); align-items: center; gap: 20px; padding: 11px 4px; border-bottom: 1px solid #dfe4ff80; font-size: .86rem; }
.progress > div:last-child { border-bottom: 0; padding-bottom: 2px; }
.progress .name { display: flex; justify-content: space-between; align-items: center; gap: 10px; color: var(--navy); }
.progress .name b { display: inline-flex; align-items: center; gap: 8px; }
.progress .name b::before { content: ""; width: 10px; height: 10px; border-radius: 50%; background: var(--c); box-shadow: 0 0 0 3px #fff, 0 0 0 4px #14163c1a; }
.progress .name span { color: var(--soft); font-variant-numeric: tabular-nums; }
.track { height: 10px; border-radius: 99px; overflow: hidden; background: #e6e9fa; }
.track i { display: block; height: 100%; border-radius: 99px; background: var(--c); }

/* Perbandingan & tabel */
.compare { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 28px; margin-top: 20px; padding-top: 20px; border-top: 1px solid var(--line); }
.metric { min-width: 0; }
.metric h3 { color: var(--navy); padding-bottom: 4px; }
.metric + .metric { padding-left: 28px; border-left: 1px solid var(--line); }
.bar { margin-top: 14px; font-size: .86rem; }
.bar .name { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.bar .track { margin-top: 7px; height: 10px; border: 0; background: #f6ebe1; }
.bar i { background: linear-gradient(90deg, #cfc9e0, #b9b2d0); }
.bar.best i { background: linear-gradient(90deg, var(--blue), #7d9bff); }
.badge { display: inline-block; margin-left: 6px; padding: 1px 10px; border-radius: 99px; border: 1px solid #ffd3b0; background: #fff0e3; color: #c2410c; font-size: .71rem; font-weight: 700; }
.scroll { overflow-x: auto; margin-top: 18px; border: 1px solid var(--line); border-radius: 20px; }
table { width: 100%; min-width: 460px; border-collapse: collapse; text-align: right; font-variant-numeric: tabular-nums; font-size: .93rem; }
th, td { padding: 13px 18px; border-bottom: 1px solid var(--line); }
tbody tr:nth-child(even) { background: #fffaf6; }
tbody tr:hover { background: #fff1e6; }
tbody tr:last-child td { border-bottom: 0; }
th { background: #fff3ea; font-weight: 700; font-size: .8rem; text-transform: uppercase; letter-spacing: .05em; color: var(--navy); }
th:first-child, td:first-child { text-align: left; font-weight: 700; color: var(--navy); }
details { margin-top: 22px; padding: 14px 20px; border-radius: 20px; background: var(--peach); border: 1px solid #f6dcc7; }
summary { cursor: pointer; color: var(--blue); font-weight: 600; font-size: .92rem; }
details p { margin-top: 8px; font-size: .9rem; color: var(--soft); line-height: 1.55; }
#intervals { margin-top: 16px !important; padding: 12px 16px; border-radius: 16px; background: var(--peach); border: 1px solid var(--line); font-family: ui-monospace, SFMono-Regular, monospace; font-size: .82rem; line-height: 1.6; color: var(--soft); }

@keyframes fade { from { opacity: .65; } to { opacity: 1; } }
@keyframes spin { to { transform: rotate(360deg); } }
@media (max-width: 860px) {
  #form { display: flex; flex-direction: column; gap: 14px; }
  .presets { grid-template-columns: 1fr 1fr; width: 100%; }
  .row.labels { margin-bottom: -6px; width: 100%; }
  #processes, .quantum, .actions { width: 100%; }
  .actions { flex-direction: row; }
  .actions button { flex: 1; }
  .compare { grid-template-columns: 1fr; gap: 20px; }
  .metric + .metric { padding-left: 0; padding-top: 20px; border-left: 0; border-top: 1px solid var(--line); }
}
@media (max-width: 600px) {
  header { padding: 16px 16px 0; }
  .head { padding: 28px 22px; border-radius: 26px; }
  .head::before { width: 160px; height: 160px; right: -50px; top: -60px; }
  main { padding: 0 16px 40px; margin-top: 18px; }
  .card { padding: 22px 20px; border-radius: 24px; }
  .stage { grid-template-columns: 1fr; gap: 16px; }
  .cpu { padding-right: 0; padding-bottom: 16px; border-right: 0; border-bottom: 1px solid var(--lav); }
  .progress > div { grid-template-columns: 1fr; gap: 6px; }
}
@media (prefers-reduced-motion: reduce) { *, *::before, *::after { animation: none !important; transition: none !important; } }
</style>
</head>
<body>
<header><div class="head">
  <h1>Simulasi Penjadwalan <span class="hl">CPU</span></h1>
  <p>Lihat langkah demi langkah cara FCFS, SJF nonpreemptif, dan Round Robin memakai satu CPU</p>
</div></header>
<main>
  <section class="card" aria-labelledby="input-heading">
    <h2 id="input-heading">Data proses</h2>
    <form id="form">
      <div class="presets" id="presets" role="group" aria-label="Skenario"></div>
      <label class="quantum">Kuantum Round Robin
        <input id="quantum" type="number" required min="1" max="10000" step="1" value="2">
      </label>
      <div class="row labels" aria-hidden="true"><span>ID</span><span>Waktu tiba</span><span>Durasi CPU</span></div>
      <div id="processes"></div>
      <p class="muted" style="margin-top:12px">Proses yang tiba bersamaan masuk antrean sesuai urutan tabel.</p>
      <div class="actions">
        <button type="submit" class="primary">Jalankan simulasi</button>
        <button type="button" id="add">Tambah proses</button>
      </div>
    </form>
    <p id="status" role="status" aria-live="polite"></p>
  </section>

  <div class="stack" id="results" hidden>
    <section class="card player" id="player" aria-label="Pemutaran simulasi">
      <div class="top">
        <div class="tabs" id="tabs" role="group" aria-label="Algoritma"></div>
        <div class="clock">waktu <strong id="clock">0</strong> / <span id="end"></span></div>
      </div>
      <p class="rule" id="rule"></p>
      <div class="stage">
        <div class="panel cpu"><h3>CPU</h3><div class="ring" id="ring"><div class="core" id="core"></div></div><small id="cpu-text"></small></div>
        <div class="panel"><h3>Antrean siap (kiri = paling depan)</h3><div class="queue" id="queue"></div></div>
      </div>
      <div class="why" id="why"></div>
      <div class="gantt" id="gantt" role="group" aria-label="Diagram Gantt"></div>
      <div class="ticks" id="ticks" aria-hidden="true"></div>
      <input type="range" id="seek" min="0" step="1" aria-label="Geser waktu simulasi">
      <div class="controls">
        <button type="button" id="play">Putar</button>
        <button type="button" id="back">Mundur 1</button>
        <button type="button" id="next">Maju 1</button>
        <button type="button" id="replay">Ulang</button>
        <button type="button" id="speed">Kecepatan 1×</button>
      </div>
      <p class="hint">Klik blok Gantt untuk melompat ke giliran itu. Pakai Maju 1 untuk mempelajarinya pelan-pelan.</p>
      <div class="progress" id="progress"></div>
    </section>

    <section class="card" aria-labelledby="compare-heading">
      <h2 id="compare-heading">Perbandingan rata-rata</h2>
      <p class="muted">Hasil akhir dalam satuan waktu. Makin pendek makin baik.</p>
      <div class="compare" id="compare"></div>
      <details>
        <summary>Apa arti ketiga metrik ini?</summary>
        <p><b>Waktu tunggu</b>: total waktu proses diam di antrean (turnaround − durasi CPU).</p>
        <p><b>Turnaround</b>: waktu dari proses tiba sampai selesai (selesai − tiba).</p>
        <p><b>Respons awal</b>: waktu dari proses tiba sampai pertama kali mendapat CPU (mulai pertama − tiba).</p>
      </details>
    </section>

    <section class="card" aria-labelledby="table-heading">
      <h2 id="table-heading">Metrik per proses</h2>
      <div class="scroll"><table>
        <thead><tr><th scope="col">Proses</th><th scope="col">Waktu tunggu</th><th scope="col">Turnaround</th><th scope="col">Respons awal</th></tr></thead>
        <tbody id="metrics"></tbody>
      </table></div>
      <p class="muted" id="intervals" style="margin-top:12px;overflow-wrap:anywhere"></p>
    </section>
  </div>
</main>
<script>
const scenarios = __SCENARIOS__;
const maxProcesses = __MAX_PROCESSES__;
const names = { FCFS: 'FCFS', SJF: 'SJF', RR: 'Round Robin' };
const rules = {
  FCFS: 'Aturan: yang masuk antrean lebih dulu dilayani lebih dulu, sampai selesai.',
  SJF: 'Aturan: saat CPU kosong, pilih proses di antrean dengan durasi CPU terpendek, lalu jalankan sampai selesai.',
  RR: 'Aturan: tiap proses mendapat giliran paling lama sebesar kuantum. Kalau belum selesai, kembali ke belakang antrean.'
};
const colors = ['#a5b4fc', '#fdba74', '#67e8f9', '#f9a8d4', '#bef264', '#d8b4fe'];
const format = new Intl.NumberFormat('id-ID', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const $ = selector => document.querySelector(selector);
const still = matchMedia('(prefers-reduced-motion: reduce)');
let selected = 'B', result = null, policy = 'RR', time = 0, playing = false, speed = 1;
let requestId = 0, lastFrame = null, frame = 0, lastView = '';

function element(tag, text = '', className = '') {
  const node = document.createElement(tag);
  if (text !== '') node.textContent = text;
  if (className) node.className = className;
  return node;
}
function button(text, onClick) {
  const node = element('button', text);
  node.type = 'button';
  node.addEventListener('click', onClick);
  return node;
}
function announce(message, error = false) {
  $('#status').className = error ? 'error' : 'muted';
  $('#status').textContent = message;
}

/* ---------- Masukan ---------- */
function showPreset() {
  Array.from($('#presets').children).forEach(b => b.setAttribute('aria-pressed', String(b.dataset.key === selected)));
}
function markChanged() {
  requestId += 1;
  pause();
  result = null;
  $('#results').hidden = true;
  announce('Data berubah. Tekan Jalankan simulasi untuk melihat hasil.');
}
function custom() { selected = 'custom'; showPreset(); markChanged(); }
function updateRows() {
  const rows = Array.from($('#processes').children);
  $('#add').disabled = rows.length >= maxProcesses;
  rows.forEach((row, index) => {
    row.style.setProperty('--c', colors[index % colors.length]);
    row.querySelectorAll('input').forEach((input, column) => {
      input.setAttribute('aria-label', ['ID', 'Waktu tiba', 'Durasi CPU'][column] + ' proses ' + (index + 1));
    });
    const remove = row.querySelector('button');
    remove.disabled = rows.length === 1;
    remove.setAttribute('aria-label', 'Hapus proses ' + (index + 1));
  });
}
function insertRow(values) {
  const row = element('div', '', 'row');
  values.forEach((value, index) => {
    const field = element('input');
    field.required = true;
    if (index === 0) {
      field.maxLength = 12;
      field.pattern = '[A-Za-z0-9_\\-]{1,12}';
    } else {
      field.type = 'number';
      field.min = index === 1 ? '0' : '1';
      field.max = '10000';
      field.step = '1';
    }
    field.value = value;
    row.append(field);
  });
  row.append(button('×', () => { row.remove(); updateRows(); custom(); }));
  $('#processes').append(row);
  return row;
}
function loadPreset(key) {
  $('#processes').replaceChildren();
  scenarios[key].forEach(insertRow);
  updateRows();
}
function readProcesses() {
  return Array.from($('#processes').children, row => {
    const [pid, arrival, burst] = row.querySelectorAll('input');
    return [pid.value, arrival.valueAsNumber, burst.valueAsNumber];
  });
}

/* ---------- Rekonstruksi antrean dari timeline buatan Python ---------- */
function buildSteps(timeline, processes) {
  const order = [...processes].sort((a, b) => a[1] - b[1]);
  const left = new Map(processes.map(([pid, , burst]) => [pid, burst]));
  const ready = [];
  let next = 0;
  const admit = clock => {
    while (next < order.length && order[next][1] <= clock) ready.push(order[next++][0]);
  };
  return timeline.map(([pid, start, end]) => {
    admit(start);
    if (pid !== 'IDLE') ready.splice(ready.indexOf(pid), 1);
    const step = { pid, start, end, queue: [...ready], left: new Map(left), arrivals: [] };
    const first = next;
    if (pid !== 'IDLE') {
      admit(end);
      step.arrivals = order.slice(first, next);
      left.set(pid, left.get(pid) - (end - start));
      if (left.get(pid) > 0) ready.push(pid);
    }
    return step;
  });
}

function explain(step) {
  if (!step) return ['Simulasi selesai', 'Semua proses sudah tuntas. Lihat perbandingan rata-rata di bawah, atau pilih algoritma lain.'];
  const { pid, start, end, queue } = step;
  const heading = 'Waktu ' + start + ' sampai ' + end + ': ';
  if (pid === 'IDLE') return [heading + 'CPU menganggur', 'Belum ada proses yang siap. CPU menunggu proses berikutnya tiba pada waktu ' + end + '.'];
  const before = step.left.get(pid), after = before - (end - start);
  let reason;
  if (!queue.length) reason = pid + ' dipilih karena hanya proses ini yang ada di antrean saat itu.';
  else if (policy === 'FCFS') reason = pid + ' dipilih karena berada paling depan di antrean.';
  else if (policy === 'SJF') {
    const burst = id => result.processes.find(p => p[0] === id)[2];
    const tied = queue.some(id => burst(id) === burst(pid));
    reason = pid + ' dipilih karena durasi CPU-nya (' + burst(pid) + ') paling pendek di antrean' + (tied ? '. Ada yang sama panjang, jadi yang lebih dulu di antrean didahulukan.' : '.');
  } else reason = pid + ' mendapat giliran karena berada paling depan di antrean.';
  let outcome;
  if (after === 0) outcome = ' ' + pid + ' selesai pada waktu ' + end + '.';
  else outcome = ' Kuantum ' + result.q + ' habis, sisa ' + after + ', sehingga ' + pid + ' kembali ke belakang antrean' +
    (step.arrivals.length ? ', di belakang proses yang baru tiba.' : '.');
  return [heading + pid + ' berjalan', reason + outcome];
}

/* ---------- Tampilan hasil ---------- */
const colorOf = pid => result.palette.get(pid);
const title = key => names[key] + (key === 'RR' ? ' (q = ' + result.q + ')' : '');
const current = () => result.data[policy];
const endTime = () => current().timeline.at(-1)[2];

function buildPolicyView() {
  const end = endTime();
  result.steps = buildSteps(current().timeline, result.processes);
  Array.from($('#tabs').children).forEach(b => b.setAttribute('aria-pressed', String(b.dataset.key === policy)));
  $('#rule').textContent = rules[policy];
  $('#end').textContent = end;
  $('#seek').max = end;
  $('#table-heading').textContent = 'Metrik per proses: ' + title(policy);
  const blocks = result.steps.map(step => {
    const block = button('', () => { pause(); time = step.start; draw(); });
    block.className = step.pid === 'IDLE' ? 'idle' : '';
    const label = step.pid + ' [' + step.start + '–' + step.end + ']';
    block.title = label;
    block.setAttribute('aria-label', 'Lompat ke ' + label);
    block.style.left = 100 * step.start / end + '%';
    block.style.width = 100 * (step.end - step.start) / end + '%';
    if (step.pid !== 'IDLE') block.style.setProperty('--c', colorOf(step.pid));
    step.fill = element('span', '', 'fill');
    step.label = element('span', (step.end - step.start) / end >= .045 ? step.pid : '');
    block.append(step.fill, step.label);
    return block;
  });
  const cursor = element('div', '', 'cursor');
  cursor.id = 'cursor';
  $('#gantt').replaceChildren(...blocks, cursor);
  const divisions = Math.min(5, end);
  $('#ticks').replaceChildren(...Array.from({ length: divisions + 1 }, (_, i) => {
    const value = Math.round(end * i / divisions);
    const tick = element('span', value);
    tick.style.left = 100 * value / end + '%';
    return tick;
  }));
  result.progress = result.processes.map(([pid, arrival, burst]) => {
    const card = element('div');
    card.style.setProperty('--c', colorOf(pid));
    const name = element('div', '', 'name');
    const state = element('span');
    name.append(element('b', pid), state);
    const track = element('div', '', 'track');
    const fill = element('i');
    track.append(fill);
    card.append(name, track);
    return { pid, arrival, burst, card, state, fill };
  });
  $('#progress').replaceChildren(...result.progress.map(p => p.card));
  $('#metrics').replaceChildren(...current().metrics.map(values => {
    const row = element('tr');
    row.append(...values.map(value => element('td', value)));
    return row;
  }));
  $('#intervals').textContent = 'Interval: ' + current().timeline.map(([p, a, b]) => p + ' [' + a + '–' + b + ']').join(' · ');
  lastView = '';
}

function buildComparison() {
  $('#compare').replaceChildren(...['Waktu tunggu', 'Turnaround', 'Respons awal'].map((label, column) => {
    const box = element('div', '', 'metric');
    box.append(element('h3', label));
    const values = Object.values(result.data).map(r => r.averages[column]);
    const max = Math.max(...values), min = Math.min(...values);
    Object.keys(result.data).forEach((key, i) => {
      const bar = element('div', '', 'bar' + (values[i] === min ? ' best' : ''));
      const name = element('div', '', 'name');
      const left = element('span', title(key));
      if (values[i] === min) left.append(element('span', 'Terbaik', 'badge'));
      name.append(left, element('b', format.format(values[i])));
      const track = element('div', '', 'track');
      const fill = element('i');
      fill.style.width = (max ? 100 * values[i] / max : 0) + '%';
      fill.style.animationDelay = i * .12 + 's';
      track.append(fill);
      bar.append(name, track);
      box.append(bar);
    });
    return box;
  }));
}

/* Dipanggil tiap frame: bagian halus. Panel lain hanya dibangun ulang saat waktu bulat berubah. */
function draw() {
  const end = endTime();
  const done = time >= end;
  const whole = Math.floor(time + 1e-6);
  result.steps.forEach(step => {
    const share = Math.max(0, Math.min(1, (time - step.start) / (step.end - step.start)));
    step.fill.style.width = 100 * share + '%';
    step.label.style.visibility = share > 0 ? 'visible' : 'hidden';
  });
  $('#cursor').style.left = 100 * time / end + '%';
  $('#cursor').hidden = done;
  const active = new Map();
  result.steps.forEach(s => active.set(s.pid, (active.get(s.pid) || 0) + Math.max(0, Math.min(time, s.end) - s.start)));
  const step = done ? null : result.steps.find(s => time >= s.start && time < s.end);
  result.progress.forEach(p => { p.fill.style.width = 100 * Math.min(1, (active.get(p.pid) || 0) / p.burst) + '%'; });
  const view = policy + ':' + whole + ':' + done;
  if (view === lastView) return;
  const stepKey = step ? policy + step.start : policy + 'done';
  lastView = view;
  $('#clock').textContent = whole;
  $('#seek').value = whole;
  const running = step && step.pid !== 'IDLE';
  const color = done ? '#86efac' : running ? colorOf(step.pid) : '#818cf8';
  $('#ring').style.setProperty('--c', color);
  $('#core').style.setProperty('--c', color);
  $('#core').textContent = done ? '✓' : step.pid;
  $('#core').style.fontSize = !done && step.pid.length > 5 ? '.7rem' : '';
  $('#cpu-text').textContent = done ? 'Semua selesai' : running ? 'Sedang bekerja' : 'Menganggur';
  const waiting = running ? [...step.queue, ...step.arrivals.filter(p => p[1] <= whole && whole < step.end).map(p => p[0])] : [];
  const chips = waiting.map(pid => {
    const chip = element('div', '', 'chip');
    chip.style.setProperty('--c', colorOf(pid));
    chip.append(element('b', pid), element('small', 'sisa ' + step.left.get(pid)));
    return chip;
  });
  const queueKey = waiting.join('|');
  if ($('#queue').dataset.key !== queueKey || !$('#queue').children.length) {
    $('#queue').dataset.key = queueKey;
    $('#queue').replaceChildren(...(chips.length ? chips : [element('span', 'Antrean kosong')]));
  } else {
    chips.forEach((chip, i) => { $('#queue').children[i].lastChild.textContent = chip.lastChild.textContent; });
  }
  result.progress.forEach(p => {
    const used = Math.min(p.burst, Math.floor((active.get(p.pid) || 0) + 1e-6));
    const state = used >= p.burst ? 'Selesai' : step && step.pid === p.pid ? 'Berjalan' : whole < p.arrival ? 'Belum tiba' : 'Menunggu';
    p.state.textContent = state + ' · ' + used + '/' + p.burst;
  });
  if ($('#why').dataset.key !== stepKey) {
    $('#why').dataset.key = stepKey;
    const [heading, body] = explain(step);
    $('#why').replaceChildren(element('strong', heading), element('p', body));
    $('#why').classList.remove('flash');
    void $('#why').offsetWidth;
    $('#why').classList.add('flash');
  }
}

/* ---------- Pemutaran ---------- */
function pause() {
  playing = false;
  cancelAnimationFrame(frame);
  $('#player').classList.remove('playing');
  $('#play').textContent = result && time >= endTime() ? 'Putar lagi' : 'Putar';
}
function tick(now) {
  if (!playing) return;
  // 1 satuan waktu = 1,2 detik pada 1×; simulasi panjang dipadatkan menjadi paling lama 40 detik.
  const rate = Math.max(1 / 1.2, endTime() / 40) * speed;
  if (lastFrame !== null) time = Math.min(endTime(), time + Math.min(.1, (now - lastFrame) / 1000) * rate);
  lastFrame = now;
  draw();
  if (time >= endTime()) pause();
  else frame = requestAnimationFrame(tick);
}
function play() {
  if (time >= endTime()) time = 0;
  playing = true;
  lastFrame = null;
  $('#player').classList.add('playing');
  $('#play').textContent = 'Jeda';
  frame = requestAnimationFrame(tick);
}
function jump(value) {
  pause();
  time = Math.max(0, Math.min(endTime(), value));
  draw();
  pause();
}
function restart() {
  pause();
  time = 0;
  draw();
  if (!still.matches) play();
}

async function run() {
  const thisRequest = ++requestId;
  const q = $('#quantum').valueAsNumber;
  const processes = readProcesses();
  pause();
  result = null;
  $('#results').hidden = true;
  announce('Menghitung penjadwalan…');
  try {
    const response = await fetch('/simulate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ processes, quantum: q })
    });
    const data = await response.json();
    if (thisRequest !== requestId) return;
    if (!response.ok) { announce(data.error, true); return; }
    result = { data, processes, q, palette: new Map(processes.map(([pid], i) => [pid, colors[i % colors.length]])) };
    $('#tabs').replaceChildren(...Object.keys(data).map(key => {
      const tab = button(title(key), () => { pause(); policy = key; time = 0; buildPolicyView(); restart(); });
      tab.dataset.key = key;
      return tab;
    }));
    $('#results').hidden = false;
    buildComparison();
    buildPolicyView();
    restart();
    announce((selected === 'custom' ? 'Data sendiri' : 'Skenario ' + selected) + ' · ' + processes.length + ' proses · kuantum RR ' + q);
  } catch (error) {
    if (thisRequest === requestId) announce('Gagal terhubung. Pastikan simulator masih berjalan di terminal.', true);
  }
}

[['A', 'Skenario A', 'Tiba bersamaan'], ['B', 'Skenario B', 'Kedatangan bertahap'], ['C', 'Skenario C', 'CPU sempat menganggur'], ['custom', 'Data sendiri', 'Isi manual']].forEach(([key, label, hint]) => {
  const preset = button(label, () => {
    selected = key;
    showPreset();
    if (key === 'custom') { markChanged(); return; }
    loadPreset(key);
    markChanged();
    if ($('#form').checkValidity()) run();
  });
  preset.dataset.key = key;
  preset.append(element('small', hint));
  $('#presets').append(preset);
});
$('#form').addEventListener('submit', event => { event.preventDefault(); run(); });
$('#processes').addEventListener('input', custom);
$('#quantum').addEventListener('input', markChanged);
$('#add').addEventListener('click', () => {
  const present = new Set(readProcesses().map(([pid]) => pid.toUpperCase()));
  let id = 1;
  while (present.has('P' + id)) id += 1;
  const row = insertRow(['P' + id, 0, 1]);
  updateRows();
  custom();
  row.querySelector('input').focus();
});
$('#play').addEventListener('click', () => (playing ? pause() : play()));
$('#back').addEventListener('click', () => jump(Math.ceil(time - 1e-6) - 1));
$('#next').addEventListener('click', () => jump(Math.floor(time + 1e-6) + 1));
$('#replay').addEventListener('click', () => { pause(); time = 0; draw(); play(); });
$('#speed').addEventListener('click', () => {
  speed = speed === .5 ? 1 : speed === 1 ? 2 : .5;
  $('#speed').textContent = 'Kecepatan ' + String(speed).replace('.', ',') + '×';
});
$('#seek').addEventListener('input', event => jump(Number(event.target.value)));
loadPreset(selected);
showPreset();
run();
</script>
</body>
</html>"""


class SimulationHandler(BaseHTTPRequestHandler):
    def send_body(self, status, content_type, body):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, status, body):
        self.send_body(status, "application/json; charset=utf-8", json.dumps(body))

    def do_GET(self):
        if self.path != "/":
            self.send_error(404)
            return
        page = PAGE.replace("__SCENARIOS__", json.dumps(SCENARIOS))
        page = page.replace("__MAX_PROCESSES__", str(MAX_PROCESSES))
        self.send_body(200, "text/html; charset=utf-8", page)

    def do_POST(self):
        if self.path != "/simulate":
            self.send_error(404)
            return
        if self.headers.get_content_type() != "application/json":
            self.send_json(415, {"error": "Gunakan format JSON untuk simulasi."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 8192:
                raise ValueError("Ukuran data simulasi tidak valid.")
            raw = self.rfile.read(length)
            try:
                payload = json.loads(raw)
            except (ValueError, RecursionError):
                raise ValueError("Format JSON tidak valid.") from None
            processes, quantum = validate(payload)
        except ValueError as error:
            self.send_json(400, {"error": str(error)})
            return
        self.send_json(200, compare(processes, quantum))

    def log_message(self, format, *args):
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", choices=SCENARIOS, default="B",
                        help="skenario keluaran terminal (bawaan: B)")
    parser.add_argument("--quantum", type=int, default=2,
                        help="kuantum RR untuk keluaran terminal (bawaan: 2)")
    parser.add_argument("--web", action="store_true", help="jalankan antarmuka web lokal")
    parser.add_argument("--port", type=int, default=8000,
                        help="port antarmuka web (bawaan: 8000)")
    args = parser.parse_args()
    if not 1 <= args.quantum <= MAX_TIME:
        parser.error(f"kuantum harus bilangan bulat 1–{MAX_TIME}")
    if not 1 <= args.port <= 65535:
        parser.error("port harus antara 1 dan 65535")
    if not args.web:
        print_comparison(args.scenario, args.quantum)
        return
    try:
        server = ThreadingHTTPServer(("127.0.0.1", args.port), SimulationHandler)
    except OSError as error:
        parser.exit(1, f"Server lokal gagal dimulai: {error}. Coba port lain, misalnya --port 8001.\n")
    with server:
        print(f"Buka http://localhost:{args.port} di browser. Tekan Ctrl+C untuk berhenti.", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nSimulator berhenti.")


if __name__ == "__main__":
    main()