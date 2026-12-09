"""Estadística descriptiva e inferencial con promedios logarítmicos (energéticos) de niveles en dB."""
from __future__ import annotations
from itertools import combinations
import numpy as np
import pandas as pd
from scipy import stats
from .eca import horario_de, limite_eca

ALFA = 0.05


# ---------------------------------------------------------------- utilidades acústicas
def promedio_log(niveles) -> float:
    """Promedio logarítmico (energético): 10·log10( media( 10^(Li/10) ) )."""
    a = np.asarray(pd.Series(niveles).dropna(), dtype=float)
    return float("nan") if a.size == 0 else float(10 * np.log10(np.mean(10 ** (a / 10))))


def corregir_ruido_fondo(laeq, fondo) -> tuple[float, str]:
    """Corrección por ruido de fondo (criterio de la NTP-ISO 1996-2 / protocolo MINAM).

    Δ = LAeqT − fondo:  Δ ≥ 10 → sin corrección | 3 ≤ Δ < 10 → resta energética | Δ < 3 → no válida.
    """
    if laeq is None or pd.isna(laeq):
        return float("nan"), "sin dato"
    if fondo is None or pd.isna(fondo):
        return float(laeq), "sin dato de ruido de fondo (sin corrección)"
    d = float(laeq) - float(fondo)
    if d >= 10:
        return float(laeq), "sin corrección (Δ ≥ 10 dB)"
    if d >= 3:
        val = 10 * np.log10(10 ** (laeq / 10) - 10 ** (fondo / 10))
        return float(val), f"corregido por ruido de fondo (Δ = {d:.1f} dB)"
    return float("nan"), f"no válida: ruido de fondo muy cercano (Δ = {d:.1f} dB < 3 dB)"


def validar_mediciones(df: pd.DataFrame) -> list[str]:
    """Advierte incoherencias típicas de captura."""
    avisos = []
    for _, r in df.iterrows():
        et = f"{r.get('estacion_codigo')} {r.get('fecha')} {r.get('hora_inicio')}"
        if pd.notna(r.get("lmax")) and pd.notna(r.get("laeqt")) and r["lmax"] < r["laeqt"]:
            avisos.append(f"{et}: Lmax < LAeqT")
        if pd.notna(r.get("lmin")) and pd.notna(r.get("laeqt")) and r["lmin"] > r["laeqt"]:
            avisos.append(f"{et}: Lmin > LAeqT")
        p = [r.get("l10"), r.get("l50"), r.get("l90")]
        if all(pd.notna(x) for x in p) and not (p[0] >= p[1] >= p[2]):
            avisos.append(f"{et}: se espera L10 ≥ L50 ≥ L90")
    return avisos


# ---------------------------------------------------------------- preparación
def preparar(est: pd.DataFrame, med: pd.DataFrame) -> pd.DataFrame:
    df = med.merge(est, left_on="estacion_codigo", right_on="codigo", how="left")
    df["horario"] = df["hora_inicio"].map(horario_de)
    res = [corregir_ruido_fondo(a, b) for a, b in zip(df["laeqt"], df["ruido_fondo"])]
    df["laeq_corr"] = [r[0] for r in res]
    df["nota_fondo"] = [r[1] for r in res]
    df["eca"] = [limite_eca(z, h) for z, h in zip(df["zonificacion"], df["horario"])]
    return df


# ---------------------------------------------------------------- descriptiva
def descriptivo(df: pd.DataFrame) -> pd.DataFrame:
    filas = []
    for (cod, hor), g in df.groupby(["estacion_codigo", "horario"], sort=True):
        laeq = promedio_log(g["laeq_corr"])
        eca = g["eca"].iloc[0]
        v = g["laeq_corr"].dropna()
        filas.append({
            "estacion": cod, "horario": hor, "zonificacion": g["zonificacion"].iloc[0],
            "n": int(len(g)), "n_validas": int(len(v)),
            "laeqt": laeq,
            "de_laeqt": float(v.std(ddof=1)) if len(v) > 1 else float("nan"),
            "ruido_fondo": promedio_log(g["ruido_fondo"]),
            "lmax_log": promedio_log(g["lmax"]), "lmax_abs": g["lmax"].max(),
            "lmin_log": promedio_log(g["lmin"]), "lmin_abs": g["lmin"].min(),
            "l10": promedio_log(g["l10"]), "l50": promedio_log(g["l50"]), "l90": promedio_log(g["l90"]),
            "eca": eca,
            "excedencia": laeq - eca if eca is not None and not np.isnan(laeq) else float("nan"),
            "cumple": (laeq <= eca) if eca is not None and not np.isnan(laeq) else None,
        })
    return pd.DataFrame(filas)


