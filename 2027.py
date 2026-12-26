#!/usr/bin/env python3
"""
🎆 Happy New Year 2027 · Cinematic Adaptive Terminal Card 🎆
🎵 Built-in festive music-box melody (auto-generated WAV)

Linux (Debian/Ubuntu/Kali)-এ চালানোর জন্য:
    sudo apt install mpv
    python3 new_year.py

Termux-এ চালানোর জন্য:
    pkg install python mpv
    python new_year.py

বন্ধ করতে: Ctrl+C
"""

import sys
import time
import random
import shutil
import math
import wave
import array
import tempfile
import threading
import subprocess
import os

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# ---------- ANSI ----------
RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
HIDE_CURSOR = "\033[?25l"
SHOW_CURSOR = "\033[?25h"
CLEAR = "\033[2J"
HOME = "\033[H"

GOLD_BRIGHT = "\033[38;5;229m"
GOLD = "\033[38;5;220m"
GOLD_MID = "\033[38;5;178m"
GOLD_DARK = "\033[38;5;136m"
GOLD_DEEP = "\033[38;5;94m"
WHITE = "\033[38;5;231m"
PURPLE = "\033[38;5;141m"
CYAN = "\033[38;5;123m"
SKY = "\033[38;5;117m"
RED = "\033[38;5;203m"
GREEN = "\033[38;5;120m"
ORANGE = "\033[38;5;214m"
PINK = "\033[38;5;212m"

SPARK_COLORS = [GOLD_BRIGHT, GOLD, WHITE, CYAN, ORANGE, SKY, PURPLE, RED, GREEN, PINK]

# ---------- Block digits ----------
DIGITS_5 = {
    "0": ["████", "█  █", "█  █", "█  █", "████"],
    "1": ["  █ ", " ██ ", "  █ ", "  █ ", "████"],
    "2": ["████", "   █", "████", "█   ", "████"],
    "3": ["████", "   █", " ███", "   █", "████"],
    "6": ["████", "█   ", "████", "█  █", "████"],
    "7": ["████", "   █", "  █ ", " █  ", "█   "],
}

# ---------- Music note frequencies ----------
FREQ_MAP = {
    'G2': 98.00, 'A2': 110.00, 'B2': 123.47,
    'C3': 130.81, 'D3': 146.83, 'E3': 164.81, 'F#3': 185.00,
    'G3': 196.00, 'A3': 220.00, 'B3': 246.94,
    'C4': 261.63, 'D4': 293.66, 'E4': 329.63,
    'F#4': 369.99, 'G4': 392.00, 'A4': 440.00, 'B4': 493.88,
    'C5': 523.25, 'D5': 587.33, 'E5': 659.25, 'F5': 698.46,
    'F#5': 739.99, 'G5': 783.99, 'A5': 880.00, 'B5': 987.77,
    'C6': 1046.50, 'D6': 1174.66, 'E6': 1318.51, 'G6': 1567.98
}

# ---------- Music playback state ----------
_music_proc = None
_music_stop = threading.Event()
_music_wav_path = None
_music_notice = None


# ---------- Helpers ----------
def term_size():
    s = shutil.get_terminal_size(fallback=(64, 28))
    return max(20, s.columns), max(12, s.lines)


def gotoxy(x, y):
    sys.stdout.write(f"\033[{max(1, int(y))};{max(1, int(x))}H")


def out(s):
    sys.stdout.write(s)


def flush():
    sys.stdout.flush()


def clear_screen():
    out(CLEAR + HOME)
    flush()


def hide_cursor():
    out(HIDE_CURSOR)
    flush()


def show_cursor():
    out(SHOW_CURSOR)
    flush()


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def in_bounds(x, y, w, h):
    return 1 <= x < w and 1 <= y < h


def make_layout(w, h):
    """কার্ড পুরো টার্মিনাল জুড়ে থাকে।"""
    return {
        "mode": "big" if (w >= 28 and h >= 19) else "compact",
        "w": w, "h": h,
        "card_x": 1, "card_y": 1,
        "card_w": w, "card_h": h,
        "cx": w // 2,
        "scale": 2 if (w >= 46 and h >= 36) else 1,
    }


def year_block_rows(year_str="2027", sx=1, sy=1):
    rows = ["", "", "", "", ""]
    for idx, d in enumerate(year_str):
        g = DIGITS_5[d]
        for r in range(5):
            rows[r] += g[r] + (" " if idx < len(year_str) - 1 else "")
    return ["".join(ch * sx for ch in row) for row in rows for _ in range(sy)]


