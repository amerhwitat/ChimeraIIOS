# Chimera II Mobile Device Profiles

The checked-in MediaTek, Qualcomm, Samsung and reference AArch64 JSON files are
**hardware-family templates**, not exact device profiles. They do not match
arbitrary phones and cannot authorize flashing.

A flash-capable profile must define exact manufacturer, model, device, SoC or
board identifiers, architecture, boot protocol, signed-image requirements,
rollback metadata, and explicit partition mappings with image SHA-256 values.
The builder refuses to generate a device package until the connected phone
matches explicit manufacturer + model + device + architecture fields.

No FRP, Activation Lock, MDM, carrier-lock, OEM authorization, Secure Boot, or
Verified Boot bypasses are implemented. Generic partition writes are disabled.
Destructive writes require an exact serial, verified images, owner authorization,
and an officially unlocked bootloader.
