"""Reproducible, modeled SCI scenario for the local demand benchmark.

This is a transparent generic-laptop scenario, not a certified footprint of
the physical ASUS laptop, the cloud deployment, or the complete MARA system.
"""
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "resultados/comparacion-energia-demanda-escalas.json"
FACTOR_SOURCE = ROOT / "resultados/summary-peru-20260928.json"
OUTPUT = ROOT / "resultados/sci-escenario-demanda"


def calculate(milliseconds, *, power_w, embodied_kg, lifetime_years, intensity):
    seconds = milliseconds / 1000
    energy_kwh = power_w * seconds / 3600000
    operational_g = energy_kwh * intensity
    embodied_g = embodied_kg * 1000 * seconds / (lifetime_years * 365 * 24 * 3600)
    return {
        "time_seconds_per_batch": seconds,
        "modeled_energy_kwh_per_batch": energy_kwh,
        "modeled_operational_g_co2e_per_batch": operational_g,
        "allocated_embodied_g_co2e_per_batch": embodied_g,
        "modeled_sci_g_co2e_per_batch": operational_g + embodied_g,
    }


def main():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    factor_data = json.loads(FACTOR_SOURCE.read_text(encoding="utf-8"))
    scenario = next(row for row in data["summary"] if row["rows"] == 12000)
    assert data["catalog_size"] == 12
    assert all(row["identical_results"] for row in data["measurements"])
    parameters = {
        "power_w": 75.0,
        "embodied_kg": 181.0,
        "lifetime_years": 4.0,
        "intensity": float(factor_data["carbon_intensity_g_co2e_per_kwh"]),
    }
    results = {
        variant: calculate(scenario[variant]["elapsed_ms_per_batch"], **parameters)
        for variant in ("before", "after")
    }
    improvement = (1 - results["after"]["modeled_sci_g_co2e_per_batch"] /
                   results["before"]["modeled_sci_g_co2e_per_batch"]) * 100
    sensitivity = []
    for watts in (50.0, 75.0, 100.0):
        sensitivity.append({
            "power_w": watts,
            "before": calculate(scenario["before"]["elapsed_ms_per_batch"],
                                **{**parameters, "power_w": watts}),
            "after": calculate(scenario["after"]["elapsed_ms_per_batch"],
                               **{**parameters, "power_w": watts}),
        })
    report = {
        "generated_at": datetime.now(timezone(timedelta(hours=-5))).isoformat(timespec="seconds"),
        "report_type": "modeled_generic_laptop_scenario_using_public_SCI_methodology",
        "certified": False,
        "functional_unit": "one completed synthetic batch of 12000 records with 12 catalog services",
        "boundary": "modeled laptop execution of the isolated demand aggregation benchmark",
        "excluded": ["cloud services", "MySQL", "voice", "external AI", "end-user devices", "network calls"],
        "resource_share": 1.0,
        "parameters": parameters,
        "parameter_meaning": {
            "power_w": "generic laptop default power model from Boavizta; not measured ASUS power",
            "embodied_kg": "generic professional laptop embodied-impact proxy from Boavizta; not ASUS-specific LCA",
            "lifetime_years": "explicit model assumption; not a manufacturer guarantee",
            "intensity": "Peru country-average reference from the existing CodeCarbon report; not hourly electricity telemetry",
        },
        "input_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        "baseline_commit": data["baseline_commit"],
        "optimized_sha256": data["optimized_sha256"],
        "source_benchmark_repetitions_per_variant": data["repetitions_per_variant"],
        "source_measurement_minimum_seconds": data["minimum_workload_seconds"],
        "results": results,
        "modeled_reduction_percent": improvement,
        "sensitivity": sensitivity,
        "sources": {
            "public_sci_specification": "https://sci.greensoftware.foundation/",
            "iso_standard_overview_only": "https://www.iso.org/standard/86612.html",
            "boavizta_generic_laptop": "https://dev.doc.api.boavizta.org/Explanations/devices/terminals_%26_peripherals/",
        },
        "limits": [
            "This is a modeled scenario informed by a local runtime benchmark, not actual whole-system carbon emissions.",
            "Power and embodied-impact inputs are generic proxies; manufacturer-specific data were not available.",
            "Runtime measurements come from the actual local ASUS device; transfer to a generic hardware model introduces uncertainty.",
            "The public SCI methodology was used; no ISO certification or independent conformity assessment is claimed.",
            "No uncertainty confidence interval is established by the power sensitivity scenarios.",
            "Offsets, renewable-energy contracts, and certificates are not subtracted from SCI.",
            "The scenario does not demonstrate low-carbon or renewable electricity at Railway or the development premises.",
        ],
    }
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "scenario.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    def number(value, decimals=6):
        return f"{value:.{decimals}f}".replace(".", ",")
    lines = [
        "# Reporte de escenario modelado siguiendo la metodología pública SCI", "",
        "Unidad funcional: un lote sintético de 12 000 registros con un catálogo de 12 servicios.",
        "Frontera: ejecución aislada de la agregación de demanda en un escenario de laptop modelada.",
        "Fórmula: SCI = (E × I + M) / R. En la tabla R equivale a un lote.", "",
        "| Parámetro | Valor y procedencia |", "|---|---|",
        "| Potencia total del equipo modelado | 75 W, valor genérico de Boavizta |",
        "| Emisiones incorporadas del equipo | 181 kgCO₂e, proxy de laptop profesional de Boavizta |",
        "| Vida útil del modelo | 4 años de calendario, supuesto declarado |",
        "| Fracción de recursos asignada | 100 % del equipo modelado durante cada lote |",
        f"| Intensidad eléctrica de referencia | {number(parameters['intensity'], 3)} gCO₂e/kWh, Perú, informe previo de CodeCarbon |",
        "| Tiempo por lote | Medianas del ensayo local, tres repeticiones por versión |", "",
        "**Tabla [número correlativo]**", "",
        "*Intensidad de carbono del escenario modelado del módulo de demanda por lote*", "",
        "| Versión | Tiempo por lote (ms) | E modelada (kWh/lote) | O modelada (gCO₂e/lote) | M asignada (gCO₂e/lote) | SCI modelado (gCO₂e/lote) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for variant, label in (("before", "Antes"), ("after", "Después")):
        row = results[variant]
        lines.append(f"| {label} | {number(row['time_seconds_per_batch'] * 1000, 4)} | "
                     f"{number(row['modeled_energy_kwh_per_batch'], 9)} | "
                     f"{number(row['modeled_operational_g_co2e_per_batch'], 9)} | "
                     f"{number(row['allocated_embodied_g_co2e_per_batch'], 9)} | "
                     f"{number(row['modeled_sci_g_co2e_per_batch'], 9)} |")
    lines += ["", "*Nota.* Elaboración propia. Escenario modelado siguiendo la metodología pública SCI, con supuestos constantes para ambas versiones. "
              "La energía y las emisiones incorporadas se estimaron con datos genéricos de Boavizta. Los tiempos proceden del ensayo local con datos sintéticos. "
              "No es la huella medida del equipo ASUS ni del sistema MARA completo. No constituye una certificación ISO ni una evaluación independiente de conformidad.", "",
              f"La reducción del SCI en este escenario modelado fue del {number(improvement, 2)} %. "
              "La reducción deriva de los tiempos observados y de mantener iguales los parámetros del modelo. "
              "No debe confundirse con el porcentaje de reducción de energía estimado directamente por CodeCarbon en otro cálculo.", "",
              "Asignación de emisiones incorporadas: M = 181 000 × (tiempo del lote en segundos / 126 144 000) × 1.", "",
              "## Sensibilidad y límites", "",
              "El JSON incluye escenarios de potencia de 50, 75 y 100 W. Son alternativas de modelado, no un intervalo de confianza. "
              "La falta de una LCA específica del ASUS y de una medición de potencia integral introduce incertidumbre. "
              "Este cálculo no respalda los criterios de suministro renovable o electricidad de baja intensidad de carbono del alojamiento.", "",
              "## Fuentes", ""]
    lines += [f"- {url}" for url in report["sources"].values()]
    (OUTPUT / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(OUTPUT), "results": results,
                      "modeled_reduction_percent": improvement}, ensure_ascii=False))


if __name__ == "__main__":
    main()
