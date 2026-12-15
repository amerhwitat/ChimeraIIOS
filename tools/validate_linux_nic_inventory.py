#!/usr/bin/env python3
import json
from pathlib import Path
root = Path(__file__).resolve().parents[1]
path = root / 'drivers/catalog/linux-upstream-nic-source-inventory.json'
data = json.loads(path.read_text(encoding='utf-8'))
assert data['schema'] == 'koronos-linux-nic-upstream-inventory/v1'
assert data['status'] == 'source-inventory-only-not-ported'
assert data['policy']['never_load_linux_kernel_modules_in_koronos'] is True
for group in ('ethernet_vendor_directories', 'wireless_vendor_directories', 'usb_driver_families'):
    entries = data[group]
    assert entries and len({entry['path'] for entry in entries}) == len(entries), group
    for entry in entries:
        assert entry['url'].startswith('https://github.com/torvalds/linux/'), entry
        assert entry['status'] == 'inventory-only', entry
print('Linux NIC upstream inventory: PASS (source inventory only; no native ports claimed)')
