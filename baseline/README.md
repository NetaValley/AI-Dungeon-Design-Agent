# U0-HW-11 baseline reproduction

From the project root, run:

```powershell
python measure_baseline.py
```

The script specifies the exact configurations, regenerates per-case JSON and text traces, and writes [summary.csv](summary.csv) and [selected_traces.md](selected_traces.md). Each command below runs the same case independently. Use the script to refresh the entire evidence set together.

```powershell
python architect.py --case supported --seed 42 --steps 400 --grid-size 9 --output baseline/supported-seed42.json --trace baseline/supported-seed42.txt
python architect.py --case supported --seed 7 --steps 400 --grid-size 9 --output baseline/supported-seed7.json --trace baseline/supported-seed7.txt
python architect.py --case blocked --seed 42 --steps 400 --grid-size 9 --output baseline/blocked-seed42.json --trace baseline/blocked-seed42.txt
python architect.py --case impossible --seed 42 --steps 400 --grid-size 9 --output baseline/impossible-case.json --trace baseline/impossible-case.txt
python architect.py --case unsupported --seed 42 --steps 400 --grid-size 9 --output baseline/unsupported-case.json --trace baseline/unsupported-case.txt
```

The last two commands are expected to exit with codes 1 and 2 respectively. The measurements were taken with Python 3.14.7. Runtime measures input validation, generation, and search through result construction. Disk writes are outside the timer. Evaluations include the initial observation and each uncached candidate. An absent score or playability metric means validation prevented search.
