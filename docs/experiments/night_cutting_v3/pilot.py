"""Serial experiment supervisor. No data from competitors or closed runs."""
import argparse
import json
import os
import platform
import random
import statistics
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ARMS = ("baseline", "best_of_k", "h01", "h02", "no_hops", "no_hints", "exchange_only", "combined",
        "no_exchange", "no_deletion")
FAMILIES = ("dense", "blockers", "premium", "tempered", "quota")
GEOMETRIES = (1709, 1987, 2683, 3121)


def native_usage(proc):
    """Read CPU and peak working set from the child process handle, even at a watchdog cutoff."""
    if os.name != "nt":
        return {}
    import ctypes
    from ctypes import wintypes

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
    times = [wintypes.FILETIME() for _ in range(4)]
    out = {}
    if k.GetProcessTimes(int(proc._handle), *(ctypes.byref(x) for x in times)):
        out["observed_process_cpu_s"] = sum((t.dwHighDateTime << 32) | t.dwLowDateTime for t in times[2:]) / 1e7
    class Memory(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD), ("peak", ctypes.c_size_t),
                    ("rest", ctypes.c_size_t * 7)]
    value = Memory()
    value.cb = ctypes.sizeof(value)
    read = ctypes.WinDLL("psapi", use_last_error=True).GetProcessMemoryInfo
    read.argtypes = [wintypes.HANDLE, ctypes.POINTER(Memory), wintypes.DWORD]
    if read(int(proc._handle), ctypes.byref(value), value.cb):
        out["observed_peak_mib"] = value.peak / 2**20
    return out


def summarize(rows):
    groups = defaultdict(dict)
    for row in rows:
        groups[row["family"], row["geometry_seed"], row["solver_seed"]][row["arm"]] = row
    differences = defaultdict(lambda: defaultdict(list))
    for (family, geom, _), arms in groups.items():
        base = arms.get("baseline")
        if base is None or "area_mm2" not in base:
            continue
        for arm, row in arms.items():
            if "area_mm2" in row:
                differences[arm][(family, geom)].append((row["area_mm2"] - base["area_mm2"]) * 100 / base["total_mm2"])
    stats = {}
    for arm, by_geom in differences.items():
        families = defaultdict(list)
        for (family, _), values in by_geom.items():
            families[family].append(statistics.mean(values))
        paired = [v for family in families.values() for v in family]
        rnd = random.Random(4081)
        draws = sorted(statistics.median([v for family in families.values() for v in rnd.choices(family, k=len(family))])
                       for _ in range(10000))
        stats[arm] = {"geometries": len(by_geom), "median_delta_pp": statistics.median(paired),
                      "worst_delta_pp": min(paired), "family_median_pp": {f: statistics.median(v) for f, v in families.items()},
                      "bootstrap95_pp": [draws[249], draws[9749]],
                      "wins_ties_losses": [sum(v > 0 for v in paired), sum(v == 0 for v in paired), sum(v < 0 for v in paired)]}
    return stats


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["functional", "strict"], required=True)
    p.add_argument("--seconds", type=int, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--geometry-seeds", type=int, nargs="+", default=[1709])
    p.add_argument("--solver-seeds", type=int, nargs="+", default=[17])
    p.add_argument("--families", choices=FAMILIES, nargs="+", default=FAMILIES)
    p.add_argument("--arms", choices=ARMS, nargs="+", default=ARMS)
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    config = {"machine": platform.platform(), "cpu": platform.processor(), "python": sys.version,
        "logical_cpus": os.cpu_count(), "git_sha": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,
        text=True).strip(), "mode": args.mode, "seconds": args.seconds, "permutation_seed": 8811,
        "geometry_seeds": args.geometry_seeds, "solver_seeds": args.solver_seeds, "families": args.families,
        "arms": args.arms, "startup_in_deadline": args.mode == "strict", "parallelism": 1}
    (args.output / "run.json").write_text(json.dumps(config, indent=2), "utf8")
    if args.mode == "functional":
        from worker import trial
    rows = []
    for index, (family, geometry_seed, solver_seed) in enumerate(
            (f, g, s) for f in args.families for g in args.geometry_seeds for s in args.solver_seeds):
        arms = list(args.arms)
        if index % 2:
            arms.reverse()
        for arm in arms:
            case = dict(family=family, geometry_seed=geometry_seed, solver_seed=solver_seed, permutation_seed=8811,
                        arm=arm, seconds=args.seconds, mode=args.mode)
            path = args.output / f"{family}-{geometry_seed}-{solver_seed}-{arm}.json"
            started = time.monotonic()
            if args.mode == "functional":
                row = trial(case, path, started)
            else:
                proc = subprocess.Popen([sys.executable, "-X", "utf8", str(HERE / "worker.py"), json.dumps(case),
                                         str(path.resolve()), str(started)], cwd=ROOT)
                usage = {}
                while proc.poll() is None and time.monotonic() < started + args.seconds:
                    for key, value in native_usage(proc).items():
                        usage[key] = max(usage.get(key, 0), value)
                    try:
                        proc.wait(timeout=max(.001, min(.20, started + args.seconds - time.monotonic())))
                    except subprocess.TimeoutExpired:
                        pass
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
                    reason = "watchdog_deadline"
                else:
                    reason = "finished" if proc.returncode == 0 else "process_failed"
                for key, value in native_usage(proc).items():
                    usage[key] = max(usage.get(key, 0), value)
                row = json.loads(path.read_text("utf8")) if path.exists() else case | {"stop": "no_saved_checkpoint"}
                row.update(usage)
                row.update(supervisor_stop=reason, exit_code=proc.returncode, end_to_end_s=round(time.monotonic()-started, 6))
                path.write_text(json.dumps(row, ensure_ascii=False), "utf8")
            print(f"{family}/{geometry_seed}/{solver_seed} {arm} {row.get('area_mm2')} {row.get('stop')}", flush=True)
            rows.append(row)
    summary = {"decision": "NO_PROMOTION", "cases": len(rows), "mode": args.mode,
        "distinct_geometry_hashes": len({r["geometry_sha256"] for r in rows if "geometry_sha256" in r}),
        "missing_results": sum("area_mm2" not in r for r in rows),
        "watchdog_stops": sum(r.get("supervisor_stop") == "watchdog_deadline" for r in rows),
        "paired": summarize(rows)}
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2), "utf8")


if __name__ == "__main__":
    main()
