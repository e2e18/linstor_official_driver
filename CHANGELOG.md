# Changelog

## Version 3.0.7(e2e_internal) - Apr 2026

- **Feature**: Live snapshot with guest filesystem freeze/thaw (`tm/snap_create_live`)
  - Integrated `get_in_use_node` to determine the host where the VM is running
  - Freezes the guest filesystem via QEMU guest agent before snapshot creation, enabling application-consistent snapshots 
  - Commands are base64-encoded to preserve shell quotes through `ssh_exec_and_log` during SSH execution
  - Guarantees filesystem thaw via `try/finally` block and SIGTERM/SIGINT/SIGHUP signal handlers, matching the behaviour of the Bash alternative driver
  - Made in parity with Delhi region Unofficial Bash based Linstor drivers

## Version 3.0.6(e2e_internal) - Dec 2025

- **Changes**: Encryption support, deployed in Chennai

## Version 3.0.5(e2e_internal) - Oct 2025

- **Changes**: Linstor updates shipped in Chennai (with no encryption support)

## Version 3.0.4

- **Source**: Upstream [LINBIT addon-linstor v3.0.4](https://github.com/LINBIT/addon-linstor/releases/tag/v3.0.4)
- **Status**: Base version forked from upstream
- **OpenNebula Support**: 6.10.1
