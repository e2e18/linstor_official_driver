# LINSTOR Driver Test Cases for OpenNebula

## Pre-requisites

- OpenNebula frontend running with LINSTOR driver deployed
- LINSTOR controller and at least 2 satellite (drbd) nodes online
- At least 1 compute host registered in OpenNebula
- A base OS image (e.g., `one-image-91`) already uploaded and in READY state
- A virtual network configured and available
- SSH access to all nodes
- Log files accessible:
  - TM logs: `/var/log/one/linstor_driver_tm.log`
  - Datastore logs: `/var/log/one/linstor_driver_datastore.log`
  - Per-VM logs: `/var/log/one/<VM_ID>.log`

## Log Verification (Apply After Every Test)

After each test step, verify:
```bash
# Check TM driver log
tail -20 /var/log/one/linstor_driver_tm.log

# Check datastore driver log
tail -20 /var/log/one/linstor_driver_datastore.log

# Check per-VM log
tail -20 /var/log/one/<VM_ID>.log

# Check LINSTOR resource state
linstor resource list -r <resource_name>
```

---

## TC-01: VM Creation from Image

**Description:** Create a new VM from an existing OS image. Verifies that the
LINSTOR driver correctly clones the image resource, creates a diskful replica
on a DRBD storage node, and activates a diskless resource on the compute host
where the VM runs.

**Pre-condition:** Base image is in READY state, LINSTOR resource for image exists.

**Steps:**
1. Create a VM using a template referencing the base image.
   ```bash
   onevm create --name test-vm-tc01 --cpu 1 --memory 1024 --disk <IMAGE_ID> --nic <VNET_ID>
   ```
2. Wait for VM to reach RUNNING state.
   ```bash
   onevm show <VM_ID> | grep STATE
   ```
3. Verify LINSTOR resource is created.
   ```bash
   linstor resource list -r one-vm-<VM_ID>-disk-0
   ```
4. Verify volume is UpToDate on DRBD node and Diskless on compute host.
   ```bash
   linstor volume list -r one-vm-<VM_ID>-disk-0
   ```
5. Check driver logs for entry/exit messages.
   ```bash
   grep "<VM_ID>" /var/log/one/linstor_driver_tm.log
   ```

**Expected Result:**
- VM reaches RUNNING state.
- `one-vm-<VM_ID>-disk-0` resource exists with 1 UpToDate diskful + 1 Diskless (InUse) on compute host.
- TM log shows: `Entering tm clone` and `Exiting tm clone successfully`.

---

## TC-02: VM Snapshot Create

**Description:** Create a snapshot of a running VM. Verifies that the LINSTOR
driver creates a DRBD snapshot on the diskful node(s) and that the snapshot
is recorded in LINSTOR.

**Pre-condition:** VM from TC-01 is in RUNNING state.

**Steps:**
1. Create a snapshot of the VM.
   ```bash
   onevm snapshot-create <VM_ID> --name "snap-tc02"
   ```
2. Wait for operation to complete.
   ```bash
   onevm show <VM_ID> | grep -A5 SNAPSHOT
   ```
3. Verify snapshot exists in LINSTOR.
   ```bash
   linstor snapshot list -r one-vm-<VM_ID>-disk-0
   ```
4. Check driver logs.
   ```bash
   grep "snap_create" /var/log/one/linstor_driver_tm.log | tail -5
   ```

**Expected Result:**
- Snapshot appears in `onevm show` output.
- LINSTOR snapshot `snapshot-<SNAP_ID>` exists with state `Successful`.
- TM log shows: `Entering tm/snap_create` and `Exiting tm/snap_create successfully`.

---

## TC-03: VM Snapshot with Live Filesystem Freeze (snap_create_live)

**Description:** Create a disk snapshot on a running VM using the live snapshot
path. Verifies that the QEMU guest agent freezes the filesystem before
snapshotting and thaws it afterward, ensuring crash-consistent snapshots.

**Pre-condition:** VM is RUNNING with QEMU guest agent installed and enabled.

**Steps:**
1. Create a disk snapshot.
   ```bash
   onevm disk-snapshot-create <VM_ID> <DISK_ID> "livesnap-tc03"
   ```
