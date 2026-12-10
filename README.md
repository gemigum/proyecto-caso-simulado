# Caso simulado: oportunidad de la información logística en una empacadora de camarón

Generador de datos sintéticos y resultados del caso simulado del Trabajo Fin de Máster
*Metodología para la adopción progresiva de capacidades analíticas para mejorar la gestión
logística de exportación en empacadoras de camarón del Ecuador mediante una arquitectura de
datos de bajo costo* (Máster Universitario en Análisis y Visualización de Datos Masivos, UNIR).

El caso representa una empacadora mediana ficticia durante 26 semanas y compara dos
situaciones sobre los mismos datos:

- **Línea base:** la información está repartida en varias fuentes (plan de embarques,
  reservas con navieras, documentos e inventario de cámaras) y se consolida a mano en un
  reporte semanal.
- **Nivel N1 de la metodología:** las mismas fuentes alimentan una tabla maestra que se
  actualiza a diario.

En la semana 18 se introduce una disrupción: una naviera retrasa el zarpe cinco días y deja
sin confirmar el 30 % de sus reservas. Como los datos son sintéticos, se sabe qué embarques
quedan afectados y cuál es su límite de acción, de modo que puede medirse cuándo se entera
la empresa en cada situación.

> **Todos los datos son ficticios.** La empresa, los clientes (`CLI-xxx`), las navieras
> (`Naviera A` a `Naviera E`), los bookings y los números de contenedor se generan al azar y
> no corresponden a ninguna empresa real. Los parámetros de volumen y destinos se calibran
> con estadísticas públicas del sector; los tiempos del proceso, con el criterio de expertos.

## Contenido

```
├── src/
│   └── generar_caso_simulado.py   Generador (todos los parámetros en PARAMS)
├── data/                          Salida con la semilla 42 y 200 réplicas
│   ├── caso_simulado.xlsx         Todas las tablas en un libro (una hoja por tabla)
│   ├── *.csv                      Las mismas tablas en CSV (UTF-8 con BOM)
│   └── parametros.json            Parámetros usados en esta ejecución
├── docs/
│   └── diccionario_datos.md       Tablas, campos y significado
├── CHANGELOG.md
├── CITATION.cff
├── LICENSE                        MIT (código)
├── LICENSE-DATA.md                CC BY 4.0 (datos)
└── requirements.txt
```

## Cómo reproducir los resultados

Requiere Python 3.10 o superior.

```bash
pip install -r requirements.txt
python src/generar_caso_simulado.py --salida data --replicas 200
```

Otras opciones:

```bash
python src/generar_caso_simulado.py --semilla 7 --salida otra_carpeta   # otra semilla
python src/generar_caso_simulado.py --duckdb                            # carga las tablas en DuckDB
```

Con la misma semilla se obtienen exactamente los mismos datos. La ejecución simple tarda unos
segundos; con 200 réplicas, cerca de un minuto.

## Resultados (Tabla 17 de la memoria)

Media de 200 réplicas e intervalo entre los percentiles 2,5 y 97,5:

| Indicador | Línea base | Con N1 |
| --- | --- | --- |
| Latencia mediana, todos los eventos (h) | 110,1 [106,3 – 114,5] | 17,2 [16,8 – 17,7] |
| Latencia P90, todos los eventos (h) | 184,8 [181,0 – 188,0] | 31,1 [29,4 – 33,2] |
| Detección a tiempo de los embarques afectados (%) | 64,7 [40,8 – 90,0] | 100 [100 – 100] |
| Margen de reacción mediano (h) | 153,8 [−15,0 – 321,0] | 252,4 [83,0 – 419,0] |
| Esfuerzo de respuesta: fuentes / pasos (5 preguntas) | 12 / 22 | 5 / 5 |

El criterio de mejora (latencia mediana reducida al menos a la mitad y detección a tiempo de
al menos el 90 %) se cumple en el 100 % de las réplicas.

La latencia de los eventos de la disrupción es la misma en todas las réplicas (119 h en la
línea base y 21 h con N1) porque todos ocurren en el mismo instante: la línea base los
muestra en el reporte del lunes siguiente y el N1, en el refresco de la mañana siguiente.

## Supuestos principales

- Volumen de 100 contenedores al mes, de 22 a 26 t cada uno, con reparto por destino según la
  CNA (China 49,5 %, Europa 21,7 %, EE. UU. 19,4 %, otros 9,4 %).
- Línea base: retraso mediano de 20 h entre el hecho y su anotación, y reporte consolidado
  cada lunes a las 09:00.
- N1: retraso mediano de 3 h; el 8 % de los cambios llega tarde (de 24 a 60 h), por ejemplo
  cuando se avisa por WhatsApp.
- El límite de acción de un embarque afectado es el cut-off de carga original.
- El certificado sanitario debe emitirse al menos 24 h antes del zarpe (parámetro
  `limite_certificado_h`).
- Cada lote entra en la cámara con más espacio libre; si no cabe en ninguna, se envía a frío
  externo. Se marca la ocupación por encima del 85 %.
- Con N1, cada pregunta de decisión se responde con una fuente y un paso. Es un supuesto, no
  una medición.

Los parámetros marcados `[EXPERTOS]` y `[PÚBLICO]` en el script indican de dónde sale cada
valor y pueden ajustarse sin tocar el resto del código.

## Limitaciones

El caso muestra el mecanismo por el que la metodología mejora la oportunidad de la
información, pero no mide su efecto en una empresa real. Los resultados dependen de los
parámetros de la línea base, que se apoyan en estimaciones de expertos.

## Cómo citar

Si usas este código o estos datos, cita el registro de Zenodo (ver `CITATION.cff`).

## Licencia

Código bajo licencia MIT. Datos bajo licencia Creative Commons Atribución 4.0 Internacional
(CC BY 4.0).
