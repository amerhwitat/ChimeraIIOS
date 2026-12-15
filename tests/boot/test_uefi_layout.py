from pathlib import Path

ROOT = Path(__file__).parents[2]


def test_spitfire_uefi_is_a_real_grub_chainloader():
    source = (ROOT / "boot/spitfire/sfu_uefi.c").read_text()
    build = (ROOT / "boot/spitfire/build-spitfire-uefi.sh").read_text()
    readme = (ROOT / "boot/spitfire/efi/README.md").read_text()
    assert "BootServices->LoadImage" in source
    assert "BootServices->StartImage" in source
    assert "EFI/CHIMERA/grubx64.efi" in readme
    assert "efi-app-x86_64" in build
    assert "ExitBootServices" in readme
    assert "EFI_ABORTED" in source


def test_spitfire_uefi_does_not_claim_direct_elf_handoff():
    source = (ROOT / "boot/spitfire/sfu_uefi.c").read_text()
    assert "koronos.elf" not in source
    assert "CHM_EFI_GRUB_PATH" in source
