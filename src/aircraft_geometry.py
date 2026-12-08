# -*- coding: utf-8 -*-
"""
Модуль расчета сводных геометрических характеристик самолета:
базовой трапеции (для обезразмеривания), фактической геометрии в плане,
САХ, плеч, статических моментов оперения и омываемых площадей с CDmin
по инженерной методике ЦАГИ / МАИ.
"""

import json
import math
import numpy as np

from src.cdmin_calc import calc_cd_min, build_cdmin_inputs_from_ui


def safe_parse_json(val, default):
    """Безопасный парсинг JSON или преобразование типов."""
    if val is None:
        return default
    if isinstance(val, (int, float, list, dict)):
        return val
    val_str = str(val).strip()
    if not val_str:
        return default
    val_str = val_str.replace("'", '"')
    try:
        return json.loads(val_str)
    except Exception:
        try:
            return float(val_str.replace(",", "."))
        except Exception:
            return default


def normalize_sweep_spec(spec):
    """
    Приводит табличное задание угла стреловидности по секциям к кусочно-постоянному (ступенчатому) виду
    для трапециевидных отсеков крыла, чтобы исключить паразитное искривление кромок на концевых секциях.
    """
    if isinstance(spec, str):
        spec = safe_parse_json(spec, 0.0)
    if isinstance(spec, (int, float)):
        return float(spec)
    if not isinstance(spec, list) or not spec:
        return 0.0
    if not isinstance(spec[0], (list, tuple)):
        return float(spec[0])
    pts = []
    for item in spec:
        if isinstance(item, (list, tuple)) and len(item) >= 2:
            pts.append([float(item[0]), float(item[1])])
    if not pts:
        return 0.0
    pts.sort(key=lambda x: x[0])
    if len(pts) == 1:
        return pts[0][1]

    step_pts = []
    n = len(pts)
    for i in range(n - 1):
        e0, v0 = pts[i]
        e1, v1 = pts[i + 1]
        if abs(e1 - e0) <= 1e-7:
            if not step_pts or step_pts[-1] != [e0, v0]:
                step_pts.append([e0, v0])
            if step_pts[-1] != [e1, v1]:
                step_pts.append([e1, v1])
            continue
        if abs(v1 - v0) <= 1e-7:
            seg_v = v0
            use_step = True
        elif i > 0 and abs(v0 - pts[i - 1][1]) <= 1e-7:
            # Переход после плоской полки (например [[0, 33.2], [0.9243, 33.2], [1, 52.1]]) — ступенька на концевом отсеке
            seg_v = v1
            use_step = True
        elif (i + 2 < n) and abs(v1 - pts[i + 2][1]) <= 1e-7:
            # Переход перед плоской полкой — ступенька на внутреннем отсеке
            seg_v = v0
            use_step = True
        else:
            # Истинное линейное изменение стреловидности без плоских полок (например [[0, 15], [1, 25]])
            use_step = False
            seg_v = v0
        if use_step:
            if not step_pts or step_pts[-1] != [e0, seg_v]:
                step_pts.append([e0, seg_v])
            if step_pts[-1] != [e1, seg_v]:
                step_pts.append([e1, seg_v])
        else:
            if not step_pts or step_pts[-1] != [e0, v0]:
                step_pts.append([e0, v0])
            if step_pts[-1] != [e1, v1]:
                step_pts.append([e1, v1])

    if len(step_pts) > 2:
        collapsed = [step_pts[0]]
        for k in range(1, len(step_pts) - 1):
            prev_v = collapsed[-1][1]
            curr_v = step_pts[k][1]
            next_v = step_pts[k + 1][1]
            if abs(curr_v - prev_v) <= 1e-7 and abs(next_v - curr_v) <= 1e-7:
                continue
            collapsed.append(step_pts[k])
        collapsed.append(step_pts[-1])
        step_pts = collapsed

    return step_pts


def extract_break_stations(*specs):
    """Извлекает внутренние станции излома (0 < eta < 1) из табличных распределений."""
    stations = set()
    for spec in specs:
        if isinstance(spec, str):
            spec = safe_parse_json(spec, 0.0)
        if isinstance(spec, list):
            for item in spec:
                if isinstance(item, (list, tuple)) and len(item) >= 1:
                    try:
                        val = round(float(item[0]), 6)
                        if 0.0 < val < 1.0:
                            stations.add(val)
                    except Exception:
                        pass
    return sorted(stations)


def interp_param_at_eta(spec, eta):
    """Интерполяция геометрического параметра (хорды, угла и т.д.) по относительному полуразмаху eta in [0, 1]."""
    if isinstance(spec, (int, float)):
        return float(spec)
    if isinstance(spec, list):
        if not spec:
            return 0.0
        if not isinstance(spec[0], (list, tuple)):
            return float(spec[0])
        pts = sorted(spec, key=lambda x: x[0])
        if eta <= pts[0][0]:
            return float(pts[0][1])
        if eta >= pts[-1][0]:
            return float(pts[-1][1])
        for i in range(len(pts) - 1):
            e0, v0 = pts[i]
            e1, v1 = pts[i+1]
            if e0 <= eta <= e1:
                t = (eta - e0) / (e1 - e0) if (e1 - e0) > 1e-6 else 0.0
                return float(v0 + t * (v1 - v0))
    return 0.0


