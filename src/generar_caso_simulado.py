"""
Caso simulado del TFM: empacadora de camarón mediana ficticia (datos sintéticos).

Genera las fuentes dispersas de la línea base (plan de embarques, reservas con
navieras, documentos, inventario de cámaras), el registro de eventos con sus
tiempos de registro y de visibilidad en dos situaciones (línea base con
consolidación manual y N1 con tabla maestra actualizada a diario), el escenario
de disrupción (una naviera retrasa el zarpe 5 días y deja sin confirmar parte de
sus reservas) y los indicadores de la memoria: reglas de paso del N1 (Tabla 9),
indicadores de oportunidad (Tabla 16) y resultados del caso (Tabla 17).

Todos los parámetros están en PARAMS. Los marcados [EXPERTOS] deben ajustarse
con las respuestas de las entrevistas (Anexo B, bloque 3); los marcados
[PÚBLICO] se calibran con estadísticas de la CNA / BCE / PRO ECUADOR.

Uso:
    python generar_caso_simulado.py            # salida en ./salida
    python generar_caso_simulado.py --semilla 7 --salida otra_carpeta
    python generar_caso_simulado.py --replicas 200   # intervalos para la Tabla 17
    python generar_caso_simulado.py --duckdb         # además carga las tablas en DuckDB

Todos los datos son sintéticos: empresa, clientes, navieras, bookings y
contenedores son ficticios y no corresponden a ninguna empresa real.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

PARAMS = {
    "semilla": 42,
    "fecha_inicio": "2026-05-04",          # lunes
    "semanas": 26,

    # ---- Volumen y mercado [PÚBLICO] ----
    # Empacadora mediana: 50-150 contenedores/mes (rango usado en la pregunta P3)
    "contenedores_mes": 100,
    "contenedores_por_embarque": {1: 0.55, 2: 0.30, 3: 0.15},
    "toneladas_por_contenedor": (22.0, 26.0),   # reefer 40' congelado [EXPERTOS: confirmar]
    # Participación por destino en volumen 2025 (CNA): China 49,5 %, Europa 21,7 %, EE. UU. 19,4 %
    "destinos": {"China": 0.495, "Europa": 0.217, "EE. UU.": 0.194, "Otros": 0.094},
    # Factor estacional por mes (1 = promedio). [PÚBLICO: ajustar con serie mensual CNA]
    "estacionalidad": {1: 0.92, 2: 0.88, 3: 0.97, 4: 1.00, 5: 1.02, 6: 0.98,
                       7: 1.05, 8: 1.06, 9: 1.03, 10: 1.05, 11: 1.03, 12: 1.01},

    # ---- Navieras ficticias: participación y día de zarpe semanal (0 = lunes) ----
    "navieras": {
        "Naviera A": {"cuota": 0.30, "dia_zarpe": 1},
        "Naviera B": {"cuota": 0.25, "dia_zarpe": 3},
        "Naviera C": {"cuota": 0.20, "dia_zarpe": 4},
        "Naviera D": {"cuota": 0.15, "dia_zarpe": 2},
        "Naviera E": {"cuota": 0.10, "dia_zarpe": 5},
    },
    "hora_zarpe": 18,

    # ---- Tiempos del proceso, en horas antes del zarpe (ETD) [EXPERTOS] ----
    "cutoff_carga_h": 48,
    "cutoff_documental_h": 72,             # límite de la DAE / SI
    # Límite del certificado sanitario: 24 h antes del zarpe según la memoria
    # (MPCEIP, 2023). Un experto propuso 48 h; si se adopta, cambiar aquí.
    "limite_certificado_h": 24,
    "plan_creado_dias_antes": (12, 25),
    "reserva_confirmacion_mediana_h": 36,
    "contenedor_asignado_dias_antes": (4, 8),
    "llenado_h_antes": (60, 96),
    "dias_en_camara": (2, 8),
    "dae_h_antes": (72, 144),
    "certificado_h_antes_normal": (50, 120),
    "certificado_h_antes_tardio": (26, 48),
    "prob_certificado_tardio": 0.12,

    # ---- Cámaras de frío ----
    "camaras": {"Cámara 1": 350, "Cámara 2": 300, "Cámara 3": 250},   # capacidad en t
    "umbral_ocupacion_pct": 85,       # sobre este nivel se evalúa alquilar frío externo

    # ---- Línea base: registro informal + consolidación manual [EXPERTOS] ----
    "lb_registro_mediana_h": 20,      # retraso entre el evento y su anotación en la fuente
    "lb_registro_sigma": 0.9,
    "lb_consolidacion_dias": [0],     # días en que se arma el reporte (0 = lunes). Ej. [0, 3]
    "lb_consolidacion_hora": 9,

    # ---- N1: tabla maestra con rutina diaria ----
    "n1_registro_mediana_h": 3,
    "n1_registro_sigma": 0.8,
    "n1_prob_registro_tardio": 0.08,  # cambios que llegan por WhatsApp y se pasan tarde
    "n1_registro_tardio_h": (24, 60),
    "n1_refresco_horas": [7],         # refrescos diarios del panel
    "n1_prob_omision_campo": 0.03,

    # ---- Escenario de disrupción ----
    "disrupcion_semana": 18,
    "disrupcion_dia": 2,               # miércoles
    "disrupcion_hora": 10,
    "disrupcion_naviera": "Naviera A",
    "disrupcion_ventana_dias": 21,     # zarpes afectados dentro de esta ventana
    "disrupcion_retraso_dias": 5,
    "disrupcion_prop_no_confirmada": 0.30,
    "disrupcion_reprogramacion_dias": 7,

    # ---- Esfuerzo de respuesta: fuentes y pasos manuales [EXPERTOS: pregunta P13] ----
    # [SUPUESTO] Con N1 cada pregunta se responde con 1 fuente (tabla maestra) y 1 paso (filtro).
    "esfuerzo": {
        "Q1. Contenedores por confirmar (próximos 7 días)": {"lb_fuentes": 2, "lb_pasos": 4},
        "Q2. Certificado pendiente a < 48 h del zarpe":     {"lb_fuentes": 3, "lb_pasos": 5},
        "Q3. Ocupación de cámaras en la semana":            {"lb_fuentes": 2, "lb_pasos": 4},
        "Q4. Toneladas por destino y semana":               {"lb_fuentes": 2, "lb_pasos": 3},
        "Q5. Embarques afectados por cambio de zarpe":      {"lb_fuentes": 3, "lb_pasos": 6},
    },
}

CAMPOS_CRITICOS = ["reserva", "naviera", "etd", "contenedor", "estado_dae", "estado_certificado"]
EXTERNO = "Frío externo"


# --------------------------------------------------------------------------
# Utilidades
# --------------------------------------------------------------------------
def horas(h):
    return pd.to_timedelta(h, unit="h")


def siguiente_instante(ts, dias_semana, horas_dia):
    """Primer instante >= ts que cae en uno de los días/horas dados."""
    base = ts.normalize()
    for d in range(0, 15):
        dia = base + pd.Timedelta(days=d)
        if dias_semana is not None and dia.dayofweek not in dias_semana:
            continue
        for h in sorted(horas_dia):
            t = dia + horas(h)
            if t >= ts:
                return t
    raise ValueError("Sin instante de consolidación en 15 días")


# --------------------------------------------------------------------------
# 1. Embarques y fuentes
# --------------------------------------------------------------------------
def generar_embarques(p, rng):
    inicio = pd.Timestamp(p["fecha_inicio"])
    nav = list(p["navieras"])
    cuotas = np.array([p["navieras"][n]["cuota"] for n in nav])
    destinos = list(p["destinos"])
    pdest = np.array(list(p["destinos"].values()))
    pdest = pdest / pdest.sum()
    ncont_vals = list(p["contenedores_por_embarque"])
    ncont_p = np.array(list(p["contenedores_por_embarque"].values()))
    cont_medio = float(np.dot(ncont_vals, ncont_p))
    emb_semana = p["contenedores_mes"] / 4.33 / cont_medio

    filas, k = [], 1
    for s in range(p["semanas"]):
        lunes = inicio + pd.Timedelta(weeks=s)
        lam = emb_semana * p["estacionalidad"][lunes.month]
        for _ in range(rng.poisson(lam)):
            naviera = rng.choice(nav, p=cuotas)
            dia = p["navieras"][naviera]["dia_zarpe"]
            etd = lunes + pd.Timedelta(days=dia) + horas(p["hora_zarpe"])
            n_c = int(rng.choice(ncont_vals, p=ncont_p))
            t = sum(rng.uniform(*p["toneladas_por_contenedor"]) for _ in range(n_c))
            filas.append({
                "embarque_id": f"EMB-{k:04d}",
                "cliente": f"CLI-{rng.integers(1, 41):03d}",
                "destino": rng.choice(destinos, p=pdest),
                "naviera": naviera,
                "contenedores": n_c,
                "toneladas": round(t, 2),
                "etd_original": etd,
            })
            k += 1
    df = pd.DataFrame(filas)
    df["semana_embarque"] = df["etd_original"].dt.isocalendar().week.astype(int)
    df["booking"] = [f"BKG-{rng.integers(100000, 999999)}" for _ in range(len(df))]
    return df


def generar_hitos(df, p, rng):
    """Fechas reales (verdad del simulador) de cada hito del embarque."""
    n = len(df)
    etd = df["etd_original"]
    u = lambda a, b: rng.uniform(a, b, n)
    df["fecha_plan_creado"] = etd - pd.to_timedelta(u(*p["plan_creado_dias_antes"]), unit="D")
    df["fecha_reserva_solicitada"] = df["fecha_plan_creado"] + pd.to_timedelta(u(0, 2), unit="D")
    conf = rng.lognormal(np.log(p["reserva_confirmacion_mediana_h"]), 0.6, n)
    df["fecha_reserva_confirmada"] = df["fecha_reserva_solicitada"] + horas(conf)
    asignado = etd - pd.to_timedelta(u(*p["contenedor_asignado_dias_antes"]), unit="D")
    df["fecha_llenado"] = etd - horas(u(*p["llenado_h_antes"]))
    # Orden lógico: reserva confirmada < contenedor asignado < llenado (12 h antes como mínimo)
    tope = df["fecha_llenado"] - horas(12)
    df["fecha_reserva_confirmada"] = np.minimum(df["fecha_reserva_confirmada"], tope - horas(2))
    df["fecha_contenedor_asignado"] = np.minimum(
        np.maximum(asignado, df["fecha_reserva_confirmada"] + horas(2)), tope)
    df["fecha_ingreso_camara"] = df["fecha_llenado"] - pd.to_timedelta(u(*p["dias_en_camara"]), unit="D")
    df["fecha_dae"] = etd - horas(u(*p["dae_h_antes"]))
    tardio = rng.random(n) < p["prob_certificado_tardio"]
    h_cert = np.where(tardio, u(*p["certificado_h_antes_tardio"]), u(*p["certificado_h_antes_normal"]))
    df["fecha_certificado"] = etd - horas(h_cert)
    df["cutoff_carga"] = etd - horas(p["cutoff_carga_h"])
    df["cutoff_documental"] = etd - horas(p["cutoff_documental_h"])
    df["limite_certificado"] = etd - horas(p["limite_certificado_h"])
    df["contenedor_ids"] = [
        ";".join(f"{'ABCDEFGHJK'[rng.integers(0, 10)]}{'ABCDEFGHJK'[rng.integers(0, 10)]}"
                 f"MU{rng.integers(1000000, 9999999)}" for _ in range(c))
        for c in df["contenedores"]
    ]
    return df


# --------------------------------------------------------------------------
# 2. Disrupción
# --------------------------------------------------------------------------
def aplicar_disrupcion(df, p, rng):
    inicio = pd.Timestamp(p["fecha_inicio"])
    t_d = (inicio + pd.Timedelta(weeks=p["disrupcion_semana"], days=p["disrupcion_dia"])
           + horas(p["disrupcion_hora"]))
    ventana = t_d + pd.Timedelta(days=p["disrupcion_ventana_dias"])
    mask = ((df["naviera"] == p["disrupcion_naviera"]) & (df["cutoff_carga"] > t_d)
            & (df["etd_original"] <= ventana))
    idx = df.index[mask]
    n_nc = int(round(len(idx) * p["disrupcion_prop_no_confirmada"]))
    no_conf = set(rng.choice(idx, size=n_nc, replace=False)) if n_nc else set()

    df["afectado"] = mask
    df["tipo_afectacion"] = ""
    df.loc[idx, "tipo_afectacion"] = "zarpe_retrasado"
    df.loc[list(no_conf), "tipo_afectacion"] = "reserva_no_confirmada"
    # Límite de acción: cut-off de carga original (reprogramar cámara, avisar al cliente, rebookear)
    df["limite_accion"] = pd.NaT
    df.loc[idx, "limite_accion"] = df.loc[idx, "cutoff_carga"]

    retraso = np.where(df["tipo_afectacion"] == "reserva_no_confirmada",
                       p["disrupcion_reprogramacion_dias"],
                       np.where(df["afectado"], p["disrupcion_retraso_dias"], 0))
    desplaz = pd.to_timedelta(retraso, unit="D")
    df["etd_final"] = df["etd_original"] + desplaz
    df["fecha_llenado_final"] = df["fecha_llenado"] + desplaz
    return df, t_d


# --------------------------------------------------------------------------
# 2b. Asignación de cámaras con control de capacidad
# --------------------------------------------------------------------------
def dias_ocupados(df, dias):
    """Índices de los días (corte 23:00) en que cada embarque está en cámara."""
    cortes = dias + horas(23)
    ini = np.searchsorted(cortes.values, df["fecha_ingreso_camara"].values, side="left")
    fin = np.searchsorted(cortes.values, df["fecha_llenado_final"].values, side="left")
    return ini, fin


def asignar_camaras(df, p):
    """Cada lote entra en la cámara con más espacio libre durante toda su estancia.
    Si no cabe en ninguna, se envía a frío externo (decisión que la empresa toma
    al superar el umbral de ocupación)."""
    dias = pd.date_range(df["fecha_ingreso_camara"].min().normalize(),
                         df["etd_final"].max().normalize(), freq="D")
    ini, fin = dias_ocupados(df, dias)
    nombres = list(p["camaras"])
    cap = np.array([p["camaras"][c] for c in nombres], dtype=float)
    ocup = np.zeros((len(nombres), len(dias)))
    asign = np.empty(len(df), dtype=object)
    for i in np.argsort(df["fecha_ingreso_camara"].values, kind="stable"):
        t = df["toneladas"].iat[i]
        a, b = ini[i], fin[i]
        libre = cap - (ocup[:, a:b].max(axis=1) if b > a else 0)
        j = int(np.argmax(libre))
        if libre[j] >= t:
            ocup[j, a:b] += t
            asign[i] = nombres[j]
        else:
            asign[i] = EXTERNO
    df["camara"] = asign
    return df


# --------------------------------------------------------------------------
# 3. Registro de eventos con latencias en las dos situaciones
# --------------------------------------------------------------------------
RESPONSABLE = {"plan_embarques": "Comercial", "reservas_naviera": "Logística",
               "inventario_camaras": "Producción y cámaras", "documentos": "Documentación"}

HITOS = {
    "plan_creado": ("fecha_plan_creado", "plan_embarques"),
    "reserva_confirmada": ("fecha_reserva_confirmada", "reservas_naviera"),
    "contenedor_asignado": ("fecha_contenedor_asignado", "reservas_naviera"),
    "ingreso_camara": ("fecha_ingreso_camara", "inventario_camaras"),
    "dae_transmitida": ("fecha_dae", "documentos"),
    "certificado_emitido": ("fecha_certificado", "documentos"),
}


def generar_eventos(df, t_d, p, rng):
    filas = []
    for _, r in df.iterrows():
        for tipo, (col, fuente) in HITOS.items():
            filas.append({"embarque_id": r["embarque_id"], "tipo_evento": tipo,
                          "fuente": fuente, "fecha_evento": r[col], "disrupcion": False})
        if r["afectado"]:
            filas.append({"embarque_id": r["embarque_id"], "tipo_evento": r["tipo_afectacion"],
                          "fuente": "reservas_naviera", "fecha_evento": t_d, "disrupcion": True})
    ev = pd.DataFrame(filas)
    ev.insert(3, "responsable", ev["fuente"].map(RESPONSABLE))
    n = len(ev)

    lag_lb = rng.lognormal(np.log(p["lb_registro_mediana_h"]), p["lb_registro_sigma"], n)
    ev["fecha_registro_lb"] = ev["fecha_evento"] + horas(lag_lb)
    ev["fecha_visible_lb"] = [siguiente_instante(t, p["lb_consolidacion_dias"], [p["lb_consolidacion_hora"]])
                              for t in ev["fecha_registro_lb"]]

    lag_n1 = rng.lognormal(np.log(p["n1_registro_mediana_h"]), p["n1_registro_sigma"], n)
    tardio = rng.random(n) < p["n1_prob_registro_tardio"]
    lag_n1 = np.where(tardio, rng.uniform(*p["n1_registro_tardio_h"], n), lag_n1)
    ev["fecha_registro_n1"] = ev["fecha_evento"] + horas(lag_n1)
    ev["fecha_visible_n1"] = [siguiente_instante(t, None, p["n1_refresco_horas"])
                              for t in ev["fecha_registro_n1"]]

    for s in ("lb", "n1"):
        ev[f"latencia_{s}_h"] = (ev[f"fecha_visible_{s}"] - ev["fecha_evento"]).dt.total_seconds() / 3600
    ev["registro_n1_24h"] = (ev["fecha_registro_n1"] - ev["fecha_evento"]) <= horas(24)
    return ev.sort_values("fecha_evento").reset_index(drop=True)


# --------------------------------------------------------------------------
# 4. Fuentes dispersas (línea base) y tabla maestra (N1)
# --------------------------------------------------------------------------
def fuentes_linea_base(df):
    plan = df[["embarque_id", "cliente", "destino", "contenedores", "toneladas",
               "semana_embarque", "fecha_plan_creado"]].copy()
    reservas = df[["embarque_id", "booking", "naviera", "etd_original", "etd_final", "cutoff_carga",
                   "cutoff_documental", "fecha_reserva_solicitada", "fecha_reserva_confirmada",
                   "contenedor_ids", "fecha_contenedor_asignado"]].copy()
    reservas["estado_reserva"] = np.where(df["tipo_afectacion"] == "reserva_no_confirmada",
                                          "no confirmada / reprogramada", "confirmada")
    # La DAE se controla contra el cut-off documental; el certificado, contra su propio límite
    docs = df[["embarque_id", "fecha_dae", "cutoff_documental",
               "fecha_certificado", "limite_certificado"]].copy()
    docs["dae_a_tiempo"] = docs["fecha_dae"] <= docs["cutoff_documental"]
    docs["certificado_a_tiempo"] = docs["fecha_certificado"] <= docs["limite_certificado"]
    return plan, reservas, docs


def inventario_camaras(df, p):
    dias = pd.date_range(df["fecha_ingreso_camara"].min().normalize(),
                         df["etd_final"].max().normalize(), freq="D")
    filas = []
    for d in dias:
        corte = d + horas(23)
        dentro = df[(df["fecha_ingreso_camara"] <= corte) & (df["fecha_llenado_final"] > corte)]
        por_cam = dentro.groupby("camara")["toneladas"].sum()
        for cam, cap in p["camaras"].items():
            t = float(por_cam.get(cam, 0.0))
            filas.append({"fecha": d.date(), "camara": cam, "toneladas": round(t, 2),
                          "capacidad_t": cap, "ocupacion_pct": round(100 * t / cap, 1),
                          "sobre_umbral": 100 * t / cap > p["umbral_ocupacion_pct"]})
        filas.append({"fecha": d.date(), "camara": EXTERNO,
                      "toneladas": round(float(por_cam.get(EXTERNO, 0.0)), 2),
                      "capacidad_t": np.nan, "ocupacion_pct": np.nan, "sobre_umbral": False})
    return pd.DataFrame(filas)


def snapshot_maestra(df, ev, t, p, rng):
    """Estado de la tabla maestra N1 tal como se ve en el instante t."""
    vis = ev[ev["fecha_visible_n1"] <= t]
    hechos = vis.groupby("embarque_id")["tipo_evento"].agg(set)
    filas = []
    for _, r in df.iterrows():
        h = hechos.get(r["embarque_id"], set())
        if "plan_creado" not in h:
            continue
        omite = lambda: rng.random() < p["n1_prob_omision_campo"]
        conf = "reserva_confirmada" in h
        afect = bool(h & {"zarpe_retrasado", "reserva_no_confirmada"})
        filas.append({
            "embarque_id": r["embarque_id"], "cliente": r["cliente"], "destino": r["destino"],
            "toneladas": r["toneladas"], "camara": r["camara"],
            "reserva": r["booking"] if conf and not omite() else None,
            "naviera": r["naviera"] if not omite() else None,
            "etd": (r["etd_final"] if afect else r["etd_original"]) if conf and not omite() else None,
            "contenedor": r["contenedor_ids"] if "contenedor_asignado" in h and not omite() else None,
            "estado_dae": ("transmitida" if "dae_transmitida" in h else "pendiente") if not omite() else None,
            "estado_certificado": ("emitido" if "certificado_emitido" in h else "pendiente") if not omite() else None,
            "alerta_naviera": "sí" if afect else "no",
            "etd_referencia": r["etd_original"],
        })
    return pd.DataFrame(filas)


# --------------------------------------------------------------------------
# 5. Indicadores
# --------------------------------------------------------------------------
def reglas_paso_n1(df, ev, p, rng):
    """Tabla 9 calculada en una instantánea semanal (lunes 08:00)."""
    inicio = pd.Timestamp(p["fecha_inicio"])
    filas = []
    for s in range(3, p["semanas"] - 2):
        t = inicio + pd.Timedelta(weeks=s) + horas(8)
        snap = snapshot_maestra(df, ev, t, p, rng)
        en_2sem = df[(df["etd_original"] > t) & (df["etd_original"] <= t + pd.Timedelta(days=14))]
        cobertura = en_2sem["embarque_id"].isin(snap["embarque_id"]).mean() if len(en_2sem) else np.nan
        a7 = snap[(snap["etd_referencia"] > t) & (snap["etd_referencia"] <= t + pd.Timedelta(days=7))]
        completitud = a7[CAMPOS_CRITICOS].notna().to_numpy().mean() if len(a7) else np.nan
        sem_ev = ev[(ev["fecha_evento"] >= t - pd.Timedelta(days=7)) & (ev["fecha_evento"] < t)]
        oportunidad = sem_ev["registro_n1_24h"].mean() if len(sem_ev) else np.nan
        filas.append({"semana": s + 1, "fecha_corte": t,
                      "cobertura_pct": round(100 * cobertura, 1),
                      "completitud_pct": round(100 * completitud, 1),
                      "oportunidad_pct": round(100 * oportunidad, 1)})
    r = pd.DataFrame(filas)
    r["cumple_cobertura"] = r["cobertura_pct"] >= 95
    r["cumple_completitud"] = r["completitud_pct"] >= 90
    r["cumple_oportunidad"] = r["oportunidad_pct"] >= 90
    r["cumple_datos"] = r[["cumple_cobertura", "cumple_completitud", "cumple_oportunidad"]].all(axis=1)
    return r


def resultados(df, ev, p):
    afect = df[df["afectado"]].set_index("embarque_id")
    evd = ev[ev["disrupcion"]].set_index("embarque_id")
    det = afect[["naviera", "destino", "tipo_afectacion", "cutoff_carga", "limite_accion"]].copy()
    for s in ("lb", "n1"):
        det[f"visible_{s}"] = evd[f"fecha_visible_{s}"]
        det[f"a_tiempo_{s}"] = det[f"visible_{s}"] <= det["limite_accion"]
        det[f"margen_{s}_h"] = (det["limite_accion"] - det[f"visible_{s}"]).dt.total_seconds() / 3600

    def fila(nombre, lb, n1, fmt=1):
        return {"indicador": nombre, "linea_base": round(lb, fmt), "con_N1": round(n1, fmt),
                "diferencia": round(n1 - lb, fmt)}

    esf = pd.DataFrame([{"pregunta": q, "lb_fuentes": v["lb_fuentes"], "lb_pasos": v["lb_pasos"],
                         "n1_fuentes": 1, "n1_pasos": 1} for q, v in p["esfuerzo"].items()])
    t17 = pd.DataFrame([
        fila("Latencia mediana, todos los eventos (h)", ev["latencia_lb_h"].median(), ev["latencia_n1_h"].median()),
        fila("Latencia P90, todos los eventos (h)", ev["latencia_lb_h"].quantile(.9), ev["latencia_n1_h"].quantile(.9)),
        fila("Latencia mediana, eventos de la disrupción (h)",
             ev.loc[ev["disrupcion"], "latencia_lb_h"].median(), ev.loc[ev["disrupcion"], "latencia_n1_h"].median()),
        fila("Detección a tiempo (%)", 100 * det["a_tiempo_lb"].mean(), 100 * det["a_tiempo_n1"].mean()),
        # Negativo = el embarque se conoce después de su límite de acción
        fila("Margen de reacción mediano (h), todos los afectados",
             det["margen_lb_h"].median(), det["margen_n1_h"].median()),
        fila("Esfuerzo de respuesta: fuentes (suma 5 preguntas)", esf["lb_fuentes"].sum(), esf["n1_fuentes"].sum(), 0),
        fila("Esfuerzo de respuesta: pasos manuales (suma 5 preguntas)", esf["lb_pasos"].sum(), esf["n1_pasos"].sum(), 0),
    ])
    return t17, det.reset_index(), esf


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def cargar_duckdb(tablas, ruta):
    """Carga las tablas en una base DuckDB (opción A de la arquitectura, Tabla 15)."""
    try:
        import duckdb
    except ImportError:
        print("DuckDB no está instalado: pip install duckdb. Se omite la carga.")
        return
    ruta.unlink(missing_ok=True)
    con = duckdb.connect(str(ruta))
    for nombre, t in tablas.items():
        con.register("tmp_df", t)
        con.execute(f'CREATE TABLE "{nombre}" AS SELECT * FROM tmp_df')
        con.unregister("tmp_df")
    con.close()
    print(f"Base DuckDB: {ruta}")


def simular(p, semilla):
    rng = np.random.default_rng(semilla)
    df = generar_embarques(p, rng)
    df = generar_hitos(df, p, rng)
    df, t_d = aplicar_disrupcion(df, p, rng)
    df = asignar_camaras(df, p)
    ev = generar_eventos(df, t_d, p, rng)
    return df, ev, t_d, rng


def replicas(p, n, out):
    """Repite la simulación con n semillas para dar intervalos a la Tabla 17."""
    filas = []
    for i in range(n):
        df, ev, _, _ = simular(p, p["semilla"] + i)
        t17, _, _ = resultados(df, ev, p)
        t17["replica"] = i + 1
        t17["afectados"] = int(df["afectado"].sum())
        filas.append(t17)
    r = pd.concat(filas)
    res = (r.groupby("indicador", sort=False)[["linea_base", "con_N1"]]
             .agg(["mean", lambda x: x.quantile(.025), lambda x: x.quantile(.975)]))
    res.columns = [f"{a}_{b}" for a, b in
                   [(c, {"mean": "media", "<lambda_0>": "p2.5", "<lambda_1>": "p97.5"}[d]) for c, d in res.columns]]
    res = res.round(1).reset_index()
    r.to_csv(out / "replicas_detalle.csv", index=False, encoding="utf-8-sig")
    res.to_csv(out / "replicas_resumen.csv", index=False, encoding="utf-8-sig")
    cumple = r.pivot_table(index="replica", columns="indicador", values="con_N1")
    lb = r.pivot_table(index="replica", columns="indicador", values="linea_base")
    k_lat = "Latencia mediana, todos los eventos (h)"
    k_det = "Detección a tiempo (%)"
    exito = ((cumple[k_lat] <= lb[k_lat] / 2) & (cumple[k_det] >= 90)).mean()
    print(f"\nRéplicas: {n}  |  afectados por réplica: media {r.groupby('replica')['afectados'].first().mean():.1f}")
    print(res.to_string(index=False))
    print(f"\nRéplicas en que se cumple el criterio de mejora (latencia <= 1/2 y detección >= 90 %): {100 * exito:.0f} %")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--semilla", type=int, default=PARAMS["semilla"])
    ap.add_argument("--salida", default="salida")
    ap.add_argument("--replicas", type=int, default=0,
                    help="número de réplicas para intervalos de la Tabla 17 (p. ej. 200)")
    ap.add_argument("--duckdb", action="store_true",
                    help="carga además todas las tablas en salida/caso_simulado.duckdb")
    a = ap.parse_args()
    p = dict(PARAMS, semilla=a.semilla)
    out = Path(a.salida)
    out.mkdir(parents=True, exist_ok=True)

    df, ev, t_d, rng = simular(p, p["semilla"])
    plan, reservas, docs = fuentes_linea_base(df)
    inv = inventario_camaras(df, p)
    maestra = snapshot_maestra(df, ev, df["etd_final"].max() + pd.Timedelta(days=1), p, rng)
    t9 = reglas_paso_n1(df, ev, p, rng)
    t17, det, esf = resultados(df, ev, p)

    tablas = {
        "plan_embarques": plan, "reservas_naviera": reservas, "documentos": docs,
        "inventario_camaras": inv, "eventos": ev, "tabla_maestra_n1": maestra,
        "afectados_disrupcion": det, "tabla9_reglas_paso": t9,
        "tabla17_resultados": t17, "esfuerzo_respuesta": esf,
        "verdad_simulador": df,
    }
    for nombre, t in tablas.items():
        t.to_csv(out / f"{nombre}.csv", index=False, encoding="utf-8-sig")
    with pd.ExcelWriter(out / "caso_simulado.xlsx") as xw:
        for nombre, t in tablas.items():
            t.to_excel(xw, sheet_name=nombre[:31], index=False)
    if a.duckdb:
        cargar_duckdb(tablas, out / "caso_simulado.duckdb")
    (out / "parametros.json").write_text(
        json.dumps(p, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    propias = inv[inv["camara"] != EXTERNO]
    pico = propias.groupby("fecha")["toneladas"].sum().max()
    cap = sum(p["camaras"].values())
    ext = df[df["camara"] == EXTERNO]
    print(f"Embarques: {len(df)}  |  contenedores: {df['contenedores'].sum()}  |  "
          f"toneladas: {df['toneladas'].sum():,.0f}")
    print(f"Disrupción: {t_d}  |  afectados: {df['afectado'].sum()} "
          f"({(df['tipo_afectacion'] == 'reserva_no_confirmada').sum()} sin confirmar)")
    print(f"Ocupación máxima de cámaras: {pico:,.0f} t de {cap} t ({100 * pico / cap:.0f} %)  |  "
          f"máximo por cámara: {propias['ocupacion_pct'].max():.0f} %")
    print(f"Lotes enviados a frío externo: {len(ext)} ({ext['toneladas'].sum():,.0f} t)  |  "
          f"días-cámara sobre {p['umbral_ocupacion_pct']} %: {int(propias['sobre_umbral'].sum())}")
    print("\nTabla 17\n", t17.to_string(index=False))
    print("\nTabla 9 (semanas que cumplen los criterios de datos):",
          int(t9["cumple_datos"].sum()), "de", len(t9))
    if a.replicas:
        replicas(p, a.replicas, out)
    print(f"\nArchivos en: {out.resolve()}")


if __name__ == "__main__":
    main()
