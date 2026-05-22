# LINSTOR OpenNebula Driver: Official vs E2E Custom Fork

## Document Purpose

This document explains every change made in the **e2e-linstor-driver** (E2E internal fork)
compared to the **addon-linstor v3.0.4** (official LINBIT upstream driver). It is intended
for reviewers, operators, and developers who need to understand exactly what was customized
and why, before deploying the E2E driver in their environment.

**Included in this repository:**

| Path | Description |
|------|-------------|
| `addon-linstor/` | Complete copy of the official LINBIT driver (v3.0.4) |
| `e2e-linstor-driver/` | Complete copy of the E2E custom fork |
| `addon-linstor_vs_e2e-linstor-driver.diff` | Raw unified diff (9,414 lines) |
| `DIFF_SUMMARY.md` | This document |

---

## Version History (E2E Fork)

| Version | Date | Changes |
|---------|------|---------|
| 3.0.4 | Upstream | Base version forked from LINBIT addon-linstor |
| 3.0.5 (e2e_internal) | Oct 2025 | LINSTOR updates shipped in Chennai (no encryption) |
| 3.0.6 (e2e_internal) | Dec 2025 | Encryption support added, deployed in Chennai |
| 3.0.7 (e2e_internal) | Apr 2026 | Live snapshot with guest freeze/thaw, parity with Delhi region bash driver |

---

## 1. Summary of All Changes

The E2E fork makes **5 categories** of changes to the official driver:

| # | Change | Impact | Affected Files |
|---|--------|--------|----------------|
| 1 | **LUKS Encryption Support** | New feature - encrypt VM disks at rest | extender.py, encryption_helper.py (new), clone, cp |
| 2 | **File-Based Logging** | Operational - debug logs written to disk | logger.py (new), all Python scripts |
| 3 | **Live Snapshot Rewrite** | Bug fix / enhancement - application-consistent snapshots | tm/linstor/snap_create_live |
| 4 | **Resource Naming Changes** | Breaking - different LINSTOR resource names | __init__.py (new), all scripts using constants |
| 5 | **Directory Restructuring** | Structural - scripts nested under linstor/ subdirectory | All files moved |

---

## 2. Directory Structure Comparison

### Official Driver (addon-linstor)

```
addon-linstor/
|-- one/                          <-- Centralized Python package
|   |-- __init__.py
|   |-- consts.py                 <-- Naming constants (OpenNebula-Image, etc.)
|   |-- datastore.py              <-- Datastore XML parser
|   |-- driver_action.py          <-- DriverAction XML parser
|   |-- extender.py               <-- LINSTOR API functions (deploy, clone, delete)
|   |-- image.py                  <-- Image XML parser
|   |-- util.py                   <-- SSH, command exec, syslog utilities
|   |-- vm.py                     <-- VM XML parser
|   `-- tests/                    <-- Unit tests
|-- datastore/                    <-- Datastore driver scripts (10 files)
|   |-- clone, cp, export, mkfs, monitor, rm
|   |-- snap_delete, snap_flatten, snap_revert, stat
|-- tm/                           <-- Transfer Manager scripts (22 files)
|   |-- clone, context, cpds, delete, failmigrate, ln
|   |-- mkimage, mkswap, monitor, mv, mvds
|   |-- postbackup, postbackup_live, postmigrate
|   |-- prebackup, prebackup_live, premigrate
|   |-- resize, snap_create, snap_create_live, snap_delete, snap_revert
|-- debian/                       <-- Debian packaging
|-- setup.py, Makefile, tox.ini   <-- Build/test tooling
`-- LICENSE, README.md, NOTES.md
```

### E2E Fork (e2e-linstor-driver)

