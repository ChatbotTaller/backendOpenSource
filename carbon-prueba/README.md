# Pruebas de huella de carbono

Esta carpeta contiene todo lo necesario para medir el consumo energetico local
del backend MARA con CodeCarbon. Los scripts y este README se pueden versionar;
el entorno virtual y los resultados generados permanecen locales mediante
`.gitignore`.

## Estructura

```text
carbon-prueba/
|-- .venv/                         Entorno Python local (ignorado)
|-- carbon-load.js                 Generador de carga HTTP
|-- measure-carbon.py              Medicion con CodeCarbon
|-- generate-carbon-report-pdf.py  Generador opcional del PDF
|-- requirements.txt               Dependencias Python
|-- resultados/                    CSV, JSON y Markdown (ignorado)
`-- informes/                      PDF final (ignorado)
```

## Preparacion inicial

Ejecutar desde la raiz de `chatbotOpenSource`:

```powershell
python -m venv .\carbon-prueba\.venv
.\carbon-prueba\.venv\Scripts\python.exe -m pip install -r .\carbon-prueba\requirements.txt
```

## Ejecutar una medicion

Terminal 1:

```powershell
$env:PORT=3100
npm start
```

Esperar hasta que el backend indique que esta escuchando en el puerto 3100.

Terminal 2:

```powershell
.\carbon-prueba\.venv\Scripts\python.exe .\carbon-prueba\measure-carbon.py `
  --base-url http://127.0.0.1:3100 `
  --seconds 60 `
  --rounds 3 `
  --connections 20
```

Los nuevos CSV y JSON se guardan en `carbon-prueba/resultados/`.

## Programar una prueba según la intensidad de carbono

`schedule-measurement.py` elige la ventana disponible de menor intensidad
pronosticada que permite ejecutar la prueba completa antes del plazo indicado.
Prepara un JSON con los intervalos del lugar donde se ejecutará el ensayo.
Cada intervalo debe incluir `start` y `end` en formato ISO 8601 con zona horaria,
y `g_co2e_per_kwh` con la intensidad prevista.

```powershell
.\carbon-prueba\.venv\Scripts\python.exe .\carbon-prueba\schedule-measurement.py `
  pronostico.json --deadline 2026-11-14T00:00:00-05:00 --minutes 8 --dry-run
```

Sustituye la fecha de ejemplo por el plazo de la prueba y reserva tiempo para
la carga, el reposo y los descansos de cada ronda. Con el backend local en
ejecución, quita `--dry-run` para ejecutar el ensayo en la ventana elegida.
Usa `--` antes de pasar argumentos de `measure-carbon.py`.

## Supervisión periódica local del módulo de demanda

`periodic-monitor.py` ejecuta una sesión finita de seguimiento. Por defecto toma
tres muestras, con inicios programados cada 60 segundos y 30 segundos de carga
por muestra. Utiliza datos sintéticos y no llama a la base de datos, a Railway
ni a los proveedores de IA. No instala una tarea en segundo plano.

```powershell
.\carbon-prueba\.venv\Scripts\python.exe .\carbon-prueba\periodic-monitor.py `
  --samples 3 --interval-seconds 60 --seconds 30 --rows 12000
```

Cada sesión conserva `monitoring.json` y `bitacora.md` en una carpeta nueva
`resultados/seguimiento-AAAAMMDD-HHMMSS/`. Se registra la versión de Node, la
huella SHA-256 del código, las fechas con zona horaria de Lima, el escenario,
la energía y las emisiones estimadas del equipo completo, el tiempo por lote y
una recomendación de revisión. Una comprobación independiente valida los
conteos esperados de la agregación en cada muestra. Los resultados parciales
se conservan si la sesión falla; una sesión fallida no acredita un seguimiento
completo.

El alcance es el módulo de demanda en un piloto local. Estos registros no
acreditan supervisión continua en producción ni el consumo de todo MARA. La
actividad de otras aplicaciones puede influir en la estimación. Para comparar
sesiones, mantener el hardware, el escenario y las condiciones de uso. Revisar
la bitácora antes de decidir una optimización y conservar el motivo de la
decisión. Después de cambios relevantes puede ejecutarse una nueva sesión
comparable; una ejecución aislada no demuestra mantenimiento periódico a largo
plazo.

## Reporte de un escenario modelado con la metodología SCI

`report-sci-scenario.py` genera un cálculo reproducible por lote de 12 000
registros a partir de los tiempos de la comparación local de versiones.
Utiliza un escenario explícito de laptop genérica con potencia de 75 W y
emisiones incorporadas de 181 kgCO2e, procedentes de Boavizta, y una vida útil
asumida de cuatro años. Incluye escenarios de sensibilidad de 50 y 100 W.

```powershell
python .\carbon-prueba\report-sci-scenario.py
```

El resultado queda en `resultados/sci-escenario-demanda/`. La energía de este
escenario está modelada; no sustituye la estimación directa de CodeCarbon.
El reporte aplica la fórmula pública SCI y declara fronteras, unidad funcional,
fuentes, asignación de emisiones incorporadas y límites. No representa la
huella real completa de MARA ni constituye una certificación ISO. Los datos
genéricos no son una LCA específica del equipo ASUS utilizado.

## Regenerar el informe PDF

```powershell
.\carbon-prueba\.venv\Scripts\python.exe .\carbon-prueba\generate-carbon-report-pdf.py
```

El PDF se guarda en `carbon-prueba/informes/`.

## Archivos que se suben a Git

- `README.md`
- `carbon-load.js`
- `measure-carbon.py`
- `schedule-measurement.py`
- `generate-carbon-report-pdf.py`
- `requirements.txt`

No se suben `.venv/`, `resultados/` ni `informes/`.
