"""top_processes: validering, sortering, filtrering og afgrænsning. Ingen rigtige processer eller ventetid."""
import json
from types import SimpleNamespace

import pytest

from opsagent.tools import processes


def proc(pid, name, cpu, mem):
    return SimpleNamespace(info={"pid": pid, "name": name, "cpu_percent": cpu, "memory_percent": mem})


@pytest.fixture
def fake_psutil(monkeypatch):
    """Sæt state.procs til de processer, andet gennemløb skal se."""
    state = SimpleNamespace(procs=[], iter_calls=[], slept=[])

    def process_iter(attrs=None, ad_value=None):
        state.iter_calls.append({"attrs": attrs, "ad_value": ad_value})
        return iter(state.procs)

    monkeypatch.setattr(processes.psutil, "process_iter", process_iter)
    monkeypatch.setattr(processes.time, "sleep", lambda seconds: state.slept.append(seconds))
    return state


# --- Validering af input -------------------------------------------------

@pytest.mark.parametrize("n", [0, -1, processes.MAX_PROCESSES + 1])
def test_n_out_of_range(n, fake_psutil):
    with pytest.raises(ValueError, match="n must be between"):
        processes.top_processes(n)
    assert fake_psutil.iter_calls == [], "processer må ikke gennemløbes ved ugyldigt n"


@pytest.mark.parametrize("n", [1, processes.MAX_PROCESSES])
def test_n_boundaries_are_allowed(n, fake_psutil):
    processes.top_processes(n)


# --- Måling --------------------------------------------------------------

def test_measures_twice_with_sleep_between(fake_psutil):
    processes.top_processes()

    assert len(fake_psutil.iter_calls) == 2
    assert fake_psutil.slept == [processes.SAMPLE_SECONDS]


def test_second_pass_uses_ad_value_zero(fake_psutil):
    processes.top_processes()
    assert fake_psutil.iter_calls[1]["ad_value"] == 0.0


# --- Resultatet ----------------------------------------------------------

def test_sorted_by_cpu_descending(fake_psutil):
    fake_psutil.procs = [proc(1, "a", 5.0, 1.0), proc(2, "b", 80.0, 2.0), proc(3, "c", 20.0, 3.0)]

    result = processes.top_processes()
    assert [p["name"] for p in result] == ["b", "c", "a"]


def test_limited_to_n(fake_psutil):
    fake_psutil.procs = [proc(i, f"p{i}", float(i), 0.1) for i in range(1, 21)]

    result = processes.top_processes(3)
    assert [p["pid"] for p in result] == [20, 19, 18]


def test_zero_cpu_is_filtered_out(fake_psutil):
    fake_psutil.procs = [proc(1, "idle", 0.0, 50.0), proc(2, "busy", 10.0, 1.0)]

    assert [p["name"] for p in processes.top_processes()] == ["busy"]


def test_idle_machine_gives_empty_list(fake_psutil):
    fake_psutil.procs = [proc(1, "idle", 0.0, 1.0), proc(2, "idle2", 0.0, 1.0)]
    assert processes.top_processes() == []


def test_values_are_rounded(fake_psutil):
    fake_psutil.procs = [proc(1, "a", 12.3456, 1.98765)]

    assert processes.top_processes() == [
        {"pid": 1, "name": "a", "cpu_percent": 12.35, "memory_percent": 1.99}
    ]


def test_cpu_above_100_is_kept(fake_psutil):
    # Flere kerner: 100 svarer til én fuld kerne.
    fake_psutil.procs = [proc(1, "multi", 350.0, 4.0)]
    assert processes.top_processes()[0]["cpu_percent"] == 350.0


def test_result_is_json_serializable(fake_psutil):
    fake_psutil.procs = [proc(1, "a", 1.0, 1.0)]
    json.dumps(processes.top_processes())
