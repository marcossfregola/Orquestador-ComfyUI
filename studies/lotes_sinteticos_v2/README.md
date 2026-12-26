# Orquestador — Lotes V2: estudio independiente (2026-12-26)

## Alcance

Prototipo para evaluar la creación simultánea de borradores mediante una selección de imágenes geométricas sintéticas, una configuración técnica común, una plantilla de animación no sexual y un conjunto de referencias sintéticas. No importa fotos o bibliotecas anteriores ni encola o genera videos.

La versión instalada en Windows es **Orquestador - Lotes V2**. Utiliza una base propia y no modifica Productiva. Esta rama parte del checkpoint documental de Productiva, pero no incluye los cambios posteriores del módulo de lotes de otras ramas.

## Componentes preservados

- [synthetic_batch_excerpt.py](synthetic_batch_excerpt.py): extracción exacta del bloque de implementación de Lotes V2, incluidas clases de bibliotecas, creación de muestras, configuración, plantillas de movimiento, grupos de referencias, diálogo, vista previa de parámetros e imágenes y autoprueba `selftest_generic_batch`.
- SHA-256 del lanzador V2 local al cotejo: `f7bfaef864b976ecd956b7949edaf2ee6bbda30172884645b376864c40c117d2`.
- SHA-256 del bloque extraído: `cd4d205b927a57cc252bd4750a3dfae36410d849f4e854de1effc3cd63092729`.

No se publicó el lanzador completo porque contiene composición del entorno local no relacionada con el estudio. El bloque es código de referencia con dependencias del anfitrión Qt, repositorio de borradores y validación de parámetros técnicos. No corresponde a una instalación autónoma descargable desde esta rama.

## Evidencia de funcionamiento

Durante las comprobaciones aisladas del 26/12 se verificaron la persistencia de bibliotecas, una muestra nueva, tres borradores con imágenes iniciales distintas, referencias compartidas y configuración idéntica, además de la vista previa de selección, parámetros, texto de plantilla y referencias. La cola se mantuvo intacta. Ejecución del prototipo local en Qt offscreen, con base temporal; no se enviaron trabajos al backend. Al preparar esta publicación se comprobó la sintaxis del bloque y la coincidencia exacta con el código local.

La biblioteca del estudio permanece limitada a material sintético generado por la aplicación y plantillas de movimiento predefinidas. No se publicaron proyectos personales, imágenes, prompts privados, bases, colas ni salidas.
