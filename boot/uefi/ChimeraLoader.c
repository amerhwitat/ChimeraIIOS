/* Chimera UEFI boot manager: enumerate firmware BootOrder and chain-load
 * selected EFI applications without rewriting or reordering firmware entries. */
#include <efi.h>
#include <efilib.h>

#define CHM_MAX_BOOT_OPTIONS 9
#define CHM_LOAD_OPTION_ACTIVE 0x00000001u

typedef struct {
  UINT32 Attributes;
  UINT16 FilePathListLength;
  /* Followed by CHAR16 Description[], EFI_DEVICE_PATH_PROTOCOL[], OptionalData[] */
} CHM_EFI_LOAD_OPTION;

typedef struct {
  UINT16 Number;
  CHAR16 *Description;
  EFI_DEVICE_PATH_PROTOCOL *FilePath;
  VOID *Allocation;
} CHM_BOOT_ENTRY;

static EFI_GUID ChmGlobalVariableGuid =
  {0x8be4df61,0x93ca,0x11d2,{0xaa,0x0d,0x00,0xe0,0x98,0x03,0x2b,0x8c}};

static EFI_STATUS read_boot_order(UINT16 **Order, UINTN *Count) {
  EFI_STATUS Status;
  UINTN Size = 0;
  *Order = NULL; *Count = 0;
  Status = uefi_call_wrapper(RT->GetVariable, 5, L"BootOrder",
      &ChmGlobalVariableGuid, NULL, &Size, NULL);
  if (Status != EFI_BUFFER_TOO_SMALL || Size < sizeof(UINT16) ||
      (Size % sizeof(UINT16)) != 0) return EFI_NOT_FOUND;
  Status = uefi_call_wrapper(BS->AllocatePool, 3, EfiLoaderData, Size, (VOID **)Order);
  if (EFI_ERROR(Status)) return Status;
  Status = uefi_call_wrapper(RT->GetVariable, 5, L"BootOrder",
      &ChmGlobalVariableGuid, NULL, &Size, *Order);
  if (EFI_ERROR(Status)) {
    uefi_call_wrapper(BS->FreePool, 1, *Order); *Order = NULL; return Status;
  }
  *Count = Size / sizeof(UINT16);
  return EFI_SUCCESS;
}

static EFI_STATUS read_boot_entry(UINT16 Number, CHM_BOOT_ENTRY *Entry) {
  CHAR16 Name[9] = L"Boot0000";
  UINTN Size = 0, DescChars = 0, Remaining;
  UINT8 *Buffer = NULL, *Cursor;
  CHM_EFI_LOAD_OPTION *Option;
  EFI_STATUS Status;
  Entry->Allocation = NULL; Entry->Description = NULL; Entry->FilePath = NULL;
  Name[4] = L"0123456789ABCDEF"[(Number >> 12) & 15];
  Name[5] = L"0123456789ABCDEF"[(Number >> 8) & 15];
  Name[6] = L"0123456789ABCDEF"[(Number >> 4) & 15];
  Name[7] = L"0123456789ABCDEF"[Number & 15];
  Status = uefi_call_wrapper(RT->GetVariable, 5, Name,
      &ChmGlobalVariableGuid, NULL, &Size, NULL);
  if (Status != EFI_BUFFER_TOO_SMALL || Size < sizeof(CHM_EFI_LOAD_OPTION) + sizeof(CHAR16))
    return EFI_NOT_FOUND;
  Status = uefi_call_wrapper(BS->AllocatePool, 3, EfiLoaderData, Size, (VOID **)&Buffer);
  if (EFI_ERROR(Status)) return Status;
  Status = uefi_call_wrapper(RT->GetVariable, 5, Name,
      &ChmGlobalVariableGuid, NULL, &Size, Buffer);
  if (EFI_ERROR(Status)) { uefi_call_wrapper(BS->FreePool, 1, Buffer); return Status; }
  Option = (CHM_EFI_LOAD_OPTION *)Buffer;
  if (!(Option->Attributes & CHM_LOAD_OPTION_ACTIVE)) {
    uefi_call_wrapper(BS->FreePool, 1, Buffer); return EFI_NOT_FOUND;
  }
  Cursor = Buffer + sizeof(CHM_EFI_LOAD_OPTION);
  Remaining = Size - sizeof(CHM_EFI_LOAD_OPTION);
  while (Remaining >= sizeof(CHAR16)) {
    if (*(CHAR16 *)Cursor == 0) break;
    Cursor += sizeof(CHAR16); Remaining -= sizeof(CHAR16); DescChars++;
  }
  if (Remaining < sizeof(CHAR16)) {
    uefi_call_wrapper(BS->FreePool, 1, Buffer); return EFI_COMPROMISED_DATA;
  }
  Entry->Description = (CHAR16 *)(Buffer + sizeof(CHM_EFI_LOAD_OPTION));
  Cursor += sizeof(CHAR16); Remaining -= sizeof(CHAR16);
  if (Option->FilePathListLength == 0 || Option->FilePathListLength > Remaining) {
    uefi_call_wrapper(BS->FreePool, 1, Buffer); return EFI_COMPROMISED_DATA;
  }
  Entry->Number = Number;
  Entry->FilePath = (EFI_DEVICE_PATH_PROTOCOL *)Cursor;
  Entry->Allocation = Buffer;
  return EFI_SUCCESS;
}

