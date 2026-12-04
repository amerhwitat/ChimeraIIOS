# Chimera Mobile Flash Tool — safe Android update helper

This is a device inventory and signed Android OTA sideload helper, not a universal firmware flasher.

## Build and use
```bash
bash mobile/flash-tool/build-tool.sh
bash mobile/flash-tool/chimera-mobile-flash.sh devices
bash mobile/flash-tool/chimera-mobile-flash.sh inspect SERIAL
bash mobile/flash-tool/chimera-mobile-flash.sh verify OTA.zip PROFILE.json PUBLIC_KEY
bash mobile/flash-tool/chimera-mobile-flash.sh sideload SERIAL OTA.zip PROFILE.json PUBLIC_KEY SERIAL:MODEL
```

Profile contract:
```json
{
  "schema": "CHIMERA-ANDROID-OTA-PROFILE-1",
  "device": { "product": "exact-product-id", "model": "exact-model-string" },
  "update": {
    "method": "adb-sideload",
    "package_type": "ota-zip",
    "allow_sideload": true,
    "data_policy": "preserve"
  }
}
```

The helper checks the exact connected product/model, verifies the OTA's detached SHA-256 signature with the supplied trusted public key, requires two explicit confirmations, then delegates package validation and installation to Android recovery. Recovery must independently accept the manufacturer's OTA signature and anti-rollback policy. Back up contacts and files first using supported device/vendor tools; a preserve-data OTA does not guarantee third-party app-data migration.

No OEM authorization, bootloader-lock, FRP, Verified Boot, secure-boot, or signing bypass; no raw partition writes; no generic fastboot flash; no exploit use. Unsupported/locked devices require the owner's official vendor authorization process. Apple devices require Apple-supported signing and restore workflows and are outside this helper. The output bundle is a tool package, not a firmware image.
