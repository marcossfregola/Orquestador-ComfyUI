# Estado del proyecto

## Continuidad y reversión — punto de recuperación 26/12/2026

La rama de continuidad de Productiva es `review/productiva-mantenimiento-20261225`. El [procedimiento de continuidad y respaldo verificado](https://github.com/marcossfregola/Orquestador-ComfyUI/blob/ad967702caa2ab00acb292806bc804a2cab8a638/PRODUCTIVA_CONTINUIDAD.md) fija el punto estable de la instalación actual: copia local del código y motor (84 archivos cotejados), huellas y separación entre código y datos operativos. Los cambios nuevos se trabajan y validan fuera de la instalación de uso diario; mantener esta misma rama para el historial. El repositorio público todavía no es un instalador reproducible completo.

## Punto de retomada — Productiva manual, mantenimiento (2026-12-25)

La instalación de uso diario incorpora limpieza de ambas colas, eliminación confirmada de proyectos con estados residuales y opción de retirar medios, biblioteca de videos organizable, renombrado asociado, recortes y limpieza verificada de fragmentos, primera imagen en el reproductor, velocidades, pantalla completa integrada y columnas de duración, tamaño y resolución.

**Código y evidencia:** [checkpoint del 25/12 y módulos versionados](https://github.com/marcossfregola/Orquestador-ComfyUI/blob/75ba1bbf157f1a34bbe3389241f8a275ff404726/PRODUCTIVA_MANTENIMIENTO_20261225.md). Los dos módulos genéricos coinciden con los locales y pasaron control de sintaxis. Son un candidato de integración, no un release reproducible ni una migración a producción. El lanzador y las dependencias locales v12 aún requieren consolidación según el plan anterior. No se publicó información de usuario ni se modificó la instalación.

## Punto de retomada — Productiva manual en Windows (2026-12-19)

**Separar instalación de repositorio.** La versión de uso diario de este corte es **Orquestador - Productiva manual**, iniciada desde su acceso directo de Windows y conectada a la base local original. No confundirla con el acceso clásico, las copias de prueba ni la vista de distribución de sólo lectura. Este checkpoint documenta el comportamiento instalado; no afirmar que `main` reproduce ese binario hasta cotejar su código y el punto de entrada. La fotografía F15/F16 de abajo queda como antecedente del repositorio, no como descripción de esta instalación.

**Código en revisión:** [rama candidata y plan de integración](https://github.com/marcossfregola/Orquestador-ComfyUI/blob/b5d1a6e69b5d8a994060c1b4f0331bfa8e867751/PRODUCTIVA_PORT.md). Se publicaron tres módulos genéricos (cola viva, validación y recuperación) y sus pruebas, no el lanzador de escritorio. El repo base usa SQLite v10; Productiva usa v12 y biblioteca gestionada v4. El enlace conserva las dependencias y los pasos para portar el resto sin mezclarlo con la instalación ni con datos reales.

### Uso diario

1. En **Proyectos**, seleccionar y abrir para consultar o continuar un borrador virgen y no reservado por la cola. Para una ejecución nueva a partir de una anterior, elegir **Usar como base**. **Conservar imagen inicial** viene marcada si existe la copia interna; se puede desmarcar o reemplazar después. El borrador copia referencias, prompts y configuración, pero no incorpora estados, intentos ni outputs del proyecto anterior. Si falta la copia interna, se avisa. No se debe buscar el archivo de origen si la copia interna está presente.
2. Preparar los cuatro insumos: imagen inicial, referencias, configuración técnica y prompts. La selección desde las bibliotecas o la carga manual son alternativas. **Guardar borrador** persiste nombre y configuración juntos; cambiar el nombre en el editor renombra el mismo borrador, no lo duplica. Los nombres duplicados se rechazan.
3. **Agregar a la cola** registra el borrador guardado como pendiente, sin iniciar nada. Para lanzar un lote, abrir **Cola**, revisar el orden y pulsar **Iniciar cola**. También se pueden agregar borradores durante una generación; entran al final. **Subir/Bajar** reordena pendientes sin afectar el activo. **Quitar pendiente** lo retira de la cola sin borrar el proyecto. Para cambiar un pendiente reservado, quitarlo, editar, guardar y agregar de nuevo. No agregar dos veces.
4. **Cola** reúne activo, pendientes y completados, con avance por fragmentos confirmados (por ejemplo, 1/2). **Detener tras el actual** deja terminar el proyecto activo, incluido su ensamblado, y conserva los demás pendientes. **Generar ahora** es la vía directa para un borrador: no lo convierte en una entrada del lote ni debe correr en paralelo con otra generación. La histórica es de consulta y no se adopta automáticamente.

### Interfaz y bibliotecas

- La vista de proyectos da prioridad a las imágenes: tira inferior de ancho completo con desplazamiento horizontal por rueda, selector de fotogramas o de inicial y referencias, datos del video final cuando existe y botones separados para abrir el video o la imagen elegida. Seleccionar un proyecto permite previsualizar; abrirlo carga sus insumos en el editor, con protección de sólo lectura donde corresponda.
- En **Referencias** se puede agregar, reemplazar, quitar o recortar una imagen individual sin afectar sus vecinas ni el archivo original; el recorte genera una copia. Retirar un conjunto de la biblioteca no elimina los archivos ni cambia las referencias ya aplicadas.
- Las bibliotecas de prompts y presets técnicos permiten guardar desde un proyecto abierto sin modificarlo y eliminar entradas con confirmación, sin alterar proyectos existentes. La biblioteca de prompts guarda plantillas completas con todos sus bloques; no hay una biblioteca operativa de chunks sueltos para combinarlos en esta interfaz. No se priorizó el editor avanzado de chunks, los fragmentos intermedios ni la reactivación de la cola histórica.
- La aplicación distingue cambios sin guardar, estados de cola y generación. Si está generando, el cierre lo informa en lugar de ignorarlo en silencio; si hay cambios, ofrece guardar, descartar o cancelar. Para cargar una versión nueva, esperar a que termine el activo y cerrar normalmente.

### Recuperación del MP4 sin repetir generación

- Caso reproducido en uso real: los chunks y el MP4 final existían, pero `ffprobe` se interrumpió al validar el archivo publicado con Windows `0xC000013A`. No se determinó qué originó la interrupción. La validación posterior y la decodificación completa confirmaron un MP4 íntegro; no había motivo para regenerar.
- Productiva manual hace hasta dos reintentos acotados **sólo de validación del mismo MP4** ante ese código. Si coincide la evidencia de integridad, cierra el trabajo y continúa la cola ya iniciada, salvo parada solicitada. Si persiste el error, la evidencia no coincide o no se puede verificar el archivo, conserva el resultado y deja el trabajo en **Revisar**. No reenvía chunks ni reensambla como parte de este reintento.
- Para un caso compatible que ya quedó en **Revisar**: **Cola → seleccionar el trabajo → Validar MP4 existente**. Verifica el archivo y registra el nuevo intento sin borrar el fallo anterior ni arrancar pendientes. No editar estados a mano ni forzar reintentos sobre un resultado incierto.

### Evidencia y cómo continuar

- El 19/12 el operador confirmó en uso real que **la cola y la recuperación del MP4 funcionaron**. La validación técnica del archivo existente también fue satisfactoria. Separar esta confirmación de las pruebas aisladas de interfaz y receptor simulado usadas para altas durante el activo, reordenamiento, parada, reanudación, persistencia y fallos reproducidos. No se afirma una corrida de toda la suite ni se declara un nuevo release.
- Próximo cambio: confirmar el acceso productivo y el delta contra la rama que se use; probar con proyectos sintéticos fuera de la base de uso y preservar el historial, el MP4 final y los pendientes. No reactivar la cola histórica ni reiniciar ComfyUI con un trabajo activo. No publicar bases, prompts de usuario, imágenes, videos, rutas personales, configuraciones locales ni logs.

## Antecedente del repositorio — corte F15/F16 (2026-10-23)

**Última actualización:** 2026-10-23
**Implementación F14.2:** `8b7258304eca384d20d4721f35639268a6036e01`; diagnóstico documental posterior `5a17e450982a67360bf08f4740528c0f90500eb9`; cierre humano aprobado el 2026-09-29.
**Baseline validado F14.4:** `ea2d50deeb59f185fddeee142e4feb39e6f2b258`.
**Implementación F14.3 publicada:** `4f1bd9320c005ef9dc0ac89855f10abc3f529681`.
**Regresión F15 sobre PR #4:** 858 tests (836 OK, 13 FAIL, 6 ERROR, 3 skips). La suite no está globalmente verde. El diferencial focal de los 19 IDs contra el padre pre-PR #4 da `NEW_REGRESSIONS=0`; la clasificación y las limitaciones están en [TESTING.md](TESTING.md).
**Estado vivo:** F13.0–F13.10, F14.1–F14.4 y F11.6A–C están **CLOSED — APROBADAS**; **F14 — CLOSED — APROBADO**. F11.6A–C quedaron integradas mediante PR #4 en `0c84890c2b2802ce013e486f42ca08db056cd930`; sus cierres son `a69c65cb28a07a15933830763ac40677afa01b5d`, `16c91f653f56438bd563a5fc2e88639865bf3518` y `a6cb9688e93a8d82e6adb522100a3f9cccd0af57`. F15 — consolidación documental y baseline — está **READY_FOR_COMMIT** en `codex/f15-consolidation`, basada en ese merge. F16 — bibliotecas locales de imágenes de referencia y prompts individuales — tiene orden aprobado, pero no está implementada; el diseño preliminar y las decisiones pendientes están en [F16_LIBRARY_DESIGN.md](F16_LIBRARY_DESIGN.md).
**Mejora de Biblioteca cerrada 2026-10-02:** eliminación segura de proyectos **CLOSED — APROBADA**; requiere confirmación humana, elimina sólo estado durable propio del proyecto, preserva archivos físicos y bloquea trabajos vivos/recovery relevante.
**Mejora visual de Biblioteca cerrada 2026-10-02:** orden por nombre A→Z/Z→A, eliminación del prefijo redundante `Proyecto:` y ocultación del rótulo `Ejecución 1` cuando el proyecto sólo tiene una ejecución. Si existen varias ejecuciones, sus números vuelven a mostrarse. **CLOSED — APROBADA** por validación humana Windows.

Este documento es la autoridad única de estado vivo. El detalle histórico de evidencia permanece en [TESTING.md](TESTING.md), [COMFYUI_INTEGRATION.md](COMFYUI_INTEGRATION.md) y Git.

## Fotografía viva verificada contra código

- F0–F10 están cerradas en la historia del proyecto. El núcleo incluye dominio y SQLite versionado, adaptador ComfyUI, perfil MiniMax H3, ejecución por chunks, retry/recovery, chaining por último frame real y ensamblado FFmpeg/FFprobe.
- F11.0–F11.5 y F11.6A–C están cerradas según la evidencia histórica y PR #4. F11.6A agrega acceso directo a resultados; F11.6B corrige el scroll y la navegación de Biblioteca; F11.6C agrega la generación explícita y durable de videos finales históricos sin regenerar chunks ni reabrir el lifecycle. Sus commits y el merge están registrados arriba y la evidencia detallada, incluida la recuperación aprobada de `f241170c`, permanece en [TESTING.md](TESTING.md). El episodio aislado «No responde» no fue reproducido ni tiene causa demostrada.
- La GUI PySide6 permite preparar y reabrir una ejecución pendiente, editar imagen inicial, referencias, prompts, chunks y parámetros, iniciar la cadena y operar recovery/retry/cancelación segura/ensamblado mediante casos de uso.
- `ProjectId` es identidad técnica opaca, global e inmutable, separada del nombre humano durable de `Project`. Biblioteca y Cola muestran, ordenan y permiten seleccionar mediante ese nombre; la GUI conserva IDs técnicos internamente. Renombrar no altera ejecuciones ni evidencia.
- La Biblioteca también permite eliminar un proyecto con confirmación explícita. El borrado es transaccional sobre SQLite: retira proyecto, ejecuciones y estado durable asociado sólo cuando no hay `QueueItem` vivo, ejecución/attempt activo o recovery/assembly relevante. No elimina MP4, chunks, frames ni otros archivos físicos.
- La preparación sin `ExecutionId` crea un UUID cuando no existe candidato y reutiliza una única ejecución H3 pendiente, virgen y editable. Si hay más de una candidata, falla cerradamente y exige selección explícita.
- La reapertura rehidrata imagen inicial y preview, referencias, prompts, cantidad/orden de chunks, parámetros globales y overrides. No crea otra ejecución al volver a preparar la candidata seleccionada.
- El código de F14.3 lleva SQLite a schema 10 mediante migración 9→10, que agrega `execution_assembly_attempts` sin inferir registros para ejecuciones históricas. Mantiene las migraciones previas: F13.0 `queue_items`/`queue_control`; F13.3 `global_defaults`; F13.4 `technical_presets`; F13.5 `chunk_templates`; F14.1 nombre durable de proyecto 7→8; F14.2 `queue_start_policy` 8→9 con `auto` predeterminado.
- F13.3 persiste exactamente los ocho parámetros técnicos públicos de Global Defaults y los materializa sólo al crear un borrador nuevo. F13.4 persiste presets técnicos nombrados y normalizados que contienen esos mismos ocho campos: su `default` es sólo metadata y nunca se aplica automáticamente. Aplicar un preset copia sus valores a un borrador realmente editable, sin guardar referencia al preset; cambios o borrado posteriores no son retroactivos. F13.5 persiste plantillas nombradas y normalizadas con una secuencia ordenada de dos o más prompts no vacíos. Aplicarla explícitamente a un borrador realmente editable reemplaza atómicamente `chunk_count`, `prompts`, cantidad/orden de chunks y sus prompts; conserva inputs, profile, valores técnicos, metadata opaca y overrides de chunks ya existentes por posición. No guarda referencia a la plantilla: actualizarla o borrarla no cambia snapshots ya aplicados. F13.2 clone, creación normal, Prepare, Start y recovery no consultan presets ni plantillas. ComfyUI continúa detrás de adaptadores y Workflow Profile/bindings; su queue interna no es la autoridad durable del producto.
- F13.7 expone sólo casos de uso no-UI para seleccionar/listar, encolar, reordenar todos los items `queued`, quitar, saltar, pausar/reanudar y duplicar un item pendiente mediante el clone F13.2. Enqueue exige una `Execution` virgen/editable y sin item vivo; remove/skip sólo terminalizan `queued` y preservan `Project`, `Execution`, chunks y evidencia. Reordenar, cambio de pausa y clone+enqueue son transacciones SQLite; un source que deja de estar `queued` aborta el clone entero. Start y la edición de secuencia fallan cerradamente si existe un item vivo, y la transición pending→running se serializa contra un enqueue para no saltar la cola.
- F13.8 agrega `claim_next_queue_item()` y `finish_claimed_queue_item()` atómicos. F14.3 endurece el cierre exitoso: una ejecución `succeeded` libera la cola sólo con evidencia durable de MP4 ensamblado y validado; el estado `succeeded` heredado de una base antigua se conserva legible, pero no basta para dar por reconciliado un activo.
- F13.9 conserva la recuperación active-first y, en F14.3, reingresa la misma cadena para continuar sólo el ensamblado cuando todos los chunks ya están completos. Si el MP4 y su evidencia no validan, el activo permanece ocupado; no se vuelve a enviar un chunk ni se reclama el siguiente.
- F13.10 expone la cola de producto en una pestaña `Cola` y agrega `Agregar a cola` sólo para un snapshot preparado y durablemente editable. `QueueDashboardUseCase → GuiFacade → worker Qt → QueuePanel` proyecta orden, nombre durable del proyecto, número de ejecución, estado de `QueueItem`, lifecycle de `Execution`, pausa, activo y el último resultado de scheduler sólo para lectura. Sus botones delegan enqueue, selección/consulta, reorder, remove, skip, duplicate y pausa/reanudar a las operaciones F13.7; no reclaman, envían, recuperan ni cancelan por su cuenta. El estado global distingue idle, paused, running, recovery, revisión manual y bloqueo; un activo ambiguo conserva el slot y no habilita el siguiente. El refresco visual periódico sólo relee snapshots durables y el estado runtime, fuera del hilo UI. Multi-GPU, paralelismo, cloud, prioridades inteligentes, auto-skip y `/interrupt` siguen fuera de alcance. La validación humana Windows aprobó la integración Start→Cola, la visibilidad del activo, el recovery tras reinicio y el retry exclusivo del chunk fallido sin doble submit.
- F14.2 conserva el autoarranque y permite elegir `auto | manual` desde Cola. Manual abre cada runtime con el gate cerrado; `Iniciar/Reanudar cola` autoriza nuevos claims sólo durante esa sesión. El claim lee la política durable dentro de su transacción, y el gate se serializa con cambios de modo; pause sigue independiente. La validación humana Windows aprobó el comportamiento Manual y Automático con ComfyUI real: trabajos en espera no arrancaron sin permiso, dos proyectos de dos chunks se ejecutaron secuencialmente al abrir el gate, ambos terminaron sin duplicados y el modo Automático inició un nuevo trabajo sin usar el botón manual. F14.2 queda CLOSED — APROBADA.
- F14.3 — **CLOSED — APROBADA**; implementación publicada en `4f1bd9320c005ef9dc0ac89855f10abc3f529681`. Las pruebas focales/integradas y la comparación diferencial fueron aprobadas (`NEW_REGRESSIONS=0`). El smoke humano Windows de dos chunks confirmó ejecución secuencial, assembly automático, reproducción completa del MP4 y continuidad/orden validados visualmente. Schema 10 registró `AssemblyAttempt #1 succeeded`; el QueueItem finalizó sólo después de evidencia durable válida. Durante assembly hubo cero Attempts de chunk nuevos y cero submits ComfyUI. El retry de un assembly fallido no se ejercitó humanamente y está cubierto por pruebas automáticas.
- F11.6C reutiliza la infraestructura de ensamblado durable F14.3. Una ejecución exitosa heredada puede añadir evidencia de ensamblado sin reabrirse; un intento histórico pendiente o fallido no autoriza el video final en Results. La carga de SQLite admite esa evidencia append-only mientras sigue incompleta, y vuelve a exigir `AssemblyAttempt.succeeded` para resolver el MP4 como resultado.
- F13.6 agrega la biblioteca de preparación como una proyección de los casos de uso existentes: lista y ordena por nombre durable de proyecto y `execution_number` local con estado derivado, abre borradores/históricos, crea proyectos por nombre con `ProjectId` generado internamente, renombra sin alterar identidad/evidencia, clona mediante F13.2 y administra Global Defaults, presets técnicos y plantillas de chunks mediante sus autoridades F13.3–F13.5. La UI no solicita IDs técnicos, no accede a SQLite, ComfyUI ni FFmpeg, y ejecuta sus operaciones en el worker GUI. El clone de Biblioteca persiste el nombre elegido antes de la creación, y la duplicación de Cola conserva el autosufijo determinista; no se guarda lineage. Crear un borrador captura por copia los Global Defaults vigentes; aplicar preset o plantilla también es por copia. Una fila `queued`, activa, histórica o inconsistente se puede consultar, pero no habilita cambios estructurales. Las acciones de cola pertenecen exclusivamente al panel F13.10 y siguen delegando a sus casos de uso.
- Para evitar cambios accidentales al recorrer Biblioteca, sus controles técnicos sensibles a la rueda derivan el wheel al scroll de la página hasta recibir un click explícito. El foco Qt, incluso automático, restaurado o por navegación, no arma la edición por rueda; un click fuera del control vuelve a desarmarla. Con click explícito, se conserva la edición normal por rueda, teclado y controles propios.
- En F11.6B, la rueda sobre la lista de proyectos queda consumida por esa lista incluso en sus límites; fuera de ella la página conserva su scroll normal. Antes de deshabilitar controles durante una operación iniciada desde Biblioteca, el foco se mueve a la barra de pestañas para evitar que Qt recorra controles internos y desplace la página. Refresco y navegación conservan posición y selección.

## F12 — first frame como referencia primaria

El código actual contiene la opción global durable `first_frame_as_primary_reference`, default `false`, incompatible con `also_ref_first_frame=true`. Cuando está activa, el mismo IMAGE efectivo de `first_frame` ocupa la primera referencia y las referencias del usuario conservan orden denso.

**RESUELTO — listo para auditoría independiente.** F12.1 comprobó desde `main` en `ac77bc892f02641eaa6c4db7b6431ce25be98ae7` que el artifact versionado `src/orquestador/profiles/artifacts/minimax_h3_api_template.v1.json`, `H3_API_TEMPLATE_SHA256` y el manifest coinciden en SHA-256 `4DCFB2783391FBA0C5090B8A78765E46AA26B9A2215B948664F0D20341EC8F25`; `load_api_template()` carga correctamente. El supuesto hash `9F6B5785483D8FCC2C2ADBD0F574DD558BE1F605F2A8D64208AB86FC6FF4E508` fue una afirmación falsa limitada a documentación de planificación, no un estado del artifact, profile ni workflow. La repetición aislada de F10 pasó 19/19; persistencia pasó 14/14, `compileall` y `git diff --check` terminaron con código 0.

No hubo cambio de topología, bindings, producción, manifest, constantes, DB/schema, UX ni datos del proyecto. La evidencia automatizada de cierre queda en [TESTING.md](TESTING.md).

## Próxima evolución decidida

La arquitectura y el orden detallado son autoridad de [ARCHITECTURE.md](ARCHITECTURE.md), [DATA_MODEL.md](DATA_MODEL.md) y [ROADMAP.md](ROADMAP.md).

Decisiones centrales:

- un borrador no requiere una entidad `Draft`: es una `Execution` pendiente, virgen, editable y no vinculada a un elemento de cola;
- enviar un borrador a cola crea un `QueueItem` durable que referencia su `ExecutionId`;
- la cola contiene ejecuciones, no proyectos;
- una ejecución con evidencia runtime queda protegida contra edición estructural;
- defaults globales, presets técnicos y plantillas de prompts son conceptos separados;
- el scheduler propio es la única autoridad para promover el siguiente `QueueItem` y debe reconciliar el activo antes de iniciar otro;
- una sola ejecución activa por GPU local por defecto.

## Próximo paso

F14 está **CLOSED — APROBADO** sobre el baseline validado `ea2d50deeb59f185fddeee142e4feb39e6f2b258`. F11.6A–C quedaron **CLOSED — APROBADAS** e integradas por PR #4 en `0c84890c2b2802ce013e486f42ca08db056cd930`. F15 consolidó la documentación y el diferencial focal `NEW_REGRESSIONS=0` en la rama `codex/f15-consolidation` y queda **READY_FOR_COMMIT**. F16 es la siguiente fase aprobada, con diseño preliminar documentado y sin implementación.

Orden aprobado:

0. **Gate pre-F14 — CLOSED — APROBADO**: hotfixes runtime reconstruidos limpiamente e integrados en `c14aa524...`; comparación diferencial contra `80943fae...` dio `NEW_REGRESSIONS=0`.
1. **F14.1 — CLOSED — APROBADA**: nombre durable/rename/clone verificados con pruebas automáticas y smoke humano Windows del 2026-09-28; evidencia en [TESTING.md](TESTING.md).
2. **F14.2 — CLOSED — APROBADA**: política durable auto/manual verificada con pruebas automáticas y smoke humano Windows con ComfyUI real; no se observó doble submit ni paralelismo indebido.
3. **F14.3 — CLOSED — APROBADA**: implementación publicada en `4f1bd9320c005ef9dc0ac89855f10abc3f529681`; pruebas automáticas y diferencial aprobados (`NEW_REGRESSIONS=0`) y smoke humano Windows aprobado. La evidencia detallada permanece en [TESTING.md](TESTING.md).
4. **F14.4 — CLOSED — APROBADA**: regresión integrada F14.1–F14.3 sin regresiones nuevas y smoke real Windows/ComfyUI aprobado; evidencia y clasificación de deuda histórica en [TESTING.md](TESTING.md).

5. **F15 — READY_FOR_COMMIT**: consolidación de F11.6A–C después de PR #4, corrección de estado documental, clasificación diferencial de los 19 incidentes y regresión reproducible. El dictamen y sus límites están en [TESTING.md](TESTING.md); el diseño preliminar F16 está en [F16_LIBRARY_DESIGN.md](F16_LIBRARY_DESIGN.md).
6. **F16 — ORDEN APROBADO; NO IMPLEMENTADA**: F16.0 investigación y diseño; F16.1 biblioteca local de imágenes de referencia; F16.2 biblioteca local de prompts individuales; F16.3 integración GUI y validación. Las decisiones pendientes del dueño del producto están enumeradas en [F16_LIBRARY_DESIGN.md](F16_LIBRARY_DESIGN.md).

**F14 — CLOSED — APROBADO.** Al cerrar F14, F11.6 quedó planificada sin iniciar. Luego se autorizó F11.6A, cerrada en el commit local indicado arriba, y la tarea actual autorizó F11.6B. No se agregaron características dentro del alcance F14.

**Cierre F14.4 (2026-10-01):** focales 303 ejecuciones (302 OK, 1 skip, 0 FAIL/ERROR); integrada 301 tests (300 OK, 1 skip, 0 FAIL/ERROR); suite completa válida del baseline limpio 816 tests (8 FAIL, 6 ERROR, 2 skips). Las 14 incidencias de suite completa coinciden con deuda histórica conocida; `NEW_REGRESSIONS=0`. Smoke integrado real con ComfyUI aprobado y reproducción humana completa del MP4: **VIDEO OK**. Detalle en [TESTING.md](TESTING.md).

## Alcance y evidencia no ejercitada en el cierre F13.6

- La validación humana final Windows fue aprobada para Biblioteca, preservación del scroll, Global Defaults, Technical Presets, Chunk Templates y sus tabs, `Crear a partir de este`, contexto proyecto/ejecución/estado, layout de overrides, bloqueo y explicación de sólo lectura de históricos. La limpieza autorizada de proyectos de prueba fue comprobada tras reiniciar la aplicación: quedó únicamente `abs`.
- La corrección final de wheel fue validada en Windows: hover sin click desplaza Biblioteca sin cambiar el valor; click explícito permite la edición por wheel; click fuera desarma el control y devuelve wheel al scroll sin modificarlo. Esta evidencia humana se conserva separada de los tests Qt focales de `TESTING.md`.
- No se ejecutó ComfyUI real, FFmpeg/FFprobe real ni una ejecución de video; F13.6 no cambia workflow, submit ni runtime.
- No se repitió la suite completa ni se revalidó el runtime Linux histórico; la evidencia nueva es la batería focal documentada en `TESTING.md`, no la sustituye.
- El host PySide6 de `F10GuiMatrixTests.test_reopened_window_loads_project_before_prepare_without_duplicate_execution` no termina de forma determinista bajo `python -m unittest`; un probe en memoria con `ea106049` reproduce el mismo comportamiento. No se contabiliza como prueba aprobada ni se corrigió fuera de F13.6.
- La prueba histórica `test_render_snapshot_without_reference_authority_preserves_existing_state` de F11.4 sigue teniendo una fixture sin `execution_id`/`execution_number`; fuente y fixture ya estaban así en `ea106049`. No se corrigió fuera de alcance. Los dos asserts de tabs actualizados por la nueva pestaña Library sí pasaron.
- No se ejecutaron UI de operaciones de cola, scheduler, submit de cola ni recovery/reconciliación de cola; pertenecen a F13.7 backend y F13.8/F13.9, no a F13.6.


### Incidencia humana F14.1 — historial del flujo de renombrado

La observación humana Windows del 2026-09-28 comprobó que crear y renombrar un proyecto conserva la identidad del `ProjectId`, pero el flujo de clone no permitía elegir el nombre antes de la creación. Una reproducción Qt/offscreen también había localizado pérdida de foco al refrescar Biblioteca. El ajuste de foco publicado en `54695cd...` resolvió sólo la escritura inmediata posterior a una copia automática y no satisfizo el contrato de producto aclarado a continuación; esa complejidad se eliminó al pasar el nombre al prompt previo.


### Aclaración de producto F14.1 — source + proyecto nuevo

**Estado:** CORRECCIÓN TÉCNICA IMPLEMENTADA; PENDIENTE SMOKE HUMANO WINDOWS.

La validación humana aclaró el contrato definitivo de `Crear a partir de esta`:

1. el proyecto source debe mantenerse intacto y seguir existiendo;
2. al pulsar `Crear a partir de esta`, antes de persistir nada se solicita `Nombre del nuevo proyecto`;
3. la UI puede sugerir `Copia de <source>`, pero la persona puede escribir cualquier nombre válido;
4. sólo al confirmar se crea un Project nuevo con ProjectId/ExecutionId nuevos y configuración copiada por valor;
5. al finalizar deben coexistir source y clone como dos proyectos independientes;
6. cancelar no crea ninguna copia;
7. el nuevo proyecto debe quedar seleccionado/abierto para poder empezar a trabajar inmediatamente sobre él;
8. `Renombrar proyecto` conserva su función administrativa separada para proyectos ya existentes.

La UI ahora solicita el nombre antes del dispatch; la frontera de aplicación lo entrega al clone canónico y SQLite normaliza, verifica unicidad mediante el índice durable y persiste el proyecto con ejecución/chunks en una transacción. Cancelar retorna antes de llamar al caso de uso. La ruta de duplicación de cola mantiene el nombre automático con sufijo. Las pruebas y la comparación diferencial están registradas en [TESTING.md](TESTING.md). No se acepta “crear copia automática → renombrarla después”. Al redactar esta nota, F14.1 seguía pendiente del smoke humano y F14.2 no estaba iniciada; el cierre posterior aprobado está registrado abajo.


### Cierre F14.1 — validación humana aprobada

**Estado:** CLOSED — APROBADA.

Validación humana Windows completada el 2026-09-28 sobre el commit de implementación `796d9afba88a1685b163c6bd85064c08de10420c`:

- el proyecto existente conserva su nombre al renombrar y tras reiniciar;
- `Crear a partir de esta` solicita `Nombre del nuevo proyecto` **antes** de persistir;
- cancelar no crea ninguna copia;
- confirmar un nombre nuevo crea un segundo proyecto independiente;
- source y clone quedan simultáneamente visibles y seleccionables;
- ambos pueden abrirse por separado;
- cerrar y reabrir la aplicación conserva ambos nombres;
- el source permanece intacto y el clone es un proyecto independiente.

Con la evidencia automática previa (`NEW_REGRESSIONS=0`) y esta validación humana, F14.1 queda cerrada. F14.2 pasa a ser la próxima slice, todavía no iniciada.


### Incidente de smoke F14.2 — Prepare deja la GUI sin responder

**Estado:** NO REPRODUCIDO; REGISTRADO COMO INCIDENTE TRANSITORIO NO BLOQUEANTE PARA EL CIERRE F14.2.

El diagnóstico controlado sobre `main=0f6dd576980f23a7b5750503e0f56cc77377bd5c` no reprodujo el freeze de >30 s. F14.1 y F14.2 mostraron tiempos de Prepare del orden de decenas de milisegundos con imágenes sintéticas de 7 MB y 50 MB; la mayor pausa del event loop medida fue ~124 ms.

Prepare y GUI se observaron en hilos distintos. SQLite quedó íntegro, sin transacciones largas ni rollback; Manual cerrado devolvió `DISPATCH_CLOSED`. No hubo llamadas a ComfyUI. La hipótesis de contención introducida por F14.2 no quedó demostrada.

Se observó que el render de preview carga QPixmap sincrónicamente y puede causar pausas breves con imágenes grandes, comportamiento ya presente en F14.1; no explica por sí solo el freeze humano de >30 s.

El incidente no reapareció en el smoke humano posterior tras reinicio de Windows: `Prepare` volvió a operar normalmente y la prueba real de cola pudo completarse. La causa raíz del freeze aislado sigue sin demostrarse; si reaparece se capturará stack/dump antes de cualquier corrección. No se modifica producción por una hipótesis no reproducida.

Estado histórico al cerrar F14.3 (2026-09-30): F14.2 y F14.3 estaban **CLOSED — APROBADAS**; F14.4 aún estaba planificada. El estado vigente posterior fue F14 completo **CLOSED — APROBADO** según el cierre F14.4 del 2026-10-01. F11.6 se planificó en ese momento; la autorización posterior y el estado actual de F11.6A se registran al comienzo de este documento.
