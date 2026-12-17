# Tesis Samuel Ramos — materiales V39

## Acceso a los anexos

- **Anexo 2:** [formatos editables Word](instrumentos/FORMATOS_ANEXO_2.docx) y [siete esquemas JSON](instrumentos). Se reconstruyen desde la Tabla II y la metodología. No son el archivo de Google original ni fichas históricas firmadas.
- **Anexo 3:** [datos piloto transcritos](datos_derivados) y cálculo independiente en `verificar_anexos.py`. Son datos de prueba, no de la muestra institucional.
- **Anexo 4:** consolidados de potencia, TCO y selección en la misma carpeta. Se conservan los «No consta». No se incluyen fotografías de visitas ni fichas originales que no se recuperaron; no se atribuye a esta publicación su disponibilidad.
- **Anexo 5:** [caso hospitalario validado](caso_hospital/CASO_HOSPITAL_V39_VALIDADO.zip). Extraer y ejecutar `python verificar_caso.py`. Distingue inventario documentado, diseño y supuestos; enumera 4096 estados. No emula tráfico clínico ni estima disponibilidad observada.
- **Red y piloto A1–B1 históricos:** [results](../../results), [scripts](../../scripts) y [reproducción V30](../v30). Se conservan sin alteración.

## Comprobación

Desde esta carpeta ejecutar `python verificar_anexos.py` (Python 3.9+, biblioteca estándar). Verifica todas las huellas SHA-256, la estructura de los siete formatos, las sumas TCO del piloto y el promedio de la Tabla XXXVIII. Para el hospital seguir el verificador dentro del ZIP.

## Corrección aritmética localizada

Tabla XXXVIII: 0 + 0,5 + 0 + 0,5 + 0 = 1,0; promedio de cinco dominios = **0,20**. La redacción anterior consignaba 0,4. La V39 corregida y este verificador emplean 0,20. No representa un porcentaje general de conformidad normativa.

Los agregados piloto CI=96 %, CO=98 % y TR=100 % se transcriben, pero no se dispone de sus denominadores originales para reconstruirlos. Los campos y fórmulas del formato QC se presentan como reconstrucción explícita.

La publicación organiza documentos disponibles y formatos; no crea nuevas mediciones, autorizaciones ni comprobaciones de campo. Las fuentes y el alcance de cada consolidado constan en [PROCEDENCIA.json](datos_derivados/PROCEDENCIA.json).