2. Wait for operation to complete.
   ```bash
   onevm show <VM_ID>
   ```
3. Verify snapshot in LINSTOR.
   ```bash
   linstor snapshot list -r one-vm-<VM_ID>-disk-0
   ```
4. Check driver logs for freeze/thaw messages.
   ```bash
   grep "snap_create_live\|Freezing\|Thawing" /var/log/one/linstor_driver_tm.log | tail -10
   ```

**Expected Result:**
- Disk snapshot created successfully.
- LINSTOR snapshot exists with state `Successful`.
- TM log shows: `Entering tm/snap_create_live`, `Freezing guest filesystem`, `Thawing guest filesystem`, `Exiting tm/snap_create_live successfully`.

---

## TC-04: VM Snapshot Restore (Revert)

**Description:** Revert a VM to a previously created snapshot. Verifies that the
LINSTOR driver rolls back the resource to the snapshot state.

**Pre-condition:** VM from TC-01 is powered off, snapshot from TC-02 exists.

**Steps:**
1. Power off the VM.
   ```bash
   onevm poweroff <VM_ID>
   ```
2. Revert to the snapshot.
   ```bash
   onevm snapshot-revert <VM_ID> <SNAP_ID>
   ```
3. Start the VM again.
   ```bash
   onevm resume <VM_ID>
   ```
4. Verify VM boots with reverted state.
5. Check driver logs.
   ```bash
   grep "snap_revert" /var/log/one/linstor_driver_tm.log | tail -5
   ```

**Expected Result:**
- VM reverts to snapshot state and boots successfully.
- TM log shows: `Entering tm/snap_revert` and `Exiting tm/snap_revert successfully`.

---

## TC-05: VM Snapshot Delete

**Description:** Delete a previously created VM snapshot. Verifies that the
LINSTOR driver removes the snapshot from DRBD nodes.

**Pre-condition:** Snapshot from TC-02 or TC-03 exists.

**Steps:**
1. Delete the snapshot.
   ```bash
   onevm snapshot-delete <VM_ID> <SNAP_ID>
   ```
2. Verify snapshot is removed from LINSTOR.
   ```bash
   linstor snapshot list -r one-vm-<VM_ID>-disk-0
   ```
3. Check driver logs.
   ```bash
   grep "snap_delete" /var/log/one/linstor_driver_tm.log | tail -5
   ```

**Expected Result:**
- Snapshot removed from OpenNebula.
- Snapshot no longer listed in `linstor snapshot list`.
- TM log shows: `Entering tm/snap_delete` and `Exiting tm/snap_delete successfully`.

---

## TC-06: Save VM Disk as Image (cpds)

**Description:** Save a running/stopped VM's disk as a new persistent image in
the datastore. Verifies that the LINSTOR driver clones the VM disk resource
into a new image resource.

**Pre-condition:** VM from TC-01 exists (running or stopped).

**Steps:**
1. Power off the VM (recommended for consistency).
   ```bash
   onevm poweroff <VM_ID>
   ```
2. Save the disk as a new image.
   ```bash
   onevm disk-saveas <VM_ID> <DISK_ID> "saved-image-tc06"
   ```
3. Wait for the image to reach READY state.
   ```bash
   oneimage show <NEW_IMAGE_ID> | grep STATE
   ```
4. Verify the new LINSTOR resource exists.
   ```bash
   linstor resource list -r one-image-<NEW_IMAGE_ID>
   linstor volume list -r one-image-<NEW_IMAGE_ID>
   ```
5. Check driver logs.
   ```bash
   grep "cpds" /var/log/one/linstor_driver_tm.log | tail -5
   ```

**Expected Result:**
- New image created in READY state.
- LINSTOR resource `one-image-<NEW_IMAGE_ID>` exists with UpToDate diskful.
- TM log shows: `Entering tm cpds` and `Exiting tm cpds with success`.

---

## TC-07: Create VM from Saved Image

**Description:** Create a new VM using the image saved in TC-06. Verifies that
the saved image can be used as a source for new VM deployments.

**Pre-condition:** Image from TC-06 is in READY state.

**Steps:**
1. Create a new VM from the saved image.
   ```bash
   onevm create --name test-vm-tc07 --cpu 1 --memory 1024 --disk <SAVED_IMAGE_ID> --nic <VNET_ID>
   ```
