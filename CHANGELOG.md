# Cambios

## 1.0.0 (2026-12-08)

Primera versión publicada. Respecto del borrador usado en la memoria:

- Las cámaras ya no superan su capacidad: cada lote entra en la cámara con más espacio libre
  durante toda su estancia y, si no cabe, se envía a frío externo. Se añade la marca de
  ocupación por encima del 85 %.
- El certificado sanitario tiene su propio límite (24 h antes del zarpe, parámetro
  `limite_certificado_h`), separado del cut-off documental de la DAE. La tabla `documentos`
  indica si cada documento llegó a tiempo.
- Se garantiza el orden reserva confirmada → contenedor asignado → llenado.
- La tabla de eventos incluye el área responsable de cada dato.
- La tabla de resultados pasa a llamarse `tabla17_resultados`, como en la memoria.
- Nueva opción `--duckdb` para cargar las tablas en una base DuckDB.
