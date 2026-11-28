"""One serial experiment worker. Import cost belongs to strict trial deadlines."""
import ctypes
import hashlib
import importlib.util
import json
import math
import os
import sys
import time
from pathlib import Path

for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "1"


def pin_one_core():
    if os.name == "nt":
        from ctypes import wintypes

        k = ctypes.WinDLL("kernel32", use_last_error=True)
        process = k.GetCurrentProcess()
        mask, system = ctypes.c_size_t(), ctypes.c_size_t()
        k.GetProcessAffinityMask.argtypes = [wintypes.HANDLE, ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(ctypes.c_size_t)]
        k.SetProcessAffinityMask.argtypes = [wintypes.HANDLE, ctypes.c_size_t]
        if not k.GetProcessAffinityMask(process, ctypes.byref(mask), ctypes.byref(system)):
            raise ctypes.WinError(ctypes.get_last_error())
        affinity = mask.value & -mask.value
        if not k.SetProcessAffinityMask(process, affinity):
            raise ctypes.WinError(ctypes.get_last_error())
        return affinity.bit_length() - 1
    core = min(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {core})
    return core


def peak_mib():
    if os.name == "nt":
        from ctypes import wintypes

        class Memory(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
                (n, ctypes.c_size_t) for n in ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                 "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage", "PagefileUsage",
                 "PeakPagefileUsage")]
        value = Memory()
        value.cb = ctypes.sizeof(value)
        api = ctypes.WinDLL("psapi", use_last_error=True).GetProcessMemoryInfo
        api.argtypes = [wintypes.HANDLE, ctypes.POINTER(Memory), wintypes.DWORD]
        if not api(ctypes.c_void_p(-1), ctypes.byref(value), value.cb):
            raise ctypes.WinError(ctypes.get_last_error())
        return value.PeakWorkingSetSize / 2**20
    import resource
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


CORE = pin_one_core()
from instances import geometry_digest, instance  # noqa: E402

from glassflow.modules.cutting.engine import CuttingEngine  # noqa: E402
from glassflow.modules.cutting.scenarios import canonical_candidate  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
VALIDATOR = ROOT / "inputs/PACK_for_teams/1_ostatki/validate.py"
spec = importlib.util.spec_from_file_location("official_geometry_validator", VALIDATOR)
official = importlib.util.module_from_spec(spec)
spec.loader.exec_module(official)


def official_check(data, plan):
    stock = [{"remnant_id": r.remnant_id, "material_id": r.material_id, "длина_мм": str(r.dimensions.length_mm),
              "ширина_мм": str(r.dimensions.width_mm), "дефект": str(int(r.defect))} for r in data.remnants]
    demand = [{"part_id": p.part_id, "material_id": p.material_id, "длина_мм": str(p.dimensions.length_mm),
               "ширина_мм": str(p.dimensions.width_mm), "премиум": str(int(p.premium))} for p in data.parts]
    materials = [{"material_id": m.material_id, "закалённое": str(int(m.tempered))} for m in data.materials]
    placements = [{k: str(v) if v is not None else "" for k, v in p.model_dump().items()} for p in plan.placements]
    _, _, ok, bad = official.check(stock, demand, placements, materials)
    assert not bad and set(ok) == {p.part_id for p in plan.placements if p.remnant_id != "NEW"}, bad
    return len(bad)


