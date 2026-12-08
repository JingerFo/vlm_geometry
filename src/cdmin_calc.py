# -*- coding: utf-8 -*-
"""
Модуль расчета омываемых площадей и минимального профильного/паразитного сопротивления CDmin
в соответствии с инженерной методикой ЦАГИ / МАИ (docs/cdmin_polar_calc.py).
Обеспечивает физический учет трения и формы агрегатов ЛА (крыло, фюзеляж, ГО, ВО, гондолы, ОМЗ, пилоны)
в полярных характеристиках и аэродинамическом качестве ЛА.
"""

import math
import numpy as np


def calc_cf(Re_L, M, X_TR=0.0):
    """
    Расчет коэффициента трения (Cf) плоской пластины в зависимости от числа Рейнольдса, Маха
    и координаты перехода ламинарного потока в турбулентный X_TR.
    """
    if Re_L <= 0:
        return 0.0
    term2 = (1.0 + 0.1 * (M ** 2)) ** 0.75
    Cf_tbl = 0.455 / ((math.log10(Re_L)) ** 2.58 * term2)
    Cf_lbl = 1.328 / (math.sqrt(Re_L) * term2)
    return float(Cf_tbl * (1.0 - X_TR) + Cf_lbl * X_TR)


def get_atmosphere_params(H_m):
    """
    Параметры стандартной атмосферы на высоте H_m (м):
    плотность rho (кг/м³), скорость звука a (м/с), динамическая вязкость mu (Па·с).
    """
    try:
        from src.atmosphere import compute_isa_atmosphere
        atm = compute_isa_atmosphere(H_m)
        rho = atm["rho"]
        a = atm["a"]
        T_K = atm["T_K"]
        # Формула Сазерленда для динамической вязкости воздуха
        mu = 1.458e-6 * (T_K ** 1.5) / (T_K + 110.4)
        return rho, mu, a
    except Exception:
        # Fallback на СА на уровне моря
        return 1.225, 1.789e-5, 340.0