2. Wait for VM to reach RUNNING state.
   ```bash
   onevm show <VM_ID> | grep STATE
   ```
3. Verify LINSTOR resource.
   ```bash
   linstor resource list -r one-vm-<VM_ID>-disk-0
   ```
4. SSH into the VM and verify it works.

**Expected Result:**
- VM boots successfully from the saved image.
- LINSTOR clone resource exists with UpToDate state.

---

## TC-08: Delete Saved Image

**Description:** Delete the image saved in TC-06. Verifies that the LINSTOR
driver removes the image resource and all associated snapshots from DRBD nodes.

**Pre-condition:** Image from TC-06 exists, no VMs are using it.

**Steps:**
1. Delete the image.
   ```bash
   oneimage delete <SAVED_IMAGE_ID>
   ```
2. Verify the LINSTOR resource is deleted.
   ```bash
   linstor resource list -r one-image-<SAVED_IMAGE_ID>
   ```
3. Check driver logs.
   ```bash
   grep "datastore rm" /var/log/one/linstor_driver_datastore.log | tail -5
   ```

**Expected Result:**
- Image removed from OpenNebula.
- LINSTOR resource `one-image-<SAVED_IMAGE_ID>` no longer exists.
- Datastore log shows: `Entering datastore rm` and `Exiting datastore rm successfully`.

---

## TC-09: Disk Resize (Increase Disk Size)

**Description:** Increase the disk size of a running VM. Verifies that the LINSTOR
driver resizes the DRBD volume and the guest filesystem sees the new size.

**Pre-condition:** VM from TC-01 is in RUNNING state.

**Steps:**
1. Note the current disk size.
   ```bash
   linstor volume list -r one-vm-<VM_ID>-disk-0
   ```
2. Resize the disk (e.g., increase by 2GB).
   ```bash
   onevm disk-resize <VM_ID> <DISK_ID> <NEW_SIZE_MB>
   ```
3. Verify LINSTOR volume size increased.
   ```bash
   linstor volume list -r one-vm-<VM_ID>-disk-0
   ```
4. SSH into the VM and verify the new size is visible.
   ```bash
   ssh <VM_IP> "lsblk"
   ssh <VM_IP> "df -h"
   ```
5. Check driver logs.
   ```bash
   grep "resize" /var/log/one/linstor_driver_tm.log | tail -5
   ```

**Expected Result:**
- LINSTOR volume size reflects the new size.
- Guest OS sees the increased disk space (may need `resize2fs` or similar).
- TM log shows: `Entering tm resize` and `Exiting tm resize successfully`.

---

## TC-10: Increase CPU and RAM (VM Resize)

**Description:** Increase the CPU and RAM of a VM. This operation is handled by
OpenNebula core (not the LINSTOR driver), but it must not break the LINSTOR
disk attachment.

**Pre-condition:** VM from TC-01 is in RUNNING or POWERED OFF state.

**Steps:**
1. Power off the VM if hot-resize is not supported.
   ```bash
   onevm poweroff <VM_ID>
   ```
2. Resize CPU and memory.
   ```bash
   onevm resize <VM_ID> --cpu 2 --memory 2048
   ```
3. Resume the VM.
   ```bash
   onevm resume <VM_ID>
   ```
4. Verify the new CPU/RAM inside the VM.
   ```bash
   ssh <VM_IP> "nproc && free -m"
   ```
5. Verify LINSTOR resource is still healthy.
   ```bash
   linstor resource list -r one-vm-<VM_ID>-disk-0
   ```

**Expected Result:**
- VM runs with updated CPU and RAM.
- LINSTOR resource remains UpToDate and InUse, no errors.

---

## TC-11: Attach Additional Volume to VM

**Description:** Create a new data disk image and attach it to a running VM.
Verifies that the LINSTOR driver deploys a new resource and activates it on
the compute host.

**Pre-condition:** VM from TC-01 is in RUNNING state.

**Steps:**
1. Create a new datablock image.
   ```bash
   oneimage create --name "datavol-tc11" --size 2048 --type DATABLOCK --persistent --datastore <DS_ID>
   ```