def compute_surface_metrics(chord_spec, sweep_spec, semispan, dihedral=0.0, side="both"):
    """
    Интегральный расчет характеристик аэродинамической поверхности:
    S - полная площадь (м²)
    span - полный размах (м)
    aspect_ratio - удлинение lambda
    taper_ratio - сужение eta = b0 / bk
    inv_taper - обратное сужение bk / b0
    mac_len - средняя аэродинамическая хорда b_сах (м)
    y_mac - координата САХ по полуразмаху (м)
    x_LE_mac - координата носика САХ от передней кромки корневого сечения (м)
    x_25_mac - координата 25% САХ от передней кромки корня (м)
    c_root - корневая хорда (м)
    c_tip - концевая хорда (м)
    sweep_LE_deg - стреловидность по передней кромке (град)
    sweep_25_deg - стреловидность по 1/4 хорды (град)
    """
    if semispan is None or float(semispan) <= 1e-6 or chord_spec is None or chord_spec == "":
        return {
            "S": 0.0,
            "S_semi": 0.0,
            "span": 0.0,
            "semispan": 0.0,
            "aspect_ratio": 0.0,
            "taper_ratio": 0.0,
            "inv_taper": 0.0,
            "mac_len": 0.0,
            "y_mac": 0.0,
            "x_LE_mac": 0.0,
            "x_25_mac": 0.0,
            "c_root": 0.0,
            "c_tip": 0.0,
            "sweep_LE_deg": 0.0,
            "sweep_25_deg": 0.0,
        }
    semispan = max(1e-4, float(semispan))
    N = 1000
    breaks = extract_break_stations(chord_spec, sweep_spec)
    etas = np.unique(np.concatenate([np.linspace(0.0, 1.0, N), np.array(breaks, dtype=float)]))
    actual_n = len(etas)
    y = etas * semispan

    norm_sweep = normalize_sweep_spec(sweep_spec)
    chords = np.array([interp_param_at_eta(chord_spec, e) for e in etas])

    if np.all(chords <= 1e-6):
        return {
            "S": 0.0,
            "S_semi": 0.0,
            "span": 0.0,
            "semispan": 0.0,
            "aspect_ratio": 0.0,
            "taper_ratio": 0.0,
            "inv_taper": 0.0,
            "mac_len": 0.0,
            "y_mac": 0.0,
            "x_LE_mac": 0.0,
            "x_25_mac": 0.0,
            "c_root": 0.0,
            "c_tip": 0.0,
            "sweep_LE_deg": 0.0,
            "sweep_25_deg": 0.0,
        }

    # Стреловидность задается по линии 1/4 хорд кусочно-постоянно на каждом трапециевидном отсеке:
    x_25_line = np.zeros(actual_n)
    for i in range(1, actual_n):
        dy_seg = y[i] - y[i - 1]
        eta_mid = 0.5 * (etas[i] + etas[i - 1])
        sw_rad = math.radians(interp_param_at_eta(norm_sweep, eta_mid))
        x_25_line[i] = x_25_line[i - 1] + dy_seg * math.tan(sw_rad)

    c_root = float(chords[0])
    c_tip = float(chords[-1])
    # Положение передней кромки сечения относительно корня:
    x_LE = x_25_line - 0.25 * chords + 0.25 * c_root

    S_semi = float(np.trapz(chords, y))
    is_both = (side == "both")
    S_total = float(2.0 * S_semi if is_both else S_semi)
    span_total = float(2.0 * semispan if is_both else semispan)

    taper = (c_root / c_tip) if c_tip > 1e-4 else 1.0
    inv_taper = (c_tip / c_root) if c_root > 1e-4 else 1.0

    if S_semi > 1e-6:
        mac_len = float((1.0 / S_semi) * np.trapz(chords ** 2, y))
        y_mac = float((1.0 / S_semi) * np.trapz(y * chords, y))
        x_LE_mac = float((1.0 / S_semi) * np.trapz(x_LE * chords, y))
    else:
        mac_len = c_root
        y_mac = 0.5 * semispan
        x_LE_mac = 0.0

    x_25_mac = x_LE_mac + 0.25 * mac_len
    aspect_ratio = (span_total ** 2) / S_total if S_total > 1e-4 else 1.0

    sweep_25_deg = math.degrees(math.atan2(x_25_line[-1], semispan)) if semispan > 1e-4 else 0.0
    sweep_LE_deg = math.degrees(math.atan2(x_LE[-1], semispan)) if semispan > 1e-4 else 0.0

    return {
        "S": S_total,
        "S_semi": S_semi,
        "span": span_total,
        "semispan": semispan,
        "aspect_ratio": aspect_ratio,
        "taper_ratio": taper,
        "inv_taper": inv_taper,
        "mac_len": mac_len,
        "y_mac": y_mac,
        "x_LE_mac": x_LE_mac,
        "x_25_mac": x_25_mac,
        "c_root": c_root,
        "c_tip": c_tip,
        "sweep_LE_deg": sweep_LE_deg,
        "sweep_25_deg": sweep_25_deg,
    }


