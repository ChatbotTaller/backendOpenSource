"""Bounded periodic monitoring of MARA's local demand aggregation workload.

This is an explicitly scoped pilot, not cloud or complete-system telemetry.
CodeCarbon estimates energy for the entire local machine during each sample.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import statistics
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from codecarbon import OfflineEmissionsTracker

CARBON_DIR = Path(__file__).resolve().parent
CONTROLLER = CARBON_DIR.parent / "src/controllers/adminInsightsController.js"
LIMA = timezone(timedelta(hours=-5))


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=3)
    parser.add_argument("--interval-seconds", type=float, default=60)
    parser.add_argument("--seconds", type=float, default=30)
    parser.add_argument("--rows", type=int, default=12000)
    parser.add_argument("--country-iso-code", default="PER")
    parser.add_argument("--output-dir", type=Path, default=CARBON_DIR / "resultados")
    args = parser.parse_args()
    if not 2 <= args.samples <= 100:
        parser.error("--samples must be between 2 and 100")
    if not math.isfinite(args.seconds) or not 30 <= args.seconds <= 3600:
        parser.error("--seconds must be between 30 and 3600")
    if not math.isfinite(args.interval_seconds) or args.interval_seconds < args.seconds + 10:
        parser.error("--interval-seconds must leave at least 10 seconds between workloads")
    if not 4 <= args.rows <= 1000000:
        parser.error("--rows must be between 4 and 1000000")
    return args


def now():
    return datetime.now(LIMA).isoformat(timespec="seconds")


def source_hash():
    return hashlib.sha256(CONTROLLER.read_bytes()).hexdigest()


def write_report(report, directory):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "monitoring.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    lines = [
        "# Bitácora de supervisión ambiental local de MARA", "",
        f"Estado: {report['status']}",
        "Alcance: agregación de demanda con datos sintéticos; equipo local completo.",
        f"Inicio (America/Lima, UTC-05): {report['started_at']}",
        f"Intervalo programado entre inicios: {report['interval_seconds']} segundos.",
        f"Escenario por muestra: {report['rows']} registros y catálogo de 3 servicios.",
        "La preparación de datos y el calentamiento se realizan antes del seguimiento energético.",
        "",
        "| Muestra | Inicio | Energía estimada (kWh) | Emisiones estimadas (gCO₂e) | Energía por lote (J) | Tiempo por lote (ms) | Resultados verificados |",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    for sample in report["samples"]:
        lines.append(
            f"| {sample['sample']} | {sample['started_at']} | {sample['energy_kwh']:.8f} | "
            f"{sample['emissions_g_co2e']:.6f} | {sample['energy_j_per_batch']:.6f} | "
            f"{sample['ms_per_batch']:.4f} | Sí |"
        )
    lines += ["", "## Decisión de revisión", "", report.get("decision", "Sesión en curso."), "",
              "## Límites", "",
              "CodeCarbon estima energía y emisiones del equipo completo, incluyendo actividad concurrente. "
              "El factor eléctrico corresponde al país configurado, no a una lectura horaria de la red. "
              "Los valores no corresponden al consumo de Railway, MySQL, las llamadas de voz ni los proveedores externos. "
              "La energía por lote distribuye la energía estimada de cada ventana entre los lotes completados. "
              "No se compara con otros escenarios que utilicen un catálogo, hardware o carga diferente. "
              "En Windows pueden existir limitaciones para detectar los sockets físicos de CPU. "
              "La ejecución es finita y no instala tareas ni acredita supervisión continua en producción."]
    if report.get("error"):
        lines += ["", "Error registrado: " + report["error"]]
    (directory / "bitacora.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def measure(args, sample_number, expected_hash, scheduled_at):
    if source_hash() != expected_hash:
        raise RuntimeError("El código cambió durante la sesión; repetir con una versión fija.")
    command = ["node", str(CARBON_DIR / "current-demand-workload.cjs"), str(args.rows), str(args.seconds)]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True, encoding="utf-8") as process:
        try:
            if process.stdout.readline().strip() != "ready":
                _, stderr = process.communicate(timeout=10)
                raise RuntimeError("No se pudo preparar la carga: " + stderr[-1000:])
            tracker = OfflineEmissionsTracker(
                country_iso_code=args.country_iso_code, tracking_mode="machine",
                measure_power_secs=5, save_to_file=False, log_level="error",
            )
            tracker.start()
            started = now()
            actual_start = time.monotonic()
            try:
                stdout, stderr = process.communicate("start\n", timeout=args.seconds + 30)
                if process.returncode:
                    raise RuntimeError("Falló la carga: " + stderr[-1000:])
            finally:
                tracker.stop()
            result = json.loads(stdout)
            if result["source_sha256"] != expected_hash or source_hash() != expected_hash:
                raise RuntimeError("El código cambió durante la medición.")
            if not result["expected_results_verified"] or result["batches"] <= 0:
                raise RuntimeError("La carga no validó los resultados esperados.")
            energy = tracker.final_emissions_data.energy_consumed
            emissions = tracker.final_emissions_data.emissions
            if not math.isfinite(energy) or energy <= 0 or not math.isfinite(emissions):
                raise RuntimeError("CodeCarbon no produjo una estimación energética válida.")
            return {
                **result, "sample": sample_number,
                "started_at": started, "finished_at": now(),
                "schedule_delay_seconds": max(0, actual_start - scheduled_at),
                "energy_kwh": energy, "emissions_g_co2e": emissions * 1000,
                "energy_j_per_batch": energy * 3600000 / result["batches"],
                "ms_per_batch": result["elapsed_ms"] / result["batches"],
                "country_iso_code": args.country_iso_code,
                "tracking_mode": "machine",
                "cpu_model": tracker.final_emissions_data.cpu_model,
            }
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate()


def main():
    args = parse_args()
    directory = args.output_dir / datetime.now(LIMA).strftime("seguimiento-%Y%m%d-%H%M%S")
    if directory.exists():
        raise RuntimeError("Ya existe una sesión con este identificador; no se sobrescribe.")
    report = {
        "status": "running", "started_at": now(),
        "scope": "local_demand_module_synthetic_data_whole_machine_energy",
        "source_sha256": source_hash(), "rows": args.rows, "catalog_size": 3,
        "interval_seconds": args.interval_seconds, "workload_seconds": args.seconds,
        "planned_samples": args.samples, "samples": [],
    }
    write_report(report, directory)
    anchor = time.monotonic()
    print(f"Bitácora: {directory}", flush=True)
    try:
        for index in range(args.samples):
            target = anchor + index * args.interval_seconds
            time.sleep(max(0, target - time.monotonic()))
            print(f"Muestra {index + 1}/{args.samples}: iniciando", flush=True)
            sample = measure(args, index + 1, report["source_sha256"], target)
            report["samples"].append(sample)
            write_report(report, directory)
            print(json.dumps(sample, ensure_ascii=False), flush=True)
        energies = [sample["energy_j_per_batch"] for sample in report["samples"]]
        times = [sample["ms_per_batch"] for sample in report["samples"]]
        spread = (max(energies) - min(energies)) / statistics.median(energies) * 100
        report["status"] = "completed"
        report["finished_at"] = now()
        report["energy_j_per_batch_median"] = statistics.median(energies)
        report["ms_per_batch_median"] = statistics.median(times)
        report["energy_range_relative_to_median_percent"] = spread
        report["decision"] = (
            f"Las {args.samples} muestras verificaron los resultados esperados. "
            f"La amplitud energética entre muestras equivale al {spread:.2f} % de la mediana. "
            + ("Se recomienda repetir bajo condiciones de actividad concurrente más controladas antes de atribuir diferencias al código. "
               if spread > 15 else "Estas muestras quedan como referencia de esta versión y este escenario. ")
            + "No se atribuye una reducción de emisiones a esta sesión, ya que no compara dos versiones."
        )
        write_report(report, directory)
    except Exception as error:
        report["status"] = "failed"
        report["error"] = f"{type(error).__name__}: {error}"
        report["finished_at"] = now()
        write_report(report, directory)
        raise
    print(f"Seguimiento completado: {directory / 'bitacora.md'}", flush=True)


if __name__ == "__main__":
    main()
