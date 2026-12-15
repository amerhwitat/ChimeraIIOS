#include "sfu_uefi.h"
#define CHM_EFI_GRUB_PATH L"\\EFI\\CHIMERA\\grubx64.efi"

static VOID chm_report(EFI_SYSTEM_TABLE *st, CHAR16 *message, EFI_STATUS status) {
    if (st && st->ConOut) {
        st->ConOut->OutputString(st->ConOut, message);
        Print(L" (status %r)\r\n", status);
        Print(L"created by Amer Abdullah Suleiman Hwitat  - عامر الحويطات - Amman 11814/Jordan for support contact amer.hwitat@proton.me\r\n");
    }
}

/* Firmware -> Spit Fire -> GRUB 2 -> Jasper/GRUB policy -> Koronos.
   GRUB owns filesystem, Secure Boot, Multiboot2 and kernel memory handoff. */
EFI_STATUS EFIAPI efi_main(EFI_HANDLE image, EFI_SYSTEM_TABLE *st) {
    EFI_STATUS status;
    EFI_LOADED_IMAGE *loaded_image = NULL;
    EFI_DEVICE_PATH *grub_path = NULL;
    EFI_HANDLE grub_image = NULL;
    UINTN exit_data_size = 0;
    CHAR16 *exit_data = NULL;

    InitializeLib(image, st);
    if (!st || !st->BootServices || !st->ConOut) return EFI_INVALID_PARAMETER;
    Print(L"Spit Fire UEFI bootstrap\r\nPreparing GRUB 2 firmware handoff...\r\n");
    Print(L"Target: %s\r\n", CHM_EFI_GRUB_PATH);

    status = uefi_call_wrapper(st->BootServices->HandleProtocol, 3,
                               image, &LoadedImageProtocol, (VOID **)&loaded_image);
    if (EFI_ERROR(status) || !loaded_image || !loaded_image->DeviceHandle) {
        chm_report(st, L"Spit Fire: cannot identify the boot volume", status);
        return EFI_ERROR(status) ? status : EFI_NOT_FOUND;
    }
    grub_path = FileDevicePath(loaded_image->DeviceHandle, (CHAR16 *)CHM_EFI_GRUB_PATH);
    if (!grub_path) {
        chm_report(st, L"Spit Fire: cannot construct GRUB device path", EFI_OUT_OF_RESOURCES);
        return EFI_OUT_OF_RESOURCES;
    }
    status = uefi_call_wrapper(st->BootServices->LoadImage, 6,
                               FALSE, image, grub_path, NULL, 0, &grub_image);
    uefi_call_wrapper(st->BootServices->FreePool, 1, grub_path);
    if (EFI_ERROR(status) || !grub_image) {
        chm_report(st, L"Spit Fire: GRUB 2 EFI image could not be loaded", status);
        return EFI_ERROR(status) ? status : EFI_LOAD_ERROR;
    }
    Print(L"GRUB 2 loaded; transferring firmware control.\r\n");
    status = uefi_call_wrapper(st->BootServices->StartImage, 3,
                               grub_image, &exit_data_size, &exit_data);
    if (exit_data) uefi_call_wrapper(st->BootServices->FreePool, 1, exit_data);
    chm_report(st, L"Spit Fire: GRUB returned instead of continuing boot", status);
    return EFI_ERROR(status) ? status : EFI_ABORTED;
}