def compute_base_trapezoid_metrics(inputs, fallback_wing_metrics=None):
    """
    Расчет геометрических характеристик базовой трапеции крыла
    по параметрам из блока «Общие параметры ЛА»:
    - trap_root_chord: Корневая хорда трапеции крыла (м)
    - trap_tip_chord: Концевая хорда трапеции крыла (м)
    - trap_semispan: Полуразмах трапеции крыла (м)
    - trap_sweep_le: Стреловидность по передней кромке трапеции крыла (град.)
    - trap_x0: Начало базовой трапеции от корня крыла X0 (м)
    При отсутствии прямых параметров трапеции использует явные wing_area / mac (для обратной совместимости).
    """
    c0 = float(safe_parse_json(inputs.get("trap_root_chord"), 0.0) or 0.0)
    ct = float(safe_parse_json(inputs.get("trap_tip_chord"), 0.0) or 0.0)
    b_semi = float(safe_parse_json(inputs.get("trap_semispan"), 0.0) or 0.0)
    sw_le_deg = float(safe_parse_json(inputs.get("trap_sweep_le"), 0.0) or 0.0)
    trap_x0 = float(safe_parse_json(inputs.get("trap_x0", inputs.get("trap_dx", 0.0)), 0.0) or 0.0)

    if c0 > 1e-6 and b_semi > 1e-6:
        ct = max(0.0, ct)
        sw_le_rad = math.radians(sw_le_deg)
        S_ref = (c0 + ct) * b_semi
        span_ref = 2.0 * b_semi
        aspect_ratio_ref = (span_ref ** 2) / S_ref if S_ref > 1e-6 else 0.0
        taper_ref = (c0 / ct) if ct > 1e-4 else 1.0
        inv_taper_ref = (ct / c0) if c0 > 1e-4 else 1.0
        tan_sw_25 = math.tan(sw_le_rad) - 0.25 * (c0 - ct) / b_semi
        tan_sw_50 = math.tan(sw_le_rad) - 0.50 * (c0 - ct) / b_semi
        sw_25_deg = math.degrees(math.atan(tan_sw_25))
        sw_50_deg = math.degrees(math.atan(tan_sw_50))
        if (c0 + ct) > 1e-6:
            mac_ref = (2.0 / 3.0) * (c0 + ct - (c0 * ct) / (c0 + ct))
            y_mac_ref = (b_semi / 3.0) * (c0 + 2.0 * ct) / (c0 + ct)
        else:
            mac_ref = c0
            y_mac_ref = 0.5 * b_semi
        x_LE_mac_ref = trap_x0 + y_mac_ref * math.tan(sw_le_rad)
        x_25_mac_ref = x_LE_mac_ref + 0.25 * mac_ref
        return {
            "S_ref": S_ref,
            "span_ref": span_ref,
            "semispan_ref": b_semi,
            "aspect_ratio_ref": aspect_ratio_ref,
            "taper_ratio_ref": taper_ref,
            "inv_taper_ref": inv_taper_ref,
            "mac_ref": mac_ref,
            "y_mac_ref": y_mac_ref,
            "x0_ref": trap_x0,
            "x_LE_mac_ref": x_LE_mac_ref,
            "x_25_mac_ref": x_25_mac_ref,
            "c_root_ref": c0,
            "c_tip_ref": ct,
            "sweep_LE_deg_ref": sw_le_deg,
            "sweep_25_deg_ref": sw_25_deg,
            "sweep_50_deg_ref": sw_50_deg,
        }

    # Обратная совместимость со старыми конфигурациями, где заданы только wing_area / mac
    S_legacy = float(safe_parse_json(inputs.get("wing_area"), 0.0) or 0.0)
    mac_legacy = float(safe_parse_json(inputs.get("mac"), 0.0) or 0.0)
    if S_legacy > 1e-6:
        w_span = fallback_wing_metrics["span"] if (fallback_wing_metrics and fallback_wing_metrics.get("span", 0.0) > 1e-6) else 0.0
        span_ref = float(safe_parse_json(inputs.get("ref_span"), w_span) or w_span)
        ar_ref = (span_ref ** 2) / S_ref if (span_ref > 1e-6 and (S_ref := S_legacy) > 1e-6) else 0.0
        if mac_legacy <= 1e-6 and fallback_wing_metrics:
            mac_legacy = fallback_wing_metrics.get("mac_len", 0.0)
        x_le_fb = (fallback_wing_metrics.get("x_LE_mac", 0.0) if fallback_wing_metrics else 0.0) + trap_x0
        sw_25_fb = fallback_wing_metrics.get("sweep_25_deg", 0.0) if fallback_wing_metrics else 0.0
        return {
            "S_ref": S_legacy,
            "span_ref": span_ref,
            "semispan_ref": 0.5 * span_ref,
            "aspect_ratio_ref": ar_ref,
            "taper_ratio_ref": fallback_wing_metrics.get("taper_ratio", 1.0) if fallback_wing_metrics else 1.0,
            "inv_taper_ref": fallback_wing_metrics.get("inv_taper", 1.0) if fallback_wing_metrics else 1.0,
            "mac_ref": mac_legacy,
            "y_mac_ref": fallback_wing_metrics.get("y_mac", 0.0) if fallback_wing_metrics else 0.0,
            "x0_ref": trap_x0,
            "x_LE_mac_ref": x_le_fb,
            "x_25_mac_ref": x_le_fb + 0.25 * mac_legacy,
            "c_root_ref": fallback_wing_metrics.get("c_root", 0.0) if fallback_wing_metrics else 0.0,
            "c_tip_ref": fallback_wing_metrics.get("c_tip", 0.0) if fallback_wing_metrics else 0.0,
            "sweep_LE_deg_ref": fallback_wing_metrics.get("sweep_LE_deg", 0.0) if fallback_wing_metrics else 0.0,
            "sweep_25_deg_ref": sw_25_fb,
            "sweep_50_deg_ref": sw_25_fb,
        }

    if fallback_wing_metrics and fallback_wing_metrics.get("S", 0.0) > 1e-6:
        x_le_fb = fallback_wing_metrics["x_LE_mac"] + trap_x0
        return {
            "S_ref": fallback_wing_metrics["S"],
            "span_ref": fallback_wing_metrics["span"],
            "semispan_ref": fallback_wing_metrics["semispan"],
            "aspect_ratio_ref": fallback_wing_metrics["aspect_ratio"],
            "taper_ratio_ref": fallback_wing_metrics["taper_ratio"],
            "inv_taper_ref": fallback_wing_metrics["inv_taper"],
            "mac_ref": fallback_wing_metrics["mac_len"],
            "y_mac_ref": fallback_wing_metrics["y_mac"],
            "x0_ref": trap_x0,
            "x_LE_mac_ref": x_le_fb,
            "x_25_mac_ref": x_le_fb + 0.25 * fallback_wing_metrics["mac_len"],
            "c_root_ref": fallback_wing_metrics["c_root"],
            "c_tip_ref": fallback_wing_metrics["c_tip"],
            "sweep_LE_deg_ref": fallback_wing_metrics["sweep_LE_deg"],
            "sweep_25_deg_ref": fallback_wing_metrics["sweep_25_deg"],
            "sweep_50_deg_ref": fallback_wing_metrics["sweep_25_deg"],
        }

    return {
        "S_ref": 0.0,
        "span_ref": 0.0,
        "semispan_ref": 0.0,
        "aspect_ratio_ref": 0.0,
        "taper_ratio_ref": 0.0,
        "inv_taper_ref": 0.0,
        "mac_ref": 0.0,
        "y_mac_ref": 0.0,
        "x0_ref": trap_x0,
        "x_LE_mac_ref": 0.0,
        "x_25_mac_ref": 0.0,
        "c_root_ref": 0.0,
        "c_tip_ref": 0.0,
        "sweep_LE_deg_ref": 0.0,
        "sweep_25_deg_ref": 0.0,
        "sweep_50_deg_ref": 0.0,
    }


