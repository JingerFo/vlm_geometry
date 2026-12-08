"""Графики геометрии и автономный HTML-отчёт."""

from __future__ import annotations

import base64
import html
import io
import math
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

from src.aircraft_geometry import interp_param_at_eta, safe_parse_json
from src.atmosphere import compute_isa_atmosphere
from src.cdmin_calc import calc_cd_min, build_cdmin_inputs_from_ui
from src.ui_theme import ACCENT, EXPORT, HEADING, apply_plot_style


def render_figure_to_base64_img(figure) -> str:
    """Отрендерить рисунок в PNG для автономного HTML без файлов рядом с отчётом."""
    buffer = io.BytesIO()
    figure.savefig(buffer, format="png", dpi=150, bbox_inches="tight", facecolor="white")
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def _float(inputs: dict[str, Any], key: str, default: float = 0.0) -> float:
    return float(safe_parse_json(inputs.get(key), default) or default)


def _surface_outline(chord_spec: Any, sweep_spec: Any, semispan: float, x_root: float = 0.0):
    if semispan <= 0:
        return np.array([]), np.array([])
    chord_spec = safe_parse_json(chord_spec, [])
    sweep_spec = safe_parse_json(sweep_spec, 0.0)
    eta = np.linspace(0.0, 1.0, 300)
    y = eta * semispan
    chords = np.array([interp_param_at_eta(chord_spec, point) for point in eta])
    x25 = np.zeros_like(y)
    for index in range(1, len(y)):
        sweep = math.radians(interp_param_at_eta(sweep_spec, float((eta[index] + eta[index - 1]) / 2)))
        x25[index] = x25[index - 1] + (y[index] - y[index - 1]) * math.tan(sweep)
    xle = x_root + x25 - 0.25 * chords + 0.25 * chords[0]
    xte = xle + chords
    return np.r_[xle, xte[::-1], xle[0]], np.r_[y, y[::-1], y[0]]


