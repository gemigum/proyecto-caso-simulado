# Diccionario de datos

Todas las fechas están en hora local (sin zona horaria) con formato `AAAA-MM-DD HH:MM:SS`.
`lb` = línea base (consolidación manual semanal); `n1` = nivel N1 (tabla maestra diaria).
ETD = fecha estimada de zarpe.

## Fuentes de la línea base

### `plan_embarques`
Plan de embarques que mantiene Comercial. Una fila por embarque.

| Campo | Tipo | Descripción |
| --- | --- | --- |
| embarque_id | texto | Identificador del embarque (`EMB-0001`) |
| cliente | texto | Código del cliente ficticio (`CLI-001` a `CLI-040`) |
| destino | texto | China, Europa, EE. UU. u Otros |
| contenedores | entero | Contenedores reefer de 40' del embarque (1 a 3) |
| toneladas | decimal | Toneladas netas del embarque |
| semana_embarque | entero | Semana ISO de la ETD original |
| fecha_plan_creado | fecha | Momento en que el embarque entra en el plan |

### `reservas_naviera`
Registro de reservas que mantiene Logística. Una fila por embarque.

| Campo | Tipo | Descripción |
| --- | --- | --- |
| embarque_id | texto | Identificador del embarque |
| booking | texto | Número de reserva ficticio (`BKG-nnnnnn`) |
| naviera | texto | Naviera ficticia (A a E) |
| etd_original | fecha | Zarpe previsto al hacer la reserva |
| etd_final | fecha | Zarpe real después de la disrupción (igual a la original si no hubo cambio) |
| cutoff_carga | fecha | Último momento para entregar el contenedor en el terminal (48 h antes del zarpe) |
| cutoff_documental | fecha | Último momento para la DAE y las instrucciones de embarque (72 h antes) |
| fecha_reserva_solicitada | fecha | Solicitud del espacio a la naviera |
| fecha_reserva_confirmada | fecha | Confirmación de la naviera |
| contenedor_ids | texto | Números de contenedor ficticios separados por `;` |
| fecha_contenedor_asignado | fecha | Asignación del contenedor físico |
| estado_reserva | texto | `confirmada` o `no confirmada / reprogramada` |

### `documentos`
Control documental que mantiene Documentación. Una fila por embarque.

| Campo | Tipo | Descripción |
| --- | --- | --- |
| embarque_id | texto | Identificador del embarque |
| fecha_dae | fecha | Transmisión de la DAE |
| cutoff_documental | fecha | Límite de la DAE |
| fecha_certificado | fecha | Emisión del certificado sanitario |
| limite_certificado | fecha | Límite del certificado (24 h antes del zarpe, configurable) |
| dae_a_tiempo | booleano | La DAE se transmitió antes de su límite |
| certificado_a_tiempo | booleano | El certificado se emitió antes de su límite |

### `inventario_camaras`
Instantánea diaria de ocupación, a las 23:00. Una fila por día y cámara, más una fila diaria
de frío externo.

| Campo | Tipo | Descripción |
| --- | --- | --- |
| fecha | fecha | Día de la instantánea |
| camara | texto | Cámara 1, 2, 3 o `Frío externo` |
| toneladas | decimal | Producto almacenado |
| capacidad_t | decimal | Capacidad de la cámara (vacía para frío externo) |
| ocupacion_pct | decimal | Toneladas / capacidad × 100 |
| sobre_umbral | booleano | Ocupación por encima del 85 % |

## Registro de eventos

### `eventos`
Tabla transaccional: una fila por cambio de estado de un embarque. Guarda por separado cuándo
ocurre el hecho, cuándo se registra y cuándo lo ve quien decide.