static EFI_STATUS choose_and_start_firmware_os(EFI_HANDLE ImageHandle) {
  UINT16 *Order = NULL;
  UINTN Count = 0, I, Used = 0;
  CHM_BOOT_ENTRY Entries[CHM_MAX_BOOT_OPTIONS];
  EFI_INPUT_KEY Key;
  UINTN EventIndex;
  EFI_STATUS Status;
  for (I=0; I<CHM_MAX_BOOT_OPTIONS; ++I) Entries[I].Allocation = NULL;
  Status = read_boot_order(&Order, &Count);
  if (EFI_ERROR(Status)) return Status;
  Print(L"\r\nExisting firmware boot entries (BootOrder):\r\n");
  for (I=0; I<Count && Used<CHM_MAX_BOOT_OPTIONS; ++I) {
    CHM_BOOT_ENTRY Candidate;
    if (!EFI_ERROR(read_boot_entry(Order[I], &Candidate))) {
      Entries[Used] = Candidate;
      Print(L"  [%d] %s (Boot%04x)\r\n", (UINT32)(Used+1),
            Candidate.Description, Candidate.Number);
      Used++;
    }
  }
  uefi_call_wrapper(BS->FreePool, 1, Order);
  if (Used == 0) return EFI_NOT_FOUND;
  Print(L"Select an existing OS/EFI loader (1-%d), or press Enter to continue Chimera: ",
        (UINT32)Used);
  Status = uefi_call_wrapper(BS->WaitForEvent, 3, 1, &ST->ConIn->WaitForKey, &EventIndex);
  if (!EFI_ERROR(Status))
    Status = uefi_call_wrapper(ST->ConIn->ReadKeyStroke, 2, ST->ConIn, &Key);
  if (!EFI_ERROR(Status) && Key.UnicodeChar >= L'1' &&
      Key.UnicodeChar <= (CHAR16)(L'0' + Used)) {
    UINTN Selected = (UINTN)(Key.UnicodeChar - L'1');
    EFI_HANDLE Child = NULL;
    CHM_BOOT_ENTRY *Entry = &Entries[Selected];
    Print(L"\r\nChain-loading %s...\r\n", Entry->Description);
    Status = uefi_call_wrapper(BS->LoadImage, 6, FALSE, ImageHandle,
        Entry->FilePath, NULL, 0, &Child);
    if (!EFI_ERROR(Status))
      Status = uefi_call_wrapper(BS->StartImage, 3, Child, NULL, NULL);
    if (EFI_ERROR(Status)) Print(L"Selected loader returned error: %r\r\n", Status);
  } else {
    Status = EFI_ABORTED;
    Print(L"\r\nContinuing Chimera boot path.\r\n");
  }
  for (I=0; I<Used; ++I)
    if (Entries[I].Allocation) uefi_call_wrapper(BS->FreePool, 1, Entries[I].Allocation);
  return Status;
}

EFI_STATUS EFIAPI efi_main(EFI_HANDLE image, EFI_SYSTEM_TABLE *st) {
  InitializeLib(image, st);
  Print(L"\r\nChimera II OS — Aurora UEFI Boot Manager\r\n");
  Print(L"Firmware: UEFI\r\n");
  if (st->FirmwareVendor) Print(L"Firmware vendor: %s\r\n", st->FirmwareVendor);
  Print(L"Firmware revision: %u\r\n", st->FirmwareRevision);
  Print(L"Existing OS discovery reads BootOrder/Boot#### only; firmware variables are not modified.\r\n");
  Print(L"Secure Boot policy is inherited; no firmware security bypass is performed.\r\n");
  Print(L"[C] Continue Chimera  [R] Recovery  [D] Diagnostics\r\n");
  (void)choose_and_start_firmware_os(image);
  Print(L"\r\nChimera boot handoff is not yet implemented in this loader build.\r\n");
  return EFI_SUCCESS;
}