2. Wait for image to be READY.
   ```bash
   oneimage show <DATAVOL_IMAGE_ID> | grep STATE
   ```
3. Verify LINSTOR resource for the image.
   ```bash
   linstor resource list -r one-image-<DATAVOL_IMAGE_ID>
   ```
4. Attach the disk to the VM.
   ```bash
   onevm disk-attach <VM_ID> --image <DATAVOL_IMAGE_ID>
   ```
5. Verify the new disk inside the VM.
   ```bash
   ssh <VM_IP> "lsblk"
   ```
6. Verify LINSTOR resource is activated on the compute host.
   ```bash
   linstor resource list -r one-image-<DATAVOL_IMAGE_ID>
   ```
7. Check driver logs.
   ```bash
   grep "<VM_ID>" /var/log/one/linstor_driver_tm.log | tail -10
   ```

**Expected Result:**
- New disk visible inside the VM.
- LINSTOR resource shows InUse/Diskless on compute host + UpToDate on DRBD node.
- TM log shows: `Entering tm ln` and `Exiting tm ln successfully`.
- Datastore log shows: `Entering datastore mkfs` and `Exiting datastore mkfs successfully`.

---

## TC-12: Detach Volume from VM

**Description:** Detach a previously attached data disk from a running VM.
Verifies that the LINSTOR driver deactivates the resource on the compute host.

**Pre-condition:** VM from TC-01 has the additional volume from TC-11 attached.

**Steps:**
1. Detach the disk.
   ```bash
   onevm disk-detach <VM_ID> <DISK_ID>
   ```
2. Verify disk is removed from VM.
   ```bash
   ssh <VM_IP> "lsblk"
   ```
3. Verify LINSTOR resource is deactivated on compute host.
   ```bash
   linstor resource list -r one-image-<DATAVOL_IMAGE_ID>
   ```
4. Check driver logs.
   ```bash
   grep "<VM_ID>" /var/log/one/linstor_driver_tm.log | tail -10
   ```

**Expected Result:**
- Disk no longer visible inside VM.
- LINSTOR resource no longer InUse on compute host (diskless removed or deactivated).
- TM log shows: `Entering tm mvds` and `Exiting tm mvds successfully`.

---

## TC-13: Volume Snapshot (Disk Snapshot on Attached Volume)

**Description:** Create a snapshot of an attached data volume. Verifies that the
LINSTOR driver creates a snapshot of the specific disk resource.

**Pre-condition:** VM has the data volume from TC-11 attached.

**Steps:**
1. Create a disk snapshot.
   ```bash
   onevm disk-snapshot-create <VM_ID> <DISK_ID> "volsnap-tc13"
   ```
2. Verify snapshot in LINSTOR.
   ```bash
   linstor snapshot list -r one-image-<DATAVOL_IMAGE_ID>
   ```
3. Check driver logs.
   ```bash
   grep "snap_create" /var/log/one/linstor_driver_tm.log | tail -5
   ```

**Expected Result:**
- Snapshot created successfully.
- LINSTOR snapshot exists with state `Successful`.
- TM log shows: `Entering tm/snap_create` and `Exiting tm/snap_create successfully`.

---

## TC-14: Volume Snapshot Revert

**Description:** Revert an attached data volume to a previous snapshot. Verifies
that the LINSTOR driver rolls back the volume resource.

**Pre-condition:** Snapshot from TC-13 exists, VM is powered off.

**Steps:**
1. Power off the VM.
   ```bash
   onevm poweroff <VM_ID>
   ```
2. Revert the disk to the snapshot.
   ```bash
   onevm disk-snapshot-revert <VM_ID> <DISK_ID> <SNAP_ID>
   ```
3. Resume the VM.
   ```bash
   onevm resume <VM_ID>
   ```
4. Verify the data is reverted.
5. Check driver logs.
   ```bash
   grep "snap_revert" /var/log/one/linstor_driver_tm.log | tail -5
   ```

**Expected Result:**
- Volume data reverted to snapshot state.
- TM log shows: `Entering tm/snap_revert` and `Exiting tm/snap_revert successfully`.

---

## TC-15: Volume Snapshot Delete

**Description:** Delete a volume snapshot. Verifies that the LINSTOR driver
removes the snapshot from DRBD nodes.