def trial(config, output, started):
    cpu_start = time.process_time() if config["mode"] == "functional" else 0
    data = instance(config["family"], config["geometry_seed"], config["solver_seed"], config["permutation_seed"])
    if config["mode"] == "functional":
        started = time.monotonic()
    total = config["seconds"]
    deadline = started + total
    # In strict trials include imports and a small window to flush the final verified checkpoint.
    search_end = deadline - (min(.4, total * .05) if config["mode"] == "strict" else 0)
    arm = config["arm"]
    active = {"study": None, "stage": "baseline", "end": search_end}
    study_class = None
    if arm not in {"baseline", "best_of_k"}:
        from operators import Study
        study_class = Study
    record = {**config, "geometry_sha256": geometry_digest(data), "stock": len(data.remnants), "parts": len(data.parts),
        "one_core": CORE, "startup_seconds": round(time.monotonic() - started, 6), "trajectory": [],
        "official_validator_sha256": hashlib.sha256(VALIDATOR.read_bytes()).hexdigest()}
    def save():
        tmp = output.with_suffix(".tmp")
        tmp.write_text(json.dumps(record, ensure_ascii=False), "utf8")
        tmp.replace(output)

    def publish(plan, stage):
        checked = canonical_candidate(data, plan)
        if checked is None:
            return
        metric = checked.metrics
        key = (metric.covered_area_mm2, metric.fully_covered_orders)
        if record["trajectory"] and key <= tuple(record["trajectory"][-1][2:]):
            return
        error_count = official_check(data, checked)
        record["trajectory"].append((round(time.monotonic() - started, 6), stage, *key))
        record.update(invalid=error_count, missing=metric.missing, free=metric.free_original_remnants,
                      area_mm2=key[0], orders=key[1], value_tg=metric.replacement_value_tg,
                      total_mm2=metric.total_area_mm2, coverage_percent=metric.coverage_percent,
                      placements=[p.model_dump(mode="json") for p in checked.placements],
                      time_to_first_valid=record["trajectory"][0][0], stop="checkpoint",
                      last_valid_cpu_s=round(time.process_time()-cpu_start, 6), last_valid_peak_mib=round(peak_mib(), 3))
        save()

    class Callback:
        def cancelled(self):
            return time.monotonic() >= active["end"]
        def progress(self, stage, completed, count):
            pass
        def incumbent(self, plan):
            checked = canonical_candidate(data, plan)
            if checked is None:
                return
            if study_class is not None:
                if active["study"] is None:
                    active["study"] = study_class(data, checked)
                    active["study"].on_improvement = publish
                else:
                    active["study"].observe(checked, active["stage"])
            publish(checked, active["stage"])

    callback = Callback()
    def run_existing(phase_end, seed):
        task = data.model_copy(deep=True)
        task.config.seed = seed
        task.config.profile = "quick" if config["mode"] == "functional" else "extended"
        task.config.time_limit_seconds = max(1, math.floor(phase_end - time.monotonic()))
        active["end"] = phase_end
        result = CuttingEngine().solve(task, callback)
        callback.incumbent(result)
        record.setdefault("native_stops", []).append(result.stop_reason)

    remaining = max(0.0, search_end - time.monotonic())
    first = time.monotonic()
    def at(fraction):
        return first + remaining * fraction
    if arm == "baseline":
        run_existing(search_end, data.config.seed)
    elif arm in {"best_of_k", "exchange_only"}:
        run_existing(at(.45), data.config.seed)
        active["stage"] = "second_seed"
        run_existing(at(.9) if arm == "exchange_only" else search_end, data.config.seed + 1)
        if arm == "exchange_only" and active["study"] is not None:
            active["study"].exchange(search_end)
    else:
        run_existing(at(.40), data.config.seed)
        study = active["study"]
        if study is not None:
            if arm == "h01":
                study.h01(search_end)
            elif arm in {"h02", "no_hops", "no_hints"}:
                study.h02(search_end, hops=0 if arm == "no_hops" else 2, hints=arm != "no_hints")
            elif arm in {"combined", "no_exchange", "no_deletion"}:
                study.h01(at(.63))
                publish(study.best, "H01")
                study.h02(at(.86) if arm != "no_exchange" else search_end)
                publish(study.best, "H02")
                if arm != "no_exchange":
                    study.exchange(search_end, deletion=arm != "no_deletion")
            else:
                raise ValueError(arm)
    study = active["study"]
    if study is not None:
        publish(study.best, arm)
        record.update(operator_counts=dict(study.stats), patterns=sum(map(len, study.pool.values())))
    record.update(wall_seconds=round(time.monotonic() - started, 6), cpu_process_seconds=round(time.process_time() - cpu_start, 6),
                  peak_mib=round(peak_mib(), 3), stop="completed" if record["trajectory"] else "no_valid_incumbent")
    save()
    return record


if __name__ == "__main__":
    trial(json.loads(sys.argv[1]), Path(sys.argv[2]), float(sys.argv[3]))