```
e2e-linstor-driver/
|-- datastore/linstor/            <-- Scripts nested under linstor/
|   |-- __init__.py               <-- NEW: local constants
|   |-- encryption_helper.py      <-- NEW: encryption param extraction
|   |-- extender.py               <-- MODIFIED: encryption support added
|   |-- logger.py                 <-- NEW: file-based rotating logger
|   |-- clone, cp, export, mkfs, monitor, rm
|   |-- snap_delete, snap_flatten, snap_revert, stat
|-- tm/linstor/                   <-- Scripts nested under linstor/
|   |-- __init__.py               <-- NEW: local constants + helper functions
|   |-- encryption_helper.py      <-- NEW: VM-level encryption helpers
|   |-- extender.py               <-- MODIFIED: encryption + logging
|   |-- logger.py                 <-- NEW: file-based rotating logger
|   |-- clone, context, cpds, delete, failmigrate, ln
|   |-- mkimage, mkswap, monitor, mv, mvds
|   |-- postbackup, postbackup_live, postmigrate
|   |-- prebackup, prebackup_live, premigrate
|   |-- resize, snap_create, snap_create_live, snap_delete, snap_revert
|-- CHANGELOG.md
`-- README.md
```

**What changed:**
- `datastore/*` moved to `datastore/linstor/*`
- `tm/*` moved to `tm/linstor/*`
- `one/` package NOT included (still required as dependency on the system)
- All packaging/build/test files removed
- 4 new Python modules added per directory

---

## 3. Resource Naming Convention Changes

### Official Driver (`one/consts.py`)

```python
PREFIX = "OpenNebula"
IMAGE_PREFIX = PREFIX + "-Image"        # Result: "OpenNebula-Image"
SNAP_PREFIX = PREFIX + "-Snap"          # Result: "OpenNebula-Snap"
CONTEXT_PREFIX = PREFIX + "-vm-context" # Result: "OpenNebula-vm-context"
VOLATILE_PREFIX = PREFIX + "-Volatile"  # Result: "OpenNebula-Volatile"
```

### E2E Fork (`datastore/linstor/__init__.py` and `tm/linstor/__init__.py`)

```python
IMAGE_PREFIX = "one-image"
SNAP_PREFIX = "snapshot"
VM_NAME_FORMAT = "one-vm-{vm_id}-disk-{disk_id}"  # (tm only)
```

### Naming Examples

| Object | Official Name | E2E Name |
|--------|--------------|----------|
| Image resource (ID 123) | `OpenNebula-Image-123` | `one-image-123` |
| Snapshot (ID 456) | `OpenNebula-Snap-456` | `snapshot-456` |
| VM disk (VM 10, disk 0) | `OpenNebula-Image-X-vm10-disk0` | `one-vm-10-disk-0` |
| Context disk | `OpenNebula-vm-context-vm10-disk1` | `OpenNebula-vm-context-vm-10-disk-1` |

**IMPORTANT**: This is a **breaking change**. Existing resources created by the official
driver will have `OpenNebula-Image-*` names. The E2E driver expects `one-image-*` names.
Migrating between drivers requires renaming LINSTOR resources or updating the constants.

Also note the context prefix fix: official driver uses `vm{id}-disk{id}` (no hyphens),
E2E fork uses `vm-{id}-disk-{id}` (with hyphens).

---

## 4. LUKS Encryption Support (New Feature)

This is the largest functional addition. It allows VM disks to be encrypted at rest
using the DRBD LUKS layer.

### 4.1 New File: `datastore/linstor/encryption_helper.py`

Extracts encryption parameters from the OpenNebula **Image template** XML:

```python
import xml.etree.ElementTree as ET

def get_encryption_params(driver):
    encryption_enabled = False
    encryption_passphrase = "cXdlcnR5JEAxMjM0"       # default base64 passphrase
    try:
        image_root = ET.fromstring(driver.image.xmlstr)
        template_elem = image_root.find("TEMPLATE")
        if template_elem is not None:
            encryption_enabled = (
                template_elem.findtext("ENCRYPTION_ENABLED", "False").lower() == "true"
            )
            encryption_passphrase = template_elem.findtext(
                "PASSPHRASE", encryption_passphrase
            )
    except Exception:
        pass
    return encryption_enabled, encryption_passphrase
```

**How to enable**: Set these attributes in the OpenNebula Image template:
```
ENCRYPTION_ENABLED = "true"
PASSPHRASE = "your-base64-passphrase"
```

### 4.2 New File: `tm/linstor/encryption_helper.py`

Extracts encryption parameters from the **VM CONTEXT** XML (different source than datastore):

```python
from one import util
import xml.etree.ElementTree as ET

def get_encryption_params(vm_id):
    encryption_enabled = False
    encryption_passphrase = "cXdlcnR5JEAxMjM0"
    try:
        vm_xml = util.show_vm(vm_id)
        root = ET.fromstring(vm_xml)
        context = root.find(".//CONTEXT")
        if context is not None:
            encryption_enabled = (
                context.findtext("ENCRYPTION_ENABLED", "False").lower() == "true"
            )
            passphrase_elem = context.find("ENCRYPTION_PASSPHRASE")
            if passphrase_elem is not None and passphrase_elem.text:
                encryption_passphrase = passphrase_elem.text
        return encryption_enabled, encryption_passphrase
    except Exception:
        return encryption_enabled, encryption_passphrase
```

### 4.3 Modified: `extender.py` `deploy()` Function

**Official version** - always uses `Resource.from_resource_group()`:

```python
def deploy(linstor_controllers, resource_name, vlm_size_str,
           resource_group=None, prefer_node=None):
    resource = Resource.from_resource_group(
        linstor_controllers, resource_group, resource_name,
        [vlm_size_str], definitions_only=bool(prefer_node)
    )
    if prefer_node:
        resource.placement.redundancy = None
        try_diskful_activate(resource, prefer_node)
        resource.autoplace()
    return resource
```

**E2E version** - adds encryption path with manual resource/volume definition creation:

```python
def deploy(linstor_controllers, resource_name, vlm_size_str,
           resource_group=None, prefer_node=None,
           encryption_enabled=False,                    # <-- NEW
           encryption_passphrase="cXdlcnR5JEAxMjM0"):  # <-- NEW

    if not encryption_enabled:
        # Same as official driver (unchanged)
        resource = Resource.from_resource_group(...)
        return resource

    # ENCRYPTION PATH: manual resource creation with LUKS layer
    uri_list = MultiLinstor.controller_uri_list(linstor_controllers)
    with MultiLinstor(uri_list) as lin:
        # Step 1: Create resource definition with LUKS in layer stack
        rs = lin.resource_dfn_create(
            name=resource_name,
            external_name=resource_name,
            layer_list=["drbd", "luks", "storage"],   # <-- LUKS layer
            resource_group=resource_group
        )

        # Step 2: Create volume definition with encryption passphrase
        size_kib = lin.parse_volume_size_to_kib(vlm_size_str)
        # Look up storage pool from resource group
        storage_pool = None
        if resource_group:
            rsc_grp = lin.resource_group_list_raise(
                filter_by_resource_groups=[resource_group]
            )
            if (rsc_grp.resource_groups and
                    rsc_grp.resource_groups[0].select_filter.storage_pool_list):
                storage_pool = rsc_grp.resource_groups[0] \
                    .select_filter.storage_pool_list[0]

        vrs = lin.volume_dfn_create(
            rsc_name=resource_name,
            size=size_kib,
            volume_nr=0,
            storage_pool=storage_pool,
            passphrase=passphrase                     # <-- LUKS passphrase
        )

    # Step 3: Autoplace the resource
    res = Resource(resource_name, uri=linstor_controllers)
    res.autoplace()
    return res
```

### 4.4 Modified: `extender.py` `clone()` Function

When encryption is enabled, **native LINSTOR clone is disabled** (forced COPY mode):

```python
def clone(..., encryption_enabled=False, encryption_passphrase="cXdlcnR5JEAxMjM0"):
    # ...
    if encryption_enabled:
        util.log_info("Encryption requested; forcing COPY mode (no native clone).")
        use_linstor_clone = False
    # ...
    # When not using linstor clone, deploy() is called with encryption params
    if encryption_enabled:
        clone_res = deploy(
            ...,
            encryption_enabled=True,
            encryption_passphrase=encryption_passphrase
        )
```

**Reason**: LINSTOR's native clone does not preserve LUKS layer configuration, so encrypted
resources must be created fresh and data copied via `dd`.

### 4.5 Scripts Modified for Encryption

| Script | What Changed |
|--------|-------------|
| `datastore/linstor/cp` | Calls `get_encryption_params(driver)`, passes to `deploy()` |
| `datastore/linstor/clone` | Calls `get_encryption_params(driver)`, passes to `clone()` |
| `tm/linstor/clone` | Calls `get_encryption_params(vm_id)`, passes to `clone()` |

---

## 5. File-Based Logging (New Feature)

### 5.1 Problem

The official driver only logs to syslog via `util.log_info()` and `util.log_error()`.
Syslog messages mix with all other system messages, making it hard to trace driver
operations during debugging.

### 5.2 Solution

Added `logger.py` in both `datastore/linstor/` and `tm/linstor/` that writes to
dedicated rotating log files:

```python
# datastore/linstor/logger.py
LOG_PATHS = [
    "/var/log/one/linstor_driver_datastore.log",  # Primary location
    "/tmp/linstor_driver_datastore.log",           # Fallback
]

MAX_LOG_SIZE = 10 * 1024 * 1024  # 10 MB per file
BACKUP_COUNT = 3                  # Keep 3 rotated backups
```

```python
# tm/linstor/logger.py
LOG_PATHS = [
    "/var/log/one/linstor_driver_tm.log",          # Primary location
    "/tmp/linstor_driver_tm.log",                   # Fallback
]
```

### 5.3 Log Format

```
2026-04-15 14:32:01 [INFO   ] [datastore/cp] Entering datastore cp
2026-04-15 14:32:01 [INFO   ] [datastore/cp] Deploying resource 'one-image-42' rsc_group='ssd_pool' ...
2026-04-15 14:32:05 [INFO   ] [datastore/cp] Exiting datastore cp successfully, resource=one-image-42 format=raw
```

### 5.4 Usage Pattern in Scripts

```python
from logger import log              # NEW import

def main():
    log.info("Entering datastore cp")           # NEW: writes to log file
    util.log_info("Entering datastore cp")       # KEPT: still writes to syslog
    # ...
    log.error("Error: ...")                      # NEW: writes to log file
```

**The original syslog calls are preserved** for backward compatibility. The file logger
is additive.

---

## 6. Live Snapshot Rewrite (`snap_create_live`)

This is a complete rewrite of the `tm/snap_create_live` script.

### 6.1 Official Driver Behavior

The official `tm/snap_create_live` is **identical to `snap_create`** - it simply creates
a LINSTOR snapshot without any guest awareness:

```python
# addon-linstor/tm/snap_create_live (official)
def main():
    util.log_info("Entering tm/snap_create_live")
    # ... parse args ...
    res_name = target_vm.disk_source(disk_id)
    if target_vm.disk_persistent(disk_id) != "YES":
        res_name = "{}-vm{}-disk{}".format(res_name, VM_ID, disk_id)

    res = Resource(name=res_name, uri=datastore.linstor_controllers)
    res.snapshot_create("{}-{}".format(consts.SNAP_PREFIX, snap_id))
    util.log_info("Exiting tm/snap_create_live")
```

**Problem**: Without freezing the guest filesystem, the snapshot captures whatever is
in the block device buffer, leading to potentially inconsistent data (crash-consistent
but not application-consistent).

### 6.2 E2E Fork Behavior

The E2E fork adds **QEMU guest agent filesystem freeze/thaw** around the snapshot:

```python
# e2e-linstor-driver/tm/linstor/snap_create_live (E2E)
import base64, signal

def main():
    # ... parse args, get resource, determine deploy host ...

    domain_name = "one-{}".format(VM_ID)

    # Build freeze/thaw commands using base64 encoding
    # (preserves JSON quotes through SSH execution)
    freeze_raw = 'virsh --connect qemu:///system qemu-agent-command {d} \
        \'{{"execute":"guest-fsfreeze-freeze"}}\''.format(d=domain_name)
    thaw_raw = 'virsh --connect qemu:///system qemu-agent-command {d} \
        \'{{"execute":"guest-fsfreeze-thaw"}}\''.format(d=domain_name)

    freeze_cmd = "echo {b} | base64 -d | bash".format(
        b=base64.b64encode(freeze_raw.encode()).decode())
    thaw_cmd = "echo {b} | base64 -d | bash".format(
        b=base64.b64encode(thaw_raw.encode()).decode())

    # Signal handlers guarantee thaw even if script is killed
    def signal_handler(signum, frame):
        do_thaw()
        sys.exit(1)

    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGHUP, signal_handler)

    # Step 1: Freeze guest filesystem
    rc = util.ssh_exec_and_log(host=deploy_host, cmd=freeze_cmd, ...)
    if rc != 0:
        # Fall back to crash-consistent snapshot
        log.warning("Failed to freeze, continuing with crash-consistent snapshot")

    try:
        # Step 2: Create snapshot while guest is frozen
        res.snapshot_create("{}-{}".format(SNAP_PREFIX, snap_id))
    finally:
        # Step 3: Always thaw (even on error)
        do_thaw()
```

### 6.3 Flow Diagram

```
Official Driver:                    E2E Fork:

  snapshot_create()                   SSH -> freeze guest FS (virsh qemu-agent)
       |                                     |
     done                             snapshot_create()
                                             |
                                      SSH -> thaw guest FS (virsh qemu-agent)
                                             |
                                           done

                                      * Signal handlers ensure thaw on SIGTERM/SIGINT
                                      * Falls back to crash-consistent if freeze fails
```

### 6.4 Requirements

- QEMU guest agent must be installed and running inside the VM
- `virsh` must be available on the hypervisor host
- The `oneadmin` user must have permissions to run `virsh` commands

---

## 7. Python Module Reorganization

### 7.1 Import Path Changes

**Official driver** uses centralized `one/` package:
```python
from one import consts, driver_action, util
from one.extender import deploy, clone, delete, get_device_path
```

**E2E fork** uses local modules + still depends on `one/` for XML parsing:
```python
from __init__ import IMAGE_PREFIX, SNAP_PREFIX        # local constants
from extender import deploy, clone, delete             # local extender (with encryption)
from encryption_helper import get_encryption_params    # local encryption helper
from logger import log                                  # local file logger
from one import driver_action, util                     # still uses one/ for XML parsing
```

### 7.2 `one/` Package Dependency

The E2E fork still requires the `one/` package to be installed on the system for:
- `one.util` - SSH execution, command logging, syslog, OpenNebula API calls
- `one.driver_action` - DriverAction XML parser
- `one.vm` - VM XML parser
- `one.datastore` - Datastore XML parser
- `one.image` - Image XML parser
- `one.consts` - Still used for CONTEXT_PREFIX and VOLATILE_PREFIX

Only `one.consts` (partially) and `one.extender` were replaced by local versions.

### 7.3 New Helper: `get_resource_name()` (tm only)

```python
# tm/linstor/__init__.py
import re

def get_resource_name(src_path):
    """Extract LINSTOR resource name from a /dev/drbd/by-res/... path."""
    match = re.search(r'by-res/([^/]+)/', src_path)
    if match:
        src_path = match.group(1)
    return src_path
```

This helper is used in `snap_create_live` to extract the resource name from the
DRBD device path.

---

## 8. Files Removed vs Added

### Removed from Official Driver

| File/Directory | Purpose | Why Removed |
|----------------|---------|-------------|
| `one/consts.py` | Naming constants | Replaced by local `__init__.py` |
| `one/extender.py` | LINSTOR API functions | Replaced by local `extender.py` with encryption |
| `one/tests/` | Unit test suite | Not needed for deployment |
| `setup.py` | pip packaging | E2E uses direct file copy |
| `setup.cfg`, `setup.cfg.py2` | Package metadata | Not needed |
| `Makefile` | Build automation | Not needed |
| `debian/` | Debian packaging | Not needed |
| `.gitlab-ci.yml` | CI/CD | E2E has separate CI |
| `tox.ini`, `tests.py`, `format.sh` | Test/formatting | Not needed |
| `MANIFEST.in` | Package manifest | Not needed |
| `NOTES.md` | Developer notes | Replaced by CHANGELOG |
| `LICENSE` | Apache 2.0 | Should be re-added |
| `.gitignore` | Git rules | Different rules needed |

### Added in E2E Fork

| File | Purpose |
|------|---------|
| `datastore/linstor/__init__.py` | Constants: `IMAGE_PREFIX`, `SNAP_PREFIX` |
| `datastore/linstor/encryption_helper.py` | Extract encryption params from Image template |
| `datastore/linstor/extender.py` | LINSTOR API with LUKS encryption support |
| `datastore/linstor/logger.py` | Rotating file logger -> `/var/log/one/linstor_driver_datastore.log` |
| `tm/linstor/__init__.py` | Constants + `get_resource_name()` + `VM_NAME_FORMAT` |
| `tm/linstor/encryption_helper.py` | Extract encryption params from VM CONTEXT |
| `tm/linstor/extender.py` | LINSTOR API with encryption + logging |
| `tm/linstor/logger.py` | Rotating file logger -> `/var/log/one/linstor_driver_tm.log` |
| `CHANGELOG.md` | E2E-specific version history |
| `README.md` | E2E-specific documentation |

---

## 9. Per-File Change Matrix

### Datastore Scripts (`datastore/` -> `datastore/linstor/`)

| Script | Changes |
|--------|---------|
| `clone` | + encryption params via `get_encryption_params(driver)`, + local imports, + file logging |
| `cp` | + encryption params passed to `deploy()`, + file logging |
| `export` | + file logging |
| `mkfs` | Import path changes only |
| `monitor` | Import path changes only |
| `rm` | + file logging, uses local `IMAGE_PREFIX` instead of `consts.IMAGE_PREFIX` |
| `snap_delete` | Uses local `SNAP_PREFIX`, + file logging |
| `snap_flatten` | Import path changes only |
| `snap_revert` | Import path changes only |
| `stat` | Unchanged (bash wrapper) |

### TM Scripts (`tm/` -> `tm/linstor/`)

| Script | Changes |
|--------|---------|
| `clone` | + encryption support, + local imports, + file logging |
| `context` | Import path changes only |
| `cpds` | Import path changes, + file logging |
| `delete` | Import path changes, + file logging |
| `failmigrate` | Unchanged (bash wrapper) |
| `ln` | Import path changes, + file logging |
| `mkimage` | Import path changes only |
| `mkswap` | Unchanged (bash wrapper) |
| `monitor` | Import path changes only |
| `mv` | Import path changes, + file logging |
| `mvds` | Import path changes only |
| `postbackup` | Unchanged (bash wrapper) |
| `postbackup_live` | Unchanged (bash wrapper) |
| `postmigrate` | Import path changes, + file logging |
| `prebackup` | Unchanged (bash wrapper) |
| `prebackup_live` | Unchanged (bash wrapper) |
| `premigrate` | Import path changes, + file logging |
| `resize` | Import path changes only |
| `snap_create` | Import path changes, naming convention changes |
| **`snap_create_live`** | **COMPLETE REWRITE** - QEMU guest freeze/thaw (see Section 6) |
| `snap_delete` | Import path changes only |
| `snap_revert` | Import path changes only |

---

## 10. How to Read the Raw Diff File

The file `addon-linstor_vs_e2e-linstor-driver.diff` uses standard unified diff format:

```
--- addon-linstor/path/to/file      (original - official driver)
+++ e2e-linstor-driver/path/to/file  (modified - E2E fork)
@@ -line,count +line,count @@
-removed line (was in official)
+added line (new in E2E)
 unchanged context line
```

- `Only in addon-linstor:` = file was **removed** in the E2E fork
- `Only in e2e-linstor-driver:` = file was **added** in the E2E fork

To apply the diff (convert official to E2E):
```bash
cd addon-linstor
patch -p1 < ../addon-linstor_vs_e2e-linstor-driver.diff
```

---

## 11. Deployment Considerations

### Prerequisites
- The `one/` Python package from addon-linstor must still be installed on the system
  (the E2E fork depends on `one.util`, `one.driver_action`, `one.vm`, `one.datastore`,
  `one.image`, and `one.consts`)
- For encryption: DRBD with LUKS support must be available
- For live snapshots: QEMU guest agent must be running inside VMs

### Resource Name Incompatibility
The E2E fork uses different resource names (`one-image-*` vs `OpenNebula-Image-*`).
Existing LINSTOR resources created by the official driver will **not** be recognized
by the E2E fork without renaming.

### Log File Locations
After deployment, check these files for driver operation logs:
- `/var/log/one/linstor_driver_datastore.log` - Datastore operations
- `/var/log/one/linstor_driver_tm.log` - Transfer Manager operations
- Falls back to `/tmp/` if `/var/log/one/` is not writable
