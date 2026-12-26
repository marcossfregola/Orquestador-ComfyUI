# Productiva manual — mantenimiento y biblioteca de videos (2026-12-25)

## Estado

Checkpoint de la instalación de Windows posterior al del 19/12. Se preservan en esta rama los dos módulos genéricos instalados, junto con el antecedente de port. No constituye un instalador ni un release integrado en `main`.

## Cambios incorporados en la instalación

- **Cola:** acción Vaciar cola con confirmación, respaldo de SQLite y cola JSON, comprobación de que el despachador esté detenido y comprobación de trabajos asociados en el backend. Retira pendientes identificados; un fragmento realmente activo bloquea la limpieza hasta que termine. Los borradores vírgenes y los proyectos se conservan.
- **Eliminación de proyectos:** avisa de los trabajos relacionados, limpia estados residuales y registros dependientes (incluida auditoría de abandono), comprueba la integridad referencial y respalda antes de modificar. Opción diferenciada para retirar también medios relacionados. No interrumpe una generación ajena.
- **Backend desconectado:** si se confirma específicamente la desconexión local, permite limpiar registros residuales; vuelve a comprobar la conexión después de confirmar. Otros errores o incertidumbre impiden la modificación.
- **Biblioteca de videos:** catálogo de finales vinculados y conservados sin proyecto, organización por carpetas, renombrado asociado al nombre del proyecto, apertura de archivos y carpetas; retención de medios según la opción elegida al eliminar.
- **Recortes y fragmentos:** vista previa del intervalo y guardado de una versión recortada; limpieza de fragmentos únicamente si existe un final comprobable. El borrado físico se realiza por separado a través de papelera y se informa cualquier fallo.
- **Reproductor:** primera imagen visible en selección, reproducción, selector de velocidad, pantalla completa integrada y salida con Escape; ventana maximizables.
- **Metadatos de videos:** columnas video, carpeta, estado, fecha, duración, tamaño y resolución, consultadas mediante ffprobe.

## Código preservado

- [queue_maintenance.py](productiva_candidate/queue_maintenance.py) — mantenimiento transaccional y limpieza de residuos; SHA-256 local: `78EC8B69FDC88B0087397DA14E24CF50A37F8C8C745A451D09510ADCE84885BB`.
- [video_library.py](productiva_candidate/video_library.py) — catálogo, medios, recorte y reproductor; SHA-256 local: `9C41680CA5C30C785CD072F3D47FB2E91CFE92881A25BFF94ECD59D1F6D7BE5A`.

El lanzador local Productiva integra ambos módulos en sus acciones de UI. Su huella al cotejo del 26/12 es `428E4B6DA5C6F8D6C21AB377467F0C9E259484846BFEAD6109C4D30C67112849`. Sigue fuera del repositorio: tiene composición local y dependencias de esquema v12 que no están integradas en el baseline público v10. No se copiaron proyectos, bibliotecas, medios, respaldos, prompts de usuario, configuraciones ni base de producción. Tampoco se copiaron cambios F16.4 de un checkout de trabajo distinto.

## Comprobaciones y pendientes

- El 26/12 se verificó sintaxis Python de ambos módulos y que sus contenidos publicados coinciden carácter por carácter con los archivos locales.
- Las mejoras se desplegaron y ejercitaron incrementalmente en Windows el 25/12; no se reejecutó el conjunto completo de pruebas durante este checkpoint ni se iniciaron tareas productivas.
- Antes de considerar la versión reproducible: consolidar dependencias y composición como indica [PRODUCTIVA_PORT.md](PRODUCTIVA_PORT.md), comprobar migraciones con bases sintéticas, probar mantenimiento y biblioteca multimedia sin tocar la instalación, y validar regresiones. Mantener las operaciones de generación fuera de estas pruebas.
