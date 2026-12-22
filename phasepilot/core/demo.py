"""Синтетические замеры в формате экспорта REW (Freq / SPL / Phase) — для демо и тестов."""
from __future__ import annotations

import os

import numpy as np

from .dsp import filter_response
from .model import Channel, Project, preset_channels
from .rew_io import make_grid

C_SOUND = 343.0
LOOPBACK_MS = 0.6  # постоянная латентность интерфейса, как при loopback-референсе

# имя канала -> (расстояние до уха, м; уровень, dB; fs драйвера, Hz; инверсия проводки)
_GEOM = {
    "Твитер лев": (0.90, -3.0, 1500, False),
    "Мид лев": (1.00, 0.0, 150, False),
    "Вуфер лев": (1.05, 1.0, 45, False),
    "Твитер прав": (1.15, -3.0, 1500, False),
    "Мид прав": (1.30, 0.0, 150, False),
    "Вуфер прав": (1.35, 1.0, 45, True),   # намеренно перевёрнутая проводка
    "Rear fill лев": (1.60, -8.0, 120, False),
    "Rear fill прав": (1.90, -8.0, 120, False),
    "Саб лев": (2.30, 2.0, 28, False),
    "Саб прав": (2.40, 2.0, 28, False),
    "Саб": (2.35, 2.0, 28, False),
}


def _driver_hp(f, fs, q=0.7):
    s = 1j * f / fs
    return s * s / (s * s + s / q + 1.0)


def synth_channel(ch: Channel, f, dist_m, level_db, fs, invert, extra_delay_ms=0.0):
    h = np.ones_like(f, dtype=complex)
    h *= _driver_hp(f, fs)
    if ch.hp.active:
        h *= filter_response(f, ch.hp.kind, ch.hp.slope, ch.hp.freq, True)
    if ch.lp.active:
        h *= filter_response(f, ch.lp.kind, ch.lp.slope, ch.lp.freq, False)
    h *= 10 ** (level_db / 20.0)
    if invert:
        h *= -1
    t = dist_m / C_SOUND + (LOOPBACK_MS + extra_delay_ms) * 1e-3
    return h * np.exp(-2j * np.pi * f * t)


def write_rew_txt(path, f, h, title="PhasePilot synthetic"):
    mag = 20 * np.log10(np.maximum(np.abs(h), 1e-12))
    ph = np.degrees(np.angle(h))
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(f"* {title}\n* Freq(Hz)\tSPL(dB)\tPhase(degrees)\n")
        for a, b, c in zip(f, mag, ph):
            fh.write(f"{a:.4f}\t{b:.3f}\t{c:.3f}\n")


def make_demo_project(out_dir: str, preset: str = "3way_rear_sub1") -> Project:
    os.makedirs(out_dir, exist_ok=True)
    f = make_grid(2.0, 20000.0, 48)  # 1/48 окт от 2 Hz, как в реальном экспорте REW
    chans = preset_channels(preset)
    for ch in chans:
        dist, lvl, fs, inv = _GEOM[ch.name]
        h = synth_channel(ch, f, dist, lvl, fs, inv)
        path = os.path.join(out_dir, ch.name.replace(" ", "_") + ".txt")
        write_rew_txt(path, f, h, ch.name)
        ch.file = path
    return Project(name="Демо: 3-way + rear fill + саб", channels=chans)