def create_planform_figure(inputs: dict[str, Any], data: dict[str, Any]):
    """Показать 2D-контуры агрегатов в интерактивном пространстве X-Y-Z."""
    figure = plt.figure(figsize=(10, 6.3), constrained_layout=True)
    ax = figure.add_subplot(111, projection="3d")
    fuselage = data.get("fuselage", {})
    fuselage_length = fuselage.get("length", 0.0)
    fuselage_width = fuselage.get("width", 0.0)
    fuselage_x = _float(inputs, "fuse_dx", -0.25 * fuselage_length)
    if fuselage_length > 0 and fuselage_width > 0:
        x = np.linspace(fuselage_x, fuselage_x + fuselage_length, 150)
        half_width = fuselage_width / 2 * np.sin(np.pi * (x - fuselage_x) / fuselage_length) ** 0.55
        fuselage_vertices = list(zip(np.r_[x, x[::-1]], np.r_[half_width, -half_width[::-1]], np.zeros(2 * len(x))))
        ax.add_collection3d(Poly3DCollection([fuselage_vertices], facecolors="#DCE7F5", edgecolors=HEADING, alpha=0.85, label="Фюзеляж"))

    def draw_symmetric(chord_key: str, sweep_key: str, span_key: str, label: str, color: str, x_root: float = 0.0):
        x, y = _surface_outline(inputs.get(chord_key), inputs.get(sweep_key), _float(inputs, span_key), x_root)
        if x.size:
            right = list(zip(x, y, np.zeros_like(x)))
            left = list(zip(x, -y, np.zeros_like(x)))
            ax.add_collection3d(Poly3DCollection([right, left], facecolors=color, edgecolors=HEADING, alpha=0.65, linewidths=1.2, label=label))

    draw_symmetric("chord_wing", "sweep_wing", "semispan_wing", "Крыло", "#8DB9F2")
    go_x = data.get("x_25_mac_ref", 0.0) + data.get("relative", {}).get("L_go", 0.0) - 0.25 * data.get("go", {}).get("c_root", 0.0)
    draw_symmetric("chord_go", "sweep_go", "semispan_go", "ГО", "#95D5B2", go_x)

    # Проекция ВО показана сверху по одну сторону оси симметрии.
    vo_x = data.get("x_25_mac_ref", 0.0) + data.get("relative", {}).get("L_vo", 0.0) - 0.25 * data.get("vo", {}).get("c_root", 0.0)
    x_vo, y_vo = _surface_outline(inputs.get("chord_vo"), inputs.get("sweep_vo"), _float(inputs, "semispan_vo"), vo_x)
    if x_vo.size:
        ax.add_collection3d(Poly3DCollection([list(zip(x_vo, y_vo, np.zeros_like(x_vo)))], facecolors="#F6BD60", edgecolors=HEADING, alpha=0.7, linewidths=1.2, label="Проекция ВО"))

    ref = data.get("reference", {})
    b = ref.get("semispan_ref", 0.0)
    c0 = ref.get("c_root_ref", 0.0)
    ct = ref.get("c_tip_ref", 0.0)
    x0 = ref.get("x0_ref", 0.0)
    tip_x = x0 + b * math.tan(math.radians(ref.get("sweep_LE_deg_ref", 0.0)))
    if b > 0:
        px = [x0, tip_x, tip_x + ct, x0 + c0, x0]
        py = [0, b, b, 0, 0]
        ax.plot(px, py, [0] * len(px), "--", color="#5B6573", lw=1.2, label="Базовая трапеция")
        ax.plot(px, [-value for value in py], [0] * len(px), "--", color="#5B6573", lw=1.2)
        mac_x = ref.get("x_LE_mac_ref", 0.0)
        mac_y = ref.get("y_mac_ref", 0.0)
        mac = ref.get("mac_ref", 0.0)
        ax.plot([mac_x, mac_x + mac], [mac_y, mac_y], [0, 0], color="#D32F2F", lw=2.2, label="САХ базовой трапеции")
        ax.scatter([ref.get("x_25_mac_ref", 0.0)], [mac_y], [0], color="#D32F2F", s=28)

    if bool(inputs.get("nacelle_enable", False)):
        count = max(0, int(_float(inputs, "nacelle_count")))
        length, width = _float(inputs, "nacelle_length"), _float(inputs, "nacelle_width")
        nx, ny = _float(inputs, "nacelle_x"), _float(inputs, "nacelle_y")
        for sign in ([1, -1] if count >= 2 else [1]):
            ax.add_collection3d(Poly3DCollection([[(nx, sign * ny - width / 2, 0), (nx + length, sign * ny - width / 2, 0), (nx + length, sign * ny + width / 2, 0), (nx, sign * ny + width / 2, 0)]], facecolors="#B8C4D6", edgecolors=HEADING, alpha=0.9, label="Гондола" if sign == 1 else None))
    x_min, x_max = ax.get_xlim3d()
    ax.plot([x_min, x_max], [0, 0], [0, 0], color="#697586", lw=0.8, label="ПСС (Z = 0)")
    ax.set_xlabel("X, м")
    ax.set_ylabel("Y, м")
    ax.set_zlabel("Z, м")
    ax.set_title("2D-модель летательного аппарата в пространстве X-Y-Z", color=HEADING, fontweight="bold", pad=12)
    ax.view_init(elev=27, azim=-63)
    ax.set_proj_type("ortho")
    ax.grid(True, linestyle="--", alpha=0.45)
    ax.legend(loc="upper left", fontsize=8, ncol=2)
    return figure


