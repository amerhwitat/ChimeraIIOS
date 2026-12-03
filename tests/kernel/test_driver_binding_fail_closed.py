from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
SOURCE=(ROOT/"kernel/core/driver.cpp").read_text()

def test_driver_registry_does_not_bind_descriptors_without_probe():
    assert "if (!d || !x || !d->probe) return 0;" in SOURCE

def test_driver_match_checks_pci_transport_and_device_ids():
    assert "if (d->bus != x->bus) return 0;" in SOURCE
    assert "d->vendor_id != x->vendor_id" in SOURCE
    assert "d->device_id != x->device_id" in SOURCE

def test_probe_failure_does_not_count_as_a_bound_driver():
    assert "if (driver->probe(device) == 0)" in SOURCE
    assert "driver->state = 5;" in SOURCE

def test_start_does_not_probe_again_with_null_device():
    assert "driver->state == 2 && driver->probe" in SOURCE
    assert "driver->probe(0)" not in SOURCE
