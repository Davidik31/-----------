"""Детерминированные входы, timeit, 7 серий; подготовка вне измерений."""
import csv
from datetime import date
import json
from pathlib import Path
import platform
from statistics import median
import sys
from timeit import repeat
from edu_platform import (check_admission, grade_test, prepare_document,
                          group_report, new_registry, demo_data)

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "data/benchmark_inputs.json").read_text(encoding="utf-8-sig"))


def modules(count):
    return [{"module_id": i, "weight": 1, "completed": True, "score": 80}
            for i in range(count)]


def run():
    results = []
    def measure(name, parameter, fn):
        milliseconds = 1000 * median(repeat(fn,
            repeat=CONFIG["repetitions"], number=CONFIG["calls_per_series"])) / CONFIG["calls_per_series"]
        results.append({"algorithm": name, "parameter": parameter,
                        "median_ms": round(milliseconds, 6)})
    for count in CONFIG["module_counts"]:
        value = modules(count)
        measure("A1", count, lambda: check_admission(value))
    for count in CONFIG["question_counts"]:
        questions = [{"question_id": i, "type": "multiple", "points": 4,
                      "correct": ["a", "c"]} for i in range(count)]
        answers = {i: ["a", "c"] for i in range(count)}
        measure("A2", count, lambda: grade_test(questions, answers))
    _, person, program = demo_data()
    for count in CONFIG["registry_sizes"]:
        registry = new_registry()
        registry["numbers"] = {f"ИМПОРТ-{i}" for i in range(count)}
        measure("A3 prepare", count, lambda: prepare_document(person, program,
            {"admitted": True}, {"passed": True}, registry,
            date.fromisoformat(CONFIG["fixed_date"])))
    for count in CONFIG["group_sizes"]:
        group = [{"listener_id": i, "name": f"Тест {i:04d}",
                  "modules": modules(CONFIG["modules_per_listener"]),
                  "final": {"passed": True}} for i in range(count)]
        measure("A4", count, lambda: group_report(group))
    output = ROOT / "data/benchmark_results.csv"
    with output.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["algorithm", "parameter", "median_ms"])
        writer.writeheader(); writer.writerows(results)
    metadata = {"python": sys.version, "platform": platform.platform(),
                "series": CONFIG["repetitions"], "calls_per_series": CONFIG["calls_per_series"],
                "note": "Это локальные измерения, не гарантия производительности."}
    (ROOT / "data/benchmark_environment.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    print(output)
    for row in results:
        print(row)


if __name__ == "__main__":
    run()
