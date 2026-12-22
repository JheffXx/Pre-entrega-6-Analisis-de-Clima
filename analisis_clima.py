import time
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd

DATA_PATH = Path("data/clima_estaciones.csv")


def generar_dataset_clima(ruta: Path, n_filas: int = 100_000) -> None:
    """Genera un dataset CSV realista de serie temporal climática (estilo NOAA) si no existe."""
    if ruta.exists():
        return

    ruta.parent.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(42)

    estaciones = ["EST_NORTE", "EST_SUR", "EST_COSTA", "EST_SIERRA", "EST_SELVA"]
    fechas = pd.date_range("2020-01-01", "2025-12-31", freq="h")

    estacion_col = rng.choice(estaciones, size=n_filas)
    fecha_col = rng.choice(fechas, size=n_filas)

    # Temperaturas base por estación (°C)
    base_temp = {
        "EST_NORTE": 22.0,
        "EST_SUR": 14.0,
        "EST_COSTA": 20.5,
        "EST_SIERRA": 11.5,
        "EST_SELVA": 28.0,
    }
    temps = np.array([base_temp[e] for e in estacion_col]) + rng.normal(0, 4.5, size=n_filas)
    precipitacion = np.maximum(0, rng.exponential(scale=3.0, size=n_filas) - 1.5).round(2)
    humedad = np.clip(rng.normal(68, 15, size=n_filas), 15, 100).round(1)

    # Inyectamos ~3% de valores nulos en temperatura para demostrar limpieza en SQL
    mask_nulos = rng.random(n_filas) < 0.03
    temps = np.where(mask_nulos, np.nan, np.round(temps, 2))

    df = pd.DataFrame({
        "estacion": estacion_col,
        "fecha": pd.to_datetime(fecha_col).strftime("%Y-%m-%d %H:%M:%S"),
        "temperatura_c": temps,
        "precipitacion_mm": precipitacion,
        "humedad_pct": humedad,
    })
    df.to_csv(ruta, index=False)
    print(f"[SETUP] Dataset generado en '{ruta}' con {n_filas:,} registros.\n")


def ejecutar_analisis_duckdb(ruta_csv: Path) -> None:
    """Ejecuta limpieza y 4 consultas analíticas con DuckDB directamente sobre el CSV."""
    # Conexión embebida en memoria (no genera archivos binarios .duckdb en disco)
    con = duckdb.connect(database=":memory:")

    # 1. Registro del archivo CSV como tabla virtual (VIEW) + limpieza de nulos
    t0 = time.perf_counter()
    con.execute(f"""
        CREATE OR REPLACE VIEW clima_crudo AS
        SELECT
            estacion,
            CAST(fecha AS TIMESTAMP) AS fecha,
            temperatura_c,
            precipitacion_mm,
            humedad_pct
        FROM read_csv_auto('{ruta_csv.as_posix()}');
    """)

    # Vista limpia: excluye nulos en temperatura (o imputa si se requiriera)
    con.execute("""
        CREATE OR REPLACE VIEW clima_limpio AS
        SELECT *
        FROM clima_crudo
        WHERE temperatura_c IS NOT NULL;
    """)
    t_carga = (time.perf_counter() - t0) * 1000
    print(f"[VIEW] Tabla virtual registrada y limpia en {t_carga:.2f} ms\n")

    # ---------------------------------------------------------
    # CONSULTA 1: Auditoría de calidad y conteos (Nulos vs Válidos)
    # ---------------------------------------------------------
    t0 = time.perf_counter()
    q1 = con.execute("""
        SELECT
            estacion,
            COUNT(*) AS total_registros,
            COUNT(*) FILTER (WHERE temperatura_c IS NULL) AS temp_nulos,
            ROUND(100.0 * COUNT(*) FILTER (WHERE temperatura_c IS NULL) / COUNT(*), 2) AS pct_nulos
        FROM clima_crudo
        GROUP BY estacion
        ORDER BY pct_nulos DESC;
    """).df()
    print(f"--- Consulta 1: Auditoría de Nulos por Estación ({(time.perf_counter() - t0)*1000:.2f} ms) ---")
    print(q1.to_string(index=False), "\n")

    # ---------------------------------------------------------
    # CONSULTA 2: Promedios mensuales de temperatura y precipitación
    # ---------------------------------------------------------
    t0 = time.perf_counter()
    q2 = con.execute("""
        SELECT
            EXTRACT(YEAR FROM fecha) AS anio,
            EXTRACT(MONTH FROM fecha) AS mes,
            ROUND(AVG(temperatura_c), 2) AS temp_promedio_c,
            ROUND(AVG(precipitacion_mm), 2) AS precip_promedio_mm,
            COUNT(*) AS mediciones
        FROM clima_limpio
        GROUP BY anio, mes
        ORDER BY anio DESC, mes DESC
        LIMIT 12;
    """).df()
    print(f"--- Consulta 2: Promedios Mensuales - Últimos 12 meses ({(time.perf_counter() - t0)*1000:.2f} ms) ---")
    print(q2.to_string(index=False), "\n")

    # ---------------------------------------------------------
    # CONSULTA 3: Máximos, mínimos históricos y desviación por estación
    # ---------------------------------------------------------
    t0 = time.perf_counter()
    q3 = con.execute("""
        SELECT
            estacion,
            ROUND(MIN(temperatura_c), 2) AS temp_min_hist,
            ROUND(AVG(temperatura_c), 2) AS temp_media_hist,
            ROUND(MAX(temperatura_c), 2) AS temp_max_hist,
            ROUND(STDDEV(temperatura_c), 2) AS desv_estandar,
            ROUND(MAX(precipitacion_mm), 2) AS lluvia_max_mm
        FROM clima_limpio
        GROUP BY estacion
        ORDER BY temp_max_hist DESC;
    """).df()
    print(f"--- Consulta 3: Extremos Históricos por Estación ({(time.perf_counter() - t0)*1000:.2f} ms) ---")
    print(q3.to_string(index=False), "\n")

    # ---------------------------------------------------------
    # CONSULTA 4: Filtrado complejo (Eventos climáticos extremos)
    # Días con olas de calor (>35°C) o lluvias intensas (>15mm) con alta humedad (>80%)
    # ---------------------------------------------------------
    t0 = time.perf_counter()
    q4 = con.execute("""
        SELECT
            estacion,
            EXTRACT(YEAR FROM fecha) AS anio,
            COUNT(*) FILTER (WHERE temperatura_c >= 35.0) AS eventos_calor_extremo,
            COUNT(*) FILTER (WHERE precipitacion_mm >= 15.0 AND humedad_pct >= 80.0) AS tormentas_intensas
        FROM clima_limpio
        WHERE temperatura_c >= 35.0
           OR (precipitacion_mm >= 15.0 AND humedad_pct >= 80.0)
        GROUP BY estacion, anio
        HAVING COUNT(*) > 5
        ORDER BY eventos_calor_extremo DESC, tormentas_intensas DESC
        LIMIT 10;
    """).df()
    print(f"--- Consulta 4: Eventos Climáticos Extremos - Filtrado Complejo ({(time.perf_counter() - t0)*1000:.2f} ms) ---")
    print(q4.to_string(index=False), "\n")

    con.close()


if __name__ == "__main__":
    generar_dataset_clima(DATA_PATH)
    ejecutar_analisis_duckdb(DATA_PATH)