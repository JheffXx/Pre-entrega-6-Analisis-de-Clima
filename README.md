# Análisis de Series Temporales Climáticas con DuckDB

Proyecto analítico ligero desarrollado en Python y SQL que utiliza **DuckDB** en modo embebido (`:memory:`) para consultar directamente archivos CSV de series temporales climáticas sin necesidad de levantar un motor de base de datos tradicional (como MySQL o PostgreSQL) ni almacenar archivos binarios de base de datos.

## Estructura del Repositorio
- `analisis_clima.py`: Script principal que genera el dataset climático (100,000 registros estilo NOAA si no existe), registra el archivo CSV como tabla virtual (`VIEW`), limpia valores nulos y ejecuta 4 consultas analíticas midiendo tiempos de respuesta.
- `requirements.txt`: Dependencias necesarias (`duckdb`, `pandas`, `numpy`).
- `.gitignore`: Bloquea archivos binarios de bases de datos (`*.duckdb`, `*.db`) y datasets pesados.

## Consultas Analíticas Implementadas
1. **Auditoría de calidad y conteos:** Identifica el volumen total de mediciones y el porcentaje de temperaturas nulas por estación meteorológica.
2. **Promedios mensuales:** Calcula promedios de temperatura y precipitación agrupados por año y mes sobre los datos limpios.
3. **Extremos históricos por estación:** Obtiene mínimos, promedios, máximos históricos y desviación estándar de temperatura y lluvia.
4. **Filtrado complejo (Eventos extremos):** Detecta ocurrencias de calor extremo (`>= 35°C`) y tormentas intensas (`precipitación >= 15mm` y `humedad >= 80%`) aplicando `FILTER` y `HAVING`.

## Instalación y Ejecución
1. Clonar el repositorio:
   ```bash
   git clone <URL_DE_TU_REPOSITORIO>
   cd <NOMBRE_DEL_REPOSITORIO>