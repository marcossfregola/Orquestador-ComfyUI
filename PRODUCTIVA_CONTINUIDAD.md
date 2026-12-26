# Continuidad de Productiva manual — punto estable del 26/12/2026

## Desde dónde continuar

- Rama única de continuidad de Productiva: `review/productiva-mantenimiento-20261225`, descendiente de `review/productiva-manual-20261219`.
- Corte anterior verificable: [mantenimiento del 25/12](https://github.com/marcossfregola/Orquestador-ComfyUI/blob/75ba1bbf157f1a34bbe3389241f8a275ff404726/PRODUCTIVA_MANTENIMIENTO_20261225.md).
- No trabajar directamente sobre el lanzador de uso diario ni hacer pull/reset del checkout local F16.4: contiene trabajo no integrado. Tampoco confundir la rama de continuidad con un binario reproducible desde GitHub.

## Respaldo de código existente

El 26/12 se creó y verificó localmente una copia ZIP de **84 archivos de código y metadatos técnicos**, independiente de la base operativa:

- Archivo: `Productiva-manual-codigo-20261226-073259.zip` en la carpeta local `Orquestador-Respaldos-Codigo` del usuario Windows.
- SHA-256: `bc042c31ce0a6bf6252eb54ac59a75994d05deef1b796a831ffccaf0fb518e22`.
- Lanzador Productiva SHA-256: `428e4b6da5c6f8d6c21ab377467f0c9e259484846bfead6109c4d30c67112849`.
- Python 3.13.14; PySide6 6.11.1.
- Contenido: lanzador exacto, módulos de mantenimiento y biblioteca, árbol de fuentes del motor que utiliza Productiva, metadatos de proyecto y manifiesto con huellas individuales.
- Verificación: integridad ZIP y coincidencia SHA-256 de los 84 archivos contra el origen, sin modificar la instalación.
- Exclusiones deliberadas: base de datos, cola, proyectos, videos, imágenes, bibliotecas, prompts de usuario, respaldos de datos, logs y cachés. El archivo no se publicó en el repositorio público.

El checkout local del motor tenía HEAD `185bdf1865adfebe064096acb1321bc02ddcd712` con cambios de trabajo. El respaldo contiene los archivos de fuente realmente presentes, no únicamente ese commit. Evitar sustituirlos indiscriminadamente por una rama remota.

## Procedimiento de desarrollo y reversión

1. Conservar el ZIP y verificar la huella antes de una intervención. Usar una copia separada de código y un entorno de prueba con datos sintéticos; nunca la base de trabajo para validar un cambio.
2. Hacer cambios pequeños, anotarlos y versionar sólo componentes genéricos en la rama de continuidad. Revisar y probar los cambios antes de actualizar la instalación.
3. Si el cambio es rechazado, conservar los archivos de la versión estable. Antes de revertir **sólo código**, esperar que la herramienta esté sin trabajos activos y verificar compatibilidad de esquema. Si hubo migraciones, no restaurar una base anterior ni perder proyectos recientes: resolver la compatibilidad mediante un procedimiento específico y un respaldo de datos autorizado.
4. Mantener separados los respaldos de código y datos. No copiar bases, medios ni configuraciones de usuario a GitHub. Si se pierde el ZIP local, la rama pública aún no basta para reconstruir completamente la instalación: completar el port genérico pendiente del lanzador y las dependencias de esquema siguiendo `PRODUCTIVA_PORT.md`.
5. Registrar cada nuevo corte validado en esta misma rama, y actualizar el enlace en `STATUS.md` de main. Las nuevas ramas de revisión son opcionales para cambios experimentales; no reemplazan el historial de Productiva.

No se detuvo ni reinició el programa para crear este checkpoint. No se ejecutaron trabajos de generación. No constituye una prueba real de rollback ni un release nuevo.