def compute_aircraft_geometry_summary(inputs, M=None, H_km=None):
    """
    Комплексный расчет всех геометрических характеристик самолета:
    1. Базовая трапеция крыла: площадь, размах, удлинение, САХ, координата фокуса 25% САХ.
    2. Фактическая геометрия плановой формы крыла, ГО, ВО, фюзеляжа, САХ и фокусы оперения,
       плечи от 25% САХ базовой трапеции до 25% САХ ГО/ВО, статические моменты оперения.
    3. Омываемые площади и паразитное сопротивление CDmin агрегатов.
    """
    inputs = inputs or {}
    if M is None or H_km is None:
        has_alt = inputs.get("altitude") not in (None, "")
        raw_vel = inputs.get("vel_min") if inputs.get("vel_min") not in (None, "") else inputs.get("velocity")
        has_vel = raw_vel not in (None, "")
        if has_alt or has_vel:
            alt_m = float(safe_parse_json(inputs.get("altitude"), 1000.0) or 0.0)
            vel_ms = float(safe_parse_json(raw_vel, 0.0) or 0.0)
            if H_km is None:
                H_km = alt_m / 1000.0
            if M is None:
                if vel_ms > 0.1:
                    try:
                        from src.atmosphere import compute_isa_atmosphere
                        atm_res = compute_isa_atmosphere(alt_m, vel_ms)
                        M = float(atm_res.get("M", 0.78))
                    except Exception:
                        M = 0.78
                else:
                    M = 0.78
        else:
            if M is None:
                M = 0.78
            if H_km is None:
                H_km = 10.6
    M = float(M)
    H_km = float(H_km)

    # 1. Фактическое крыло в плане (из вкладки Геометрия аэродинамических поверхностей)
    wing_enabled = bool(safe_parse_json(inputs.get("wing_enabled"), True))
    b_w = float(safe_parse_json(inputs.get("semispan_wing"), 0.0) or 0.0) if wing_enabled else 0.0
    ch_w = safe_parse_json(inputs.get("chord_wing"), None) if wing_enabled else None
    sw_w = safe_parse_json(inputs.get("sweep_wing"), 0.0)
    dih_w = float(safe_parse_json(inputs.get("dihedral_wing"), 0.0) or 0.0)
    w_metrics = compute_surface_metrics(ch_w, sw_w, b_w, dih_w, side="both")

    # 0. Базовая трапеция (вычисляется через параметры трапеции крыла в Общих параметрах ЛА)
    ref_metrics = compute_base_trapezoid_metrics(inputs, fallback_wing_metrics=w_metrics)
    ref_metrics["M_perp_ref"] = M * math.cos(math.radians(ref_metrics.get("sweep_25_deg_ref", 0.0)))
    S_ref = ref_metrics["S_ref"]
    span_ref = ref_metrics["span_ref"]
    aspect_ratio_ref = ref_metrics["aspect_ratio_ref"]
    b_mac_input = ref_metrics["mac_ref"]
    x25_ref = ref_metrics["x_25_mac_ref"]

    # 2. Горизонтальное оперение (ГО / ПГО)
    go_enabled = bool(safe_parse_json(inputs.get("go_enabled"), True))
    ch_go = safe_parse_json(inputs.get("chord_go"), None) if go_enabled else None
    sw_go = safe_parse_json(inputs.get("sweep_go"), 0.0)
    b_go = float(safe_parse_json(inputs.get("semispan_go"), 0.0) or 0.0) if go_enabled else 0.0
    dih_go = float(safe_parse_json(inputs.get("dihedral_go"), 0.0) or 0.0)
    go_metrics = compute_surface_metrics(ch_go, sw_go, b_go, dih_go, side="both")

    # 3. Вертикальное оперение (ВО)
    vo_enabled = bool(safe_parse_json(inputs.get("vo_enabled"), True))
    ch_vo = safe_parse_json(inputs.get("chord_vo"), None) if vo_enabled else None
    sw_vo = safe_parse_json(inputs.get("sweep_vo"), 0.0)
    b_vo = float(safe_parse_json(inputs.get("semispan_vo"), 0.0) or 0.0) if vo_enabled else 0.0
    dih_vo = float(safe_parse_json(inputs.get("dihedral_vo"), 90.0) or 90.0)
    vo_metrics = compute_surface_metrics(ch_vo, sw_vo, b_vo, dih_vo, side="right")

    # 4. Плечи от 25% САХ базовой трапеции до 25% САХ ГО/ВО и координаты корня оперения (dx_go, dx_vo)
    raw_l_go = inputs.get("L_go") if str(inputs.get("L_go", "")).strip() else inputs.get("dx_go", 0.0)
    raw_l_vo = inputs.get("L_vo") if str(inputs.get("L_vo", "")).strip() else inputs.get("dx_vo", 0.0)
    L_go = float(safe_parse_json(raw_l_go, 0.0) or 0.0) if go_metrics["S"] > 1e-6 else 0.0
    L_vo = float(safe_parse_json(raw_l_vo, 0.0) or 0.0) if vo_metrics["S"] > 1e-6 else 0.0

    dx_go = (x25_ref + L_go - go_metrics["x_25_mac"]) if go_metrics["S"] > 1e-6 else 0.0
    dx_vo = (x25_ref + L_vo - vo_metrics["x_25_mac"]) if vo_metrics["S"] > 1e-6 else 0.0
    # Координата connect_to["dx"] в MachUpX измеряется между 25% корневых хорд крыла и оперения (+X вперед):
    c0_wing_actual = w_metrics["c_root"]
    connect_dx_go = (-dx_go + 0.25 * (c0_wing_actual - go_metrics["c_root"])) if go_metrics["S"] > 1e-6 else 0.0
    connect_dx_vo = (-dx_vo + 0.25 * (c0_wing_actual - vo_metrics["c_root"])) if vo_metrics["S"] > 1e-6 else 0.0
    x_25_go_abs = (x25_ref + L_go) if go_metrics["S"] > 1e-6 else 0.0
    x_25_vo_abs = (x25_ref + L_vo) if vo_metrics["S"] > 1e-6 else 0.0

    S_rel_go = (go_metrics["S"] / S_ref) if S_ref > 1e-4 else 0.0
    L_rel_go = (L_go / b_mac_input) if b_mac_input > 1e-4 else 0.0
    A_go = (go_metrics["S"] * L_go) / (S_ref * b_mac_input) if (S_ref > 1e-4 and b_mac_input > 1e-4) else 0.0

    S_rel_vo = (vo_metrics["S"] / S_ref) if S_ref > 1e-4 else 0.0
    L_rel_vo = (L_vo / b_mac_input) if b_mac_input > 1e-4 else 0.0
    L_rel_vo_span = (L_vo / span_ref) if span_ref > 1e-4 else 0.0
    A_vo = (vo_metrics["S"] * L_vo) / (S_ref * span_ref) if (S_ref > 1e-4 and span_ref > 1e-4) else 0.0

    M_perp_ref = float(M) * math.cos(math.radians(ref_metrics.get("sweep_25_deg_ref", 0.0)))
    ref_metrics["M_perp_ref"] = M_perp_ref

    # Расчет площадей управляющих поверхностей (элероны, закрылки, РВ, РН)
    def _calc_ctrl_area(chord_spec, semispan_val, cf_key, r_key, t_key, symmetric_pair=True):
        if semispan_val <= 1e-6 or chord_spec is None:
            return 0.0
        cf = float(safe_parse_json(inputs.get(cf_key), 0.0) or 0.0)
        r_eta = float(safe_parse_json(inputs.get(r_key), 0.0) or 0.0)
        t_eta = float(safe_parse_json(inputs.get(t_key), 0.0) or 0.0)
        if cf <= 1e-6 or t_eta <= r_eta:
            return 0.0
        r_eta = max(0.0, min(1.0, r_eta))
        t_eta = max(0.0, min(1.0, t_eta))
        if t_eta <= r_eta:
            return 0.0
        etas_c = np.linspace(r_eta, t_eta, 100)
        ch_c = np.array([interp_param_at_eta(chord_spec, float(e)) for e in etas_c])
        area_one = float(np.trapz(cf * ch_c, etas_c * semispan_val))
        return 2.0 * area_one if symmetric_pair else area_one

    ctrl_areas = {
        "S_aileron": _calc_ctrl_area(ch_w, b_w, "chord_fraction_aileron", "root_span_aileron", "tip_span_aileron", True) if wing_enabled else 0.0,
        "S_flap": _calc_ctrl_area(ch_w, b_w, "chord_fraction_flap", "root_span_flap", "tip_span_flap", True) if wing_enabled else 0.0,
        "S_elevator": _calc_ctrl_area(ch_go, b_go, "chord_fraction_elevator", "root_span_elevator", "tip_span_elevator", True) if go_enabled else 0.0,
        "S_rudder": _calc_ctrl_area(ch_vo, b_vo, "chord_fraction_rudder", "root_span_rudder", "tip_span_rudder", False) if vo_enabled else 0.0,
    }

    # 5. Фюзеляж
    fuse_enabled = bool(safe_parse_json(inputs.get("fuse_enabled"), True))
    fuse_l = float(safe_parse_json(inputs.get("fuse_length"), 0.0) or 0.0) if fuse_enabled else 0.0
    fuse_w = float(safe_parse_json(inputs.get("fuse_width"), 0.0) or 0.0) if fuse_enabled else 0.0
    fuse_h_raw = inputs.get("fuse_height")
    fuse_h = float(safe_parse_json(fuse_h_raw if (fuse_h_raw is not None and str(fuse_h_raw).strip() != "") else fuse_w, 0.0) or 0.0) if fuse_enabled else 0.0
    fuse_eq_d = math.sqrt(fuse_w * fuse_h) if (fuse_w * fuse_h) > 0 else 0.0
    fuse_lambda = (fuse_l / fuse_eq_d) if fuse_eq_d > 1e-4 else 0.0

    # 6. Омываемые площади и CDmin
    cdmin_inputs = build_cdmin_inputs_from_ui(inputs, M=M, H_km=H_km)
    cd_min_val, cd_breakdown, s_wet_total = calc_cd_min(M, H_km, cdmin_inputs)
    # calc_cd_min применяет Kcorr_total к сумме после построения списка вкладов.
    # Для отчёта и проверки баланса масштабируем отображаемые вклады тем же
    # множителем, сохраняя исходные значения в CD_MIN_raw.
    breakdown_sum = sum(float(item.get("CD_MIN", 0.0)) for item in cd_breakdown)
    if breakdown_sum > 0.0:
        display_scale = cd_min_val / breakdown_sum
        for item in cd_breakdown:
            raw_value = float(item.get("CD_MIN", 0.0))
            item["CD_MIN_raw"] = raw_value
            item["CD_MIN"] = raw_value * display_scale

    return {
        "S_ref": S_ref,
        "span_ref": span_ref,
        "mac_ref": b_mac_input,
        "aspect_ratio_ref": aspect_ratio_ref,
        "x0_ref": ref_metrics["x0_ref"],
        "x_LE_mac_ref": ref_metrics["x_LE_mac_ref"],
        "x_25_mac_ref": x25_ref,
        "reference": ref_metrics,
        "wing": w_metrics,
        "go": go_metrics,
        "vo": vo_metrics,
        "relative": {
            "L_go": L_go,
            "L_vo": L_vo,
            "dx_go": dx_go,
            "dx_vo": dx_vo,
            "connect_dx_go": connect_dx_go,
            "connect_dx_vo": connect_dx_vo,
            "x_25_go_abs": x_25_go_abs,
            "x_25_vo_abs": x_25_vo_abs,
            "S_rel_go": S_rel_go,
            "L_rel_go": L_rel_go,
            "A_go": A_go,
            "S_rel_vo": S_rel_vo,
            "L_rel_vo": L_rel_vo,
            "L_rel_vo_span": L_rel_vo_span,
            "A_vo": A_vo
        },
        "controls": ctrl_areas,
        "fuselage": {
            "length": fuse_l,
            "width": fuse_w,
            "height": fuse_h,
            "eq_diameter": fuse_eq_d,
            "lambda_fuse": fuse_lambda
        },
        "cdmin": {
            "cd_min_total": cd_min_val,
            "s_wet_total": s_wet_total,
            "breakdown": cd_breakdown,
            "M": M,
            "H_km": H_km
        }
    }


