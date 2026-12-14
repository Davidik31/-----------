"""Run two controlled mutations in isolated copies of the teaching project."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
cases = [
    ("db/schema.sql", "LEFT JOIN module_progress", "JOIN module_progress", "missing"),
    ("python/edu_platform.py", "score < min_score", "score <= min_score", "threshold"),
]


def run(path):
    return subprocess.run([sys.executable, "-B", str(path / "db/check.py")],
                          text=True, capture_output=True, check=False)


def main():
    run(root).check_returncode()
    for filename, old, new, scenario in cases:
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp)
            for name in ("db/schema.sql", "db/check.py", "python/edu_platform.py"):
                (copy / name).parent.mkdir(exist_ok=True)
                shutil.copyfile(root / name, copy / name)
            target = copy / filename
            source = target.read_text(encoding="utf-8")
            if source.count(old) != 1:
                raise ValueError(f"Expected one occurrence of {old}")
            target.write_text(source.replace(old, new), encoding="utf-8")
            result = run(copy)
            if result.returncode == 0 or f"AssertionError: ('{scenario}'," not in result.stderr:
                raise RuntimeError(result.stderr or "Mutation survived")
            print(result.stderr.splitlines()[-1])
    run(root).check_returncode()
    print("Both mutations detected. Original checks passed before and after.")


if __name__ == "__main__":
    main()
