"""Текстовый отчёт и CSV с рекомендуемыми настройками DSP."""
from __future__ import annotations

import csv

from .model import DRIVERS, ROT_MODES, SIDES, Project
from .optimizer import Result


def settings_rows(result: Result):
    return [
        (c.name, SIDES.get(c.side, c.side), DRIVERS.get(c.driver, c.driver),
         f"{c.delay_ms:.2f}", f"{c.pol_deg}°", f"{c.rot_deg:.0f}°")
        for c in result.channels
    ]


def write_csv(result: Result, path: str) -> None:
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["Канал", "Сторона", "Излучатель", "Задержка, мс", "Полярность", "Phase rotation"])
        w.writerows(settings_rows(result))


def build_text(result: Result, project: Project) -> str:
    s = project.settings
    L = []
    L.append(f"Awave — {project.name}")
    L.append("=" * 60)
    L.append("")
    L.append("РЕКОМЕНДУЕМЫЕ НАСТРОЙКИ DSP (абсолютные значения)")
    L.append(f"{'Канал':<18}{'Задержка, мс':>13}{'Полярность':>12}{'Rotation':>10}")
    for c in result.channels:
        L.append(f"{c.name:<18}{c.delay_ms:>13.2f}{str(c.pol_deg) + '°':>12}{f'{c.rot_deg:.0f}°':>10}")
    L.append("")
    L.append("КРОССОВЕРЫ (когерентность суммы 0…1, 1 = полностью синфазно)")
    if result.pairs:
        for p in result.pairs:
            L.append(f"  {p.a_name} + {p.b_name} @ {p.fc:.0f} Гц: {p.mean_before:.2f} → {p.mean_after:.2f}")
    else:
        L.append("  пары не найдены — проверьте частоты и типы фильтров")
    L.append("")
    L.append("СЦЕНА: разница прихода правый − левый, мс (0 = симметрично)")
    for drv, nl, nr, b, a in result.lr:
        L.append(f"  {DRIVERS.get(drv, drv)} ({nl} / {nr}): {b:+.2f} → {a:+.2f}")
    sc = result.scene
    if sc:
        L.append("")
        L.append("СЦЕНА: суммарные левая и правая стороны (без rear fill), до → после")
        L.append(f"  ITD (R позже L), 200–1600 Гц: {sc['itd_before_ms']:+.3f} → {sc['itd_after_ms']:+.3f} мс")
        for b in sc["bands"]:
            L.append(f"  {b['lo']:>4}–{b['hi']:<5} Гц: ILD {b['ild_before']:+.1f} → {b['ild_after']:+.1f} дБ, "
                     f"когерентность L/R {b['coh_before']:.2f} → {b['coh_after']:.2f}")
        la = {(x['left'], x['right']): x for x in sc.get("levels_after", [])}
        if la:
            L.append("  Уровни пар (правый − левый, в рабочей полосе). Рекомендация — подстроить gain в DSP:")
            for x in la.values():
                if abs(x["diff_db"]) >= 1.0:
                    L.append(f"    {x['left']} / {x['right']} ({x['lo']:.0f}–{x['hi']:.0f} Гц): {x['diff_db']:+.1f} дБ"
                             f" → убавить правый на {x['diff_db']:.1f} дБ" if x["diff_db"] > 0 else
                             f"    {x['left']} / {x['right']} ({x['lo']:.0f}–{x['hi']:.0f} Гц): {x['diff_db']:+.1f} дБ"
                             f" → убавить левый на {-x['diff_db']:.1f} дБ")
                else:
                    L.append(f"    {x['left']} / {x['right']}: {x['diff_db']:+.1f} дБ — в норме")
    if result.rear:
        L.append("")
        L.append(f"REAR FILL: запаздывание относительно фронта (цель {s.rear_lag_min_ms:.1f}–{s.rear_lag_max_ms:.1f} мс)")
        for name, b, a in result.rear:
            L.append(f"  {name}: {b:+.2f} → {a:+.2f} мс")
    if result.warnings:
        L.append("")
        L.append("ВНИМАНИЕ")
        L += [f"  • {w}" for w in result.warnings]
    L.append("")
    L.append("ПРИМЕЧАНИЯ")
    L.append(f"  • Модель phase rotation: {ROT_MODES.get(s.rot_mode, s.rot_mode)}. "
             "Убедитесь, что она соответствует вашему DSP; при расхождении смотрите результат повторного замера.")
    L.append("  • Полярность определена относительно соседних полос. Абсолютную полярность "
             "системы проверьте отдельно (импульс в REW должен быть положительным).")
    L.append("  • Расчёт по замеру в одной точке (место водителя). После применения настроек снимите замеры заново.")
    return "\n".join(L)