def create_cdmin_figure(inputs: dict[str, Any], data: dict[str, Any]):
    figure, (ax_curve, ax_bar) = plt.subplots(1, 2, figsize=(12, 6.5))
    altitude = _float(inputs, "altitude", 1000.0)
    velocity = _float(inputs, "velocity", 96.0)
    current_atm = compute_isa_atmosphere(altitude, velocity)
    calc_inputs = build_cdmin_inputs_from_ui(inputs, M=current_atm["M"], H_km=altitude / 1000)
    speeds = np.linspace(max(30, velocity * 0.45), max(80, velocity * 1.55), 60)
    colors = [ACCENT, EXPORT, "#D97706"]
    for height_km, color in zip((0.0, 5.0, 10.0), colors):
        atmospheres = [compute_isa_atmosphere(height_km * 1000, speed) for speed in speeds]
        cds = [calc_cd_min(atm["M"], height_km, calc_inputs)[0] for atm in atmospheres]
        ax_curve.plot(speeds, cds, color=color, lw=2, label=f"H = {height_km:.0f} км")
    ax_curve.scatter([velocity], [data["cdmin"]["cd_min_total"]], color="#D32F2F", s=45, zorder=6, label="Текущая точка")
    apply_plot_style(ax_curve, xlabel="V, м/с", ylabel="CDmin", title="CDmin по скорости и высоте")
    ax_curve.legend(fontsize=8)

    breakdown = data.get("cdmin", {}).get("breakdown", [])
    names = [entry.get("Агрегат", "?") for entry in breakdown]
    values = [entry.get("CD_MIN", 0.0) for entry in breakdown]
    total = sum(values) or 1.0
    indices = np.arange(len(names))
    bars = ax_bar.barh(indices, values, color="#6EA8E7")
    ax_bar.set_yticks(indices, [str(index) for index in indices], fontsize=9)
    ax_bar.invert_yaxis()
    for bar, value in zip(bars, values):
        ax_bar.text(bar.get_width(), bar.get_y() + bar.get_height() / 2, f" {value:.4f} ({value / total * 100:.1f}%)", va="center", fontsize=8)
    apply_plot_style(ax_bar, xlabel="Вклад в CDmin", title="Вклады агрегатов")
    # Пустые Line2D дают текстовую легенду без цветных прямоугольников.
    handles = [Line2D([], [], linestyle="none", label=f"{index} — {name}") for index, name in enumerate(names)]
    ax_bar.legend(
        handles=handles,
        title="Агрегаты",
        loc="lower right",
        fontsize=8,
        title_fontsize=8,
        frameon=True,
        handlelength=0,
        handletextpad=0,
    )
    figure.tight_layout()
    return figure


def _fmt(value: Any, digits: int = 3) -> str:
    try:
        return f"{float(value):.{digits}f}"
    except (ValueError, TypeError):
        return "-"