| Campo | Tipo | Descripción |
| --- | --- | --- |
| embarque_id | texto | Identificador del embarque |
| tipo_evento | texto | `plan_creado`, `reserva_confirmada`, `contenedor_asignado`, `ingreso_camara`, `dae_transmitida`, `certificado_emitido`, `zarpe_retrasado` o `reserva_no_confirmada` |
| fuente | texto | Fuente donde se anota el evento |
| responsable | texto | Área dueña del dato |
| fecha_evento | fecha | Momento en que ocurre el hecho |
| disrupcion | booleano | El evento pertenece al escenario de disrupción |
| fecha_registro_lb | fecha | Anotación en la fuente, línea base |
| fecha_visible_lb | fecha | Aparición en el reporte semanal |
| fecha_registro_n1 | fecha | Anotación en la tabla maestra |
| fecha_visible_n1 | fecha | Aparición en el panel tras el refresco diario |
| latencia_lb_h | decimal | Horas entre el hecho y su visibilidad, línea base |
| latencia_n1_h | decimal | Horas entre el hecho y su visibilidad, N1 |
| registro_n1_24h | booleano | Registrado en N1 en 24 h o menos (criterio de oportunidad, Tabla 9) |

## Nivel N1

### `tabla_maestra_n1`
Estado de la tabla maestra al final del periodo. Una fila por embarque. Un campo vacío
representa un dato aún no visible o no anotado (el 3 % de los campos se omite a propósito).

| Campo | Tipo | Descripción |
| --- | --- | --- |
| embarque_id, cliente, destino, toneladas | | Como en el plan de embarques |
| camara | texto | Cámara asignada al lote |
| reserva | texto | Booking, si la confirmación ya es visible |
| naviera | texto | Naviera |
| etd | fecha | Zarpe vigente (el final si hubo aviso de la naviera) |
| contenedor | texto | Números de contenedor, si ya se asignaron |
| estado_dae | texto | `transmitida` o `pendiente` |
| estado_certificado | texto | `emitido` o `pendiente` |
| alerta_naviera | texto | `sí` si el embarque está afectado por la disrupción |
| etd_referencia | fecha | Zarpe original, usado para los filtros por horizonte |

Los seis campos críticos del criterio de completitud son reserva, naviera, etd, contenedor,
estado_dae y estado_certificado.

## Indicadores

### `tabla9_reglas_paso`
Reglas de datos del paso N1 → N2 (Tabla 9), evaluadas cada lunes a las 08:00.

| Campo | Descripción |
| --- | --- |
| semana, fecha_corte | Semana del caso y momento de la evaluación |
| cobertura_pct | Embarques de las próximas dos semanas presentes en la tabla maestra (umbral ≥ 95 %) |
| completitud_pct | Campos críticos llenos en embarques a 7 días o menos (umbral ≥ 90 %) |
| oportunidad_pct | Eventos de la semana anterior registrados en 24 h o menos (umbral ≥ 90 %) |
| cumple_* | Cumplimiento de cada criterio y de los tres a la vez (`cumple_datos`) |

### `afectados_disrupcion`
Una fila por embarque afectado por la disrupción.

| Campo | Descripción |
| --- | --- |
| tipo_afectacion | `zarpe_retrasado` (5 días) o `reserva_no_confirmada` (reprogramado 7 días) |
| limite_accion | Último momento para actuar: cut-off de carga original |
| visible_lb / visible_n1 | Momento en que la afectación se conoce en cada situación |
| a_tiempo_lb / a_tiempo_n1 | Se conoce antes del límite de acción |
| margen_lb_h / margen_n1_h | Horas entre que se conoce y el límite (negativo = tarde) |

### `tabla17_resultados`
Indicadores de la Tabla 17 con la semilla 42: valor en línea base, con N1 y diferencia.

### `esfuerzo_respuesta`
Fuentes y pasos manuales necesarios para responder cada una de las cinco preguntas de
decisión en cada situación.

### `replicas_resumen` y `replicas_detalle`
Resultados de 200 réplicas (semillas 42 a 241): media y percentiles 2,5 y 97,5 por
indicador, y el valor de cada réplica.

## Referencia

### `verdad_simulador`
Fechas reales de todos los hitos de cada embarque, tal como las genera el simulador. Sirve
para comprobar los indicadores; en una empresa real esta tabla no existiría.

### `parametros.json`
Parámetros con los que se generó la salida.