# ---------------------------------------------------------------- inferencial
def _holm(p: list[float]) -> list[float]:
    m, orden = len(p), np.argsort(p)
    aj, mx = np.empty(m), 0.0
    for i, idx in enumerate(orden):
        mx = max(mx, (m - i) * p[idx])
        aj[idx] = min(1.0, mx)
    return aj.tolist()


def _normal(v: np.ndarray, alfa: float):
    if len(v) < 3 or np.ptp(v) == 0:
        return None  # no evaluable
    return bool(stats.shapiro(v).pvalue > alfa)


def _comparar(grupos: dict[str, np.ndarray], alfa: float) -> dict:
    normal = {k: _normal(v, alfa) for k, v in grupos.items()}
    todos_normales = all(x is not False for x in normal.values())
    try:
        p_lev = float(stats.levene(*grupos.values()).pvalue)
    except ValueError:
        p_lev = float("nan")
    homog = not (p_lev < alfa)  # NaN se trata como homogéneo
    nombres = list(grupos)
    res = {"grupos": {k: {"n": len(v), "normal": normal[k]} for k, v in grupos.items()},
           "levene_p": p_lev, "post_hoc": []}

    if len(nombres) == 2:
        a, b = (grupos[n] for n in nombres)
        if todos_normales:
            r = stats.ttest_ind(a, b, equal_var=False)
            res.update(prueba="t de Welch", estadistico=float(r.statistic), p=float(r.pvalue))
        else:
            r = stats.mannwhitneyu(a, b, alternative="two-sided")
            res.update(prueba="U de Mann-Whitney", estadistico=float(r.statistic), p=float(r.pvalue))
    else:
        if todos_normales and homog:
            r = stats.f_oneway(*grupos.values())
            res.update(prueba="ANOVA de un factor", estadistico=float(r.statistic), p=float(r.pvalue))
        else:
            r = stats.kruskal(*grupos.values())
            res.update(prueba="Kruskal-Wallis", estadistico=float(r.statistic), p=float(r.pvalue))
        pares = list(combinations(nombres, 2))
        pv = []
        for x, y in pares:
            if todos_normales:
                pv.append(float(stats.ttest_ind(grupos[x], grupos[y], equal_var=False).pvalue))
            else:
                pv.append(float(stats.mannwhitneyu(grupos[x], grupos[y], alternative="two-sided").pvalue))
        for (x, y), p, pa in zip(pares, pv, _holm(pv)):
            res["post_hoc"].append({
                "par": f"{x} vs {y}", "dif_laeq_db": promedio_log(grupos[x]) - promedio_log(grupos[y]),
                "p": p, "p_holm": pa, "significativo": pa < alfa})
        res["post_hoc_metodo"] = "t de Welch" if todos_normales else "U de Mann-Whitney"
    res["significativo"] = res["p"] < alfa
    res["parametrico"] = res["prueba"] in ("t de Welch", "ANOVA de un factor")
    return res


def inferencial(df: pd.DataFrame, alfa: float = ALFA) -> dict:
    """Comparaciones entre estaciones (por horario) y prueba contra el ECA (por estación y horario)."""
    out = {"alfa": alfa, "comparaciones": {}, "vs_eca": []}
    for hor, gh in df.groupby("horario"):
        grupos = {c: g["laeq_corr"].dropna().to_numpy() for c, g in gh.groupby("estacion_codigo")}
        grupos = {c: v for c, v in grupos.items() if len(v) >= 2}
        if len(grupos) >= 2:
            out["comparaciones"][hor] = _comparar(grupos, alfa)
    for (cod, hor), g in df.groupby(["estacion_codigo", "horario"]):
        v, eca = g["laeq_corr"].dropna().to_numpy(), g["eca"].iloc[0]
        fila = {"estacion": cod, "horario": hor, "n": len(v), "eca": eca, "t": None, "p": None, "excede": None}
        if len(v) >= 3 and eca is not None and np.ptp(v) > 0:
            r = stats.ttest_1samp(v, eca, alternative="greater")
            fila.update(t=float(r.statistic), p=float(r.pvalue), excede=bool(r.pvalue < alfa))
        out["vs_eca"].append(fila)
    return out


