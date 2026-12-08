"""check_disk: filtrering af filsystemer og omregning til GB. Den rigtige disk læses aldrig."""
from types import SimpleNamespace

import pytest

from opsagent.tools import disk

GB = 1_000_000_000


def partition(mountpoint, fstype):
    return SimpleNamespace(mountpoint=mountpoint, fstype=fstype)


def usage(total, used, free, percent):
    return SimpleNamespace(total=total, used=used, free=free, percent=percent)


@pytest.fixture
def fake_psutil(monkeypatch):
    """Sæt partitions og usages, før check_disk() kaldes."""
    state = SimpleNamespace(partitions=[], usages={}, asked=[])

    def disk_usage(mountpoint):
        state.asked.append(mountpoint)
        return state.usages[mountpoint]

    monkeypatch.setattr(disk.psutil, "disk_partitions", lambda *a, **k: state.partitions)
    monkeypatch.setattr(disk.psutil, "disk_usage", disk_usage)
    return state


def test_one_disk_converted_to_gb(fake_psutil):
    fake_psutil.partitions = [partition("/", "ext4")]
    fake_psutil.usages = {"/": usage(total=100 * GB, used=40 * GB, free=60 * GB, percent=40.0)}

    assert disk.check_disk() == [{
        "mountpoint": "/",
        "total_gb": 100.0,
        "used_gb": 40.0,
        "free_gb": 60.0,
        "percent": 40.0,
    }]


def test_values_are_rounded_to_two_decimals(fake_psutil):
    fake_psutil.partitions = [partition("/", "ext4")]
    fake_psutil.usages = {"/": usage(total=1_234_567_891, used=123_456_789, free=1_111_111_102, percent=10.123)}

    result = disk.check_disk()[0]
    assert result["total_gb"] == 1.23
    assert result["used_gb"] == 0.12
    assert result["free_gb"] == 1.11
    assert result["percent"] == 10.12


@pytest.mark.parametrize("fstype", ["squashfs", "tmpfs", "overlay"])
def test_blocked_fstypes_are_skipped(fstype, fake_psutil):
    fake_psutil.partitions = [partition("/", "ext4"), partition("/snap/x", fstype)]
    fake_psutil.usages = {"/": usage(10 * GB, 5 * GB, 5 * GB, 50.0)}

    result = disk.check_disk()
    assert [d["mountpoint"] for d in result] == ["/"]
    assert "/snap/x" not in fake_psutil.asked, "disk_usage må ikke kaldes for et filsystem, der er sorteret fra"


def test_several_disks_keep_order(fake_psutil):
    fake_psutil.partitions = [partition("/", "ext4"), partition("/boot/efi", "vfat"), partition("/data", "xfs")]
    fake_psutil.usages = {
        "/": usage(10 * GB, 1 * GB, 9 * GB, 10.0),
        "/boot/efi": usage(1 * GB, 0, 1 * GB, 0.0),
        "/data": usage(20 * GB, 19 * GB, 1 * GB, 95.0),
    }

    assert [d["mountpoint"] for d in disk.check_disk()] == ["/", "/boot/efi", "/data"]


def test_no_partitions_gives_empty_list(fake_psutil):
    assert disk.check_disk() == []


def test_result_is_json_serializable(fake_psutil):
    # run_tools sender resultatet gennem json.dumps.
    import json

    fake_psutil.partitions = [partition("/", "ext4")]
    fake_psutil.usages = {"/": usage(10 * GB, 5 * GB, 5 * GB, 50.0)}
    json.dumps(disk.check_disk())