**Pre-condition:** Snapshot from TC-13 exists.

**Steps:**
1. Delete the disk snapshot.
   ```bash
   onevm disk-snapshot-delete <VM_ID> <DISK_ID> <SNAP_ID>
   ```
2. Verify snapshot is removed from LINSTOR.
   ```bash
   linstor snapshot list -r one-image-<DATAVOL_IMAGE_ID>
   ```
3. Check driver logs.
   ```bash
   grep "snap_delete" /var/log/one/linstor_driver_tm.log | tail -5
   ```

**Expected Result:**
- Snapshot deleted from OpenNebula.
- Snapshot no longer listed in `linstor snapshot list`.
- TM log shows: `Entering tm/snap_delete` and `Exiting tm/snap_delete successfully`.

---

## TC-16: Delete Attached Volume (Image)

**Description:** Delete the data volume image after detaching from VM. Verifies
that the LINSTOR driver removes the resource and all snapshots.

**Pre-condition:** Volume from TC-11 is detached from VM (TC-12 completed).

**Steps:**
1. Delete the image.
   ```bash
   oneimage delete <DATAVOL_IMAGE_ID>
   ```
2. Verify LINSTOR resource is deleted.
   ```bash
   linstor resource list -r one-image-<DATAVOL_IMAGE_ID>
   ```
3. Check driver logs.
   ```bash
   grep "datastore rm" /var/log/one/linstor_driver_datastore.log | tail -5
   ```

**Expected Result:**
- Image deleted from OpenNebula.
- LINSTOR resource no longer exists.
- Datastore log shows: `Entering datastore rm` and `Exiting datastore rm successfully`.

---

## TC-17: VM Delete

**Description:** Terminate and delete the test VM. Verifies that the LINSTOR
driver cleans up all resources — disk resources, context resources, and
symlinks on compute host.

**Pre-condition:** VM from TC-01 exists (any state).

**Steps:**
1. Terminate the VM.
   ```bash
   onevm terminate --hard <VM_ID>
   ```
2. Wait for VM to reach DONE state.
   ```bash
   onevm show <VM_ID> | grep STATE
   ```
3. Verify LINSTOR resource for VM disk is deleted (non-persistent disk).
   ```bash
   linstor resource list -r one-vm-<VM_ID>-disk-0
   ```
4. Check driver logs.
   ```bash
   grep "<VM_ID>" /var/log/one/linstor_driver_tm.log | tail -10
   ```

**Expected Result:**
- VM reaches DONE state.
- LINSTOR resource `one-vm-<VM_ID>-disk-0` no longer exists (for non-persistent disks).
- TM log shows: `Entering tm delete` and `Exiting tm delete successfully`.

---

## TC-18: VM Live Migration

**Description:** Live migrate a running VM from one compute host to another.
Verifies that the LINSTOR driver activates the resource on the destination
host, migrates the VM, and deactivates on the source host.

**Pre-condition:** VM is RUNNING, at least 2 compute hosts available.

**Steps:**
1. Note the current host.
   ```bash
   onevm show <VM_ID> | grep HOST
   ```
2. Migrate the VM.
   ```bash
   onevm migrate --live <VM_ID> <DEST_HOST_ID>
   ```
3. Wait for migration to complete.
   ```bash
   onevm show <VM_ID> | grep HOST
   ```
4. Verify LINSTOR resource is now InUse on the new host.
   ```bash
   linstor resource list -r one-vm-<VM_ID>-disk-0
   ```
5. Check driver logs.
   ```bash
   grep "premigrate\|postmigrate" /var/log/one/linstor_driver_tm.log | tail -10
   ```

**Expected Result:**
- VM running on new host without interruption.
- LINSTOR resource shows Diskless/InUse on new host, old host deactivated.
- TM log shows: `Entering tm/premigrate`, `Exiting tm/premigrate successfully`, `Entering tm/postmigrate`, `Exiting tm/postmigrate successfully`.

---

## TC-19: Create VM with Encryption Enabled

**Description:** Create a VM with disk encryption enabled. Verifies that the
LINSTOR driver creates the resource with LUKS layer and encrypts the volume.