try:
    from PyQt5.QtWidgets import (
        QFrame, QVBoxLayout, QHBoxLayout, QLabel, QGridLayout,
        QTableWidget, QTableWidgetItem, QHeaderView, QScrollArea, QWidget
    )
    from PyQt5.QtCore import Qt
    from PyQt5.QtGui import QFont

    class GeometrySummaryCard(QFrame):
        """
        Виджет сводки характеристик геометрии и омываемых площадей агрегатов.
        Выполнен в едином колоночном стиле карточек параметров.
        """
        def __init__(self, parent=None):
            super().__init__(parent)
            self.setObjectName("geometrySummaryCard")
            self.setStyleSheet("""
                QFrame#geometrySummaryCard {
                    background-color: #FFFFFF;
                    border: 1px solid #CBD5E1;
                    border-radius: 8px;
                    padding: 4px;
                }
                QFrame.summaryColCard {
                    background-color: #F8FAFC;
                    border: 1px solid #E2E8F0;
                    border-radius: 6px;
                    padding: 6px;
                }
                QLabel.sectionH {
                    font-size: 9.5pt;
                    font-weight: bold;
                    color: #1E3A8A;
                    border-bottom: 1.5px solid #3B82F6;
                    padding-bottom: 3px;
                    margin-bottom: 4px;
                }
                QLabel.keyLbl {
                    color: #475569;
                    font-size: 8.5pt;
                }
                QLabel.valLbl {
                    color: #0F172A;
                    font-weight: 600;
                    font-size: 8.5pt;
                    font-family: monospace;
                }
                QLabel.highVal {
                    color: #2563EB;
                    font-weight: bold;
                    font-size: 9pt;
                    font-family: monospace;
                }
            """)
            self._init_ui()

        def _make_col_card(self, title_text):
            card = QFrame()
            card.setProperty("class", "summaryColCard")
            card.setStyleSheet(
                "QFrame { background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 6px; }"
                "QLabel { border: none; background: transparent; }"
            )
            vlay = QVBoxLayout(card)
            vlay.setContentsMargins(8, 6, 8, 6)
            vlay.setSpacing(3)
            lbl = QLabel(title_text)
            lbl.setProperty("class", "sectionH")
            lbl.setStyleSheet(
                "font-size: 9.5pt; font-weight: bold; color: #1E3A8A; "
                "border-bottom: 1.5px solid #3B82F6; padding-bottom: 3px; margin-bottom: 2px;"
            )
            vlay.addWidget(lbl)
            grid = QGridLayout()
            grid.setSpacing(3)
            grid.setContentsMargins(0, 2, 0, 0)
            vlay.addLayout(grid)
            vlay.addStretch()
            return card, grid

        def _init_ui(self):
            layout = QVBoxLayout(self)
            layout.setContentsMargins(8, 6, 8, 6)
            layout.setSpacing(8)

            # Верхняя полоса: заголовок и бейдж
            header = QHBoxLayout()
            lbl_title = QLabel("Сводные геометрические и аэродинамические характеристики")
            lbl_title.setStyleSheet("font-size: 10.5pt; font-weight: bold; color: #0F172A;")
            self.lbl_mode_badge = QLabel("M=0.78 | H=10.6 км")
            self.lbl_mode_badge.setStyleSheet(
                "background-color: #DBEAFE; color: #1D4ED8; font-size: 8.5pt; font-weight: bold; padding: 2px 8px; border-radius: 4px;"
            )
            header.addWidget(lbl_title)
            header.addStretch()
            header.addWidget(self.lbl_mode_badge)
            layout.addLayout(header)

            # Единая сетка колонок в одном стиле (2x2 или вертикальный стек карточек)
            cards_grid = QGridLayout()
            cards_grid.setSpacing(8)

            # Блок 1: Базовая трапеция крыла
            card1, grid1 = self._make_col_card("Базовая трапеция крыла")
            self.lbl_ref_S = self._add_field(grid1, 0, "Площадь базовой трапеции:", "—", is_high=True)
            self.lbl_ref_span = self._add_field(grid1, 1, "Размах базовой трапеции:", "—")
            self.lbl_ref_ar = self._add_field(grid1, 2, "Удлинение базовой трапеции:", "—", is_high=True)
            self.lbl_ref_taper = self._add_field(grid1, 3, "Сужение η / обратное 1/η:", "—")
            self.lbl_ref_sweeps = self._add_field(grid1, 4, "Стреловидность χ_1/4 / χ_1/2:", "—")
            self.lbl_ref_mperp = self._add_field(grid1, 5, "Эффективное число M_⊥:", "—")
            self.lbl_ref_mac = self._add_field(grid1, 6, "САХ базовой трапеции:", "—", is_high=True)
            self.lbl_ref_x0 = self._add_field(grid1, 7, "Начало трапеции X0:", "—")
            self.lbl_ref_xle = self._add_field(grid1, 8, "Координата носика САХ трапеции:", "—")
            self.lbl_ref_x25 = self._add_field(grid1, 9, "Координата 25% САХ трапеции:", "—", is_high=True)
            cards_grid.addWidget(card1, 0, 0)

            # Блок 2: Фактическое крыло в плане, механизация и фюзеляж
            card2, grid2 = self._make_col_card("Крыло в плане, рули и фюзеляж")
            self.lbl_w_S = self._add_field(grid2, 0, "Площадь крыла в плане:", "—")
            self.lbl_w_span = self._add_field(grid2, 1, "Размах крыла в плане:", "—")
            self.lbl_w_ar = self._add_field(grid2, 2, "Удлинение крыла в плане:", "—")
            self.lbl_w_taper = self._add_field(grid2, 3, "Сужение крыла η / 1/η:", "—")
            self.lbl_w_mac = self._add_field(grid2, 4, "САХ крыла в плане:", "—")
            self.lbl_w_xle = self._add_field(grid2, 5, "Координата носика САХ крыла:", "—")
            self.lbl_w_x25 = self._add_field(grid2, 6, "Координата 25% САХ крыла:", "—")
            self.lbl_ctrl_w = self._add_field(grid2, 7, "Площадь закрылков / элеронов:", "—")
            self.lbl_f_l = self._add_field(grid2, 8, "Длина / удлинение фюзеляжа:", "—")
            self.lbl_f_ar = self._add_field(grid2, 9, "Эквивалентный диаметр фюзеляжа:", "—")
            cards_grid.addWidget(card2, 0, 1)

            # Блок 3: Оперение (САХ, фокусы, плечи и статические моменты)
            card3, grid3 = self._make_col_card("Горизонтальное и вертикальное оперение")
            self.lbl_go_S = self._add_field(grid3, 0, "Площадь ГО / ВО:", "—")
            self.lbl_ctrl_tail = self._add_field(grid3, 1, "Площадь РВ / РН:", "—")
            self.lbl_go_mac = self._add_field(grid3, 2, "САХ ГО:", "—", is_high=True)
            self.lbl_go_x25 = self._add_field(grid3, 3, "Координата 25% САХ ГО:", "—")
            self.lbl_vo_mac = self._add_field(grid3, 4, "САХ ВО:", "—", is_high=True)
            self.lbl_vo_x25 = self._add_field(grid3, 5, "Координата 25% САХ ВО:", "—")
            self.lbl_emp_lgo = self._add_field(grid3, 6, "Плечо ГО L_ГО / L̄_ГО:", "—")
            self.lbl_emp_lvo = self._add_field(grid3, 7, "Плечо ВО L_ВО / L̄_ВО:", "—")
            self.lbl_emp_ago = self._add_field(grid3, 8, "Статический момент ГО A_ГО:", "—", is_high=True)
            self.lbl_emp_avo = self._add_field(grid3, 9, "Статический момент ВО A_ВО:", "—", is_high=True)
            cards_grid.addWidget(card3, 1, 0)

            # Блок 4: Омываемые площади и CDmin агрегатов (в том же колоночном стиле)
            card4, self.grid_cdmin = self._make_col_card("Омываемые площади и CDmin агрегатов")
            self.cdmin_row_labels = {}
            default_agg_names = [
                "Крыло", "Фюзеляж", "Горизонтальное оперение", "Вертикальное оперение",
                "Гондолы двигателей", "Пилоны", "ОМЗ"
            ]
            for idx, agg_name in enumerate(default_agg_names):
                self.cdmin_row_labels[agg_name] = self._add_field(self.grid_cdmin, idx, f"{agg_name}:", "—")
            self.lbl_cdmin_total = self._add_field(
                self.grid_cdmin, len(default_agg_names), "ИТОГО по самолету:", "—", is_high=True
            )
            cards_grid.addWidget(card4, 1, 1)

            cards_grid.setColumnStretch(0, 1)
            cards_grid.setColumnStretch(1, 1)
            layout.addLayout(cards_grid)

            # Скрытая таблица для обратной совместимости с автотестами и экспортом
            self.table_cdmin = QTableWidget(0, 5, self)
            self.table_cdmin.setHorizontalHeaderLabels([
                "Агрегат", "Омываемая площадь (м²)", "Характерный размер (м)", "Число Re", "CDmin"
            ])
            self.table_cdmin.setVisible(False)

        def _add_field(self, grid, row, label_text, default_val, is_high=False):
            lbl_k = QLabel(label_text)
            lbl_k.setProperty("class", "keyLbl")
            lbl_k.setStyleSheet("color: #475569; font-size: 8.5pt;")
            lbl_v = QLabel(default_val)
            if is_high:
                lbl_v.setProperty("class", "highVal")
                lbl_v.setStyleSheet("color: #2563EB; font-weight: bold; font-size: 8.5pt; font-family: monospace;")
            else:
                lbl_v.setProperty("class", "valLbl")
                lbl_v.setStyleSheet("color: #0F172A; font-weight: 600; font-size: 8.5pt; font-family: monospace;")
            grid.addWidget(lbl_k, row, 0)
            grid.addWidget(lbl_v, row, 1, alignment=Qt.AlignRight)
            return lbl_v

        def update_summary(self, inputs, M=None, H_km=None):
            """Обновление всех текстовых полей и сводки CDmin."""
            try:
                if isinstance(inputs, dict) and "reference" in inputs and "wing" in inputs:
                    data = inputs
                else:
                    data = compute_aircraft_geometry_summary(inputs, M=M, H_km=H_km)
                ref = data["reference"]
                w = data["wing"]
                go = data["go"]
                vo = data["vo"]
                rel = data["relative"]
                f = data["fuselage"]
                cdm = data["cdmin"]

                # 1. Базовая трапеция
                self.lbl_ref_S.setText(f"{ref['S_ref']:.4f} м²")
                self.lbl_ref_span.setText(f"{ref['span_ref']:.3f} м")
                self.lbl_ref_ar.setText(f"{ref['aspect_ratio_ref']:.4f}")
                self.lbl_ref_taper.setText(f"{ref.get('taper_ratio_ref', 1.0):.4f} / {ref.get('inv_taper_ref', 1.0):.4f}")
                self.lbl_ref_sweeps.setText(f"{ref.get('sweep_25_deg_ref', 0.0):.2f}° / {ref.get('sweep_50_deg_ref', 0.0):.2f}°")
                self.lbl_ref_mperp.setText(f"{ref.get('M_perp_ref', cdm['M'] * math.cos(math.radians(ref.get('sweep_25_deg_ref', 0.0)))):.4f}")
                self.lbl_ref_mac.setText(f"{ref['mac_ref']:.4f} м")
                self.lbl_ref_x0.setText(f"{ref.get('x0_ref', 0.0):.3f} м")
                self.lbl_ref_xle.setText(f"{ref['x_LE_mac_ref']:.4f} м")
                self.lbl_ref_x25.setText(f"{ref['x_25_mac_ref']:.4f} м")

                # 2. Фактическое крыло, рули и фюзеляж
                ctrl = data.get("controls", {})
                self.lbl_w_S.setText(f"{w['S']:.3f} м²")
                self.lbl_w_span.setText(f"{w['span']:.3f} м")
                self.lbl_w_ar.setText(f"{w['aspect_ratio']:.4f}")
                self.lbl_w_taper.setText(f"{w['taper_ratio']:.3f} / {w['inv_taper']:.3f}")
                self.lbl_w_mac.setText(f"{w['mac_len']:.4f} м")
                self.lbl_w_xle.setText(f"{w['x_LE_mac']:.4f} м")
                self.lbl_w_x25.setText(f"{w['x_25_mac']:.4f} м")
                self.lbl_ctrl_w.setText(f"{ctrl.get('S_flap', 0.0):.2f} м² / {ctrl.get('S_aileron', 0.0):.2f} м²")
                self.lbl_f_l.setText(f"{f['length']:.2f} м / λ={f['lambda_fuse']:.2f}")
                self.lbl_f_ar.setText(f"{f['eq_diameter']:.3f} м")

                # 3. Оперение (САХ и фокусы ГО и ВО, плечи и статические моменты)
                self.lbl_go_S.setText(f"{go['S']:.2f} м² / {vo['S']:.2f} м²")
                self.lbl_ctrl_tail.setText(f"{ctrl.get('S_elevator', 0.0):.2f} м² / {ctrl.get('S_rudder', 0.0):.2f} м²")
                self.lbl_go_mac.setText(f"{go['mac_len']:.4f} м")
                x25_go_abs = rel.get("x_25_go_abs", ref["x_25_mac_ref"] + rel["L_go"])
                self.lbl_go_x25.setText(f"{go['x_25_mac']:.3f} м | X={x25_go_abs:.3f} м")
                self.lbl_vo_mac.setText(f"{vo['mac_len']:.4f} м")
                x25_vo_abs = rel.get("x_25_vo_abs", ref["x_25_mac_ref"] + rel["L_vo"])
                self.lbl_vo_x25.setText(f"{vo['x_25_mac']:.3f} м | X={x25_vo_abs:.3f} м")
                self.lbl_emp_lgo.setText(f"{rel['L_go']:.3f} м / {rel['L_rel_go']:.4f}")
                self.lbl_emp_lvo.setText(f"{rel['L_vo']:.3f} м / {rel['L_rel_vo']:.4f}")
                self.lbl_emp_ago.setText(f"{rel['A_go']:.4f}")
                self.lbl_emp_avo.setText(f"{rel['A_vo']:.4f}")

                # Бейдж режима
                self.lbl_mode_badge.setText(f"M={cdm['M']:.2f} | H={cdm['H_km']:.1f} км | CDmin={cdm['cd_min_total']:.5f}")

                # 4. Колонка и таблица CDmin
                breakdown = cdm["breakdown"]
                for lbl in self.cdmin_row_labels.values():
                    lbl.setText("—")

                self.table_cdmin.setRowCount(len(breakdown) + 1)
                for r, item in enumerate(breakdown):
                    agg_name = item.get("Агрегат", "")
                    s_wet = item.get("Омываемая площадь", 0.0)
                    l_ref = item.get("Характерный размер (м)", 0.0)
                    re_val = item.get("Re", 0.0)
                    cd_val = item.get("CD_MIN", 0.0)

                    if agg_name in self.cdmin_row_labels:
                        self.cdmin_row_labels[agg_name].setText(
                            f"Sом={s_wet:.1f} м² | CDmin={cd_val:.5f}"
                        )

                    it_name = QTableWidgetItem(agg_name)
                    it_swet = QTableWidgetItem(f"{s_wet:.2f}")
                    it_l = QTableWidgetItem(f"{l_ref:.2f}")
                    it_re = QTableWidgetItem(f"{re_val:.2e}")
                    it_cd = QTableWidgetItem(f"{cd_val:.5f}")

                    it_swet.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    it_l.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    it_re.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    it_cd.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

                    self.table_cdmin.setItem(r, 0, it_name)
                    self.table_cdmin.setItem(r, 1, it_swet)
                    self.table_cdmin.setItem(r, 2, it_l)
                    self.table_cdmin.setItem(r, 3, it_re)
                    self.table_cdmin.setItem(r, 4, it_cd)

                self.lbl_cdmin_total.setText(
                    f"Sом={cdm['s_wet_total']:.1f} м² | CDmin={cdm['cd_min_total']:.5f}"
                )

                # Строка ИТОГО в скрытой таблице
                r_tot = len(breakdown)
                it_tot_name = QTableWidgetItem("ИТОГО ЛА")
                it_tot_name.setFont(QFont("Arial", 8, QFont.Bold))
                it_tot_swet = QTableWidgetItem(f"{cdm['s_wet_total']:.2f}")
                it_tot_swet.setFont(QFont("Arial", 8, QFont.Bold))
                it_tot_swet.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

                it_tot_dash1 = QTableWidgetItem("—")
                it_tot_dash1.setTextAlignment(Qt.AlignCenter)
                it_tot_dash2 = QTableWidgetItem("—")
                it_tot_dash2.setTextAlignment(Qt.AlignCenter)

                it_tot_cd = QTableWidgetItem(f"{cdm['cd_min_total']:.5f}")
                it_tot_cd.setFont(QFont("Arial", 8, QFont.Bold))
                it_tot_cd.setForeground(Qt.blue)
                it_tot_cd.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

                self.table_cdmin.setItem(r_tot, 0, it_tot_name)
                self.table_cdmin.setItem(r_tot, 1, it_tot_swet)
                self.table_cdmin.setItem(r_tot, 2, it_tot_dash1)
                self.table_cdmin.setItem(r_tot, 3, it_tot_dash2)
                self.table_cdmin.setItem(r_tot, 4, it_tot_cd)

                return data
            except Exception as e:
                print(f"Ошибка обновления карточки сводки геометрии: {e}")
                return None

        update_geometry = update_summary

        def clear(self):
            """Очистка всех отображаемых параметров при сбросе формы"""
            for lbl in [
                self.lbl_ref_S, self.lbl_ref_span, self.lbl_ref_ar, self.lbl_ref_taper,
                self.lbl_ref_sweeps, self.lbl_ref_mperp,
                self.lbl_ref_mac, self.lbl_ref_x0, self.lbl_ref_xle, self.lbl_ref_x25,
                self.lbl_w_S, self.lbl_w_span, self.lbl_w_ar, self.lbl_w_taper,
                self.lbl_w_mac, self.lbl_w_xle, self.lbl_w_x25, self.lbl_ctrl_w,
                self.lbl_go_S, self.lbl_ctrl_tail, self.lbl_go_mac, self.lbl_go_x25,
                self.lbl_vo_mac, self.lbl_vo_x25,
                self.lbl_emp_ago, self.lbl_emp_avo, self.lbl_emp_lgo, self.lbl_emp_lvo,
                self.lbl_f_l, self.lbl_f_ar, self.lbl_cdmin_total
            ]:
                lbl.setText("—")
            for lbl in self.cdmin_row_labels.values():
                lbl.setText("—")
            self.lbl_mode_badge.setText("Ожидание расчета CDmin")
            self.table_cdmin.setRowCount(0)

        def update_geometry(self, data_or_inputs):
            """Совместимость с внешними вызовами."""
            if isinstance(data_or_inputs, dict):
                return self.update_summary(data_or_inputs)
            return None

except ImportError:
    pass
