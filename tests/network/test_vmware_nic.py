"""Tests for the VMware host helper's explicit NIC definition.

The helper is executed for real; it only writes a .vmx file and never starts a
virtual machine. This proves the generated guest has an explicit, inspectable
NIC adapter instead of relying on a VMware default.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "tools" / "vmware" / "chimera-vmware.sh"


def run_helper(tmp_path: Path, **overrides: str) -> subprocess.CompletedProcess:
    iso = tmp_path / "dummy.iso"
    iso.write_bytes(b"test iso")
    env = os.environ.copy()
    env.update(
        {
            "CHIMERA_ISO": str(iso),
            "CHIMERA_VMWARE_DIR": str(tmp_path / "vmware"),
            "CHIMERA_VMX": str(tmp_path / "vmware" / "chimera.vmx"),
            "CHIMERA_VMDK": str(tmp_path / "vmware" / "chimera.vmdk"),
            "CHIMERA_NVRAM": str(tmp_path / "vmware" / "chimera.nvram"),
        }
    )
    env.update(overrides)
    return subprocess.run(
        ["bash", str(SCRIPT)],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        env=env,
    )


def test_default_vmware_nic_is_vmxnet3(tmp_path):
    result = run_helper(tmp_path)
    assert result.returncode == 0, result.stdout

    vmx = (tmp_path / "vmware" / "chimera.vmx").read_text(encoding="utf-8")
    assert 'ethernet0.present = "TRUE"' in vmx
    assert 'ethernet0.virtualDev = "vmxnet3"' in vmx
    assert 'ethernet0.connectionType = "nat"' in vmx
    assert 'ethernet0.startConnected = "TRUE"' in vmx
    assert "vmxnet3" in result.stdout


def test_vmware_nic_can_be_e1000e(tmp_path):
    result = run_helper(tmp_path, CHIMERA_VM_NIC="e1000e")
    assert result.returncode == 0, result.stdout

    vmx = (tmp_path / "vmware" / "chimera.vmx").read_text(encoding="utf-8")
    assert 'ethernet0.virtualDev = "e1000e"' in vmx


def test_vmware_nic_can_be_e1000(tmp_path):
    result = run_helper(tmp_path, CHIMERA_VM_NIC="e1000")
    assert result.returncode == 0, result.stdout
    vmx = (tmp_path / "vmware" / "chimera.vmx").read_text(encoding="utf-8")
    assert 'ethernet0.virtualDev = "e1000"' in vmx


def test_unknown_vmware_nic_is_refused(tmp_path):
    result = run_helper(tmp_path, CHIMERA_VM_NIC="rtl8139")
    assert result.returncode == 2
    assert "CHIMERA_VM_NIC must be vmxnet3, e1000e or e1000" in result.stdout


def test_vmware_nic_connection_is_configurable(tmp_path):
    result = run_helper(tmp_path, CHIMERA_VM_NIC_CONNECTION="bridged")
    assert result.returncode == 0, result.stdout
    vmx = (tmp_path / "vmware" / "chimera.vmx").read_text(encoding="utf-8")
    assert 'ethernet0.connectionType = "bridged"' in vmx
