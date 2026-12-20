"""Уровни каналов: целевая кривая, замеры MMM и расчёт gain «по самому тихому излучателю».

Принцип. Для каждого канала берётся уровень его АЧХ в рабочей полосе (между частотами среза фильтров),
отсчитанный от целевой кривой: e = 10·lg среднее(10^((L − T)/10)) — мощностное среднее, устойчивое к узким провалам.
Самый тихий (относительно цели) излучатель остаётся без изменений, остальные уменьшаются до него:
gain = e_min − e ≤ 0. Усиления нет — запас по громкости не расходуется.
Rear fill ставится на заданный сдвиг ниже фронта (rear_offset_db) и участвует в выборе самого тихого по этому правилу.

Фазу и время прихода MMM не даёт (усреднение по позициям размазывает их), поэтому здесь используется только амплитуда.
"""
from __future__ import annotations

import numpy as np

from .rew_io import RewFormatError, _parse_line

LO_OPEN = 30.0  # нижняя граница полосы канала без ВЧ-фильтра, Гц
HI_OPEN = 16000.0  # верхняя граница полосы канала без НЧ-фильтра, Гц


def read_target(path: str):
    """Целевая кривая: текст «частота, дБ» (комментарии *, #, ;). Возвращает (f, дБ), отсортированные по частоте."""
    rows = []
    try:
        with open(path, "r", encoding="utf-8-sig", errors="replace") as fh:
            for line in fh:
                s = line.strip()
                if not s or s[0] in "*#;":
                    continue
                v = _parse_line(s)
                if v is not None and len(v) >= 2 and v[0] > 0:
                    rows.append(v[:2])
    except OSError as e:
        raise RewFormatError(f"Целевая кривая: {e}") from e
    if len(rows) < 5:
        raise RewFormatError("Целевая кривая: нужен текстовый файл с парами «частота, дБ» (не менее 5 точек).")
    a = np.asarray(rows, dtype=float)
    a = a[np.isfinite(a).all(axis=1)]
    a = a[np.argsort(a[:, 0])]
    _, u = np.unique(a[:, 0], return_index=True)
    a = a[u]
    return a[:, 0], a[:, 1]


def target_on_grid(grid, target):
    """Целевая кривая (дБ) на сетке grid; вне заданного диапазона — значения крайних точек."""
    if target is None:
        return np.zeros_like(grid, dtype=float)
    tf, td = target
    return np.interp(np.log(grid), np.log(tf), td)


def channel_band(ch):
    lo = ch.hp.freq if ch.hp.active else LO_OPEN
    hi = ch.lp.freq if ch.lp.active else HI_OPEN
    if hi <= lo * 1.15:  # вырожденная полоса — расширяем
        lo, hi = lo / 1.2, hi * 1.2
    return float(lo), float(hi)


def band_level_db(f, mag, t_db, lo, hi) -> float:
    """Мощностное среднее (L − T) в полосе [lo, hi], дБ. Сетка логарифмическая, поэтому среднее арифметическое равномерно по октавам."""
    m = (f >= lo) & (f <= hi)
    if m.sum() < 3:
        raise ValueError("слишком узкая полоса для оценки уровня")
    d = 20 * np.log10(np.maximum(mag[m], 1e-12)) - t_db[m]
    return float(10 * np.log10(np.mean(10 ** (d / 10.0))))


def compute_gains(chs, level_resps, sources, s, target=None):
    """chs — включённые каналы; level_resps — отклики для оценки уровня (GridResponse); sources — 'mmm'/'fixed' по каналам.

    Возвращает (список словарей по каналам, список предупреждений).
    """
    f = level_resps[0].f
    t_db = target_on_grid(f, target)
    warns = []
    e, band = [], []
    for c, r in zip(chs, level_resps):
        lo, hi = channel_band(c)
        try:
            e.append(band_level_db(f, r.mag, t_db, lo, hi))
        except ValueError:
            raise ValueError(f"Канал «{c.name}»: слишком узкая рабочая полоса для оценки уровня.") from None
        band.append((lo, hi))
    rear = [c.driver == "rear_fill" for c in chs]
    # приведённый уровень: для тыла вычитаем желаемый сдвиг (тыл должен быть на rear_offset_db ниже фронта)
    n = [ei - (s.rear_offset_db if rf else 0.0) for ei, rf in zip(e, rear)]
    ref = min(n)
    quiet = chs[int(np.argmin(n))].name
    step = max(float(s.gain_step_db), 0.0)
    out = []
    for k, c in enumerate(chs):
        g = ref - n[k]
        if step > 0:
            g = round(g / step) * step
        if g < -s.gain_max_cut_db:
            warns.append(f"«{c.name}»: нужное снижение {g:.1f} дБ больше допустимых {s.gain_max_cut_db:.0f} дБ — проверьте уровни замеров.")
            g = -float(s.gain_max_cut_db)
        out.append({
            "name": c.name, "gain_db": round(float(g), 3), "level_db": round(float(e[k]), 2),
            "band": [band[k][0], band[k][1]], "source": sources[k], "rear": bool(rear[k]),
        })
    if any(x == "fixed" for x in sources):
        names = ", ".join(c.name for c, x in zip(chs, sources) if x == "fixed")
        warns.append("Уровень рассчитан по замеру в одной точке (нет замера MMM): " + names +
                     ". В одной точке мешают интерференционные провалы — для уровней надёжнее MMM.")
    if target is None:
        warns.append("Целевая кривая не задана — уровни выравниваются по плоской АЧХ в рабочих полосах.")
    return out, warns, quiet
