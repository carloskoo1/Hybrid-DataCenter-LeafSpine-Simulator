# Reproducción de resultados de la tesis de Samuel Ramos Alva

Este paquete acompaña la tesis V30 sobre el modelo de centro de datos centralizado e híbrido en Cajamarca. Distingue los registros históricos R0–R2, el piloto A1–B1 y los escenarios calculados. El historial del simulador proviene del [repositorio original](https://github.com/carloskoo/Hybrid-DataCenter-LeafSpine-Simulator/tree/af3907214dcad183ee2fec67668096dac4ca7eed).

## Verificación sin ejecutar Mininet

Desde una terminal con Git y Python 3:

```bash
git clone https://github.com/carloskoo1/Hybrid-DataCenter-LeafSpine-Simulator.git
cd Hybrid-DataCenter-LeafSpine-Simulator
python3 scripts/reproducir_v30.py --salida salidas_v30
```

`salidas_v30` debe ser un directorio nuevo. Para verificar sin escribir archivos, omita `--salida`. El programa utiliza la biblioteca estándar de Python y verifica la integridad del ZIP y de los cuatro CSV históricos antes de exportar.

| Resultado de la tesis V30 | Fuente y procedimiento | Archivo generado |
| --- | --- | --- |
| Tablas XVIII–XXI y datos para Figuras 22–26 | `results/S0.csv`, `S1.csv` y `S2.csv` corresponden a R0, R1 y R2. Se preservan cuatro filas por escenario y se selecciona la tercera para la Tabla XXI. | `tablas_XVIII_XX_red_historica.csv`, `tabla_XXI_fila_3.csv` |
| Piloto HE3, §4.1.3 y §4.2.3 | ZIP original con código, versiones, configuraciones, envíos, recepciones, orden de corte y estados. Se recalcula el resultado de cada corrida a partir de las marcas monótonas. | `piloto_A1_B1_verificado.csv` |
| Tablas XXIII y A19-1 | `escenarios.json` reproduce E0–E2 a 37,35 kW TI, 8 760 h/año y USD 0,15/kWh. PUE y disponibilidad son entradas supuestas. | `tablas_XXIII_A19_1_escenarios.csv` |
| Tablas XXXI–XXXIII | `escenarios.json` contiene el flujo de referencia de dos perfiles. Usa el CAPEX original, reposiciones, crecimiento, descuento y sensibilidad del beneficio. | `tabla_XXXI_flujo_base.csv`, `tablas_XXXII_XXXIII_finanzas.csv` |
| Tablas A19-3 y A19-4 | [Cotejo documental agregado](cotejo_diseno.csv) con las medidas del anteproyecto y sus pruebas requeridas. Los expedientes de las ocho sedes tienen acceso restringido. | Archivo CSV de referencia |

El resultado esperado para A1 es **1 999/2 000 datagramas recibidos** y un intervalo operacional de **5,680 ms**. Para B1 es **2 000/2 000 recibidos** y el intervalo queda sin valor. E0 y E2 producen 687 090,60 y 490 779,00 kWh/año bajo sus supuestos, una reducción calculada del **28,57 %**. El VAN de referencia se redondea a **S/ 255 269** y la TIR a **15,65 %**.

### Interpretación de los registros históricos

`tabla_bench_fase2.csv` coincide con la **cuarta** fila de cada archivo. Las capturas de demostración del Anexo 5 son una fuente separada. Cada fila histórica carece de ID de corrida, fecha y parámetros por observación. La columna `t_failover_s` mide el intervalo entre el comienzo del sondeo posterior al corte y la primera respuesta ICMP. Las pérdidas ICMP corresponden a la condición nominal o a la medición previa al corte. Los campos vacíos indican valores ausentes.

## Repetición del piloto A1–B1

El archivo [Piloto_HE3_Samuel_WSL.zip](Piloto_HE3_Samuel_WSL.zip) conserva la corrida del 7 de noviembre de 2026 y su código exacto. La huella del archivo figura en [Piloto_HE3_Samuel_WSL.sha256](Piloto_HE3_Samuel_WSL.sha256). `LEEME.md`, `entorno.txt` y `apt-plan.txt` dentro del ZIP documentan el entorno observado.

Use una VM de laboratorio o una instancia WSL2 dedicada con Ubuntu 22.04 amd64. El piloto requiere permisos de administrador para crear espacios de nombres de red, montaje y procesos. En esa instancia, instale las dependencias:

```bash
sudo apt-get update
sudo apt-get install mininet openvswitch-switch frr iproute2 iputils-ping
```

Desde la raíz del repositorio, cree una carpeta de laboratorio y ejecute cada modelo en una salida distinta:

```bash
repo="$PWD"
lab="$(mktemp -d /var/tmp/he3-v30.XXXXXX)"
python3 -m zipfile -e "$repo/reproducibilidad/v30/Piloto_HE3_Samuel_WSL.zip" "$lab/archivo"
printf '/\n' > "$lab/frr-prefix"
git -C "$repo" rev-parse HEAD > "$lab/commit.txt"
date -u > "$lab/fecha_utc.txt"
uname -r > "$lab/kernel.txt"
dpkg-query -W mininet openvswitch-switch frr libc-ares2 libyang2 > "$lab/versiones.txt"
sudo bash "$lab/archivo/ejecutar_aislado.sh" A "$lab" "$lab/A1-nueva"
sudo bash "$lab/archivo/ejecutar_aislado.sh" B "$lab" "$lab/B1-nueva"
```

El prefijo `/` indica una instalación de FRRouting en las rutas del sistema. Para usar binarios extraídos de paquetes Ubuntu, escriba en `frr-prefix` el directorio que contiene el árbol `usr/` extraído. En la corrida archivada se utilizaron Mininet 2.3.0, OVS 2.17.9 y FRRouting 8.1, con las revisiones de paquete especificadas en el ZIP.

El piloto usa datagramas de 512 bytes a 200 paquetes/s, equivalentes a 0,8192 Mb/s de carga de aplicación, y analiza 10 s desde el inicio de la orden de corte. El intervalo operacional requiere una pérdida seguida del inicio de cinco entregas consecutivas. Las tablas de estado y los contadores del corte registran la ruta activa y la alternativa. Las consultas `vtysh` quedaron vacías en B1. La evidencia disponible de B1 consiste en las rutas OSPF del núcleo y la tabla de MAC remotas VXLAN. A1 y B1 representan una corrida exploratoria por arquitectura y los resultados de nuevas ejecuciones dependen de la temporización del equipo.

## Repetición del simulador histórico

Utilice una VM Linux dedicada, con las dependencias indicadas en [SYSTEM_REQUIREMENTS.md](../../SYSTEM_REQUIREMENTS.md) y con los módulos de Python disponibles para el intérprete que ejecuta `sudo`. La rutina histórica de limpieza opera sobre los puentes y procesos de la VM. Desde la raíz del repositorio:

```bash
corrida="$(mktemp -d)"
git rev-parse HEAD > "$corrida/commit.txt"
date -u > "$corrida/fecha_utc.txt"
dpkg-query -W mininet openvswitch-switch iperf3 > "$corrida/versiones.txt"
RUN_ROOT="$corrida" MODE=stp DUR=30 PAR=4 LOSS_LS=0.2 ./scripts/run_all.sh
```

Los registros se escriben en `$corrida/results/`. Los valores de duración y flujos corresponden a la ejecución de demostración. Para comparar nuevas corridas, conserve también el estado previo de los puertos, los parámetros de STP, el enlace activo y los registros de cada repetición.