**Pre-condition:** Template has ENCRYPTION_ENABLED=YES and ENCRYPTION_PASSPHRASE set in CONTEXT.

**Steps:**
1. Create a VM with encryption parameters in the template.
   ```bash
   onevm create <ENCRYPTED_TEMPLATE_ID>
   ```
2. Wait for VM to reach RUNNING state.
3. Verify LINSTOR resource has LUKS layer.
   ```bash
   linstor resource list -r one-vm-<VM_ID>-disk-0
   ```
4. Verify LUKS in the layer stack.
   ```bash
   linstor volume list -r one-vm-<VM_ID>-disk-0
   ```

**Expected Result:**
- VM running with encrypted disk.
- LINSTOR resource shows `DRBD,LUKS,STORAGE` in Layers column.
- TM log shows: `Entering tm clone` with encryption=True.

---

## TC-20: Datastore Monitor

**Description:** Verify the datastore monitor reports correct storage usage.
Verifies that the LINSTOR driver correctly queries storage pool capacity.

**Steps:**
1. Check datastore info in OpenNebula.
   ```bash
   onedatastore show <DS_ID>
   ```
2. Compare with LINSTOR storage pool data.
   ```bash
   linstor storage-pool list -s data
   ```
3. Check driver logs.
   ```bash
   grep "monitor" /var/log/one/linstor_driver_datastore.log | tail -5
   grep "monitor" /var/log/one/linstor_driver_tm.log | tail -5
   ```

**Expected Result:**
- USED_MB, TOTAL_MB, FREE_MB values in OpenNebula are consistent with LINSTOR pool data.
- Logs show: `Entering datastore monitor` and `Exiting datastore monitor` with values.

---

## Test Execution Order

| Order | Test Case | Dependency     |
|-------|-----------|----------------|
| 1     | TC-01     | None           |
| 2     | TC-02     | TC-01          |
| 3     | TC-03     | TC-01          |
| 4     | TC-04     | TC-02          |
| 5     | TC-05     | TC-02 or TC-03 |
| 6     | TC-09     | TC-01          |
| 7     | TC-10     | TC-01          |
| 8     | TC-06     | TC-01          |
| 9     | TC-07     | TC-06          |
| 10    | TC-08     | TC-06, TC-07   |
| 11    | TC-11     | TC-01          |
| 12    | TC-13     | TC-11          |
| 13    | TC-14     | TC-13          |
| 14    | TC-15     | TC-13          |
| 15    | TC-12     | TC-11          |
| 16    | TC-16     | TC-12          |
| 17    | TC-18     | TC-01          |
| 18    | TC-19     | None           |
| 19    | TC-20     | None           |
| 20    | TC-17     | All above      |

---

## Test Result Template

| TC ID | Description               | Status | LINSTOR Verified | Log Verified | Notes |
|-------|---------------------------|--------|------------------|--------------|-------|
| TC-01 | VM Creation               |        |                  |              |       |
| TC-02 | Snapshot Create           |        |                  |              |       |
| TC-03 | Live Snapshot (fsfreeze)  |        |                  |              |       |
| TC-04 | Snapshot Restore          |        |                  |              |       |
| TC-05 | Snapshot Delete           |        |                  |              |       |
| TC-06 | Save Disk as Image        |        |                  |              |       |
| TC-07 | Create VM from Saved Img  |        |                  |              |       |
| TC-08 | Delete Saved Image        |        |                  |              |       |
| TC-09 | Disk Resize               |        |                  |              |       |
| TC-10 | CPU/RAM Resize            |        |                  |              |       |
| TC-11 | Attach Volume             |        |                  |              |       |
| TC-12 | Detach Volume             |        |                  |              |       |
| TC-13 | Volume Snapshot           |        |                  |              |       |
| TC-14 | Volume Snapshot Revert    |        |                  |              |       |
| TC-15 | Volume Snapshot Delete    |        |                  |              |       |
| TC-16 | Delete Volume             |        |                  |              |       |
| TC-17 | VM Delete                 |        |                  |              |       |
| TC-18 | VM Live Migration         |        |                  |              |       |
| TC-19 | VM with Encryption        |        |                  |              |       |
| TC-20 | Datastore Monitor         |        |                  |              |       |
