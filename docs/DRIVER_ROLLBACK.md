# Driver rollback and safe replacement

The Driver Manager must retain a last-known-good package and binding snapshot per device. Before replacing a driver it stages the candidate, verifies exact hardware IDs, signature/hash, license, ABI, dependencies and test evidence, and records the existing working binding.

## User experience
For each device show: detected hardware ID, current driver/version, proposed driver/version, source and license, evidence grade, test results, required reboot, known-good version, and rollback availability. Offer **Install for this device**, **Keep current driver**, and **Roll back to previous driver**. Each action requires explicit per-device confirmation.

## Transaction
1. Snapshot current binding and immutable package metadata.
2. Verify candidate and stage it without changing the active binding.
3. Ask for explicit approval.
4. Ask an authorized native adapter to switch at a safe device/reboot boundary.
5. Verify device initialization, link/I/O, reset, hotplug and stability.
6. Commit the new known-good snapshot only after health checks; on failure ask the adapter to restore the previous binding.
7. Keep safe-mode boot and offline recovery available.

The Python rollback manager in `drivers/python/driver_rollback.py` implements atomic metadata snapshots, package hash verification, explicit approval and an injected native-adapter boundary. It deliberately does not execute shell commands or load kernel modules. Actual rollback is not enabled until a privileged, capability-authorized Koronos adapter implements and tests that contract.

## Evidence policy
Only E4/E5 drivers may be marked production rollback candidates. E0-E3 remain experimental. A missing package, hash mismatch, absent adapter acknowledgement or unknown device identity must fail closed.