def full_scale(L, text):
    """লেখাটি স্ক্রিনের সাথে মানানসই পরিমিত স্কেলে দেখায় (যাতে ফুল স্ক্রিন না হয়ে যায়)।"""
    base = len(year_block_rows(text)[0])
    if len(text) == 1:
        sx = max(1, min(3, int(L["w"] * 0.25) // base))
        sy = max(1, min(3, int(L["h"] * 0.24) // 5))
    else:
        sx = max(1, min(3, int(L["w"] * 0.62) // base))
        sy = max(1, min(sx, int(L["h"] * 0.30) // 5))
    return sx, sy


def draw_scaled(L, text, colors):
    sx, sy = full_scale(L, text)
    rows = year_block_rows(text, sx, sy)
    x = max(1, L["cx"] - len(rows[0]) // 2 + 1)
    y = max(1, L["h"] // 2 - len(rows) // 2)
    for i, row in enumerate(rows):
        if y + i >= L["h"]:
            break
        gotoxy(x, y + i)
        out(f"{BOLD}{colors[min(len(colors) - 1, i // sy)]}{row[:max(1, L['w'] - x)]}{RESET}")


# ================================================================
#  🎵 MUSIC GENERATION & PLAYBACK
# ================================================================
def generate_new_year_wav(path):
    """
    Synthesize a warm celesta & harp arrangement of 'Auld Lang Syne' (G major)
    as a mono WAV with sparkling intro chime, arpeggiated chords, bass & reverb.
    """
    sample_rate = 22050
    beat = 0.48

    chime = [
        ('G4', 0.20), ('B4', 0.20), ('D5', 0.20),
        ('G5', 0.20), ('B5', 0.20), ('D6', 0.25), ('G6', 0.70),
    ]

    melody_bars = [
        [('G4', 1.5), ('G4', 0.5), ('G4', 1.0), ('B4', 1.0)],
        [('A4', 1.5), ('G4', 0.5), ('A4', 1.0), ('B4', 1.0)],
        [('G4', 1.5), ('G4', 0.5), ('B4', 1.0), ('D5', 1.0)],
        [('E5', 3.0), ('E5', 1.0)],
        [('D5', 1.5), ('B4', 0.5), ('B4', 1.0), ('G4', 1.0)],
        [('A4', 1.5), ('G4', 0.5), ('A4', 1.0), ('B4', 1.0)],
        [('G4', 1.5), ('E4', 0.5), ('E4', 1.0), ('D4', 1.0)],
        [('G4', 3.0), ('E5', 1.0)],
        # Chorus (bright & lifted)
        [('D5', 1.5), ('B4', 0.5), ('B4', 1.0), ('G4', 1.0)],
        [('A4', 1.5), ('G4', 0.5), ('A4', 1.0), ('B4', 1.0)],
        [('G4', 1.5), ('G4', 0.5), ('B4', 1.0), ('D5', 1.0)],
        [('E5', 3.0), ('E5', 1.0)],
        [('D5', 1.5), ('B4', 0.5), ('B4', 1.0), ('G4', 1.0)],
        [('A4', 1.5), ('G4', 0.5), ('A4', 1.0), ('B4', 1.0)],
        [('G4', 1.5), ('E4', 0.5), ('E4', 1.0), ('D4', 1.0)],
        [('G4', 4.0)],
    ]

    bass_bars = [
        [('G2', 2.0), ('D3', 2.0)],
        [('D3', 2.0), ('A2', 2.0)],
        [('G2', 2.0), ('B2', 2.0)],
        [('C3', 2.0), ('G2', 2.0)],
        [('G2', 2.0), ('D3', 2.0)],
        [('D3', 2.0), ('A2', 2.0)],
        [('E3', 2.0), ('D3', 2.0)],
        [('G2', 4.0)],
        [('G2', 2.0), ('D3', 2.0)],
        [('D3', 2.0), ('A2', 2.0)],
        [('G2', 2.0), ('B2', 2.0)],
        [('C3', 2.0), ('G2', 2.0)],
        [('G2', 2.0), ('D3', 2.0)],
        [('D3', 2.0), ('A2', 2.0)],
        [('E3', 2.0), ('D3', 2.0)],
        [('G2', 4.0)],
    ]

    arp_chords = [
        ['G3', 'B3', 'D4', 'G4'],
        ['D3', 'A3', 'D4', 'F#4'],
        ['G3', 'B3', 'D4', 'G4'],
        ['C4', 'E4', 'G4', 'C5'],
        ['G3', 'B3', 'D4', 'G4'],
        ['D3', 'A3', 'D4', 'F#4'],
        None,  # split Em -> D7
        ['G3', 'B3', 'D4', 'G4'],
        ['G3', 'B3', 'D4', 'G4'],
        ['D3', 'A3', 'D4', 'F#4'],
        ['G3', 'B3', 'D4', 'G4'],
        ['C4', 'E4', 'G4', 'C5'],
        ['G3', 'B3', 'D4', 'G4'],
        ['D3', 'A3', 'D4', 'F#4'],
        None,  # split Em -> D7
        ['G3', 'B3', 'D4', 'G4'],
    ]

    chime_dur = sum(d for _, d in chime) + 0.15
    bar_start = chime_dur + 1.0 * beat
    total_dur = bar_start + 16 * 4.0 * beat + 1.8
    total_samples = int(sample_rate * total_dur)
    buffer = [0.0] * total_samples

    def add_tone(freq, start_time, duration, volume, instrument='celesta'):
        if duration <= 0:
            return
        start_sample = int(start_time * sample_rate)
        if start_sample >= total_samples:
            return
        n_samples = min(int(duration * sample_rate), total_samples - start_sample)
        if n_samples <= 0:
            return

        if instrument == 'bass':
            att_s = max(1, int(0.025 * sample_rate))
            decay = 1.6
            h2, h3 = 0.18, 0.0
        elif instrument == 'harp':
            att_s = max(1, int(0.012 * sample_rate))
            decay = 2.8
            h2, h3 = 0.28, 0.08
        else:  # celesta / music-box
            att_s = max(1, int(0.008 * sample_rate))
            decay = 2.4
            h2, h3 = 0.34, 0.12

        rel_s = max(1, int(min(0.08, duration * 0.25) * sample_rate))
        rel_start = max(att_s, n_samples - rel_s)

        w1 = 2.0 * math.pi * freq / sample_rate
        w2 = 2.0 * w1
        w3 = 3.0 * w1
        decay_step = math.exp(-decay / sample_rate)
        env_decay = 1.0

        for i in range(n_samples):
            if i < att_s:
                env = i / att_s
            elif i < rel_start:
                env = env_decay
            else:
                env = env_decay * max(0.0, (n_samples - i) / rel_s)
            env_decay *= decay_step

            sig = math.sin(w1 * i)
            if h2:
                sig += h2 * math.sin(w2 * i)
            if h3:
                sig += h3 * math.sin(w3 * i)
            buffer[start_sample + i] += sig * env * volume

    # 1. Sparkling intro chime
    t = 0.0
    for note, dur in chime:
        add_tone(FREQ_MAP[note], t, max(dur * 2.2, 0.8), 0.34, 'celesta')
        t += dur

    # 2. Pickup note
    add_tone(FREQ_MAP['D4'], chime_dur, 1.4 * beat, 0.44, 'celesta')

    # 3. Melody + Chorus shimmer
    t = bar_start
    for bar_idx, bar in enumerate(melody_bars):
        is_chorus = bar_idx >= 8
        for note, beats_len in bar:
            dur = max(beats_len * beat * 1.15, 0.45)
            freq = FREQ_MAP[note]
            add_tone(freq, t, dur, 0.46 if not is_chorus else 0.42, 'celesta')
            if is_chorus:
                add_tone(freq * 2.0, t, dur * 0.9, 0.16, 'celesta')
            t += beats_len * beat

    # 4. Warm Bass
    t = bar_start
    for bar in bass_bars:
        for note, beats_len in bar:
            add_tone(FREQ_MAP[note], t, beats_len * beat * 0.95, 0.28, 'bass')
            t += beats_len * beat

    # 5. Flowing Harp Arpeggios
    arp_pattern = (0, 1, 2, 3, 2, 1, 2, 3)
    for bar_idx, chord in enumerate(arp_chords):
        bar_t = bar_start + bar_idx * 4.0 * beat
        if bar_idx == 15:
            # Final lush sweeping G major arpeggio
            sweep = ['G3', 'B3', 'D4', 'G4', 'B4', 'D5', 'G5']
            for k, note in enumerate(sweep):
                add_tone(FREQ_MAP[note], bar_t + k * 0.11, 2.8, 0.19, 'harp')
            continue

        if chord is None:
            half1 = ['E3', 'B3', 'E4', 'G4']
            half2 = ['D3', 'A3', 'D4', 'F#4']
            for k, idx in enumerate((0, 1, 2, 3)):
                add_tone(FREQ_MAP[half1[idx]], bar_t + k * 0.5 * beat, 1.3 * beat, 0.15, 'harp')
            for k, idx in enumerate((0, 1, 2, 3)):
                add_tone(FREQ_MAP[half2[idx]], bar_t + (2.0 + k * 0.5) * beat, 1.3 * beat, 0.15, 'harp')
        else:
            for k, idx in enumerate(arp_pattern):
                add_tone(FREQ_MAP[chord[idx]], bar_t + k * 0.5 * beat, 1.4 * beat, 0.15, 'harp')

    # 6. Lush multi-tap reverb
    d1 = int(0.09 * sample_rate)
    d2 = int(0.17 * sample_rate)
    d3 = int(0.26 * sample_rate)
    for i in range(d3, total_samples):
        buffer[i] += buffer[i - d1] * 0.20 + buffer[i - d2] * 0.12 + buffer[i - d3] * 0.07

    # 7. Normalize cleanly
    peak = max(abs(s) for s in buffer) if buffer else 1.0
    if peak > 0.0:
        scale = 0.92 / peak
        buffer = [s * scale for s in buffer]

    with wave.open(path, 'w') as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        samples = array.array('h', (int(max(-1.0, min(1.0, s)) * 32767) for s in buffer))
        wav.writeframes(samples.tobytes())


def find_audio_players():
    """Return list of available (name, cmd_base, supports_loop) players."""
    candidates = [
        ("mpv", ["mpv", "--no-video", "--no-terminal", "--really-quiet", "--loop=inf"], True),
        ("ffplay", ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", "-loop", "0"], True),
        ("pw-play", ["pw-play"], False),
        ("paplay", ["paplay"], False),
        ("play", ["play", "-q"], False),
        ("aplay", ["aplay", "-q"], False),
        ("cvlc", ["cvlc", "--intf", "dummy", "--loop", "--quiet"], True),
        ("termux-media-player", ["termux-media-player", "play"], False),
    ]
    return [(name, cmd, loops) for name, cmd, loops in candidates if shutil.which(name)]


def start_music():
    global _music_wav_path, _music_notice

    players = find_audio_players()
    if not players:
        _music_notice = "Audio muted: no player found (install mpv: sudo apt install mpv  OR  pkg install mpv)."
        return

    wav_path = os.path.join(tempfile.gettempdir(), "newyear2027_melody_v3.wav")
    _music_wav_path = wav_path

    def worker():
        global _music_proc, _music_notice
        if not os.path.exists(wav_path) or os.path.getsize(wav_path) < 10000:
            try:
                generate_new_year_wav(wav_path)
            except Exception as e:
                _music_notice = f"Audio muted: failed to generate WAV ({e})."
                return

        if not os.path.exists(wav_path):
            return

        for name, cmd_base, loops in players:
            if _music_stop.is_set():
                return
            try:
                if loops:
                    start_ts = time.time()
                    _music_proc = subprocess.Popen(
                        cmd_base + [wav_path],
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                    while _music_proc.poll() is None:
                        if _music_stop.is_set():
                            _music_proc.terminate()
                            return
                        time.sleep(0.2)
                    if time.time() - start_ts < 1.0 or _music_proc.returncode not in (0, None):
                        continue
                    return

                failed_fast = False
                while not _music_stop.is_set():
                    start_ts = time.time()
                    _music_proc = subprocess.Popen(
                        cmd_base + [wav_path],
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                    while _music_proc.poll() is None:
                        if _music_stop.is_set():
                            _music_proc.terminate()
                            return
                        time.sleep(0.2)
                    if (time.time() - start_ts < 0.8) and _music_proc.returncode != 0:
                        failed_fast = True
                        break
                    time.sleep(0.3)
                if not failed_fast:
                    return
            except Exception:
                continue

        if not _music_stop.is_set():
            _music_notice = "Audio muted: available player(s) failed to output sound (try installing mpv)."

    threading.Thread(target=worker, daemon=True).start()


def stop_music():
    _music_stop.set()
    global _music_proc
    if _music_proc is not None:
        try:
            _music_proc.terminate()
            _music_proc.wait(timeout=0.8)
        except Exception:
            try:
                _music_proc.kill()
            except Exception:
                pass


# ================================================================
#  CINEMATIC INTRO
# ================================================================
def intro_stage0_starlight(L):
    w, h = L["w"], L["h"]
    cx, cy = L["cx"], L["h"] // 2
    stars = []
    for _ in range(max(12, (w * h) // 65)):
        stars.append({
            "x": random.randint(2, max(2, w - 2)),
            "y": random.randint(1, max(1, h - 2)),
            "phase": random.random() * math.tau,
            "speed": random.uniform(1.0, 2.4),
            "on": False,
        })

    meteors = [
        {"x": 2.0, "y": float(max(2, h // 5)), "vx": 1.45, "vy": 0.58, "delay": 0.2, "trail": []},
        {"x": float(max(4, w - 8)), "y": float(max(2, h // 6)), "vx": -1.35, "vy": 0.62, "delay": 1.0, "trail": []},
    ]

    for i in range(2, 8):
        left = i % 2 == 0
        meteors.append({
            "x": 2.0 if left else float(w - 3),
            "y": float(max(2, h * i // 9)),
            "vx": 1.5 if left else -1.5,
            "vy": 0.6,
            "delay": 0.3 * i,
            "trail": []
        })

    total_steps = 44
    for step in range(total_steps):
        t = step * 0.085
        for s in stars:
            a = (math.sin(t * s["speed"] + s["phase"]) + 1) / 2
            if a > 0.62:
                ch = "✦" if a > 0.85 else "·"
                col = GOLD_BRIGHT if a > 0.85 else GOLD_DARK
                if in_bounds(s["x"], s["y"], w, h):
                    gotoxy(s["x"], s["y"])
                    out(f"{col}{ch}{RESET}")
                s["on"] = True
            elif s["on"]:
                if in_bounds(s["x"], s["y"], w, h):
                    gotoxy(s["x"], s["y"])
                    out(" ")
                s["on"] = False

        for m in meteors:
            if t < m["delay"]:
                continue
            m["x"] += m["vx"]
            m["y"] += m["vy"]
            ix, iy = int(m["x"]), int(m["y"])
            m["trail"].append((ix, iy))
            if len(m["trail"]) > 7:
                ox, oy = m["trail"].pop(0)
                if in_bounds(ox, oy, w, h):
                    gotoxy(ox, oy)
                    out(" ")
            for idx, (tx, ty) in enumerate(m["trail"]):
                if in_bounds(tx, ty, w, h):
                    gotoxy(tx, ty)
                    if idx == len(m["trail"]) - 1:
                        out(f"{BOLD}{WHITE}✦{RESET}")
                    elif idx >= len(m["trail"]) - 4:
                        out(f"{GOLD_BRIGHT}·{RESET}")
                    else:
                        out(f"{GOLD_DARK}·{RESET}")

        if step > 22:
            prog = min(1.0, (step - 22) / 20.0)
            half = max(0, int((cx - 4) * prog))
            gotoxy(max(1, cx - half), cy)
            out(f"{GOLD_DARK}{'─' * (half * 2 + 1)}{RESET}")

        flush()
        time.sleep(0.065)

    time.sleep(0.25)


def intro_stage1_year_shatter(L):
    w, h = L["w"], L["h"]
    cx, cy = L["cx"], L["h"] // 2
    big = (h >= 16 and w >= 28)

    vgrad = [GOLD_BRIGHT, GOLD, GOLD_MID, GOLD_DARK, GOLD_DEEP]
    if big:
        draw_scaled(L, "2026", vgrad)
    else:
        gotoxy(max(1, cx - 2), cy)
        out(f"{BOLD}{GOLD_BRIGHT}2026{RESET}")
    flush()

    time.sleep(0.55)
    for pulse in range(3):
        if big:
            pcol = [WHITE, GOLD_BRIGHT, GOLD, GOLD_MID, GOLD_DARK] if pulse % 2 == 0 else vgrad
            draw_scaled(L, "2026", pcol)
        else:
            gotoxy(max(1, cx - 2), cy)
            out(f"{BOLD}{WHITE if pulse % 2 == 0 else GOLD_BRIGHT}2026{RESET}")
        flush()
        time.sleep(0.22)

    for _ in range(4):
        for _ in range(3):
            sx = random.randint(2, max(2, w - 2))
            sy = random.randint(1, max(1, h - 2))
            gotoxy(sx, sy)
            out(f"{random.choice(SPARK_COLORS)}✦{RESET}")
        flush()
        time.sleep(0.08)

    particles = []
    if big:
        bx, by = full_scale(L, "2026")
        rows = year_block_rows("2026", bx, by)
        sx = max(1, cx - len(rows[0]) // 2 + 1)
        top = max(1, cy - len(rows) // 2)
        for r, row in enumerate(rows):
            for c, ch in enumerate(row):
                if ch == "█" and (r + c) % max(1, bx * by // 2) == 0:
                    ang = random.uniform(-math.pi, math.pi)
                    sp = random.uniform(0.8, 2.2)
                    particles.append({
                        "x": float(sx + c),
                        "y": float(top + r),
                        "vx": math.cos(ang) * sp * w / 40,
                        "vy": math.sin(ang) * sp * h / 45 - 0.3,
                        "color": random.choice([GOLD_BRIGHT, GOLD, CYAN, WHITE, ORANGE]),
                        "char": random.choice(["✦", "✧", "✶", "·", "*"]),
                        "life": random.uniform(0.9, 1.4),
                        "prev": None,
                    })
    else:
        for _ in range(26):
            ang = random.random() * math.tau
            particles.append({
                "x": float(cx), "y": float(cy),
                "vx": math.cos(ang) * random.uniform(1.0, 2.4),
                "vy": math.sin(ang) * random.uniform(0.6, 1.4),
                "color": random.choice(SPARK_COLORS),
                "char": random.choice(["✦", "✧", "·"]),
                "life": random.uniform(0.9, 1.3),
                "prev": None,
            })

    clear_screen()
    for _ in range(34):
        for p in particles:
            if p["prev"]:
                px, py = p["prev"]
                if in_bounds(px, py, w, h):
                    gotoxy(px, py)
                    out(" ")
            p["prev"] = (int(p["x"]), int(p["y"]))
            p["x"] += p["vx"] * 0.9
            p["y"] += p["vy"] * 0.75
            p["vy"] += 0.085
            p["vx"] *= 0.985
            p["life"] -= 0.04
            if p["life"] <= 0:
                continue
            ix, iy = int(p["x"]), int(p["y"])
            if in_bounds(ix, iy, w, h):
                gotoxy(ix, iy)
                out(f"{p['color']}{p['char']}{RESET}")
        flush()
        time.sleep(0.042)
        particles = [p for p in particles if p["life"] > 0]

    time.sleep(0.25)


def intro_stage2_timewheel(L):
    w, h = L["w"], L["h"]
    cx, cy = L["cx"], L["h"] // 2
    max_r = max(4, w // 2 - 2)
    yk = max(0.2, (h // 2 - 2) / max(1, max_r))

    frames = 36
    rotors = ["◴", "◷", "◶", "◵"]
    for step in range(frames):
        t = step / frames
        radius = max_r * (1.0 - 0.65 * t)
        pts = []
        n_pts = 48
        ang_off = step * 0.24
        for i in range(n_pts):
            ang = ang_off + (math.tau * i / n_pts)
            rx = cx + math.cos(ang) * radius
            ry = cy + math.sin(ang) * radius * yk
            pts.append((int(rx), int(ry)))

        for idx, (px, py) in enumerate(pts):
            if in_bounds(px, py, w, h):
                if idx % 5 == 0:
                    ch, col = "✦", GOLD_BRIGHT
                elif idx % 2 == 0:
                    ch, col = "·", GOLD
                else:
                    ch, col = "─", GOLD_DARK
                gotoxy(px, py)
                out(f"{col}{ch}{RESET}")

        for arm, spd in ((0.9, 2.0), (0.5, -1.4), (0.3, 3.1)):
            a = step * 0.28 * spd
            for dist in range(2, int(radius * arm) + 1):
                hx = int(cx + math.cos(a) * dist)
                hy = int(cy + math.sin(a) * dist * yk)
                if in_bounds(hx, hy, w, h):
                    gotoxy(hx, hy)
                    out(f"{GOLD_MID if dist % 2 == 0 else GOLD_BRIGHT}·{RESET}")

        if in_bounds(cx, cy, w, h):
            gotoxy(cx, cy)
            out(f"{BOLD}{GOLD_BRIGHT}◈{RESET}")

        if in_bounds(cx - 1, cy - 6, w, h):
            gotoxy(cx - 1, cy - 6)
            out(f"{GOLD_MID}{rotors[step % 4]}{RESET}")

        flush()
        time.sleep(0.052)

        for (px, py) in pts:
            if in_bounds(px, py, w, h):
                gotoxy(px, py)
                out(" ")
        for arm, spd in ((0.9, 2.0), (0.5, -1.4), (0.3, 3.1)):
            a = step * 0.28 * spd
            for dist in range(2, int(radius * arm) + 1):
                hx = int(cx + math.cos(a) * dist)
                hy = int(cy + math.sin(a) * dist * yk)
                if in_bounds(hx, hy, w, h):
                    gotoxy(hx, hy)
                    out(" ")

    time.sleep(0.2)


def intro_stage3_countdown(L):
    w, h = L["w"], L["h"]
    cx, cy = L["cx"], L["h"] // 2

    for num in ("3", "2", "1"):
        clear_screen()

        rx, ry = max(6, w // 2 - 4), max(6, h // 2 - 4)
        for rad in range(1, 15):
            col = GOLD_DARK if rad < 8 else GOLD_MID
            for deg in range(0, 360, 6):
                ang = math.radians(deg)
                x = int(cx + math.cos(ang) * rx * rad / 14)
                y = int(cy + math.sin(ang) * ry * rad / 14)
                if in_bounds(x, y, w, h):
                    gotoxy(x, y)
                    out(f"{col}·{RESET}")
            flush()
            time.sleep(0.032)

        if h >= 16 and w >= 24:
            vgrad = [GOLD_BRIGHT, GOLD, GOLD_MID, GOLD_DARK, GOLD_DEEP]
            draw_scaled(L, num, vgrad)
        else:
            gotoxy(cx, cy)
            out(f"{BOLD}{GOLD_BRIGHT}{num}{RESET}")
        flush()
        time.sleep(0.45)

        for orbit in range(3):
            ring_r = 1.0 - orbit * 0.12
            for i in range(24):
                ang = (math.tau / 24) * i + orbit * 0.5
                ox = int(cx + math.cos(ang) * rx * ring_r)
                oy = int(cy + math.sin(ang) * ry * ring_r)
                if in_bounds(ox, oy, w, h):
                    gotoxy(ox, oy)
                    out(f"{GOLD_BRIGHT if i % 2 == 0 else CYAN}✦{RESET}")
            if h >= 16 and w >= 24:
                draw_scaled(L, num, [WHITE if orbit % 2 == 0 else GOLD_BRIGHT] * 5)
            flush()
            time.sleep(0.22)

        time.sleep(0.18)

    out(f"{BOLD}{WHITE}{CLEAR}{HOME}{RESET}")
    flush()
    time.sleep(0.12)


def intro_stage4_rocket(L):
    w, h = L["w"], L["h"]
    cx = L["cx"]
    bottom_y = max(3, h - 2)
    target_y = min(bottom_y - 1, max(3, h // 4))

    rocket_y = float(bottom_y)
    trail = []
    frame = 0
    while rocket_y > target_y:
        rocket_y -= max(0.42, h / 70)
        frame += 1
        rx = int(cx + math.sin(frame * 0.35) * 2.2)
        ry = int(rocket_y)

        if len(trail) > 9:
            ox, oy = trail.pop(0)
            if in_bounds(ox, oy, w, h):
                gotoxy(ox, oy)
                out(" ")

        trail.append((rx, ry))
        for i, (tx, ty) in enumerate(trail):
            if not in_bounds(tx, ty, w, h):
                continue
            gotoxy(tx, ty)
            if i == len(trail) - 1:
                out(f"{BOLD}{WHITE}▲{RESET}")
            elif i >= len(trail) - 3:
                out(f"{GOLD_BRIGHT}╽{RESET}")
            elif i >= len(trail) - 6:
                out(f"{GOLD}│{RESET}")
            else:
                out(f"{GOLD_DARK}·{RESET}")
        flush()
        time.sleep(0.038)

    apex_x, apex_y = trail[-1] if trail else (cx, target_y)
    for _ in range(3):
        if in_bounds(apex_x, apex_y, w, h):
            gotoxy(apex_x, apex_y)
            out(f"{BOLD}{WHITE}✦{RESET}")
        flush()
        time.sleep(0.15)
        if in_bounds(apex_x, apex_y, w, h):
            gotoxy(apex_x, apex_y)
            out(f"{BOLD}{GOLD_BRIGHT}*{RESET}")
        flush()
        time.sleep(0.12)

    for tx, ty in trail:
        if in_bounds(tx, ty, w, h):
            gotoxy(tx, ty)
            out(" ")
    flush()

    bx, by = float(apex_x), float(apex_y)
    particles = []
    for _ in range(130):
        ang = random.random() * math.tau
        sp = random.uniform(0.55, 1.75)
        particles.append({
            "x": bx, "y": by,
            "vx": math.cos(ang) * sp * w / 34,
            "vy": math.sin(ang) * sp * h / 40,
            "life": random.uniform(0.85, 1.35),
            "color": random.choice(SPARK_COLORS),
            "char": random.choice(["*", "✦", "✧", "✶", "·"]),
            "prev": None,
        })

    for ring_r in range(1, max(2, max(w // 2, h * 3 // 4)), 3):
        for deg in range(0, 360, 8):
            ang = math.radians(deg)
            x = int(bx + math.cos(ang) * ring_r)
            y = int(by + math.sin(ang) * ring_r * 0.48)
            if in_bounds(x, y, w, h):
                gotoxy(x, y)
                out(f"{WHITE if ring_r < 5 else GOLD_BRIGHT}·{RESET}")
        flush()
        time.sleep(0.02)

    for _ in range(34):
        for p in particles:
            if p["life"] <= 0:
                continue
            if p["prev"]:
                px, py = p["prev"]
                if in_bounds(px, py, w, h):
                    gotoxy(px, py)
                    out(" ")
            p["prev"] = (int(p["x"]), int(p["y"]))
            p["x"] += p["vx"] * 1.05
            p["y"] += p["vy"] * 0.7
            p["vy"] += 0.07
            p["vx"] *= 0.99
            p["life"] -= 0.035
            ix, iy = int(p["x"]), int(p["y"])
            if in_bounds(ix, iy, w, h):
                gotoxy(ix, iy)
                out(f"{p['color']}{p['char']}{RESET}")
        flush()
        time.sleep(0.042)
        particles = [p for p in particles if p["life"] > 0]

    time.sleep(0.25)


def intro_stage5_vortex(L):
    w, h = L["w"], L["h"]
    cx, cy = L["cx"], L["h"] // 2
    max_r = max(4, w // 2 - 2)
    yk = max(0.2, (h // 2 - 2) / max(1, max_r))

    frames = 44
    prev_pts = []
    for step in range(frames):
        t = step / frames
        radius = max_r * (1.0 - 0.92 * t)
        arm_angle = step * 0.34

        cur_pts = []
        for arm in range(8):
            base = arm * (math.tau / 8) + arm_angle
            for k in range(6):
                r = radius * (1.0 - k * 0.11)
                ang = base + k * 0.22
                x = int(cx + math.cos(ang) * r)
                y = int(cy + math.sin(ang) * r * yk)
                cur_pts.append((x, y, arm == 0 or k == 0))

        for (px, py, _) in prev_pts:
            if in_bounds(px, py, w, h):
                gotoxy(px, py)
                out(" ")

        for idx, (x, y, bright) in enumerate(cur_pts):
            if in_bounds(x, y, w, h):
                gotoxy(x, y)
                if bright and idx % 3 == 0:
                    out(f"{BOLD}{GOLD_BRIGHT}✦{RESET}")
                elif idx % 2 == 0:
                    out(f"{GOLD}·{RESET}")
                else:
                    out(f"{GOLD_DARK}·{RESET}")

        prev_pts = cur_pts
        flush()
        time.sleep(0.045)

    for (px, py, _) in prev_pts:
        if in_bounds(px, py, w, h):
            gotoxy(px, py)
            out(" ")

    for r in range(4, 0, -1):
        clear_screen()
        for _ in range(max(1, (w * h) // (r * 14))):
            gotoxy(random.randint(1, max(1, w - 1)), random.randint(1, max(1, h - 1)))
            out(f"{random.choice(SPARK_COLORS)}✦{RESET}")
        for dx in range(-r, r + 1):
            for dy in (-1, 0, 1):
                x = cx + dx
                y = cy + dy
                if in_bounds(x, y, w, h):
                    gotoxy(x, y)
                    out(f"{BOLD}{GOLD_BRIGHT}✦{RESET}")
        flush()
        time.sleep(0.08)

    time.sleep(0.25)


def intro_stage6_curtain_split(L):
    w, h = L["w"], L["h"]
    steps = 14
    for step in range(steps + 1):
        p = step / steps
        ease = 1 - (1 - p) ** 2
        edge_l = int((w // 2) * ease)
        edge_r = w - edge_l

        if 1 <= edge_l < w:
            for y in range(1, h + 1):
                gotoxy(edge_l, y)
                out(f"{BOLD}{GOLD_BRIGHT}┃{RESET}" if step < steps else " ")
        if 1 <= edge_r < w:
            for y in range(1, h + 1):
                gotoxy(edge_r, y)
                out(f"{BOLD}{GOLD_BRIGHT}┃{RESET}" if step < steps else " ")
        flush()
        time.sleep(0.055)

    clear_screen()
    time.sleep(0.15)


def run_cinematic_intro():
    for stage in (intro_stage0_starlight, intro_stage1_year_shatter,
                  intro_stage2_timewheel, intro_stage3_countdown,
                  intro_stage4_rocket, intro_stage5_vortex,
                  intro_stage6_curtain_split):
        clear_screen()
        stage(make_layout(*term_size()))


# ================================================================
#  CARD FRAME + CONTENT
# ================================================================
def draw_frame_char(L, progress=1.0, from_corners=False):
    x, y, w, h = L["card_x"], L["card_y"], L["card_w"], L["card_h"]
    cx_card = x + w // 2
    cy_card = y + h // 2

    if not from_corners:
        half_w = max(0, int((w // 2 - 1) * progress))
        half_h = max(0, int((h // 2 - 1) * progress))
        gotoxy(max(1, cx_card - half_w), y)
        out(f"{GOLD_MID}{'═' * (half_w * 2 + 1)}{RESET}")
        gotoxy(max(1, cx_card - half_w), y + h - 1)
        out(f"{GOLD_MID}{'═' * (half_w * 2 + 1)}{RESET}")
        for dy in range(-half_h, half_h + 1):
            gotoxy(x, clamp(cy_card + dy, 1, h))
            out(f"{GOLD_MID}║{RESET}")
            gotoxy(x + w - 1, clamp(cy_card + dy, 1, h))
            out(f"{GOLD_MID}║{RESET}")
    else:
        seg_w = max(1, int(((w // 2) - 1) * progress))
        gotoxy(x, y)
        out(f"{GOLD_MID}╔{'═' * seg_w}{RESET}")
        gotoxy(max(1, x + w - 1 - seg_w), y)
        out(f"{GOLD_MID}{'═' * seg_w}╗{RESET}")
        gotoxy(x, y + h - 1)
        out(f"{GOLD_MID}╚{'═' * seg_w}{RESET}")
        gotoxy(max(1, x + w - 1 - seg_w), y + h - 1)
        out(f"{GOLD_MID}{'═' * seg_w}╝{RESET}")
        seg_h = max(1, int(((h // 2) - 1) * progress))
        for dy in range(1, seg_h + 1):
            gotoxy(x, min(h, y + dy))
            out(f"{GOLD_MID}║{RESET}")
            gotoxy(x + w - 1, min(h, y + dy))
            out(f"{GOLD_MID}║{RESET}")
            gotoxy(x, max(1, y + h - 1 - dy))
            out(f"{GOLD_MID}║{RESET}")
            gotoxy(x + w - 1, max(1, y + h - 1 - dy))
            out(f"{GOLD_MID}║{RESET}")

    if progress >= 1.0:
        for cx_, cy_ in [(x, y), (x + w - 1, y), (x, y + h - 1), (x + w - 1, y + h - 1)]:
            gotoxy(cx_, cy_)
            out(f"{BOLD}{GOLD_BRIGHT}✦{RESET}")


def animate_card_opening(L):
    clear_screen()
    x, y, w, h = L["card_x"], L["card_y"], L["card_w"], L["card_h"]

    corners = [(x, y), (x + w - 1, y), (x + w - 1, y + h - 1), (x, y + h - 1)]
    for cx_, cy_ in corners:
        gotoxy(cx_, cy_)
        out(f"{BOLD}{GOLD_BRIGHT}✦{RESET}")
        flush()
        time.sleep(0.12)

    time.sleep(0.15)

    steps = 18
    for step in range(1, steps + 1):
        p = step / steps
        draw_frame_char(L, progress=p, from_corners=True)
        flush()
        time.sleep(0.045)

    draw_frame_char(L, progress=1.0)
    flush()
    time.sleep(0.2)

    for frac in (0.25, 0.5, 0.75):
        gx = clamp(int(x + w * frac), x + 1, x + w - 2)
        gotoxy(gx, y)
        out(f"{BOLD}{WHITE}✦{RESET}")
        gotoxy(gx, y + h - 1)
        out(f"{BOLD}{WHITE}✦{RESET}")
        flush()
        time.sleep(0.09)
        gotoxy(gx, y)
        out(f"{GOLD_MID}═{RESET}")
        gotoxy(gx, y + h - 1)
        out(f"{GOLD_MID}═{RESET}")
        flush()
        time.sleep(0.05)


def compute_content_layout(L):
    x, y, w, h = L["card_x"], L["card_y"], L["card_w"], L["card_h"]
    cx = L["cx"]
    coords = {}

    if L["mode"] == "compact":
        top = y + max(2, (h - 9) // 2)
        coords["label_y"] = top
        coords["greet_y"] = top + 2
        coords["year_y"] = top + 4
        coords["msg_y"] = top + 6
        coords["foot_y"] = top + 8
        coords["protect_x1"] = x + 2
        coords["protect_x2"] = x + w - 3
        coords["protect_y1"] = y + 1
        coords["protect_y2"] = y + h - 2
        L["protect"] = (x, x + w, y, y + h)
        L["sky_h"] = 0
        L["skyline"] = set()
        return coords

    sc = L["scale"]
    extra = 5 * (sc - 1)
    top = y + max(2, (h - 17 - extra) // 2)
    coords["label_y"] = top
    coords["div1_y"] = top + 1
    coords["greet_y"] = top + 3
    coords["year_y"] = top + 5
    coords["msg_y"] = top + 11 + extra
    coords["div2_y"] = top + 14 + extra
    coords["foot_y"] = top + 15 + extra

    max_half_text = max(16, 19 * sc // 2 + 2)
    coords["protect_x1"] = cx - max_half_text
    coords["protect_x2"] = cx + max_half_text
    coords["protect_y1"] = top - 1
    coords["protect_y2"] = top + 16 + extra

    last = y + h - 2
    coords["count_y"] = top + 18 + extra if top + 18 + extra <= last else None
    if coords["count_y"]:
        coords["protect_y2"] = coords["count_y"]
    sky_h = min(7, last - coords["protect_y2"] - 1)
    L["sky_h"] = sky_h if sky_h >= 3 else 0
    L["skyline"] = set()
    L["protect"] = (coords["protect_x1"], coords["protect_x2"],
                    coords["protect_y1"], coords["protect_y2"])
    return coords


def put_centered(row_y, text, color=GOLD_BRIGHT, bold=True, cx=None):
    if cx is None:
        cx = term_size()[0] // 2
    start = max(1, cx - len(text) // 2)
    gotoxy(start, row_y)
    out(f"{BOLD if bold else ''}{color}{text}{RESET}")


def put_gold_centered(row_y, text, cx=None):
    if cx is None:
        cx = term_size()[0] // 2
    start = max(1, cx - len(text) // 2)
    ramp = [GOLD_BRIGHT, GOLD, GOLD_MID, GOLD_MID, GOLD_DARK]
    for i, ch in enumerate(text):
        gotoxy(start + i, row_y)
        out(" " if ch == " " else f"{BOLD}{ramp[i % len(ramp)]}{ch}{RESET}")


def typewrite_centered(row_y, text, cx, color=GOLD_BRIGHT, delay=0.032):
    start = max(1, cx - len(text) // 2)
    for i, ch in enumerate(text):
        gotoxy(start + i, row_y)
        out(" " if ch == " " else f"{BOLD}{color}{ch}{RESET}")
        flush()
        time.sleep(delay)


def reveal_content_animated(L, coords, fast=False):
    cx = L["cx"]
    d_char = 0.008 if fast else 0.032
    d_pause = 0.04 if fast else 0.14

    if L["mode"] == "compact":
        typewrite_centered(coords["label_y"], "✦ 2027 ✦", cx, GOLD_BRIGHT, delay=d_char)
        time.sleep(d_pause)
        typewrite_centered(coords["greet_y"], "HAPPY NEW YEAR", cx, GOLD_MID, delay=d_char)
        time.sleep(d_pause)
        gotoxy(max(1, cx - 2), coords["year_y"])
        out(f"{BOLD}{GOLD_BRIGHT}2027{RESET}")
        flush()
        time.sleep(d_pause)
        put_centered(coords["msg_y"], "Best Wishes", GOLD_DARK, cx=cx, bold=False)
        flush()
        return

    typewrite_centered(coords["label_y"], "THE CELEBRATION BEGINS", cx, GOLD_DARK, delay=d_char)
    time.sleep(d_pause)

    half = 11
    for grow in range(2, 11, 2):
        gotoxy(max(1, cx - 1 - grow), coords["div1_y"])
        out(f"{GOLD_DARK}{'─' * grow}{RESET}")
        gotoxy(cx + 2, coords["div1_y"])
        out(f"{GOLD_DARK}{'─' * grow}{RESET}")
        flush()
        time.sleep(0.04 if not fast else 0.015)
    gotoxy(max(1, cx - half), coords["div1_y"])
    out(f"{GOLD_DARK}{'─' * 10} ✦ {'─' * 10}{RESET}")
    flush()
    time.sleep(d_pause)

    typewrite_centered(coords["greet_y"], "HAPPY NEW YEAR", cx, GOLD_BRIGHT, delay=d_char * 1.3)
    time.sleep(d_pause)

    sc = L["scale"]
    rows = year_block_rows("2027", sc, sc)
    width = len(rows[0])
    start_x = max(1, cx - width // 2)
    vgrad = [c for c in (GOLD_BRIGHT, GOLD, GOLD_MID, GOLD_DARK, GOLD_DEEP) for _ in range(sc)]
    for i, row in enumerate(rows):
        gotoxy(start_x, coords["year_y"] + i)
        out(f"{BOLD}{vgrad[i]}{row}{RESET}")
        flush()
        time.sleep(0.06 if fast else 0.13)

    if not fast:
        for row_i in range(len(rows)):
            gotoxy(start_x, coords["year_y"] + row_i)
            out(f"{BOLD}{WHITE}{rows[row_i]}{RESET}")
            flush()
            time.sleep(0.05)
            gotoxy(start_x, coords["year_y"] + row_i)
            out(f"{BOLD}{vgrad[row_i]}{rows[row_i]}{RESET}")
            flush()
            time.sleep(0.04)

    time.sleep(d_pause)

    if not fast:
        typewrite_centered(coords["msg_y"], "May this year bring you", cx, GOLD_MID, delay=0.024)
        typewrite_centered(coords["msg_y"] + 1, "joy and endless blessings", cx, GOLD_MID, delay=0.024)
    else:
        put_gold_centered(coords["msg_y"], "May this year bring you", cx=cx)
        put_gold_centered(coords["msg_y"] + 1, "joy and endless blessings", cx=cx)
    flush()
    time.sleep(d_pause)

    gotoxy(max(1, cx - half), coords["div2_y"])
    out(f"{GOLD_DARK}{'─' * 10} ✦ {'─' * 10}{RESET}")
    flush()
    time.sleep(d_pause * 0.5)
    typewrite_centered(coords["foot_y"], "NEW BEGINNINGS · 2027", cx, GOLD_DARK, delay=d_char)
    flush()
    time.sleep(0.15)


# ================================================================
#  LIVE ANIMATIONS
# ================================================================
def get_side_zones(L, coords):
    x, y, w, h = L["card_x"], L["card_y"], L["card_w"], L["card_h"]
    px1, px2, py1, py2 = (coords["protect_x1"], coords["protect_x2"],
                          coords["protect_y1"], coords["protect_y2"])
    zones = []
    h -= L.get("sky_h", 0)
    if px1 - 2 >= x + 3:
        zones.append((x + 2, y + 2, px1 - 2, y + h - 3))
    if x + w - 3 >= px2 + 2:
        zones.append((px2 + 2, y + 2, x + w - 3, y + h - 3))
    if py1 - 1 >= y + 1:
        zones.append((x + 3, y + 1, x + w - 4, py1 - 1))
    if y + h - 2 >= py2 + 1:
        zones.append((x + 3, py2 + 1, x + w - 4, y + h - 2))
    return [z for z in zones if z[2] >= z[0] and z[3] >= z[1]]


class BorderWave:
    def __init__(self, L):
        self.L = L
        x, y, w, h = L["card_x"], L["card_y"], L["card_w"], L["card_h"]
        self.x, self.y, self.w, self.h = x, y, w, h
        self.perim = max(4, 2 * (w - 1) + 2 * (h - 1))
        self.pos = 0
        self.tail_len = 9
        self.prev_positions = []

    def _coord(self, p):
        x, y, w, h = self.x, self.y, self.w, self.h
        p %= self.perim
        if p < w - 1:
            return x + p, y
        p -= w - 1
        if p < h - 1:
            return x + w - 1, y + p
        p -= h - 1
        if p < w - 1:
            return x + w - 1 - p, y + h - 1
        p -= w - 1
        return x, y + h - 1 - p

    def _char_at(self, px, py):
        x, y, w, h = self.x, self.y, self.w, self.h
        if (px, py) in [(x, y), (x + w - 1, y), (x, y + h - 1), (x + w - 1, y + h - 1)]:
            return "✦"
        return "═" if (py == y or py == y + h - 1) else "║"

    def step(self):
        for p in self.prev_positions:
            px, py = self._coord(p)
            ch = self._char_at(px, py)
            color = GOLD_BRIGHT if ch == "✦" else GOLD_MID
            gotoxy(px, py)
            out(f"{color}{ch}{RESET}")
        self.pos = (self.pos + 1) % self.perim
        self.prev_positions = []
        tail_colors = [WHITE, GOLD_BRIGHT, GOLD_BRIGHT, GOLD, GOLD, GOLD_MID, GOLD_MID]
        for i in range(self.tail_len):
            p = (self.pos - i) % self.perim
            px, py = self._coord(p)
            self.prev_positions.append(p)
            ch = self._char_at(px, py)
            gotoxy(px, py)
            out(f"{BOLD if i < 2 else ''}{tail_colors[min(i, len(tail_colors)-1)]}{ch}{RESET}")


class CornerGlints:
    def __init__(self, L):
        x, y, w, h = L["card_x"], L["card_y"], L["card_w"], L["card_h"]
        self.corners = [(x, y), (x + w - 1, y), (x + w - 1, y + h - 1), (x, y + h - 1)]
        self.idx = 0
        self.timer = 0.0
        self.active_corner = None

    def step(self, dt):
        self.timer += dt
        if self.timer > 1.1:
            if self.active_corner:
                cx_, cy_ = self.active_corner
                gotoxy(cx_, cy_)
                out(f"{GOLD_BRIGHT}✦{RESET}")
            self.active_corner = self.corners[self.idx % 4]
            self.idx += 1
            self.timer = 0.0
        if self.active_corner:
            cx_, cy_ = self.active_corner
            pulse = int((self.timer * 10) % 2)
            gotoxy(cx_, cy_)
            out(f"{BOLD}{WHITE if pulse == 0 else GOLD_BRIGHT}✦{RESET}")


class SideSparks:
    def __init__(self, L, zones, count=10):
        self.L = L
        self.zones = zones
        self.items = [self._make() for _ in range(count)]

    def _make(self):
        if not self.zones:
            return None
        z = random.choice(self.zones)
        return {
            "x": float(random.randint(z[0], z[2])),
            "y": float(random.randint(z[1], z[3])),
            "phase": random.random() * math.tau,
            "speed": random.uniform(1.2, 2.6),
            "char": random.choice(["✦", "✧", "·", "✶"]),
            "color": random.choice(SPARK_COLORS),
            "on": False,
        }

    def step(self, t):
        for idx, it in enumerate(self.items):
            if it is None:
                continue
            a = (math.sin(t * it["speed"] + it["phase"]) + 1) / 2
            if a > 0.65:
                gotoxy(int(it["x"]), int(it["y"]))
                out(f"{it['color']}{it['char']}{RESET}")
                it["on"] = True
            elif it["on"]:
                gotoxy(int(it["x"]), int(it["y"]))
                out(" ")
                it["on"] = False
                if a < 0.15:
                    new_it = self._make()
                    if new_it:
                        self.items[idx] = new_it


class RisingSparks:
    def __init__(self, L, zones, count=5):
        self.L = L
        self.zones = zones
        self.items = [self._make() for _ in range(count)]

    def _make(self):
        if not self.zones:
            return None
        z = random.choice(self.zones)
        x = random.randint(z[0], z[2])
        return {
            "x": float(x), "y": float(z[3]), "z": z,
            "vy": random.uniform(0.28, 0.58),
            "color": random.choice([GOLD_BRIGHT, GOLD, GOLD_MID, CYAN]),
            "char": random.choice(["·", "·", "✦"]),
        }

    def step(self):
        for idx, p in enumerate(self.items):
            if p is None:
                continue
            ix, iy = int(p["x"]), int(p["y"])
            z = p["z"]
            if z[0] <= ix <= z[2] and z[1] <= iy <= z[3]:
                gotoxy(ix, iy)
                out(" ")
            p["y"] -= p["vy"]
            ix, iy = int(p["x"]), int(p["y"])
            if iy < z[1]:
                self.items[idx] = self._make()
                continue
            gotoxy(ix, iy)
            out(f"{p['color']}{p['char']}{RESET}")


def outside_card(L, x, y):
    """ফ্রেমের ভিতরের ফাঁকা আকাশ (লেখা ও শহর বাদে)।"""
    if not (1 < x < L["w"] and 1 < y < L["h"]):
        return False
    x1, x2, y1, y2 = L["protect"]
    if x1 <= x <= x2 and y1 <= y <= y2:
        return False
    return (x, y) not in L["skyline"]


def put_outside(L, x, y, s):
    if outside_card(L, x, y):
        gotoxy(x, y)
        out(s)


class ShootingStar:
    def __init__(self, L):
        self.L = L
        self.active = False
        self.timer = random.uniform(3.0, 6.0)
        self.x = self.y = 0.0
        self.vx = 2.4
        self.vy = 1.0
        self.trail = []

    def step(self, dt):
        L = self.L
        if not self.active:
            self.timer -= dt
            if self.timer <= 0:
                self.active = True
                if random.random() < 0.5:
                    self.x = float(random.randint(2, max(3, L["w"] // 3)))
                    self.vx = random.uniform(1.8, 2.6)
                else:
                    self.x = float(random.randint(max(3, L["w"] * 2 // 3), max(4, L["w"] - 2)))
                    self.vx = -random.uniform(1.8, 2.6)
                self.y = float(random.randint(2, max(3, L["h"] // 4)))
                self.vy = random.uniform(0.65, 1.1)
                self.trail = []
            return

        self.x += self.vx
        self.y += self.vy
        self.trail.append((int(self.x), int(self.y)))
        if len(self.trail) > 6:
            put_outside(L, *self.trail.pop(0), " ")

        if self.x > L["w"] + 5 or self.x < -5 or self.y > L["h"] + 5:
            for tx, ty in self.trail:
                put_outside(L, tx, ty, " ")
            self.trail = []
            self.active = False
            self.timer = random.uniform(3.5, 6.5)
            return

        for i, (tx, ty) in enumerate(self.trail):
            if i == len(self.trail) - 1:
                put_outside(L, tx, ty, f"{BOLD}{WHITE}✦{RESET}")
            elif i >= len(self.trail) - 3:
                put_outside(L, tx, ty, f"{GOLD_BRIGHT}·{RESET}")
            else:
                put_outside(L, tx, ty, f"{GOLD_DARK}·{RESET}")


class ExteriorFirework:
    """রকেট উপরে উঠে, তারপর নানা প্যাটার্নে ফেটে ধীরে ধীরে মিলিয়ে যায়।"""

    STYLES = ("ring", "double_ring", "willow", "star", "spiral")

    def __init__(self, cx, cy, L, start_y, style=None):
        self.L = L
        self.x, self.target = cx, cy
        self.rocket_y = float(start_y)
        self.trail = []
        self.particles = None
        self.color = random.choice(SPARK_COLORS)
        self.color2 = random.choice(SPARK_COLORS)
        self.style = style or random.choice(self.STYLES)

    def _burst(self):
        self.particles = []
        if self.style == "double_ring":
            for ring_idx, (n, sp_scale, col) in enumerate((
                (14, 0.55, self.color2),
                (22, 1.05, self.color),
            )):
                for i in range(n):
                    ang = math.tau * i / n + ring_idx * 0.2
                    sp = random.uniform(0.9, 1.1) * sp_scale
                    self.particles.append({
                        "x": float(self.x), "y": float(self.target),
                        "vx": math.cos(ang) * sp * 2.0,
                        "vy": math.sin(ang) * sp * 1.0,
                        "life": random.uniform(0.85, 1.25),
                        "grav": 1.1, "drag": 0.94, "col": col,
                        "prev": None,
                    })
        elif self.style == "willow":
            n = 26
            for i in range(n):
                ang = math.tau * i / n + random.uniform(-0.1, 0.1)
                sp = random.uniform(0.5, 1.2)
                self.particles.append({
                    "x": float(self.x), "y": float(self.target),
                    "vx": math.cos(ang) * sp * 1.7,
                    "vy": math.sin(ang) * sp * 0.8 - 0.3,
                    "life": random.uniform(1.1, 1.6),
                    "grav": 1.9, "drag": 0.95, "col": GOLD_BRIGHT,
                    "prev": None,
                })
        elif self.style == "star":
            n = 25
            for i in range(n):
                ang = math.tau * i / n
                sp = 0.55 + 0.65 * abs(math.cos(2.5 * ang))
                self.particles.append({
                    "x": float(self.x), "y": float(self.target),
                    "vx": math.cos(ang) * sp * 2.0,
                    "vy": math.sin(ang) * sp * 1.0,
                    "life": random.uniform(0.9, 1.3),
                    "grav": 0.9, "drag": 0.94, "col": self.color,
                    "prev": None,
                })
        elif self.style == "spiral":
            n = 24
            for i in range(n):
                ang = math.tau * i / n
                sp = 0.4 + 0.8 * (i / n)
                self.particles.append({
                    "x": float(self.x), "y": float(self.target),
                    "vx": math.cos(ang) * sp * 2.1,
                    "vy": math.sin(ang) * sp * 1.05,
                    "life": random.uniform(0.9, 1.35),
                    "grav": 1.0, "drag": 0.95, "col": self.color if i % 2 == 0 else self.color2,
                    "prev": None,
                })
        else:
            n = 22
            for i in range(n):
                ang = math.tau * i / n
                sp = random.uniform(0.85, 1.15)
                self.particles.append({
                    "x": float(self.x), "y": float(self.target),
                    "vx": math.cos(ang) * sp * 2.0,
                    "vy": math.sin(ang) * sp * 1.0,
                    "life": random.uniform(0.8, 1.3),
                    "grav": 1.2, "drag": 0.94, "col": self.color,
                    "prev": None,
                })

    def update(self, dt):
        for x, y in self.trail:
            put_outside(self.L, x, y, " ")
        if self.particles is None:
            self.rocket_y -= dt * 14
            y = int(self.rocket_y)
            if y <= self.target:
                self.trail = []
                self._burst()
                return
            self.trail = [(self.x, y), (self.x, y + 1), (self.x, y + 2)]
            for (x, ty), ch in zip(self.trail, (f"{WHITE}▲", f"{GOLD}│", f"{GOLD_DEEP}·")):
                put_outside(self.L, x, ty, ch + RESET)
            return
        for p in self.particles:
            if p["prev"]:
                put_outside(self.L, *p["prev"], " ")
            p["life"] -= dt
            p["prev"] = None
            if p["life"] <= 0:
                continue
            p["x"] += p["vx"] * dt * 8
            p["y"] += p["vy"] * dt * 4
            p["vx"] *= p["drag"]
            p["vy"] = p["vy"] * p["drag"] + dt * p["grav"]
            life = p["life"]
            if life > 0.8:
                ch = f"{BOLD}{WHITE}✦"
            elif life > 0.4:
                ch = f"{p['col']}*"
            else:
                ch = f"{DIM}{p['col']}·"
            p["prev"] = (int(p["x"]), int(p["y"]))
            put_outside(self.L, *p["prev"], ch + RESET)
        self.particles = [p for p in self.particles if p["life"] > 0]

    def dead(self):
        return self.particles is not None and not self.particles


class GoldDust:
    """কার্ডের আকাশে ধীরে ঝরে পড়া সোনালি কণা।"""

    def __init__(self, L):
        self.L = L
        count = max(8, L["w"] // 4)
        self.items = [self._make(random.uniform(2, max(3, L["h"] - 2))) for _ in range(count)]

    def _make(self, y=2.0):
        return {"x": random.randint(2, max(2, self.L["w"] - 2)), "y": y,
                "v": random.uniform(2.0, 5.0), "phase": random.random() * math.tau,
                "color": random.choice([GOLD, GOLD_MID, GOLD_DARK]), "prev": None}

    def step(self, t, dt):
        for i, p in enumerate(self.items):
            if p["prev"]:
                put_outside(self.L, *p["prev"], " ")
            p["y"] += p["v"] * dt
            if p["y"] >= self.L["h"] - 1:
                self.items[i] = self._make()
                continue
            x = int(p["x"] + math.sin(t * 1.5 + p["phase"]) * 1.5)
            p["prev"] = (x, int(p["y"]))
            put_outside(self.L, *p["prev"], f"{p['color']}·{RESET}")


class ConfettiShower:
    """উৎসবের রঙিন কনফেটি ঝরে পড়া।"""

    SHAPES = ("▪", "▫", "▴", "▾", "♦", "✧")

    def __init__(self, L):
        self.L = L
        count = max(6, L["w"] // 8)
        self.items = [self._make(random.uniform(2, max(3, L["h"] - 2))) for _ in range(count)]

    def _make(self, y=2.0):
        return {
            "x": float(random.randint(2, max(2, self.L["w"] - 2))),
            "y": y,
            "v": random.uniform(2.5, 4.5),
            "amp": random.uniform(1.2, 2.8),
            "phase": random.random() * math.tau,
            "color": random.choice([GOLD_BRIGHT, CYAN, RED, GREEN, PURPLE, PINK, ORANGE]),
            "prev": None,
        }

    def step(self, t, dt):
        for i, p in enumerate(self.items):
            if p["prev"]:
                put_outside(self.L, *p["prev"], " ")
            p["y"] += p["v"] * dt
            if p["y"] >= self.L["h"] - self.L.get("sky_h", 0) - 1:
                self.items[i] = self._make()
                continue
            x = int(p["x"] + math.sin(t * 2.2 + p["phase"]) * p["amp"])
            y = int(p["y"])
            shape = self.SHAPES[int(t * 4 + i) % len(self.SHAPES)]
            p["prev"] = (x, y)
            put_outside(self.L, x, y, f"{p['color']}{shape}{RESET}")


class SparkFountain:
    """দুই পাশের নিচ থেকে মাঝে মাঝে সোনালি ফুলঝুরির ফোয়ারা।"""

    def __init__(self, L, coords):
        self.L = L
        self.bases = []
        y_base = L["h"] - L.get("sky_h", 0) - 2
        if y_base > 8:
            if coords["protect_x1"] >= 10:
                self.bases.append(max(4, coords["protect_x1"] // 2))
            if L["w"] - coords["protect_x2"] >= 10:
                self.bases.append(min(L["w"] - 4, (coords["protect_x2"] + L["w"]) // 2))
        self.y_base = y_base
        self.particles = []
        self.timer = 4.0

    def step(self, dt):
        if not self.bases:
            return
        self.timer += dt
        cycle = self.timer % 10.0
        if cycle < 3.0 and len(self.particles) < 28:
            for bx in self.bases:
                if random.random() < 0.65:
                    self.particles.append({
                        "x": float(bx),
                        "y": float(self.y_base),
                        "vx": random.uniform(-3.8, 3.8),
                        "vy": -random.uniform(7.5, 12.5),
                        "life": random.uniform(0.75, 1.15),
                        "color": random.choice([GOLD_BRIGHT, GOLD, WHITE, ORANGE, CYAN]),
                        "prev": None,
                    })

        alive = []
        for p in self.particles:
            if p["prev"]:
                put_outside(self.L, *p["prev"], " ")
            p["life"] -= dt
            if p["life"] <= 0:
                continue
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            p["vy"] += 11.0 * dt
            ix, iy = int(p["x"]), int(p["y"])
            if iy > self.y_base:
                continue
            p["prev"] = (ix, iy)
            ch = "✦" if p["life"] > 0.6 else ("*" if p["life"] > 0.25 else "·")
            put_outside(self.L, ix, iy, f"{BOLD if p['life'] > 0.6 else ''}{p['color']}{ch}{RESET}")
            alive.append(p)
        self.particles = alive


def draw_shimmer(rows, x, y, base_colors, pos):
    """আলোর একটা তির্যক রেখা লেখার উপর দিয়ে চলে যায়।"""
    x = max(1, x)
    for r, row in enumerate(rows):
        line = []
        for c, ch in enumerate(row):
            d = abs(c + r - pos)
            color = WHITE if d < 1.5 else GOLD_BRIGHT if d < 3.5 else base_colors[r]
            line.append(color + ch)
        gotoxy(x, y + r)
        out(BOLD + "".join(line) + RESET)


class Shimmer:
    def __init__(self, L, coords):
        self.L, self.coords = L, coords
        self.t = 0.0

    def step(self, dt):
        self.t = (self.t + dt) % 3.2
        pos = self.t * 28 - 4
        cx = self.L["cx"]
        greet = "HAPPY NEW YEAR"
        draw_shimmer([greet], cx - len(greet) // 2, self.coords["greet_y"], [GOLD], pos)
        sc = self.L["scale"]
        rows = year_block_rows("2027", sc, sc)
        draw_shimmer(rows, cx - len(rows[0]) // 2, self.coords["year_y"],
                     [c for c in (GOLD_BRIGHT, GOLD, GOLD_MID, GOLD_DARK, GOLD_DEEP) for _ in range(sc)], pos - 6)


class DividerSparkle:
    """ডিভাইডার লাইনের ওপর দিয়ে আলোর তরঙ্গ বয়ে যায়।"""

    LINE = f"{'─' * 10} ✦ {'─' * 10}"

    def __init__(self, L, coords):
        self.cx = L["cx"]
        self.ys = [coords["div1_y"], coords["div2_y"]]
        self.t = 0.0

    def step(self, dt):
        self.t = (self.t + dt) % 3.6
        pos = self.t * 14 - 3
        x0 = max(1, self.cx - len(self.LINE) // 2)
        for idx, y in enumerate(self.ys):
            p = pos if idx == 0 else (len(self.LINE) - pos)
            buf = []
            for c, ch in enumerate(self.LINE):
                if ch == "✦":
                    col = WHITE if int(self.t * 4) % 2 == 0 else GOLD_BRIGHT
                    buf.append(f"{BOLD}{col}{ch}{RESET}")
                else:
                    d = abs(c - p)
                    col = WHITE if d < 1.2 else (GOLD_BRIGHT if d < 2.8 else GOLD_DARK)
                    buf.append(f"{col}{ch}{RESET}")
            gotoxy(x0, y)
            out("".join(buf))


class WishRotator:
    """শুভেচ্ছা বার্তা ফেড হয়ে বদলায়।"""
    WISHES = [
        ("May this year bring you", "joy and endless blessings"),
        ("May every single morning", "find you full of hope"),
        ("Good health, sweet moments", "and dreams that come true"),
        ("New chapters, new courage", "and brighter horizons"),
    ]
    FADE = [236, 58, 94, 136, 178]
    HOLD = 5.0

    def __init__(self, L, coords):
        self.L, self.coords = L, coords
        self.idx, self.t = 0, 1.0

    def step(self, dt):
        self.t += dt
        if self.t > self.HOLD + 1.0:
            self.t = 0.0
            self.idx = (self.idx + 1) % len(self.WISHES)
        if self.t < 0.5:
            level = self.t / 0.5
        elif self.t > self.HOLD + 0.5:
            level = (self.HOLD + 1.0 - self.t) / 0.5
        else:
            level = 1.0
        color = f"\033[38;5;{self.FADE[int(clamp(level, 0, 1) * 4)]}m"
        width = min(29, self.L["card_w"] - 2)
        for i, text in enumerate(self.WISHES[self.idx]):
            put_centered(self.coords["msg_y"] + i, text[:width].center(width),
                         color, cx=self.L["cx"])


class SkyLanterns:
    """আকাশে দুলতে দুলতে উপরে ওঠা ফানুস।"""

    def __init__(self, L):
        self.L = L
        count = max(3, L["w"] // 16)
        self.items = [self._make(random.uniform(2, max(3, L["h"] - 2))) for _ in range(count)]

    def _make(self, y=None):
        L = self.L
        return {"x": random.randint(2, max(2, L["w"] - 2)),
                "y": float(L["h"] - L.get("sky_h", 0) - 1 if y is None else y),
                "v": random.uniform(1.0, 2.2), "phase": random.random() * math.tau,
                "prev": []}

    def step(self, t, dt):
        for i, p in enumerate(self.items):
            for x, y in p["prev"]:
                put_outside(self.L, x, y, " ")
            p["y"] -= p["v"] * dt
            if p["y"] < 1:
                self.items[i] = self._make()
                continue
            x = int(p["x"] + math.sin(t * 0.8 + p["phase"]) * 2)
            y = int(p["y"])
            flame = ORANGE if math.sin(t * 9 + p["phase"]) > 0 else GOLD
            put_outside(self.L, x, y, f"{BOLD}{flame}◆{RESET}")
            put_outside(self.L, x, y + 1, f"{GOLD_DEEP}╵{RESET}")
            p["prev"] = [(x, y), (x, y + 1)]


def new_year_countdown():
    left = int(time.mktime((2027, 1, 1, 0, 0, 0, 0, 0, -1)) - time.time())
    if left <= 0:
        return "★ WELCOME 2027 ★"
    d, rem = divmod(left, 86400)
    h, rem = divmod(rem, 3600)
    m, sec = divmod(rem, 60)
    return f"{d}d {h:02}h {m:02}m {sec:02}s"


class LiveFooter:
    """ফুটারে কাউন্টডাউন বা শুভেচ্ছা পালা করে দেখায়।"""

    def __init__(self, L, coords):
        self.L, self.coords = L, coords
        self.has_dedicated_countdown = bool(coords.get("count_y"))
        self.t = 0.0

    def step(self, dt):
        self.t += dt
        if self.has_dedicated_countdown:
            if self.t % 10 < 5:
                text, color = "NEW BEGINNINGS · 2027", GOLD_DARK
            else:
                text, color = "✦ CHEERS TO 2027 ✦", GOLD_MID
        else:
            if self.t % 12 < 8:
                text, color = new_year_countdown(), GOLD_BRIGHT
            else:
                text, color = "NEW BEGINNINGS · 2027", GOLD_DARK
        width = min(23, self.L["card_w"] - 2)
        put_centered(self.coords["foot_y"], text.center(width), color, cx=self.L["cx"])


class YearGlitter:
    """2027-এর ফাঁকা জায়গায় ক্ষণিকের ঝিকিমিকি।"""

    def __init__(self, L, coords):
        sc = L["scale"]
        rows = year_block_rows("2027", sc, sc)
        x0 = max(1, L["cx"] - len(rows[0]) // 2)
        self.cells = [(x0 + c, coords["year_y"] + r)
                      for r, row in enumerate(rows)
                      for c, ch in enumerate(row) if ch == " "]
        self.count = min(2 * sc, len(self.cells))

    def step(self):
        if self.count <= 0:
            return
        for x, y in random.sample(self.cells, self.count):
            gotoxy(x, y)
            out(f"{random.choice([WHITE, GOLD_BRIGHT, CYAN])}{random.choice('✦✧·')}{RESET}")


class ExteriorStars:
    def __init__(self, L):
        self.L = L
        self.stars = []
        for _ in range((L["w"] * L["h"]) // 45):
            x = random.randint(2, max(2, L["w"] - 1))
            y = random.randint(2, max(2, L["h"] - 1))
            if outside_card(L, x, y):
                self.stars.append({"x": x, "y": y,
                                   "phase": random.random() * math.tau,
                                   "speed": random.uniform(0.8, 2.2),
                                   "on": False})

    def step(self, t):
        for s in self.stars:
            a = (math.sin(t * s["speed"] + s["phase"]) + 1) / 2
            if a > 0.7:
                gotoxy(s["x"], s["y"])
                out(f"{GOLD_BRIGHT}✦{RESET}" if a > 0.85 else f"{GOLD_DARK}·{RESET}")
                s["on"] = True
            elif s["on"]:
                gotoxy(s["x"], s["y"])
                out(" ")
                s["on"] = False


class Skyline:
    """শহরের ছায়া, জানালার বাতি মিটমিট করে।"""

    def __init__(self, L):
        self.windows, self.timer = [], 0.0
        self.cells = {}
        height, x = L["sky_h"], 2
        while height and x < L["w"] - 1:
            bw = random.randint(3, 6)
            bh = random.randint(2, height)
            for dx in range(min(bw, L["w"] - x)):
                for dy in range(bh):
                    pos = (x + dx, L["h"] - 1 - dy)
                    window = dy < bh - 1 and dx % 2 == 1 and dx < bw - 1
                    self.cells[pos] = window
                    if window:
                        self.windows.append(pos)
            x += bw + 1
        L["skyline"] = set(self.cells)
        for pos, window in self.cells.items():
            self._paint(pos, window and random.random() < 0.5)

    def _paint(self, pos, lit):
        gotoxy(*pos)
        if self.cells[pos]:
            out(f"\033[48;5;236m{GOLD if lit else GOLD_DEEP}▪{RESET}")
        else:
            out(f"\033[48;5;236m {RESET}")

    def step(self, dt):
        self.timer += dt
        if self.timer > 0.25 and self.windows:
            self.timer = 0.0
            for pos in random.sample(self.windows, min(3, len(self.windows))):
                self._paint(pos, random.random() < 0.6)


def draw_countdown(L, coords):
    """২০২৭ সালের ১ জানুয়ারি রাত ১২টা পর্যন্ত লাইভ কাউন্টডাউন।"""
    if not coords.get("count_y"):
        return
    left = int(time.mktime((2027, 1, 1, 0, 0, 0, 0, 0, -1)) - time.time())
    if left > 0:
        d, rest = divmod(left, 86400)
        hh, rest = divmod(rest, 3600)
        mm, ss = divmod(rest, 60)
        text = f"◷ {d}d {hh:02d}h {mm:02d}m {ss:02d}s"
        color = CYAN
    else:
        text = "✦ WELCOME 2027 ✦"
        color = random.choice([GOLD_BRIGHT, WHITE])
    put_centered(coords["count_y"], text.center(min(24, L["w"] - 2)), color, cx=L["cx"])


def launch_fireworks(L, coords, count):
    """লেখার উপরে, নিচে বা দুই পাশের ফাঁকা আকাশে আতশবাজি।"""
    top, bottom = coords["protect_y1"], coords["protect_y2"]
    px1, px2 = coords["protect_x1"], coords["protect_x2"]
    end = L["h"] - L.get("sky_h", 0) - 2
    areas = []
    if top >= 8:
        areas.append((4, max(5, L["w"] - 4), 3, top - 3, top - 1))
    if end - bottom >= 6:
        areas.append((4, max(5, L["w"] - 4), bottom + 2, end - 3, end))
    if px1 >= 12 and end >= 10:
        areas.append((5, px1 - 4, 3, max(4, end // 2), end))
    if L["w"] - px2 >= 12 and end >= 10:
        areas.append((px2 + 4, L["w"] - 5, 3, max(4, end // 2), end))

    result = []
    for i in range(count if areas else 0):
        x_lo, x_hi, y_lo, y_hi, start = random.choice(areas)
        fx = random.randint(min(x_lo, x_hi), max(x_lo, x_hi))
        fy = random.randint(min(y_lo, y_hi), max(y_lo, y_hi))
        result.append(ExteriorFirework(fx, fy, L, start + i * 2))
    return result


def quiet_keyboard():
    """কিবোর্ডের চাপ যেন স্ক্রিনে না ছাপে (Ctrl+C কাজ করবে)।"""
    try:
        import termios
        fd = sys.stdin.fileno()
        old = termios.tcgetattr(fd)
        new = termios.tcgetattr(fd)
        new[3] &= ~(termios.ECHO | termios.ICANON)
        termios.tcsetattr(fd, termios.TCSANOW, new)
    except Exception:
        return lambda: None

    def restore():
        try:
            termios.tcflush(fd, termios.TCIFLUSH)
            termios.tcsetattr(fd, termios.TCSANOW, old)
        except Exception:
            pass
    return restore


def repaint_static(L, coords):
    """লেখার অংশ নতুন করে আঁকে, বাড়তি দাগ মুছে যায়।"""
    if L["mode"] != "big":
        return
    x1, x2 = max(2, coords["protect_x1"]), min(L["w"] - 1, coords["protect_x2"])
    top = coords["label_y"]
    for y in (top + 2, top + 4, coords["msg_y"] - 1, coords["msg_y"] + 2,
              coords["msg_y"] + 5):
        if 1 < y < L["h"]:
            gotoxy(x1, y)
            out(" " * max(1, x2 - x1 + 1))
    put_centered(top, "THE CELEBRATION BEGINS".center(min(29, L["w"] - 2)),
                 GOLD_DARK, bold=False, cx=L["cx"])


# ================================================================
#  MAIN
# ================================================================
def build_scene(L, coords):
    big = L["mode"] == "big"
    side_zones = get_side_zones(L, coords)
    border_wave = BorderWave(L) if big else None
    border_wave2 = BorderWave(L) if big else None
    if border_wave2:
        border_wave2.pos = border_wave2.perim // 2
    return {
        "big": big,
        "border_wave": border_wave,
        "border_wave2": border_wave2,
        "corner_glints": CornerGlints(L) if big else None,
        "side_sparks": SideSparks(L, side_zones, count=12 if big else 5),
        "rising": RisingSparks(L, side_zones, count=5 if big else 2),
        "shooting": ShootingStar(L),
        "ext_stars": ExteriorStars(L),
        "city": Skyline(L),
        "dust": GoldDust(L),
        "confetti": ConfettiShower(L) if big else None,
        "fountain": SparkFountain(L, coords) if big else None,
        "shimmer": Shimmer(L, coords) if big else None,
        "dividers": DividerSparkle(L, coords) if big else None,
        "wishes": WishRotator(L, coords) if big else None,
        "lanterns": SkyLanterns(L),
        "footer": LiveFooter(L, coords) if big else None,
        "glitter": YearGlitter(L, coords) if big else None,
    }


def run():
    restore_keyboard = quiet_keyboard()
    out("\033[?1049h")
    hide_cursor()
    start_music()

    err_msg = None
    exit_code = 0

    try:
        run_cinematic_intro()

        L = make_layout(*term_size())
        coords = compute_content_layout(L)
        animate_card_opening(L)

        reveal_content_animated(L, coords, fast=False)

        scene = build_scene(L, coords)
        fireworks = launch_fireworks(L, coords, 3)

        finale_timer = 0.0
        count_timer = 1.0
        firework_timer = 0.0
        t = 0.0
        last_size = term_size()
        DT = 0.05

        while True:
            t += DT
            firework_timer += DT
            finale_timer += DT

            cur_size = term_size()
            if cur_size != last_size:
                last_size = cur_size
                L = make_layout(*cur_size)
                clear_screen()
                draw_frame_char(L, progress=1.0)
                coords = compute_content_layout(L)
                reveal_content_animated(L, coords, fast=True)
                scene = build_scene(L, coords)
                fireworks = launch_fireworks(L, coords, 2)
                finale_timer = 0.0
                firework_timer = 0.0
                flush()
                continue

            out("\033[?2026h")  # পুরো ফ্রেম একসাথে দেখাও (ফ্লিকার কমে)
            scene["ext_stars"].step(t)
            scene["dust"].step(t, DT)
            if scene["confetti"]:
                scene["confetti"].step(t, DT)
            scene["lanterns"].step(t, DT)
            if scene["fountain"]:
                scene["fountain"].step(DT)

            if scene["border_wave2"]:
                scene["border_wave2"].step()
            if scene["border_wave"]:
                scene["border_wave"].step()
            if scene["corner_glints"]:
                scene["corner_glints"].step(DT)
            scene["shooting"].step(DT)

            if finale_timer > 16.0:
                fireworks += launch_fireworks(L, coords, 5)
                finale_timer, firework_timer = 0.0, 0.0
            elif firework_timer > 2.2:
                fireworks += launch_fireworks(L, coords, 1)
                firework_timer = 0.0

            for fw in fireworks:
                fw.update(DT)
            fireworks = [fw for fw in fireworks if not fw.dead()]

            scene["side_sparks"].step(t)
            scene["rising"].step()
            scene["city"].step(DT)

            count_timer += DT
            if count_timer >= 0.5:
                count_timer = 0.0
                repaint_static(L, coords)
                draw_countdown(L, coords)

            if scene["shimmer"]:
                scene["shimmer"].step(DT)
                scene["dividers"].step(DT)
                scene["wishes"].step(DT)
                scene["glitter"].step()
                scene["footer"].step(DT)

            out("\033[?2026l")
            flush()
            time.sleep(DT)

    except KeyboardInterrupt:
        exit_code = 0
    except Exception as e:
        err_msg = f"Error: {e}"
        exit_code = 1
    finally:
        stop_music()
        out("\033[?2026l")
        show_cursor()
        restore_keyboard()
        out("\033[?1049l")
        flush()
        if err_msg:
            print(err_msg)
        else:
            print("✦ Thanks for celebrating! ✦")
        if _music_notice:
            print(_music_notice)

    sys.exit(exit_code)


if __name__ == "__main__":
    run()