def render_geometry_summary_html(data: dict[str, Any], *, plan_image: str = "", cdmin_image: str = "") -> str:
    """Сформировать HTML-сводку без графических вложений."""
    cd = data.get("cdmin", {})
    ref, wing, go, vo = data.get("reference", {}), data.get("wing", {}), data.get("go", {}), data.get("vo", {})
    controls, rel = data.get("controls", {}), data.get("relative", {})
    # В итоговом словаре CDmin уже есть высота и число Маха. Восстанавливаем
    # V, rho и q для самодостаточной HTML-сводки без зависимости от UI.
    height_m = float(cd.get("H_km", 0.0) or 0.0) * 1000.0
    atmosphere_at_rest = compute_isa_atmosphere(height_m, 0.0)
    velocity = float(cd.get("M", 0.0) or 0.0) * atmosphere_at_rest["a"]
    atmosphere = compute_isa_atmosphere(height_m, velocity)
    rows = "".join(
        "<tr>" + "".join(f"<td>{html.escape(str(value))}</td>" for value in (
            entry.get("Агрегат", "-"), _fmt(entry.get("Омываемая площадь")), _fmt(entry.get("Характерный размер (м)")),
            f"{entry.get('Re', 0):.3e}", _fmt(entry.get("CD_MIN"), 5), _fmt(entry.get("CD_MIN", 0) / (cd.get("cd_min_total", 1) or 1) * 100, 1),
        )) + "</tr>" for entry in cd.get("breakdown", [])
    )
    return f"""<!doctype html><html lang="ru"><head><meta charset="utf-8"><title>Инженерная сводка ЛА</title>
<style>body{{font:15px 'Segoe UI',Arial,sans-serif;color:#2E3A59;margin:28px;background:#F5F7FA}} h1,h2{{color:#1A3C6D}} .card,table{{background:#fff;border:1px solid #D3DCE6;border-radius:8px;padding:16px;margin:16px 0}} .kpi{{display:inline-block;margin:6px 18px 6px 0}} table{{border-collapse:collapse;width:100%;padding:0}} th,td{{border:1px solid #D3DCE6;padding:8px;text-align:right}} th:first-child,td:first-child{{text-align:left}} th{{background:#EAF0F7;color:#1A3C6D}} img{{max-width:100%;margin:14px 0;border:1px solid #D3DCE6}}</style></head><body>
<h1>Инженерная сводка геометрии ЛА</h1><div class="card"><h2>Расчётный режим</h2><span class="kpi">H = {_fmt(height_m, 0)} м</span><span class="kpi">V = {_fmt(atmosphere['V'], 1)} м/с</span><span class="kpi">M = {_fmt(atmosphere['M'], 3)}</span><span class="kpi">ρ = {_fmt(atmosphere['rho'], 4)} кг/м³</span><span class="kpi">q = {_fmt(atmosphere['q'], 0)} Па</span><span class="kpi">CD<sub>min</sub> = {_fmt(cd.get('cd_min_total'), 5)}</span><span class="kpi">S<sub>ом</sub> = {_fmt(cd.get('s_wet_total'))} м²</span></div>
<h2>Базовая трапеция и фактическое крыло</h2><table><tr><th>Параметр</th><th>Базовая трапеция</th><th>Фактическое крыло</th></tr><tr><td>S<sub>баз</sub> / S<sub>пл</sub>, м²</td><td>{_fmt(ref.get('S_ref'))}</td><td>{_fmt(wing.get('S'))}</td></tr><tr><td>l, м</td><td>{_fmt(ref.get('semispan_ref'))}</td><td>{_fmt(wing.get('semispan'))}</td></tr><tr><td>λ</td><td>{_fmt(ref.get('aspect_ratio_ref'))}</td><td>{_fmt(wing.get('aspect_ratio'))}</td></tr><tr><td>η = c<sub>к</sub>/c<sub>0</sub></td><td>{_fmt(ref.get('inv_taper_ref'))}</td><td>{_fmt(wing.get('inv_taper'))}</td></tr><tr><td>b<sub>САХ</sub>, м</td><td>{_fmt(ref.get('mac_ref'))}</td><td>{_fmt(wing.get('mac_len'))}</td></tr><tr><td>X<sub>25</sub>, м</td><td>{_fmt(ref.get('x_25_mac_ref'))}</td><td>{_fmt(wing.get('x_25_mac'))}</td></tr><tr><td>Площади органов управления, м²</td><td colspan="2">Элероны {_fmt(controls.get('S_aileron'))}; закрылки {_fmt(controls.get('S_flap'))}</td></tr></table>
<h2>Оперение и статические моменты</h2><table><tr><th>Параметр</th><th>ГО</th><th>ВО</th></tr><tr><td>S, м²</td><td>{_fmt(go.get('S'))}</td><td>{_fmt(vo.get('S'))}</td></tr><tr><td>L, м</td><td>{_fmt(rel.get('L_go'))}</td><td>{_fmt(rel.get('L_vo'))}</td></tr><tr><td>L̄</td><td>{_fmt(rel.get('L_rel_go'))}</td><td>{_fmt(rel.get('L_rel_vo'))}</td></tr><tr><td>A</td><td>{_fmt(rel.get('A_go'))}</td><td>{_fmt(rel.get('A_vo'))}</td></tr></table>
<h2>Вклады агрегатов</h2><table><tr><th>Агрегат</th><th>S<sub>ом</sub>, м²</th><th>l<sub>хар</sub>, м</th><th>Re</th><th>CD<sub>min</sub></th><th>Доля, %</th></tr>{rows}<tr><th>Итого</th><th>{_fmt(cd.get('s_wet_total'))}</th><th>-</th><th>-</th><th>{_fmt(cd.get('cd_min_total'),5)}</th><th>100.0</th></tr></table></body></html>"""