# ---------------------------------------------------------------- interpretación
def _f(x, d=1):
    return "—" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.{d}f}"


def interpretar(desc: pd.DataFrame, inf: dict) -> list[str]:
    txt = []
    for _, r in desc.iterrows():
        base = (f"Estación {r.estacion} ({r.zonificacion.lower()}, horario {r.horario}): "
                f"LAeqT = {_f(r.laeqt)} dB(A) (promedio logarítmico, n = {r.n_validas})")
        if r.cumple is None:
            txt.append(base + "; no se pudo evaluar frente al ECA (datos insuficientes o no válidos).")
        elif r.cumple:
            txt.append(base + f", {_f(abs(r.excedencia))} dB(A) por debajo del ECA de {_f(r.eca, 0)} dB(A): CUMPLE.")
        else:
            txt.append(base + f", supera en {_f(r.excedencia)} dB(A) el ECA de {_f(r.eca, 0)} dB(A): NO CUMPLE.")
        if pd.notna(r.l10) and pd.notna(r.l90):
            txt.append(f"   La diferencia L10 − L90 = {_f(r.l10 - r.l90)} dB indica "
                       + ("fuerte variabilidad (fuentes intermitentes, p. ej. tránsito)." if r.l10 - r.l90 > 10
                          else "un ruido relativamente estable."))
    for f in inf["vs_eca"]:
        if f["p"] is not None:
            txt.append(f"Prueba t unilateral frente al ECA – {f['estacion']} ({f['horario']}): p = {f['p']:.4f}; "
                       + ("el nivel medido supera significativamente el ECA." if f["excede"]
                          else "no hay evidencia estadística de que el nivel medio supere el ECA."))
    for hor, c in inf["comparaciones"].items():
        concl = "existen diferencias significativas" if c["significativo"] else "no se detectan diferencias significativas"
        txt.append(f"Comparación entre estaciones ({hor}) con {c['prueba']}: p = {c['p']:.4f}; "
                   f"{concl} entre estaciones (α = {inf['alfa']}).")
    return txt


def conclusiones(desc: pd.DataFrame, inf: dict) -> list[str]:
    ev = desc[desc["cumple"].notna()]
    if ev.empty:
        return ["No hay datos válidos suficientes para evaluar el cumplimiento del ECA."]
    c = []
    cumplen, incumplen = ev[ev["cumple"] == True], ev[ev["cumple"] == False]  # noqa: E712
    c.append(f"Se evaluaron {len(ev)} combinaciones estación-horario: {len(cumplen)} cumplen y "
             f"{len(incumplen)} no cumplen el ECA para Ruido (D.S. N° 085-2003-PCM).")
    if not incumplen.empty:
        peor = incumplen.sort_values("excedencia", ascending=False).iloc[0]
        c.append("La mayor excedencia se registró en la estación " f"{peor.estacion} ({peor.horario}): "
                 f"{_f(peor.excedencia)} dB(A) sobre el ECA.")
        c.append("Se recomienda identificar las fuentes predominantes y evaluar medidas de control en las "
                 "estaciones que no cumplen.")
    sig = [h for h, v in inf["comparaciones"].items() if v["significativo"]]
    if sig:
        c.append("Existen diferencias estadísticamente significativas entre estaciones en el horario: " + ", ".join(sig) + ".")
    elif inf["comparaciones"]:
        c.append("No se detectaron diferencias estadísticamente significativas entre estaciones.")
    c.append("Los resultados corresponden únicamente a las fechas y condiciones del monitoreo.")
    return c
