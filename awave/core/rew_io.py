"""Чтение экспорта REW (Frequency response → текст: Гц, дБ, фаза°) и приведение к общей сетке."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


class RewFormatError(ValueError):
    """Файл не похож на экспорт АЧХ+ФЧХ из REW."""


@dataclass
class Measurement:
    freq: np.ndarray
    mag_db: np.ndarray
    phase_deg: np.ndarray
    title: str = ""
    meta: dict = None  # timing_mode, timing_ref (из .mdat), snr_db


@dataclass
class GridResponse:
    """Отклик на общей лог-сетке: линейная амплитуда и РАЗВЁРНУТАЯ фаза (рад)."""

    f: np.ndarray
    mag: np.ndarray
    phi: np.ndarray
    bulk_delay_s: float = 0.0
    phimin: np.ndarray = None  # минимально-фазовая фаза по исходному замеру, на той же сетке
    meta: dict = None
    ext: dict = None  # расширенная сетка (весь диапазон замера): f, mag, phi (развёрнутая), valid — для оценки прихода


def estimate_snr_db(mag_db) -> float:
    """Грубая оценка запаса сигнал/шум: пик АЧХ минус «полка» шума (10-й процентиль по уровню).

    Для замера без шума в хвостах оценка завышена, поэтому используется только как предупреждение.
    """
    m = np.asarray(mag_db, dtype=float)
    m = m[np.isfinite(m)]
    if len(m) < 20:
        return 0.0
    return float(m.max() - np.percentile(m, 10))


def make_grid(f_lo: float = 20.0, f_hi: float = 20000.0, ppo: int = 96) -> np.ndarray:
    octaves = np.log2(f_hi / f_lo)
    n = int(round(octaves * ppo)) + 1
    return np.geomspace(f_lo, f_hi, n)


def _parse_line(s: str):
    if ";" in s:
        toks = [t for t in s.split(";") if t.strip()]
    elif "\t" in s:
        toks = [t for t in s.split("\t") if t.strip()]
    elif " " in s:
        toks = s.split()
    else:
        toks = s.split(",")
    vals = []
    for t in toks:
        try:
            vals.append(float(t.strip().replace(",", ".")))
        except ValueError:
            return None
    return vals


def read_rew_txt(path: str, need_phase: bool = True) -> Measurement:
    rows = []
    title = ""
    two_col = 0
    with open(path, "r", encoding="utf-8-sig", errors="replace") as fh:
        for line in fh:
            s = line.strip()
            if not s:
                continue
            if s.startswith("*"):
                if not title and "Measurement" not in s and len(s) > 2:
                    title = s.lstrip("* ").strip()
                continue
            vals = _parse_line(s)
            if vals is None:
                continue
            if len(vals) == 2:
                two_col += 1
            if len(vals) >= 3:
                rows.append(vals[:3])
            elif len(vals) == 2 and not need_phase:
                rows.append([vals[0], vals[1], 0.0])
    if not rows:
        if two_col:
            raise RewFormatError(
                "В файле нет столбца фазы. Экспортируйте АЧХ вместе с фазой "
                "(Frequency response → Export → Text, столбцы Freq, SPL, Phase)."
            )
        raise RewFormatError("Не удалось найти числовые данные (Гц, дБ, фаза°).")
    a = np.asarray(rows, dtype=float)
    a = a[np.isfinite(a).all(axis=1) & (a[:, 0] > 0)]
    if len(a) < 20:
        raise RewFormatError("Слишком мало точек в файле замера.")
    a = a[np.argsort(a[:, 0])]
    _, uniq = np.unique(a[:, 0], return_index=True)
    a = a[uniq]
    return Measurement(a[:, 0], a[:, 1], a[:, 2], title, {"snr_db": estimate_snr_db(a[:, 1])})


def estimate_bulk_delay(f, mag_db, phase_deg, tmax: float = 0.03, step: float = 1e-5) -> float:
    """Положение пика импульсной характеристики (с учётом loopback), по АЧХ+ФЧХ."""
    sel = f >= 20.0
    ff, mm, pp = f[sel], mag_db[sel], phase_deg[sel]
    if len(ff) < 10:
        return 0.0
    stride = max(1, len(ff) // 4000)
    ff, mm, pp = ff[::stride], mm[::stride], pp[::stride]
    df = np.gradient(ff)
    z = (10 ** (mm / 20.0)) * df * np.exp(1j * np.deg2rad(pp))
    # опора по времени может быть «позже» сигнала (отрицательная задержка), поэтому ищем и ниже нуля
    taus = np.arange(-0.01, tmax, step)
    acc = np.empty(len(taus))
    chunk = 500
    for i in range(0, len(taus), chunk):
        t = taus[i : i + chunk]
        acc[i : i + chunk] = np.abs(np.exp(2j * np.pi * np.outer(t, ff)) @ z)
    return float(taus[int(np.argmax(acc))])


def to_grid(meas: Measurement, grid: np.ndarray) -> GridResponse:
    f = meas.freq
    tau0 = estimate_bulk_delay(f, meas.mag_db, meas.phase_deg)
    ph = np.deg2rad(meas.phase_deg)
    resid = np.unwrap(ph + 2 * np.pi * f * tau0)
    phi_u = resid - 2 * np.pi * f * tau0
    lf, lg = np.log(f), np.log(grid)
    mag_db = np.interp(lg, lf, meas.mag_db)
    phi = np.interp(lg, lf, phi_u)
    from .dsp import min_phase

    phimin = np.interp(lg, lf, min_phase(f, 10 ** (meas.mag_db / 20.0)))
    meta = dict(meas.meta or {})
    meta.setdefault("snr_db", estimate_snr_db(meas.mag_db))
    meta["bulk_delay_ms"] = tau0 * 1e3
    return GridResponse(grid.copy(), 10 ** (mag_db / 20.0), phi, tau0, phimin, meta, _extended(f, meas.mag_db, phi_u))


def _extended(f, mag_db, phi_u, ppo: int = 96):
    """Весь диапазон замера на логарифмической сетке + маска «здесь есть данные» (вне дыр и границ замера)."""
    f = np.asarray(f, float)
    lo, hi = max(float(f[0]), 0.5), min(float(f[-1]), 24000.0)
    if hi <= lo * 2:
        return None
    fe = make_grid(lo, hi, ppo)
    lf, le = np.log2(f), np.log2(fe)
    mag_e = np.interp(le, lf, mag_db)
    phi_e = np.interp(le, lf, phi_u)
    j = np.clip(np.searchsorted(lf, le), 1, len(lf) - 1)
    dist = np.minimum(np.abs(le - lf[j - 1]), np.abs(le - lf[j]))
    gap = max(1.0 / 10.0, 2.5 * float(np.median(np.diff(lf))))
    return {"f": fe, "mag": 10 ** (mag_e / 20.0), "phi": phi_e, "valid": dist < gap,
            "sigma": _phase_noise(f, phi_u, fe)}


def _phase_noise(f, phi, fe, half_oct: float = 0.125, min_pts: int = 12):
    """Локальный СКО шума фазы (рад) на сетке fe: медиана |третьей разности| сырой фазы в окне ±half_oct
    (расширяется до min_pts точек). Третья разность почти не чувствительна к гладкой кривизне фазы."""
    f = np.asarray(f, float)
    if len(f) < 40:
        return np.full(len(fe), 0.05)
    d3 = np.abs(phi[3:] - 3 * phi[2:-1] + 3 * phi[1:-2] - phi[:-3])
    fc = f[1:-2] * 0 + 0.5 * (f[1:-2] + f[2:-1])  # центр четвёрки точек
    lf = np.log2(fc)
    out = np.empty(len(fe))
    le = np.log2(fe)
    for i, x in enumerate(le):
        a, b = np.searchsorted(lf, [x - half_oct, x + half_oct])
        if b - a < min_pts:
            m = (a + b) // 2
            a, b = max(0, m - min_pts // 2), min(len(lf), m + min_pts // 2)
        out[i] = np.median(d3[a:b]) / 0.6745 / np.sqrt(20.0) if b > a else 1.0
    return out


def check_aliasing(meas: Measurement) -> bool:
    """True, если шаг по частоте слишком велик для надёжной развёртки фазы."""
    f = meas.freq
    tau0 = estimate_bulk_delay(f, meas.mag_db, meas.phase_deg)
    ph = np.deg2rad(meas.phase_deg) + 2 * np.pi * f * tau0
    steps = np.abs(np.diff(np.angle(np.exp(1j * ph))))
    # шум в тихой части спектра не считаем: оцениваем только значимые по уровню точки
    strong = (meas.mag_db >= meas.mag_db.max() - 40.0) & (f >= 20.0)
    ok = strong[1:] & strong[:-1]
    if ok.sum() < 10:
        return False
    return bool(np.mean(steps[ok] > 2.8) > 0.02)


# ---------------------------------------------------------------------------
# Файлы проектов REW (.mdat): набор измерений в Java-сериализации
# ---------------------------------------------------------------------------
_MDAT_CACHE: dict = {}


def _sval(v) -> str:
    if v is None:
        return ""
    for a in ("value", "_value"):
        if hasattr(v, a):
            return str(getattr(v, a))
    return str(v)


def read_rew_mdat(path: str) -> list:
    """Возвращает список Measurement (АЧХ + фаза в градусах) из файла .mdat REW.

    Поддерживаются измерения с линейной сеткой частот (обычный результат свипа).
    """
    import os

    key = (os.path.abspath(path), os.path.getmtime(path))
    if key in _MDAT_CACHE:
        return _MDAT_CACHE[key]
    try:
        import javaobj.v2 as javaobj
    except ImportError as e:  # pragma: no cover
        raise RewFormatError("Для чтения .mdat нужен пакет javaobj-py3.") from e
    try:
        with open(path, "rb") as fh:
            objs = javaobj.load(fh)
    except Exception as e:  # noqa: BLE001
        raise RewFormatError(f"Не удалось прочитать .mdat: {e}") from e

    out, skipped_log = [], 0
    for i, o in enumerate(objs):
        if getattr(getattr(o, "classdesc", None), "name", None) != "roomeqwizard.MeasData":
            continue
        d = {}
        for _cd, fl in o.field_data.items():
            for k, v in fl.items():
                d[getattr(k, "name", k)] = v
        spl, phs = d.get("splValues"), d.get("phaseValues")
        if spl is None or phs is None:
            continue
        if d.get("isLogSpaced"):
            skipped_log += 1
            continue
        mag = np.asarray(list(spl), dtype=float)
        ph = np.asarray(list(phs), dtype=float)
        if len(mag) != len(ph) or len(mag) < 20:
            continue
        freq = float(d["startFreq"]) + float(d["freqStep"]) * np.arange(len(mag))
        ok = freq > 0
        title = _sval(d.get("shortDesc")) or _sval(d.get("sourceFileName")) or f"#{len(out) + 1}"
        tmode = getattr(d.get("timingReferenceMode"), "constant", None)
        meta = {
            "timing_mode": str(tmode) if tmode is not None else "",
            "timing_ref": _sval(d.get("timingRefName")),
            "snr_db": estimate_snr_db(mag[ok]),
        }
        out.append(Measurement(freq[ok], mag[ok], ph[ok], title, meta))
    if not out:
        extra = " (измерения с лог-сеткой не поддерживаются)" if skipped_log else ""
        raise RewFormatError("В .mdat не найдено измерений с АЧХ и фазой" + extra + ".")
    _MDAT_CACHE[key] = out
    return out


def load_measurement(path: str, index: int = -1, need_phase: bool = True) -> Measurement:
    """Единая точка загрузки: текстовый экспорт или измерение из .mdat по номеру."""
    if path.lower().endswith(".mdat"):
        ms = read_rew_mdat(path)
        i = 0 if index < 0 else index
        if i >= len(ms):
            raise RewFormatError(f"В файле только {len(ms)} измерений, а нужно №{i + 1}.")
        return ms[i]
    return read_rew_txt(path, need_phase)


def to_grid_mag(meas: Measurement, grid: np.ndarray) -> GridResponse:
    """Только амплитуда на общей сетке (для замеров MMM: их фаза не используется)."""
    mag_db = np.interp(np.log(grid), np.log(meas.freq), meas.mag_db)
    return GridResponse(grid.copy(), 10 ** (mag_db / 20.0), np.zeros_like(grid), 0.0, None, dict(meas.meta or {}))