def calc_cd_min(M, H_km, inputs):
    """
    Расчет омываемых площадей агрегатов и минимального коэффициента сопротивления (CDmin).
    
    Параметры:
      M: число Маха полета (float)
      H_km: высота полета в километрах (float)
      inputs: словарь геометрических и аэродинамических параметров ЛА
      
    Возвращает:
      CD_MIN_total: суммарный коэффициент минимального сопротивления ЛА
      breakdown: список словарей с характеристиками по агрегатам
      total_wet_area: суммарная омываемая площадь ЛА (м²)
    """
    M = max(0.01, float(M))
    H_km = max(0.0, float(H_km))
    H_m = H_km * 1000.0

    rho, mu, a = get_atmosphere_params(H_m)
    V = M * a

    S_ref = float(inputs.get('S_ref', 100.0))
    if S_ref <= 0.0:
        S_ref = 100.0

    CD_MIN_total = 0.0
    breakdown = []
    total_wet_area = 0.0

    # 1. Крыло
    S_pl_wing = float(inputs.get('S_pl_wing', S_ref))
    if S_pl_wing > 0.0:
        tc = float(inputs.get('tc', 0.12))
        L_wing_chord = float(inputs.get('L_wing_chord', 4.0))
        if L_wing_chord > 0.0:
            Re_wing = rho * V * L_wing_chord / mu
            Xtr_wing = float(inputs.get('Xtr_wing', 0.03))
            Cf_wing = calc_cf(Re_wing, M, X_TR=Xtr_wing)
            FF_wing = 1.0 + 3.7 * tc * (1.0 + 0.25 * tc)
            S_wet_wing = S_pl_wing * (2.0 + 0.1843 * tc + 1.5268 * (tc ** 2) - 0.8395 * (tc ** 3))
            val = Cf_wing * FF_wing * (S_wet_wing / S_ref) * float(inputs.get('Kcorr_wing', 1.03))
            CD_MIN_total += val
            total_wet_area += S_wet_wing
            breakdown.append({
                'Агрегат': 'Крыло',
                'Омываемая площадь': S_wet_wing,
                'Характерный размер (м)': L_wing_chord,
                'Re': Re_wing,
                'CD_MIN': val
            })

    # 2. Фюзеляж
    L_F = float(inputs.get('L_F', 0.0))
    if L_F > 0.0:
        Re_fus = rho * V * L_F / mu
        Xtr_fus = float(inputs.get('Xtr_fus', 0.03))
        Cf_fus = calc_cf(Re_fus, M, X_TR=Xtr_fus)
        W_F = float(inputs.get('W_F', 3.0))
        H_F = float(inputs.get('H_F', 3.0))
        D_MID = math.sqrt(H_F * W_F) if (H_F * W_F) > 0.0 else 3.0
        FR_F = L_F / D_MID if D_MID > 0.0 else 10.0
        FF_fus = 1.0 + 0.0025 * FR_F + 60.0 / (FR_F ** 3)

        L_NOS = float(inputs.get('L_NOS', 0.2 * L_F))
        L_AFT = float(inputs.get('L_AFT', 0.33 * L_F))
        S_BAS = float(inputs.get('S_BAS', 0.082))
        S_MID = math.pi * (D_MID ** 2) / 4.0
        S_wet_fus = 0.0
        if S_MID > 0.0:
            S_wet_fus = (math.pi / 4.0 * D_MID) * (
                2.8 * L_NOS + 2.5 * (1.0 + math.sqrt(max(0.0, S_BAS / S_MID))) * L_AFT + 4.0 * max(0.0, L_F - L_NOS - L_AFT)
            )

        val = Cf_fus * FF_fus * (S_wet_fus / S_ref) * float(inputs.get('Kcorr_fus', 1.35))
        CD_MIN_total += val
        total_wet_area += S_wet_fus
        breakdown.append({
            'Агрегат': 'Фюзеляж',
            'Омываемая площадь': S_wet_fus,
            'Характерный размер (м)': L_F,
            'Re': Re_fus,
            'CD_MIN': val
        })

    # 3. Горизонтальное оперение (ГО)
    S_pl_HT = float(inputs.get('S_pl_HT', 0.0))
    if S_pl_HT > 0.0:
        tc_HT = float(inputs.get('tc_HT', 0.08))
        L_chord_HT = float(inputs.get('L_chord_HT', 2.0))
        if L_chord_HT > 0.0:
            Re_HT = rho * V * L_chord_HT / mu
            Xtr_HT = float(inputs.get('Xtr_HT', 0.03))
            Cf_HT = calc_cf(Re_HT, M, X_TR=Xtr_HT)
            FF_HT = 1.0 + 3.7 * tc_HT * (1.0 + 0.25 * tc_HT)
            S_wet_HT = S_pl_HT * (2.0 + 0.1843 * tc_HT + 1.5268 * (tc_HT ** 2) - 0.8395 * (tc_HT ** 3))
            val = Cf_HT * FF_HT * (S_wet_HT / S_ref) * float(inputs.get('Kcorr_HT', 1.1))
            CD_MIN_total += val
            total_wet_area += S_wet_HT
            breakdown.append({
                'Агрегат': 'Горизонтальное оперение',
                'Омываемая площадь': S_wet_HT,
                'Характерный размер (м)': L_chord_HT,
                'Re': Re_HT,
                'CD_MIN': val
            })

    # 4. Вертикальное оперение (ВО)
    S_pl_VT = float(inputs.get('S_pl_VT', 0.0))
    if S_pl_VT > 0.0:
        tc_VT = float(inputs.get('tc_VT', 0.08))
        L_chord_VT = float(inputs.get('L_chord_VT', 2.0))
        if L_chord_VT > 0.0:
            Re_VT = rho * V * L_chord_VT / mu
            Xtr_VT = float(inputs.get('Xtr_VT', 0.03))
            Cf_VT = calc_cf(Re_VT, M, X_TR=Xtr_VT)
            FF_VT = 1.0 + 3.7 * tc_VT * (1.0 + 0.25 * tc_VT)
            S_wet_VT = S_pl_VT * (2.0 + 0.1843 * tc_VT + 1.5268 * (tc_VT ** 2) - 0.8395 * (tc_VT ** 3))
            val = Cf_VT * FF_VT * (S_wet_VT / S_ref) * float(inputs.get('Kcorr_VT', 1.0))
            CD_MIN_total += val
            total_wet_area += S_wet_VT
            breakdown.append({
                'Агрегат': 'Вертикальное оперение',
                'Омываемая площадь': S_wet_VT,
                'Характерный размер (м)': L_chord_VT,
                'Re': Re_VT,
                'CD_MIN': val
            })

    # 5. Гондолы двигателей
    N_nac = float(inputs.get('N_nac', 0.0))
    L_nac = float(inputs.get('L_nac', 0.0))
    if N_nac > 0.0 and L_nac > 0.0:
        Re_nac = rho * V * L_nac / mu
        Xtr_nac = float(inputs.get('Xtr_nac', 0.03))
        Cf_nac = calc_cf(Re_nac, M, X_TR=Xtr_nac)
        W_N = float(inputs.get('W_N', 1.5))
        H_N = float(inputs.get('H_N', 1.5))
        D_NAC = math.sqrt(H_N * W_N) if (H_N * W_N) > 0.0 else 1.5
        FR_NAC = L_nac / D_NAC if D_NAC > 0.0 else 10.0
        FF_NAC = 1.0 + 0.35 / FR_NAC

        D_inl_D_nac = float(inputs.get('D_inl_D_nac', 0.9))
        D_out_D_nac = float(inputs.get('D_out_D_nac', 0.75))
        L_mid = float(inputs.get('L_mid', 0.35))

        S_wetN = D_NAC * L_nac * (2.0 + 0.35 * L_mid + 0.8 * L_mid * D_inl_D_nac + 1.15 * (1.0 - L_mid) * D_out_D_nac)
        val = N_nac * Cf_nac * FF_NAC * (S_wetN / S_ref) * float(inputs.get('Kcorr_nac', 1.5))
        CD_MIN_total += val
        total_wet_area += S_wetN * N_nac
        breakdown.append({
            'Агрегат': 'Гондолы двигателей',
            'Омываемая площадь': S_wetN * N_nac,
            'Характерный размер (м)': L_nac,
            'Re': Re_nac,
            'CD_MIN': val
        })

    # 6. Обтекатели механизмов закрылков (ОМЗ)
    N_omz = float(inputs.get('N_omz', 0.0))
    L_omz = float(inputs.get('L_omz', 0.0))
    T_omz = float(inputs.get('T_omz', 0.0))
    if N_omz > 0.0 and L_omz > 0.0 and T_omz > 0.0:
        Re_omz = rho * V * L_omz / mu
        Xtr_omz = float(inputs.get('Xtr_omz', 0.03))
        Cf_omz = calc_cf(Re_omz, M, X_TR=Xtr_omz)
        T_L = T_omz / L_omz
        FF_omz = 1.0 + 2.7 * T_L + 100.0 * (T_L ** 4)
        S_proj_omz = L_omz * T_omz
        S_wet_omz = 2.2 * S_proj_omz
        val = N_omz * Cf_omz * FF_omz * (S_wet_omz / S_ref) * float(inputs.get('Kcorr_omz', 1.0))
        CD_MIN_total += val
        total_wet_area += S_wet_omz * N_omz
        breakdown.append({
            'Агрегат': 'ОМЗ',
            'Омываемая площадь': S_wet_omz * N_omz,
            'Характерный размер (м)': L_omz,
            'Re': Re_omz,
            'CD_MIN': val
        })

    # 7. Пилоны
    N_pyl = float(inputs.get('N_pyl', 0.0))
    S_proj_pyl = float(inputs.get('S_proj_pyl', 0.0))
    if N_pyl > 0.0 and S_proj_pyl > 0.0:
        tc_pyl = float(inputs.get('tc_pyl', 0.12))
        L_pyl = math.sqrt(S_proj_pyl) * 2.0
        Re_pyl = rho * V * L_pyl / mu
        Xtr_pyl = float(inputs.get('Xtr_pyl', 0.03))
        Cf_pyl = calc_cf(Re_pyl, M, X_TR=Xtr_pyl)
        FF_pyl = 1.0 + 3.7 * tc_pyl * (1.0 + 0.25 * tc_pyl)
        S_wet_pyl = 2.0 * S_proj_pyl * (1.0 + 0.2 * tc_pyl)
        val = N_pyl * Cf_pyl * FF_pyl * (S_wet_pyl / S_ref) * float(inputs.get('Kcorr_pyl', 1.0))
        CD_MIN_total += val
        total_wet_area += S_wet_pyl * N_pyl
        breakdown.append({
            'Агрегат': 'Пилоны',
            'Омываемая площадь': S_wet_pyl * N_pyl,
            'Характерный размер (м)': L_pyl,
            'Re': Re_pyl,
            'CD_MIN': val
        })

    CD_MIN_total *= float(inputs.get('Kcorr_total', 1.05))
    return float(CD_MIN_total), breakdown, float(total_wet_area)


