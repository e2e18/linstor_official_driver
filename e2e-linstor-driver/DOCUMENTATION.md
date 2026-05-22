# E2E Networks LINSTOR Addon Driver — Complete Documentation

> **Version**: 3.0.7 (e2e_internal) | **Base**: LINBIT addon-linstor v3.0.4  
> **Tested on**: OpenNebula 6.10.1 | **NOT compatible with**: OpenNebula 6.4.5

---

## Table of Contents

1. [Overview](#overview)
2. [Architecture](#architecture)
3. [Directory Structure](#directory-structure)
4. [Resource Naming Conventions](#resource-naming-conventions)
5. [Shared Python Modules](#shared-python-modules)
   - [\_\_init\_\_.py](#__init__py)
   - [logger.py](#loggerpy)
   - [encryption_helper.py](#encryption_helperpy)
   - [extender.py](#extenderpy)
6. [Datastore Driver Scripts](#datastore-driver-scripts)
   - [mkfs](#mkfs--create-new-image-with-filesystem)
   - [cp](#cp--copy-image-into-datastore)
   - [clone](#datastore-clone--clone-an-existing-image)
   - [rm](#rm--delete-an-image)
   - [stat](#stat--check-image-status)
   - [monitor](#datastore-monitor--report-storage-capacity)
   - [export](#export--export-image-to-staging)
   - [snap_delete](#datastore-snap_delete--delete-image-snapshot)
   - [snap_revert](#datastore-snap_revert--revert-image-to-snapshot)
   - [snap_flatten](#snap_flatten--flatten-zfs-snapshot)
7. [Transfer Manager (TM) Scripts](#transfer-manager-tm-scripts)
   - [mkimage](#mkimage--create-volatile-disk)
   - [mkswap](#mkswap--create-swap-disk)
   - [ln](#ln--link-resource-to-vm)
   - [clone (TM)](#tm-clone--clone-image-for-vm)
   - [mv](#mv--move-disk-between-hosts)
   - [mvds](#mvds--lightweight-move-shared-storage)
   - [cpds](#cpds--copy-resource-before-migration)
   - [delete](#delete--remove-vm-disk)
   - [resize](#resize--grow-vm-disk)
   - [context](#context--manage-context-images)
   - [snap_create](#snap_create--crash-consistent-snapshot)
   - [snap_create_live](#snap_create_live--application-consistent-snapshot)
   - [snap_delete (TM)](#tm-snap_delete--delete-vm-snapshot)
   - [snap_revert (TM)](#tm-snap_revert--revert-vm-to-snapshot)
   - [premigrate](#premigrate--prepare-live-migration)
   - [postmigrate](#postmigrate--finalize-live-migration)
   - [failmigrate](#failmigrate--rollback-failed-migration)
   - [monitor (TM)](#tm-monitor--report-storage-capacity)
   - [prebackup / postbackup](#prebackup--postbackup)
   - [prebackup_live / postbackup_live](#prebackup_live--postbackup_live)
8. [Encryption Support](#encryption-support)
9. [Deployment Guide](#deployment-guide)
10. [Operational Workflows](#operational-workflows)
11. [Troubleshooting](#troubleshooting)

---

## Overview

This is the **E2E Networks fork** of the LINBIT LINSTOR addon for OpenNebula. It integrates [LINSTOR](https://linbit.com/linstor/) distributed storage with OpenNebula's datastore and transfer manager (TM) subsystems, allowing VMs to use DRBD-replicated block devices as their disk backend.

**What it does:**
- Provisions LINSTOR resources (DRBD volumes) as VM disks
- Handles image lifecycle: create, clone, snapshot, delete, export
- Manages runtime disk operations: attach, move, migrate, resize
- Supports LUKS encryption for volumes
- Supports live snapshots with guest filesystem freeze/thaw

**Key dependencies:**
- `linstor` Python API (python-linstor >= 0.9.5)
- `one` Python modules (OpenNebula remotes library)
- `cryptsetup` and `socat` on storage satellite nodes

---

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    OpenNebula Frontend                    │
│                                                          │
│  ┌──────────────────┐    ┌────────────────────────────┐  │
│  │ Datastore Driver  │    │   Transfer Manager (TM)    │  │
│  │ /datastores/linstor│   │   /tm/linstor              │  │
│  │                    │    │                            │  │
│  │ mkfs, cp, clone,  │    │ mkimage, ln, clone, mv,   │  │
│  │ rm, export,       │    │ delete, resize, snap_*,    │  │
│  │ monitor, snap_*   │    │ premigrate, postmigrate    │  │
│  └────────┬───────────┘    └──────────┬─────────────────┘  │
│           │                           │                    │
│           └─────────┬─────────────────┘                    │
│                     │                                      │
│           ┌─────────▼──────────┐                           │
│           │  Shared Modules     │                           │
│           │  extender.py        │                           │
│           │  encryption_helper  │                           │
│           │  logger.py          │                           │
│           │  __init__.py        │                           │
│           └─────────┬──────────┘                           │
└─────────────────────┼──────────────────────────────────────┘
                      │
          ┌───────────▼──────────────┐
          │   LINSTOR Controller(s)   │
          │   (Python API over TCP)   │
          └───────────┬──────────────┘
                      │
     ┌────────────────┼────────────────┐
     │                │                │
┌────▼────┐     ┌─────▼────┐     ┌────▼────┐
│ Node A  │     │  Node B  │     │ Node C  │
│ DRBD +  │     │  DRBD +  │     │  DRBD + │
│ Storage │     │  Storage │     │  Storage│
└─────────┘     └──────────┘     └─────────┘
```

**Flow**: OpenNebula invokes datastore scripts for image management and TM scripts for VM runtime operations. Both call into shared `extender.py` functions, which use the LINSTOR Python API to manage DRBD resources across the cluster.

---

## Directory Structure

```
e2e-linstor-driver/
├── README.md                        # Project overview and deployment steps
├── CHANGELOG.md                     # Version history
├── datastore/
│   └── linstor/
│       ├── __init__                 # (empty marker)
│       ├── __init__.py              # Constants: IMAGE_PREFIX, SNAP_PREFIX
│       ├── logger.py                # Rotating file logger (datastore)
│       ├── encryption_helper.py     # Extract encryption params from IMAGE XML
│       ├── extender.py              # Core LINSTOR operations (shared logic)
│       ├── mkfs                     # Create image with filesystem
│       ├── cp                       # Copy/download image into datastore
│       ├── clone                    # Clone an existing image
│       ├── rm                       # Delete image
│       ├── stat                     # Image status (delegates to fs/stat)
│       ├── monitor                  # Report storage pool capacity
│       ├── export                   # Export image to staging directory
│       ├── snap_delete              # Delete image snapshot
│       ├── snap_revert              # Revert image to snapshot
│       └── snap_flatten             # Flatten ZFS snapshot
└── tm/
    └── linstor/
        ├── __init__                 # (empty marker)
        ├── __init__.py              # Constants + get_resource_name() helper
        ├── logger.py                # Rotating file logger (TM)
        ├── encryption_helper.py     # Extract encryption params from VM XML
        ├── extender.py              # Core LINSTOR operations (same as datastore)
        ├── mkimage                  # Create volatile/ephemeral disk
        ├── mkswap                   # Create swap disk (wrapper)
        ├── ln                       # Link/activate resource for VM
        ├── clone                    # Clone image for a new VM disk
        ├── mv                       # Move disk between hosts
        ├── mvds                     # Lightweight move (shared storage)
        ├── cpds                     # Copy resource before migration
        ├── delete                   # Delete/deactivate VM disk
        ├── resize                   # Resize VM disk
        ├── context                  # Manage VM context images
        ├── snap_create              # Crash-consistent snapshot
        ├── snap_create_live         # App-consistent snapshot (freeze/thaw)
        ├── snap_delete              # Delete VM snapshot
        ├── snap_revert              # Revert VM to snapshot
        ├── premigrate               # Prepare live migration
        ├── postmigrate              # Finalize live migration
        ├── failmigrate              # Rollback failed migration
        ├── monitor                  # Report storage capacity
        ├── prebackup                # Backup preparation (delegates to shared)
        ├── postbackup               # Backup cleanup (delegates to shared)
        ├── prebackup_live           # Live backup preparation
        └── postbackup_live          # Live backup cleanup
```

---

## Resource Naming Conventions

| Type | Naming Pattern | Example |
|------|---------------|---------|
| Datastore Image | `one-image-{image_id}` | `one-image-42` |
| Non-Persistent VM Disk | `one-vm-{vm_id}-disk-{disk_id}` | `one-vm-100-disk-0` |
| Persistent VM Disk | Uses image source name directly | `one-image-42` |
| Volatile/Swap Disk | `one-volatile-vm-{vm_id}-disk-{disk_id}` | `one-volatile-vm-100-disk-2` |
| Snapshot | `snapshot-{snap_id}` | `snapshot-3` |
| Context Image (legacy) | `one-vm-{vm_id}-disk-{disk_id}[-{ctx_id}]` | `one-vm-100-disk-3-2` |

---

## Shared Python Modules

These modules exist in **both** `datastore/linstor/` and `tm/linstor/` and provide the core logic used by all scripts.

### `__init__.py`

**Purpose**: Defines constants and helper functions used across all scripts.

**Datastore version:**
```python
IMAGE_PREFIX = "one-image"
SNAP_PREFIX = "snapshot"
```

**TM version** (adds `get_resource_name()`):
```python
IMAGE_PREFIX = "one-image"
SNAP_PREFIX = "snapshot"
VM_NAME_FORMAT = "one-vm-{vm_id}-disk-{disk_id}"

def get_resource_name(src_path):
    """Extracts LINSTOR resource name from a DRBD device path.
    
    Example:
      Input:  "/dev/drbd/by-res/one-image-42/0"
      Output: "one-image-42"
    """
```

**Example usage:**
```python
from __init__ import IMAGE_PREFIX, SNAP_PREFIX, get_resource_name

res_name = get_resource_name("/dev/drbd/by-res/one-vm-100-disk-0/0")
# Returns: "one-vm-100-disk-0"

snap_name = "{}-{}".format(SNAP_PREFIX, 3)
# Returns: "snapshot-3"
```

---

### `logger.py`

**Purpose**: Provides rotating file-based logging for all driver scripts. Each script automatically logs with its name prefix.

**Log locations** (first writable path wins):
- `/var/log/one/linstor_driver_datastore.log` (datastore scripts)
- `/var/log/one/linstor_driver_tm.log` (TM scripts)
- Falls back to `/tmp/` if `/var/log/one/` is not writable

**Configuration:**
- Max log file size: 10 MB
- Backup files kept: 3 (rotating)
- Log level: DEBUG

**Example log output:**
```
2026-04-15 14:32:01 [INFO   ] [tm/snap_create_live] Entering tm/snap_create_live src:host1:/vm/100/disk.0 snap_id:3 vm_id:100 ds_id:1
2026-04-15 14:32:01 [WARNING] [tm/snap_create_live] Failed to freeze guest filesystem on node1, continuing with crash-consistent snapshot
```

**Usage in scripts:**
```python
from logger import log

log.info("Deploying resource one-image-42")
log.error("Failed to activate resource on node1")
log.warning("Falling back to diskless activation")
```

---

### `encryption_helper.py`

**Purpose**: Extracts encryption configuration from OpenNebula XML metadata.

There are **two versions** — one for each driver context:

#### Datastore version
Reads from **Image template XML** (`TEMPLATE/ENCRYPTION_ENABLED` and `TEMPLATE/PASSPHRASE`):

```python
def get_encryption_params(driver):
    """
    Args:
        driver: OpenNebula datastore driver action object (has driver.image.xmlstr)
    Returns:
        tuple: (encryption_enabled: bool, encryption_passphrase: str)
    """
```

**Example:**
```python
# Image XML has: <TEMPLATE><ENCRYPTION_ENABLED>True</ENCRYPTION_ENABLED><PASSPHRASE>mykey123</PASSPHRASE></TEMPLATE>
enabled, passphrase = get_encryption_params(driver)
# enabled = True, passphrase = "mykey123"
```

#### TM version
Reads from **VM context XML** (`CONTEXT/ENCRYPTION_ENABLED` and `CONTEXT/ENCRYPTION_PASSPHRASE`):

```python
def get_encryption_params(vm_id):
    """
    Args:
        vm_id: OpenNebula VM ID (int)
    Returns:
        tuple: (encryption_enabled: bool, encryption_passphrase: str)
    """
```

**Example:**
```python
# VM 100 has context: ENCRYPTION_ENABLED=True, ENCRYPTION_PASSPHRASE=secretkey
enabled, passphrase = get_encryption_params(100)
# enabled = True, passphrase = "secretkey"
```

**Default passphrase**: `cXdlcnR5JEAxMjM0` (base64-encoded `qwerty$@1234`) — used when no passphrase is specified.

---

### `extender.py`

**Purpose**: The core module containing all LINSTOR resource management functions. This is the most critical file in the driver.

#### `deploy()`

Creates a new LINSTOR resource with optional encryption support.

```python
def deploy(linstor_controllers, resource_name, vlm_size_str,
           resource_group=None, prefer_node=None,
           encryption_enabled=False, encryption_passphrase="cXdlcnR5JEAxMjM0"):
```

**Flow:**
1. Without encryption: Uses `Resource.from_resource_group()` to create from resource group template
2. With encryption: Manually creates resource definition with `["drbd", "luks", "storage"]` layer stack, then creates encrypted volume definition with passphrase
3. If `prefer_node` is set: Activates diskful on that node first, then autoplaces remaining replicas

**Example scenario:**
```
# Creating a 10GiB encrypted image on resource group "ssd_pool"
deploy("linstor://ctrl1:3370", "one-image-42", "10240MiB",
       resource_group="ssd_pool", encryption_enabled=True, encryption_passphrase="mykey")

# Result: LINSTOR resource "one-image-42" with DRBD+LUKS+Storage layers
# Autoplaced across nodes per resource group redundancy settings
```

#### `delete()`

Deletes a resource and **all its snapshots**.

```python
def delete(resource_name, uri_list):
```

**Flow:**
1. Queries all snapshots for the resource
2. Deletes each snapshot one by one
3. Deletes the resource definition itself

**Example:**
```
# Delete image one-image-42 and all its snapshots
delete("one-image-42", "linstor://ctrl1:3370")
# Deletes: snapshot-1, snapshot-2, snapshot-3, then one-image-42
```

#### `clone()`

Clones a resource using either native LINSTOR clone or copy-based (dd) clone.

```python
def clone(resource, clone_name, resource_group=None, prefer_node=None,
          new_size=None, allow_dependent_clone=False,
          encryption_enabled=False, encryption_passphrase="cXdlcnR5JEAxMjM0"):
```

**Native clone** (fast, ZFS/thin backend): Uses LINSTOR's built-in snapshot+clone.  
**Copy clone** (forced when encryption is enabled or resource groups differ): Deploys a new resource and uses `dd` to copy data block-by-block.

**Example:**
```
# Clone one-image-42 to one-vm-100-disk-0 (non-persistent VM disk)
resource = Resource("one-image-42", uri="linstor://ctrl1:3370")
success, used_native = clone(resource, "one-vm-100-disk-0", resource_group="ssd_pool")
# success=True, used_native=True (if same resource group, no encryption)
```

#### `get_rsc_name()`

Determines the correct LINSTOR resource name for a VM disk.

```python
def get_rsc_name(target_vm, disk_id):
```

| Condition | Resource Name |
|-----------|--------------|
| Volatile disk (no source) | `one-volatile-vm-{vm_id}-disk-{disk_id}` |
| Non-persistent disk | `one-vm-{vm_id}-disk-{disk_id}` |
| Persistent disk | Uses `disk_source` from image (e.g., `one-image-42`) |
| CDROM (non-persistent) | Uses `disk_source` (shared read-only) |

#### `get_device_path()`

Gets the `/dev/` path for a LINSTOR resource.

```python
def get_device_path(res):
```

**Tries in order:**
1. `res.volumes[0].device_path` (e.g., `/dev/drbd/by-res/one-image-42/0`)
2. `/dev/drbd{minor}` (fallback using DRBD minor number)
3. Raises `RuntimeError` if neither available

#### `calculate_space()`

Reports storage pool capacity, dividing by the redundancy factor.

```python
def calculate_space(lin, storage_pools, auto_place_count):
    # Returns: (used_mib, total_mib, free_mib)
```

**Example:**
```
# Cluster has 3 nodes, each with 1TB, auto_place_count=2 (2 replicas)
# Effective capacity = 3TB / 2 = 1.5TB usable
calculate_space(lin, ["ssd_pool"], 2)
# Returns: (500000, 1500000, 1000000)  # (used, total, free) in MiB
```

#### `get_in_use_node()`

Returns the node where a resource is currently primary (in-use by a VM).

```python
def get_in_use_node(resource):
    # Returns: "node1" or None if all secondary
```

#### `resize_disk()`

Resizes a LINSTOR volume and the QCOW2 image inside it (if applicable).

```python
def resize_disk(resource, target_vm, disk_id, new_size):
```

**Example:**
```
# Grow VM 100's disk 0 from 10GB to 20GB
resize_disk(resource, target_vm, "0", 20480)
# 1. Sets LINSTOR volume size to 20480 MiB
# 2. If disk is QCOW2: runs "qemu-img resize /dev/drbd1234 20480M" on primary node
```

#### `wait_resource_ready()`

Waits for DRBD synchronization to complete (up to 1200 seconds / 20 minutes).

```python
def wait_resource_ready(resource, timeout=1200):
```

#### `is_device_open()`

Checks if a block device is currently opened by any process (used for CDROM sharing).

```python
def is_device_open(host, device_path):
    # Returns: True if any process has the device open
```

#### Other helpers

| Function | Purpose |
|----------|---------|
| `delete_vm_contexts()` | Deletes all context images for a VM |
| `get_current_context()` | Gets latest context resource name |
| `get_current_context_id()` | Gets latest context index |
| `get_satellite_nodes()` | Lists all LINSTOR satellite/combined nodes |
| `get_satellite_nodes_online()` | Same but only online nodes |
| `get_storage_pool_names()` | Gets pool names from a datastore's resource group |
| `try_diskful_activate()` | Tries diskful, falls back to diskless activation |
| `resize_if_qcow2()` | Resizes QCOW2 image via qemu-img on the primary node |

---

## Datastore Driver Scripts

These scripts manage **image lifecycle** in the OpenNebula datastore. They are invoked by OpenNebula when images are created, cloned, deleted, etc.

**Installation path**: `/var/lib/one/remotes/datastore/linstor/`

---

### `mkfs` — Create New Image with Filesystem

**Invoked by**: `oneimage create` (when TYPE=DATABLOCK with FS)  
**Arguments**: `driver_action` (base64 XML), `image_id`

**What it does:**
1. Parses image configuration (size, filesystem type, resource group)
2. Checks if encryption is enabled via `encryption_helper`
3. Calls `deploy()` to create a LINSTOR resource
4. SSH into a random diskful node and runs `mkfs` to create the filesystem
5. Outputs the resource name to stdout

**Example OpenNebula operation:**
```bash
# User creates a 20GB ext4 datablock image
oneimage create --name "my-volume" --size 20480 --type DATABLOCK --fs ext4 --datastore linstor_ds

# Behind the scenes:
# 1. OpenNebula calls: datastore/linstor/mkfs <base64_xml> 42
# 2. Script creates LINSTOR resource "one-image-42" (20GiB)
# 3. Runs "mkfs.ext4 /dev/drbd/by-res/one-image-42/0" on a storage node
# 4. Outputs: "one-image-42"
```

---

### `cp` — Copy Image into Datastore

**Invoked by**: `oneimage create` (from URL or file)  
**Arguments**: `driver_action` (base64 XML), `image_id`

**What it does:**
1. Creates a new LINSTOR resource for the image
2. Downloads the image from URL or copies from local path
3. Uses `dd` (with sparse flag for thin provisioning) piped over SSH
4. Detects image format (raw, qcow2, etc.)
5. Outputs: `<resource_name> <format>`

**Example:**
```bash
# Import a QCOW2 image from HTTP
oneimage create --name "ubuntu-22.04" --path "http://images.example.com/ubuntu.qcow2" --datastore linstor_ds

# Behind the scenes:
# 1. OpenNebula calls: datastore/linstor/cp <base64_xml> 55
# 2. Creates LINSTOR resource "one-image-55"
# 3. Downloads and DDs the image to DRBD device
# 4. Outputs: "one-image-55 qcow2"
```

---

### Datastore `clone` — Clone an Existing Image

**Invoked by**: `oneimage clone`  
**Arguments**: `driver_action` (base64 XML), `image_id`

**What it does:**
1. Reads the source image's resource name (the cloning source)
2. Calls `clone()` to duplicate the resource
3. Uses native LINSTOR clone when possible, falls back to copy mode

**Example:**
```bash
# Clone image 42 to create a new image
oneimage clone 42 --name "my-volume-copy"

# Behind the scenes:
# 1. OpenNebula calls: datastore/linstor/clone <base64_xml> 60
# 2. Clones "one-image-42" -> "one-image-60"
# 3. If same resource group and no encryption: native LINSTOR clone (fast)
# 4. Otherwise: dd-based copy (slower but works across pools)
```

---

### `rm` — Delete an Image

**Invoked by**: `oneimage delete`  
**Arguments**: `driver_action` (base64 XML), `image_id`

**What it does:**
1. Calls `delete()` which removes all snapshots first
2. Then removes the resource definition

**Example:**
```bash
oneimage delete 42
# Deletes resource "one-image-42" and all its snapshots from LINSTOR
```

---

### `stat` — Check Image Status

**Invoked by**: OpenNebula internal checks  
**Type**: Bash script (one-liner)

**What it does:**  
Delegates directly to OpenNebula's built-in `fs/stat` script.

---

### Datastore `monitor` — Report Storage Capacity

**Invoked by**: OpenNebula monitoring daemon  
**Arguments**: `driver_action` (base64 XML), `image_id`

**What it does:**
1. Connects to LINSTOR and queries storage pool capacity
2. Divides by auto-place count (redundancy factor) for effective capacity
3. Outputs capacity in MB format

**Example output:**
```
USED_MB=512000
TOTAL_MB=1536000
FREE_MB=1024000
```

---

### `export` — Export Image to Staging

**Invoked by**: `oneimage export` or marketplace operations  
**Arguments**: `driver_action` (base64 XML), `image_id`

**What it does:**
1. DDs the LINSTOR resource to a file in the staging directory
2. Calculates MD5 checksum
3. Detects image format
4. Returns XML with import source, MD5, size, and format

**Example output:**
```xml
<IMPORT_INFO>
  <IMPORT_SOURCE>ssh://node1:/var/tmp/one-image-42.raw</IMPORT_SOURCE>
  <MD5>a1b2c3d4e5f6...</MD5>
  <SIZE>20480</SIZE>
  <FORMAT>raw</FORMAT>
</IMPORT_INFO>
```

---

### Datastore `snap_delete` — Delete Image Snapshot

**Arguments**: `driver_action`, `image_id`

Deletes a snapshot from a datastore image resource using `Resource.snapshot_delete()`.

---

### Datastore `snap_revert` — Revert Image to Snapshot

**Arguments**: `driver_action`, `image_id`

Reverts a datastore image to a previous snapshot state using `Resource.snapshot_rollback()`.

---

### `snap_flatten` — Flatten ZFS Snapshot

**Arguments**: `driver_action`, `image_id`

**What it does:**
1. Creates a temporary resource from the snapshot
2. Deletes the original resource
3. Clones the temp resource back to the original name
4. Deletes the temp resource
5. Errors if ZFS storage pool is detected (ZFS has different semantics)

**Use case:** After cloning with ZFS-backed storage, the clone depends on the parent snapshot. Flattening makes the clone independent.

---

## Transfer Manager (TM) Scripts

These scripts handle **VM runtime disk operations** — everything that happens after an image leaves the datastore and enters the VM lifecycle.

**Installation path**: `/var/lib/one/remotes/tm/linstor/`

---

### `mkimage` — Create Volatile Disk

**Invoked by**: VM instantiation (for volatile/ephemeral disks)  
**Arguments**: `SIZE`, `FORMAT`, `DST`, `VM_ID`, `DS_ID`

**What it does:**
1. Creates a LINSTOR resource named `one-volatile-vm-{vm_id}-disk-{disk_id}`
2. Activates the resource on the destination host
3. If format is not raw: creates a filesystem on the device
4. Creates a symlink from the VM path to the DRBD device

**Example:**
```
# VM 100 needs a 5GB ephemeral scratch disk
# OpenNebula calls: tm/linstor/mkimage 5120 ext4 host1:/vm/100/disk.2 100 1

# Creates: one-volatile-vm-100-disk-2 (5GiB)
# Runs: mkfs.ext4 /dev/drbd/by-res/one-volatile-vm-100-disk-2/0
# Links: /vm/100/disk.2 -> /dev/drbd/by-res/one-volatile-vm-100-disk-2/0
```

---

### `mkswap` — Create Swap Disk

**Type**: Bash wrapper  
**Arguments**: `SIZE`, `DST`, `VM_ID`, `DS_ID`

Simply calls `mkimage SIZE swap DST VM_ID DS_ID`. The `mkimage` script handles swap format creation.

---

### `ln` — Link Resource to VM

**Invoked by**: VM start (for persistent images)  
**Arguments**: `SRC`, `DST`, `VM_ID`, `DS_ID`

**What it does:**
1. Activates the LINSTOR resource on the destination host
2. Creates a symlink from the VM disk path to the DRBD device path

**Example:**
```
# VM 100 starts with persistent image one-image-42
# OpenNebula calls: tm/linstor/ln one-image-42 host1:/vm/100/disk.0 100 1

# Activates one-image-42 on host1
# Creates: /vm/100/disk.0 -> /dev/drbd/by-res/one-image-42/0
```

---

### TM `clone` — Clone Image for VM

**Invoked by**: VM instantiation (for non-persistent images)  
**Arguments**: `SRC`, `DST`, `VM_ID`, `DS_ID`

**What it does:**
1. Clones the source image to a new VM-specific resource (`one-vm-{vm_id}-disk-{disk_id}`)
2. If the new disk is larger than the source: resizes after cloning
3. Activates on the destination host and creates symlink
4. Supports encryption passthrough

**Example:**
```
# VM 100 uses non-persistent copy of one-image-42 (10GB), VM requests 20GB
# OpenNebula calls: tm/linstor/clone one-image-42 host1:/vm/100/disk.0 100 1

# 1. Clones one-image-42 -> one-vm-100-disk-0
# 2. Resizes one-vm-100-disk-0 from 10GB to 20GB
# 3. If QCOW2: qemu-img resize on primary node
# 4. Activates on host1 and creates symlink
```

---

### `mv` — Move Disk Between Hosts

**Invoked by**: VM migration, cold-move, or system DS changes  
**Arguments**: `SRC`, `DST`, `VM_ID`, `DS_ID`

This is one of the most complex scripts, handling multiple scenarios:

#### Scenario 1: LINSTOR to LINSTOR (most common)
Both source and destination are LINSTOR satellite nodes.
```
# Activate on destination, deactivate on source, update symlinks
# No data movement needed — DRBD handles replication
```

#### Scenario 2: LINSTOR to non-LINSTOR
Destination is not a LINSTOR node (e.g., undeploy to SSH storage).
```
# DD data from a diskful node to destination via SSH pipe
# dd if=/dev/drbd1234 bs=4M | ssh dst_host 'dd of=/vm/100/disk.0 bs=4M'
# Delete LINSTOR resource after successful copy
```

#### Scenario 3: Non-LINSTOR to LINSTOR
Source is not a LINSTOR node (e.g., deploy from SSH storage).
```
# Create new LINSTOR resource via deploy()
# DD data from source file to LINSTOR device via SSH pipe
# Delete source file after successful copy
```

#### VM Directory Move (no disk_id)
When moving the entire VM directory (final move on system DS).
```
# Uses tar | ssh for sparse directory copy
# Cleans up context images
```

---

### `mvds` — Lightweight Move (Shared Storage)

**Arguments**: `SRC`, `DST`, `VM_ID`, `DS_ID`

Lighter than `mv` — only deactivates the resource on the source host and unlinks the symlink. Used when LINSTOR acts as shared storage (resource is already accessible everywhere).

---

### `cpds` — Copy Resource Before Migration

**Arguments**: `SRC`, `DST`, `unused`, `VM_ID`, `DS_ID`

Clones a resource in place (same or nearby node). Used when OpenNebula needs to save a copy of the disk before a destructive operation.

---

### `delete` — Remove VM Disk

**Invoked by**: VM termination or disk detach  
**Arguments**: `SRC`, `VM_ID`, `DS_ID`

**What it does:**
- **Non-persistent disk**: Deactivates and deletes the VM-specific resource (`one-vm-*`)
- **Persistent disk**: Only deactivates (the image resource is preserved)
- **CDROM**: Checks if device is still open by other VMs before deactivating
- **Final VM delete**: Also cleans up context images

**Example:**
```
# VM 100 is destroyed
# For non-persistent disk 0: deletes one-vm-100-disk-0
# For persistent disk 1 (one-image-42): only deactivates, image preserved
# Cleans up context images one-vm-100-disk-2-*
```

---

### `resize` — Grow VM Disk

**Invoked by**: `onevm disk-resize`  
**Arguments**: `SRC`, `SIZE` (MB), `VM_ID`, `DS_ID`

Calls `resize_disk()` which:
1. Sets the new LINSTOR volume size
2. If QCOW2: runs `qemu-img resize` on the primary node

---

### `context` — Manage Context Images

**Invoked by**: VM context regeneration  
**Arguments**: Standard TM arguments

Cleans up old LINSTOR-based context images (pre-v3.x compatibility) and delegates to OpenNebula's built-in `tm/ssh/context` for the actual context ISO creation.

---

### `snap_create` — Crash-Consistent Snapshot

**Invoked by**: `onevm disk-snapshot-create`  
**Arguments**: `SRC`, `SNAP_ID`, `VM_ID`, `DS_ID`

Creates a point-in-time snapshot of the DRBD resource. This is **crash-consistent** — equivalent to pulling the power cord and restoring.

```
# Snapshot VM 100 disk 0
# Creates LINSTOR snapshot "snapshot-3" on resource "one-vm-100-disk-0"
```

---

### `snap_create_live` — Application-Consistent Snapshot

**Invoked by**: `onevm disk-snapshot-create` (with QEMU guest agent)  
**Arguments**: `SRC`, `SNAP_ID`, `VM_ID`, `DS_ID`

**This is the crown jewel of v3.0.7.** Creates an application-consistent snapshot by:

1. **Determines the host** where the VM is running via `get_in_use_node()`
2. **Freezes the guest filesystem** using the QEMU guest agent:
   ```
   virsh qemu-agent-command one-100 '{"execute":"guest-fsfreeze-freeze"}'
   ```
3. **Creates the LINSTOR snapshot** while the filesystem is frozen
4. **Thaws the filesystem** in a `try/finally` block (guaranteed execution)
5. **Signal handlers** (SIGTERM, SIGINT, SIGHUP) also trigger thaw for safety

**Key implementation detail**: Commands are base64-encoded to preserve JSON quotes through SSH:
```python
freeze_raw = "virsh --connect qemu:///system qemu-agent-command one-100 '{\"execute\":\"guest-fsfreeze-freeze\"}'"
freeze_cmd = "echo <base64> | base64 -d | bash"
```

**Fallback**: If freeze fails (no guest agent installed), continues with crash-consistent snapshot.

**Example workflow:**
```
1. Determine VM 100 is running on node1
2. SSH to node1: freeze guest filesystem
3. Create LINSTOR snapshot "snapshot-3" on "one-vm-100-disk-0"
4. SSH to node1: thaw guest filesystem (guaranteed via try/finally)
```

---

### TM `snap_delete` — Delete VM Snapshot

Deletes a snapshot from a VM disk resource.

---

### TM `snap_revert` — Revert VM to Snapshot

Reverts a VM disk to a previous snapshot state.

---

### `premigrate` — Prepare Live Migration

**Invoked by**: `onevm migrate` (live migration)  
**Arguments**: `SRC_HOST`, `DST_HOST`, `DST_PATH`, `VM_ID`, `DS_ID`

**What it does:**
1. Iterates over all VM disks that use the `linstor` TM driver
2. **Activates** each disk resource on the destination host
3. Sets `allow_two_primaries = True` (required for DRBD live migration — both source and destination need read-write access simultaneously)
4. Creates symlinks on the destination host
5. Handles context disk specially (may SCP if not LINSTOR-backed)
6. Calls `util.migrate_other()` to run OpenNebula's standard migration logic

**Example:**
```
# Live migrate VM 100 from host1 to host2
# 1. Activates one-vm-100-disk-0 on host2 (allow_two_primaries=True)
# 2. Activates one-vm-100-disk-1 on host2 (allow_two_primaries=True)
# 3. Creates symlinks on host2
# 4. OpenNebula performs QEMU live migration
```

---

### `postmigrate` — Finalize Live Migration

**Invoked by**: After successful live migration  
**Arguments**: `SRC_HOST`, `DST_HOST`, `DST_PATH`, `VM_ID`, `DS_ID`

**What it does:**
1. **Deactivates** all VM disks on the source host
2. Sets `allow_two_primaries = False` (restore normal DRBD mode)
3. Removes the VM directory from the source host
4. Calls `util.migrate_other()` for standard cleanup

---

### `failmigrate` — Rollback Failed Migration

**Type**: Bash script  
**Invoked by**: When live migration fails

Essentially runs `postmigrate` with source and destination swapped — deactivates on the (failed) destination and ensures the source remains active.

---

### TM `monitor` — Report Storage Capacity

Same as the datastore `monitor` — reports `USED_MB`, `TOTAL_MB`, `FREE_MB`.

---

### `prebackup` / `postbackup`

**Type**: Bash scripts  
Delegate to OpenNebula's built-in `tm/shared/prebackup` and `tm/shared/postbackup`.

---

### `prebackup_live` / `postbackup_live`

**Type**: Bash scripts  
Delegate to OpenNebula's built-in `tm/shared/prebackup_live` and `tm/shared/postbackup_live`.

---

## Encryption Support

Added in **v3.0.6**, deployed in Chennai datacenter.

### How it works

When encryption is enabled, LINSTOR creates volumes with a **LUKS layer** between DRBD and the storage backend:

```
┌──────────┐
│   DRBD   │  ← Network replication
├──────────┤
│   LUKS   │  ← Encryption (AES-256)
├──────────┤
│ Storage  │  ← Physical disk (LVM/ZFS)
└──────────┘
```

### Enabling encryption

**For datastore images** — set in the image template:
```
ENCRYPTION_ENABLED = "True"
PASSPHRASE = "your-secret-key"
```

**For VM disks** — set in the VM context:
```
CONTEXT = [
  ENCRYPTION_ENABLED = "True",
  ENCRYPTION_PASSPHRASE = "your-secret-key"
]
```

### Limitations when encryption is enabled

1. **Native LINSTOR clone is disabled** — all clones use copy mode (dd), which is slower
2. **Default passphrase** is `cXdlcnR5JEAxMjM0` if none is specified
3. Requires `cryptsetup` installed on all storage satellite nodes

---

## Deployment Guide

### Prerequisites

| Component | Requirement |
|-----------|------------|
| OpenNebula | 6.10.1 (tested) |
| LINSTOR | Controller + satellites configured |
| python-linstor | >= 0.9.5 |
| Storage nodes | `cryptsetup` and `socat` installed |

### Installation Steps

1. **Copy driver files to OpenNebula remotes:**
   ```bash
   # On the OpenNebula frontend:
   scp -r datastore/linstor/ /var/lib/one/remotes/datastore/linstor/
   scp -r tm/linstor/ /var/lib/one/remotes/tm/linstor/
   ```

2. **Sync to all hosts:**
   ```bash
   onehost sync -f
   ```

3. **Verify on satellite nodes:**
   ```bash
   # Ensure required packages
   which cryptsetup   # Required for encryption
   which socat        # Required for LINSTOR communication
   ```

4. **Configure OpenNebula datastore:**
   ```bash
   # Create a LINSTOR-backed datastore
   onedatastore create <<EOF
   NAME = "linstor_images"
   TM_MAD = "linstor"
   DS_MAD = "linstor"
   LINSTOR_CONTROLLERS = "linstor://controller1:3370"
   LINSTOR_RESOURCE_GROUP = "opennebula_default"
   EOF
   ```

### Release Process

1. Create a branch for changes
2. Inform dev teams before deploying to dev environment
3. Test thoroughly in E2E test environment
4. Submit to SRE team for production rollout
5. SRE creates a ticket in [Zoho Sprints](https://sprints.zoho.com/workspace/e2enetworks#projectdetails/P14)
6. SRE schedules production rollout

---

## Operational Workflows

### VM Lifecycle with LINSTOR

```
Image Created (datastore/mkfs or datastore/cp)
    │
    ▼
Image Cloned for VM (tm/clone) ─── or ─── Image Linked (tm/ln) [persistent]
    │                                              │
    ▼                                              ▼
VM Running ◄──────────────────────────────────────►
    │
    ├── Snapshot (tm/snap_create or tm/snap_create_live)
    ├── Resize (tm/resize)
    ├── Live Migrate (tm/premigrate → tm/postmigrate)
    │
    ▼
VM Terminated (tm/delete)
    │
    ├── Non-persistent: Resource deleted
    └── Persistent: Resource deactivated (image preserved)
```

### Live Migration Flow

```
premigrate                          postmigrate
    │                                    │
    ├─ Activate disks on DST             ├─ Deactivate disks on SRC
    ├─ allow_two_primaries = True        ├─ allow_two_primaries = False
    ├─ Create symlinks on DST            ├─ Remove VM dir on SRC
    ├─ Handle context disk               └─ Done
    └─ QEMU live migration starts
```

### Live Snapshot Flow (snap_create_live)

```
1. Find VM host via get_in_use_node()
2. Register signal handlers (SIGTERM/SIGINT/SIGHUP → thaw)
3. Freeze guest filesystem (QEMU guest agent)
4. Create LINSTOR snapshot
5. Thaw guest filesystem (try/finally guarantees execution)
```

---

## Troubleshooting

### Log locations

| Log File | Content |
|----------|---------|
| `/var/log/one/linstor_driver_datastore.log` | Datastore operations |
| `/var/log/one/linstor_driver_tm.log` | TM operations |
| `/var/log/one/oned.log` | OpenNebula daemon (util.log_info output) |

### Common issues

**Resource stuck in "Deleting" state:**
```bash
# Check for remaining snapshots
linstor snapshot list --resource one-image-42
# Manually delete if needed
linstor snapshot delete one-image-42 snapshot-1
linstor resource-definition delete one-image-42
```

**Live snapshot freeze fails:**
- Ensure `qemu-guest-agent` is installed and running inside the VM
- Check that the VM definition includes a `virtio-serial` channel for the guest agent
- The driver falls back to crash-consistent snapshot automatically

**Encryption clone is slow:**
- Expected: encryption forces copy-mode clone (dd instead of native LINSTOR clone)
- Monitor with: `tail -f /var/log/one/linstor_driver_tm.log`

**Migration fails with "allow_two_primaries" error:**
- DRBD may not support this on the current backend
- Check DRBD version: `drbdadm --version`
- Ensure both nodes have the resource defined

**Device path not found:**
```bash
# Check DRBD device existence
ls /dev/drbd/by-res/one-image-42/
# Check minor number
linstor volume list --resource one-image-42
```