def _parse_ui_bool(val, default=True):
    if val is None:
        return default
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return bool(val)
    s = str(val).strip().lower()
    if not s:
        return default
    return s in ("true", "1", "yes", "on", "да")


def build_cdmin_inputs_from_ui(ui_inputs, M=0.78, H_km=10.6):
    """
    Автоматическое формирование словаря параметров для calc_cd_min
    строго из данных пользовательского интерфейса (ui_inputs) с учетом чекбоксов агрегатов.
    """
    from src.aircraft_geometry import safe_parse_json, compute_surface_metrics, compute_base_trapezoid_metrics

    wing_enabled = _parse_ui_bool(ui_inputs.get("wing_enabled"), True)
    fuse_enabled = _parse_ui_bool(ui_inputs.get("fuse_enabled"), True)
    go_enabled = _parse_ui_bool(ui_inputs.get("go_enabled"), True)
    vo_enabled = _parse_ui_bool(ui_inputs.get("vo_enabled"), True)
    nac_enable = _parse_ui_bool(ui_inputs.get("nacelle_enable"), False)

    # 1. Крыло (фактическое в плане)
    w_metrics = None
    b_w_raw = str(ui_inputs.get("semispan_wing", "")).strip()
    ch_w_raw = str(ui_inputs.get("chord_wing", "")).strip()
    if wing_enabled and b_w_raw and ch_w_raw:
        ch_w = safe_parse_json(ch_w_raw, [[0, 2.0], [1, 1.0]])
        sw_w = safe_parse_json(ui_inputs.get("sweep_wing"), 0.0)
        b_w = float(safe_parse_json(b_w_raw, 0.0) or 0.0)
        if b_w > 1e-4:
            w_metrics = compute_surface_metrics(ch_w, sw_w, b_w, side="both")
            mac_w = w_metrics["mac_len"]
            S_pl_wing = w_metrics["S"]
        else:
            mac_w = 0.0
            S_pl_wing = 0.0
    else:
        mac_w = 0.0
        S_pl_wing = 0.0

    # Базовая площадь S_ref (из базовой трапеции или поля wing_area, либо площади крыла)
    trap_metrics = compute_base_trapezoid_metrics(ui_inputs, fallback_wing_metrics=w_metrics)
    if trap_metrics and trap_metrics.get("S_ref", 0.0) > 0.0:
        S_ref = float(trap_metrics["S_ref"])
    else:
        S_ref = float(safe_parse_json(ui_inputs.get("wing_area"), 0.0) or 0.0)
        if S_ref <= 0.0:
            S_ref = S_pl_wing if S_pl_wing > 0.0 else 100.0

    # 2. Фюзеляж
    if fuse_enabled:
        fuse_l = float(safe_parse_json(ui_inputs.get("fuse_length"), 0.0) or 0.0)
        fuse_w = float(safe_parse_json(ui_inputs.get("fuse_width"), 0.0) or 0.0)
        fuse_h = float(safe_parse_json(ui_inputs.get("fuse_height"), fuse_w) or fuse_w)
        if fuse_l <= 0.0 or (fuse_w <= 0.0 and fuse_h <= 0.0):
            fuse_l = 0.0
    else:
        fuse_l = 0.0
        fuse_w = 0.0
        fuse_h = 0.0

    raw_l_nos = str(ui_inputs.get("fuse_l_nos", ui_inputs.get("L_NOS", ""))).strip()
    fuse_l_nos = float(safe_parse_json(raw_l_nos, 0.20 * fuse_l) or 0.0) if raw_l_nos else (0.20 * fuse_l)
    raw_l_aft = str(ui_inputs.get("fuse_l_aft", ui_inputs.get("L_AFT", ""))).strip()
    fuse_l_aft = float(safe_parse_json(raw_l_aft, 0.33 * fuse_l) or 0.0) if raw_l_aft else (0.33 * fuse_l)
    raw_s_bas = str(ui_inputs.get("fuse_s_bas", ui_inputs.get("S_BAS", ""))).strip()
    fuse_s_bas = float(safe_parse_json(raw_s_bas, 0.0) or 0.0) if raw_s_bas else 0.0

    # 3. ГО
    b_go = float(safe_parse_json(ui_inputs.get("semispan_go"), 0.0) or 0.0) if go_enabled else 0.0
    ch_go_raw = str(ui_inputs.get("chord_go", "")).strip()
    if go_enabled and b_go > 0.01 and ch_go_raw:
        ch_go = safe_parse_json(ch_go_raw, 0.0)
        sw_go = safe_parse_json(ui_inputs.get("sweep_go"), 0.0)
        go_metrics = compute_surface_metrics(ch_go, sw_go, b_go, side="both")
        S_pl_HT = go_metrics["S"]
        mac_go = go_metrics["mac_len"]
    else:
        S_pl_HT = 0.0
        mac_go = 0.0

    # 4. ВО
    b_vo = float(safe_parse_json(ui_inputs.get("semispan_vo"), 0.0) or 0.0) if vo_enabled else 0.0
    ch_vo_raw = str(ui_inputs.get("chord_vo", "")).strip()
    if vo_enabled and b_vo > 0.01 and ch_vo_raw:
        ch_vo = safe_parse_json(ch_vo_raw, 0.0)
        sw_vo = safe_parse_json(ui_inputs.get("sweep_vo"), 0.0)
        vo_metrics = compute_surface_metrics(ch_vo, sw_vo, b_vo, side="right")
        S_pl_VT = vo_metrics["S"]
        mac_vo = vo_metrics["mac_len"]
    else:
        S_pl_VT = 0.0
        mac_vo = 0.0

    # Относительные толщины профилей крыла, ГО, ВО
    tc_wing = float(safe_parse_json(ui_inputs.get("tc", ui_inputs.get("tc_wing")), 0.12) or 0.12)
    tc_ht = float(safe_parse_json(ui_inputs.get("tc_HT", ui_inputs.get("tc_go")), 0.08) or 0.08)
    tc_vt = float(safe_parse_json(ui_inputs.get("tc_VT", ui_inputs.get("tc_vo")), 0.08) or 0.08)

    # 5. Гондолы двигателей и пилоны (активны только при включенном чекбоксе nacelle_enable)
    L_nac = float(safe_parse_json(ui_inputs.get("nacelle_length", ui_inputs.get("L_nac")), 0.0) or 0.0)
    W_nac = float(safe_parse_json(ui_inputs.get("nacelle_width", ui_inputs.get("nacelle_diameter", ui_inputs.get("W_N"))), 0.0) or 0.0)
    H_nac = float(safe_parse_json(ui_inputs.get("nacelle_height", ui_inputs.get("H_N", W_nac)), W_nac) or W_nac)
    raw_n_nac = safe_parse_json(ui_inputs.get("nacelle_count", ui_inputs.get("N_nac")), 2.0)
    n_nac_val = float(raw_n_nac if raw_n_nac is not None else 2.0)
    N_nac = n_nac_val if (nac_enable and L_nac > 0.0 and W_nac > 0.0) else 0.0

    d_inl = float(safe_parse_json(ui_inputs.get("nacelle_d_inl", ui_inputs.get("D_inl_D_nac")), 0.9) or 0.9)
    d_out = float(safe_parse_json(ui_inputs.get("nacelle_d_out", ui_inputs.get("D_out_D_nac")), 0.75) or 0.75)
    l_mid = float(safe_parse_json(ui_inputs.get("nacelle_l_mid", ui_inputs.get("L_mid")), 0.35) or 0.35)

    # 6. ОМЗ и Пилоны
    N_omz = float(safe_parse_json(ui_inputs.get("N_omz"), 0.0) or 0.0) if wing_enabled else 0.0
    L_omz = float(safe_parse_json(ui_inputs.get("L_omz"), 0.0) or 0.0)
    T_omz = float(safe_parse_json(ui_inputs.get("T_omz"), 0.0) or 0.0)

    raw_n_pyl = float(safe_parse_json(ui_inputs.get("N_pyl"), 0.0) or 0.0)
    S_proj_pyl = float(safe_parse_json(ui_inputs.get("S_proj_pyl"), 0.0) or 0.0)
    N_pyl = raw_n_pyl if (nac_enable and S_proj_pyl > 0.0) else 0.0
    tc_pyl = float(safe_parse_json(ui_inputs.get("tc_pyl"), 0.12) or 0.12)

    calc_inputs = {
        'S_ref': S_ref,
        'S_pl_wing': S_pl_wing,
        'tc': tc_wing,
        'L_wing_chord': mac_w,
        'Xtr_wing': float(safe_parse_json(ui_inputs.get("Xtr_wing"), 0.03) or 0.03),
        'Kcorr_wing': float(safe_parse_json(ui_inputs.get("Kcorr_wing"), 1.03) or 1.03),

        'L_F': fuse_l,
        'W_F': fuse_w,
        'H_F': fuse_h,
        'L_NOS': fuse_l_nos,
        'L_AFT': fuse_l_aft,
        'S_BAS': fuse_s_bas,
        'Xtr_fus': float(safe_parse_json(ui_inputs.get("Xtr_fus"), 0.03) or 0.03),
        'Kcorr_fus': float(safe_parse_json(ui_inputs.get("Kcorr_fus"), 1.35) or 1.35),

        'S_pl_HT': S_pl_HT,
        'tc_HT': tc_ht,
        'L_chord_HT': mac_go,
        'Xtr_HT': float(safe_parse_json(ui_inputs.get("Xtr_HT"), 0.03) or 0.03),
        'Kcorr_HT': float(safe_parse_json(ui_inputs.get("Kcorr_HT"), 1.1) or 1.1),

        'S_pl_VT': S_pl_VT,
        'tc_VT': tc_vt,
        'L_chord_VT': mac_vo,
        'Xtr_VT': float(safe_parse_json(ui_inputs.get("Xtr_VT"), 0.03) or 0.03),
        'Kcorr_VT': float(safe_parse_json(ui_inputs.get("Kcorr_VT"), 1.0) or 1.0),

        'N_nac': N_nac,
        'L_nac': L_nac,
        'W_N': W_nac,
        'H_N': H_nac,
        'D_inl_D_nac': d_inl,
        'D_out_D_nac': d_out,
        'L_mid': l_mid,
        'Xtr_nac': float(safe_parse_json(ui_inputs.get("Xtr_nac"), 0.03) or 0.03),
        'Kcorr_nac': float(safe_parse_json(ui_inputs.get("Kcorr_nac"), 1.5) or 1.5),

        'N_omz': N_omz,
        'L_omz': L_omz,
        'T_omz': T_omz,
        'Xtr_omz': float(safe_parse_json(ui_inputs.get("Xtr_omz"), 0.03) or 0.03),
        'Kcorr_omz': float(safe_parse_json(ui_inputs.get("Kcorr_omz"), 1.0) or 1.0),

        'N_pyl': N_pyl,
        'S_proj_pyl': S_proj_pyl,
        'tc_pyl': tc_pyl,
        'Xtr_pyl': float(safe_parse_json(ui_inputs.get("Xtr_pyl"), 0.03) or 0.03),
        'Kcorr_pyl': float(safe_parse_json(ui_inputs.get("Kcorr_pyl"), 1.0) or 1.0),

        'Kcorr_total': float(safe_parse_json(ui_inputs.get("Kcorr_total"), 1.05) or 1.05)
    }

    return calc_inputs

