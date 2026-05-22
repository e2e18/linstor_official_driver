#!/usr/bin/env python3
"""Generate LINSTOR Driver Test Cases Excel file."""

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

wb = Workbook()

# ── Color / style constants ──
HEADER_FILL = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
HEADER_FONT = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
SECTION_FILL = PatternFill(start_color="D6E4F0", end_color="D6E4F0", fill_type="solid")
SECTION_FONT = Font(name="Calibri", bold=True, size=11)
BODY_FONT = Font(name="Calibri", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
CENTER = Alignment(horizontal="center", vertical="top", wrap_text=True)
THIN_BORDER = Border(
    left=Side(style="thin"),
    right=Side(style="thin"),
    top=Side(style="thin"),
    bottom=Side(style="thin"),
)

PASS_FILL = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
FAIL_FILL = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")


# ════════════════════════════════════════════
# Sheet 1 – Test Cases
# ════════════════════════════════════════════
ws = wb.active
ws.title = "Test Cases"

headers = [
    "TC ID", "Category", "Test Case Name", "Description",
    "Pre-Condition", "Steps", "Expected Result",
    "LINSTOR Verification Command", "Log Verification Command",
    "Dependency",
]
col_widths = [8, 16, 28, 45, 30, 55, 45, 45, 45, 12]

for col_idx, (header, width) in enumerate(zip(headers, col_widths), 1):
    cell = ws.cell(row=1, column=col_idx, value=header)
    cell.font = HEADER_FONT
    cell.fill = HEADER_FILL
    cell.alignment = CENTER
    cell.border = THIN_BORDER
    ws.column_dimensions[cell.column_letter].width = width

test_cases = [
    {
        "id": "TC-01",
        "cat": "VM Lifecycle",
        "name": "VM Creation from Image",
        "desc": "Create a new VM from an existing OS image. Verifies that the LINSTOR driver clones the image resource, creates a diskful replica on a DRBD node, and activates a diskless on the compute host.",
        "pre": "Base image in READY state.\nLINSTOR resource for image exists.\nVirtual network available.",
        "steps": "1. Create VM:\n   onevm create --name test-vm --cpu 1 --memory 1024 --disk <IMAGE_ID> --nic <VNET_ID>\n2. Wait for RUNNING state:\n   onevm show <VM_ID> | grep STATE\n3. Verify LINSTOR resource:\n   linstor resource list -r one-vm-<VM_ID>-disk-0\n4. Verify volume is UpToDate:\n   linstor volume list -r one-vm-<VM_ID>-disk-0\n5. Check driver logs.",
        "expected": "- VM reaches RUNNING state.\n- one-vm-<VM_ID>-disk-0 exists with 1 UpToDate diskful + 1 Diskless (InUse) on compute host.\n- TM log: Entering tm clone / Exiting tm clone successfully.",
        "linstor_cmd": "linstor resource list -r one-vm-<VM_ID>-disk-0\nlinstor volume list -r one-vm-<VM_ID>-disk-0",
        "log_cmd": "grep \"<VM_ID>\" /var/log/one/linstor_driver_tm.log\ngrep \"clone\" /var/log/one/linstor_driver_tm.log | tail -5",
        "dep": "None",
    },
    {
        "id": "TC-02",
        "cat": "Snapshot",
        "name": "VM Snapshot Create",
        "desc": "Create a snapshot of a running VM. Verifies that the LINSTOR driver creates a DRBD snapshot on the diskful node(s).",
        "pre": "VM from TC-01 is in RUNNING state.",
        "steps": "1. Create snapshot:\n   onevm snapshot-create <VM_ID> --name \"snap-tc02\"\n2. Wait for completion:\n   onevm show <VM_ID> | grep -A5 SNAPSHOT\n3. Verify snapshot in LINSTOR:\n   linstor snapshot list -r one-vm-<VM_ID>-disk-0\n4. Check driver logs.",
        "expected": "- Snapshot appears in onevm show output.\n- LINSTOR snapshot snapshot-<SNAP_ID> exists with state Successful.\n- TM log: Entering tm/snap_create / Exiting tm/snap_create successfully.",
        "linstor_cmd": "linstor snapshot list -r one-vm-<VM_ID>-disk-0",
        "log_cmd": "grep \"snap_create\" /var/log/one/linstor_driver_tm.log | tail -5",
        "dep": "TC-01",
    },
    {
        "id": "TC-03",
        "cat": "Snapshot",
        "name": "Live Snapshot with Filesystem Freeze",
        "desc": "Create a disk snapshot on a running VM using the live snapshot path. Verifies QEMU guest agent freezes filesystem before snapshot and thaws afterward.",
        "pre": "VM is RUNNING with QEMU guest agent installed and enabled.",
        "steps": "1. Create disk snapshot:\n   onevm disk-snapshot-create <VM_ID> <DISK_ID> \"livesnap-tc03\"\n2. Wait for completion.\n3. Verify snapshot in LINSTOR:\n   linstor snapshot list -r one-vm-<VM_ID>-disk-0\n4. Check logs for freeze/thaw messages.",
        "expected": "- Disk snapshot created successfully.\n- LINSTOR snapshot exists with state Successful.\n- TM log: Freezing guest filesystem / Thawing guest filesystem / Exiting tm/snap_create_live successfully.",
        "linstor_cmd": "linstor snapshot list -r one-vm-<VM_ID>-disk-0",
        "log_cmd": "grep \"snap_create_live\\|Freezing\\|Thawing\" /var/log/one/linstor_driver_tm.log | tail -10",
        "dep": "TC-01",
    },
    {
        "id": "TC-04",
        "cat": "Snapshot",
        "name": "VM Snapshot Restore (Revert)",
        "desc": "Revert a VM to a previously created snapshot. Verifies that the LINSTOR driver rolls back the resource to the snapshot state.",
        "pre": "VM powered off. Snapshot from TC-02 exists.",
        "steps": "1. Power off VM:\n   onevm poweroff <VM_ID>\n2. Revert to snapshot:\n   onevm snapshot-revert <VM_ID> <SNAP_ID>\n3. Resume VM:\n   onevm resume <VM_ID>\n4. Verify VM boots with reverted state.\n5. Check driver logs.",
        "expected": "- VM reverts to snapshot state and boots successfully.\n- TM log: Entering tm/snap_revert / Exiting tm/snap_revert successfully.",
        "linstor_cmd": "linstor resource list -r one-vm-<VM_ID>-disk-0",
        "log_cmd": "grep \"snap_revert\" /var/log/one/linstor_driver_tm.log | tail -5",
        "dep": "TC-02",
    },
    {
        "id": "TC-05",
        "cat": "Snapshot",
        "name": "VM Snapshot Delete",
        "desc": "Delete a previously created VM snapshot. Verifies that the LINSTOR driver removes the snapshot from DRBD nodes.",
        "pre": "Snapshot from TC-02 or TC-03 exists.",
        "steps": "1. Delete snapshot:\n   onevm snapshot-delete <VM_ID> <SNAP_ID>\n2. Verify snapshot removed from LINSTOR:\n   linstor snapshot list -r one-vm-<VM_ID>-disk-0\n3. Check driver logs.",
        "expected": "- Snapshot removed from OpenNebula.\n- Snapshot not listed in linstor snapshot list.\n- TM log: Entering tm/snap_delete / Exiting tm/snap_delete successfully.",
        "linstor_cmd": "linstor snapshot list -r one-vm-<VM_ID>-disk-0",
        "log_cmd": "grep \"snap_delete\" /var/log/one/linstor_driver_tm.log | tail -5",
        "dep": "TC-02",
    },
    {
        "id": "TC-06",
        "cat": "Image",
        "name": "Save VM Disk as Image (cpds)",
        "desc": "Save a VM's disk as a new persistent image in the datastore. Verifies the LINSTOR driver clones the VM disk resource into a new image resource.",
        "pre": "VM from TC-01 exists (running or stopped).",
        "steps": "1. Power off VM:\n   onevm poweroff <VM_ID>\n2. Save disk as image:\n   onevm disk-saveas <VM_ID> <DISK_ID> \"saved-image-tc06\"\n3. Wait for image READY state:\n   oneimage show <NEW_IMAGE_ID> | grep STATE\n4. Verify LINSTOR resource:\n   linstor resource list -r one-image-<NEW_IMAGE_ID>\n5. Check driver logs.",
        "expected": "- New image in READY state.\n- LINSTOR resource one-image-<NEW_IMAGE_ID> exists with UpToDate diskful.\n- TM log: Entering tm cpds / Exiting tm cpds with success.",
        "linstor_cmd": "linstor resource list -r one-image-<NEW_IMAGE_ID>\nlinstor volume list -r one-image-<NEW_IMAGE_ID>",
        "log_cmd": "grep \"cpds\" /var/log/one/linstor_driver_tm.log | tail -5",
        "dep": "TC-01",
    },
    {
        "id": "TC-07",
        "cat": "Image",
        "name": "Create VM from Saved Image",
        "desc": "Create a new VM using the saved image from TC-06. Verifies that saved images can be reused for new VM deployments.",
        "pre": "Image from TC-06 is in READY state.",
        "steps": "1. Create VM from saved image:\n   onevm create --name test-vm-tc07 --cpu 1 --memory 1024 --disk <SAVED_IMAGE_ID> --nic <VNET_ID>\n2. Wait for RUNNING state.\n3. Verify LINSTOR resource:\n   linstor resource list -r one-vm-<VM_ID>-disk-0\n4. SSH into VM and verify it works.",
        "expected": "- VM boots successfully from saved image.\n- LINSTOR clone resource exists with UpToDate state.",
        "linstor_cmd": "linstor resource list -r one-vm-<VM_ID>-disk-0",
        "log_cmd": "grep \"clone\" /var/log/one/linstor_driver_tm.log | tail -5",
        "dep": "TC-06",
    },
    {
        "id": "TC-08",
        "cat": "Image",
        "name": "Delete Saved Image",
        "desc": "Delete the saved image from TC-06. Verifies the LINSTOR driver removes the image resource and all associated snapshots.",
        "pre": "Image from TC-06 exists, no VMs using it.",
        "steps": "1. Delete image:\n   oneimage delete <SAVED_IMAGE_ID>\n2. Verify LINSTOR resource deleted:\n   linstor resource list -r one-image-<SAVED_IMAGE_ID>\n3. Check driver logs.",
        "expected": "- Image removed from OpenNebula.\n- LINSTOR resource no longer exists.\n- Datastore log: Entering datastore rm / Exiting datastore rm successfully.",
        "linstor_cmd": "linstor resource list -r one-image-<SAVED_IMAGE_ID>",
        "log_cmd": "grep \"datastore rm\" /var/log/one/linstor_driver_datastore.log | tail -5",
        "dep": "TC-06",
    },
    {
        "id": "TC-09",
        "cat": "Disk",
        "name": "Disk Resize (Increase Size)",
        "desc": "Increase the disk size of a running VM. Verifies that the LINSTOR driver resizes the DRBD volume and the guest sees the new size.",
        "pre": "VM from TC-01 is in RUNNING state.",
        "steps": "1. Note current size:\n   linstor volume list -r one-vm-<VM_ID>-disk-0\n2. Resize disk:\n   onevm disk-resize <VM_ID> <DISK_ID> <NEW_SIZE_MB>\n3. Verify LINSTOR volume size:\n   linstor volume list -r one-vm-<VM_ID>-disk-0\n4. SSH into VM and verify:\n   lsblk && df -h\n5. Check driver logs.",
        "expected": "- LINSTOR volume size reflects new size.\n- Guest OS sees increased disk space.\n- TM log: Entering tm resize / Exiting tm resize successfully.",
        "linstor_cmd": "linstor volume list -r one-vm-<VM_ID>-disk-0",
        "log_cmd": "grep \"resize\" /var/log/one/linstor_driver_tm.log | tail -5",
        "dep": "TC-01",
    },
    {
        "id": "TC-10",
        "cat": "VM Lifecycle",
        "name": "CPU and RAM Resize",
        "desc": "Increase CPU and RAM of a VM. Handled by OpenNebula core but must not break the LINSTOR disk attachment.",
        "pre": "VM from TC-01 in RUNNING or POWERED OFF state.",
        "steps": "1. Power off VM:\n   onevm poweroff <VM_ID>\n2. Resize CPU/RAM:\n   onevm resize <VM_ID> --cpu 2 --memory 2048\n3. Resume VM:\n   onevm resume <VM_ID>\n4. Verify inside VM:\n   nproc && free -m\n5. Verify LINSTOR resource healthy:\n   linstor resource list -r one-vm-<VM_ID>-disk-0",
        "expected": "- VM runs with updated CPU and RAM.\n- LINSTOR resource remains UpToDate and InUse, no errors.",
        "linstor_cmd": "linstor resource list -r one-vm-<VM_ID>-disk-0",
        "log_cmd": "onevm show <VM_ID> | grep -E 'CPU|MEMORY'",
        "dep": "TC-01",
    },
    {
        "id": "TC-11",
        "cat": "Volume",
        "name": "Attach Additional Volume",
        "desc": "Create a new data disk image and attach it to a running VM. Verifies that the LINSTOR driver deploys a new resource and activates it on the compute host.",
        "pre": "VM from TC-01 is in RUNNING state.",
        "steps": "1. Create datablock image:\n   oneimage create --name \"datavol-tc11\" --size 2048 --type DATABLOCK --persistent --datastore <DS_ID>\n2. Wait for READY state.\n3. Verify LINSTOR resource:\n   linstor resource list -r one-image-<DATAVOL_ID>\n4. Attach to VM:\n   onevm disk-attach <VM_ID> --image <DATAVOL_ID>\n5. Verify inside VM:\n   lsblk\n6. Check driver logs.",
        "expected": "- New disk visible inside VM.\n- LINSTOR resource shows InUse on compute host + UpToDate on DRBD node.\n- TM log: Entering tm ln / Exiting tm ln successfully.",
        "linstor_cmd": "linstor resource list -r one-image-<DATAVOL_ID>",
        "log_cmd": "grep \"tm ln\" /var/log/one/linstor_driver_tm.log | tail -5",
        "dep": "TC-01",
    },
    {
        "id": "TC-12",
        "cat": "Volume",
        "name": "Detach Volume from VM",
        "desc": "Detach a previously attached data disk from a running VM. Verifies the LINSTOR driver deactivates the resource on the compute host.",
        "pre": "VM has volume from TC-11 attached.",
        "steps": "1. Detach disk:\n   onevm disk-detach <VM_ID> <DISK_ID>\n2. Verify removed from VM:\n   lsblk\n3. Verify LINSTOR deactivated:\n   linstor resource list -r one-image-<DATAVOL_ID>\n4. Check driver logs.",
        "expected": "- Disk no longer visible inside VM.\n- LINSTOR resource deactivated on compute host.\n- TM log: Entering tm mvds / Exiting tm mvds successfully.",
        "linstor_cmd": "linstor resource list -r one-image-<DATAVOL_ID>",
        "log_cmd": "grep \"mvds\" /var/log/one/linstor_driver_tm.log | tail -5",
        "dep": "TC-11",
    },
    {
        "id": "TC-13",
        "cat": "Volume",
        "name": "Volume Snapshot Create",
        "desc": "Create a snapshot of an attached data volume. Verifies the LINSTOR driver creates a snapshot of the specific disk resource.",
        "pre": "VM has volume from TC-11 attached.",
        "steps": "1. Create disk snapshot:\n   onevm disk-snapshot-create <VM_ID> <DISK_ID> \"volsnap-tc13\"\n2. Verify in LINSTOR:\n   linstor snapshot list -r one-image-<DATAVOL_ID>\n3. Check driver logs.",
        "expected": "- Snapshot created successfully.\n- LINSTOR snapshot exists with state Successful.\n- TM log: Entering tm/snap_create / Exiting tm/snap_create successfully.",
        "linstor_cmd": "linstor snapshot list -r one-image-<DATAVOL_ID>",
        "log_cmd": "grep \"snap_create\" /var/log/one/linstor_driver_tm.log | tail -5",
        "dep": "TC-11",
    },
    {
        "id": "TC-14",
        "cat": "Volume",
        "name": "Volume Snapshot Revert",
        "desc": "Revert an attached data volume to a previous snapshot. Verifies the LINSTOR driver rolls back the volume resource.",
        "pre": "Snapshot from TC-13 exists, VM is powered off.",
        "steps": "1. Power off VM:\n   onevm poweroff <VM_ID>\n2. Revert disk to snapshot:\n   onevm disk-snapshot-revert <VM_ID> <DISK_ID> <SNAP_ID>\n3. Resume VM:\n   onevm resume <VM_ID>\n4. Verify data is reverted.\n5. Check driver logs.",
        "expected": "- Volume data reverted to snapshot state.\n- TM log: Entering tm/snap_revert / Exiting tm/snap_revert successfully.",
        "linstor_cmd": "linstor resource list -r one-image-<DATAVOL_ID>",
        "log_cmd": "grep \"snap_revert\" /var/log/one/linstor_driver_tm.log | tail -5",
        "dep": "TC-13",
    },
    {
        "id": "TC-15",
        "cat": "Volume",
        "name": "Volume Snapshot Delete",
        "desc": "Delete a volume snapshot. Verifies the LINSTOR driver removes the snapshot from DRBD nodes.",
        "pre": "Snapshot from TC-13 exists.",
        "steps": "1. Delete disk snapshot:\n   onevm disk-snapshot-delete <VM_ID> <DISK_ID> <SNAP_ID>\n2. Verify removed from LINSTOR:\n   linstor snapshot list -r one-image-<DATAVOL_ID>\n3. Check driver logs.",
        "expected": "- Snapshot deleted from OpenNebula.\n- Snapshot not in linstor snapshot list.\n- TM log: Entering tm/snap_delete / Exiting tm/snap_delete successfully.",
        "linstor_cmd": "linstor snapshot list -r one-image-<DATAVOL_ID>",
        "log_cmd": "grep \"snap_delete\" /var/log/one/linstor_driver_tm.log | tail -5",
        "dep": "TC-13",
    },
    {
        "id": "TC-16",
        "cat": "Volume",
        "name": "Delete Volume (Image)",
        "desc": "Delete the data volume image after detaching from VM. Verifies the LINSTOR driver removes the resource and all snapshots.",
        "pre": "Volume from TC-11 is detached (TC-12 done).",
        "steps": "1. Delete image:\n   oneimage delete <DATAVOL_ID>\n2. Verify LINSTOR resource deleted:\n   linstor resource list -r one-image-<DATAVOL_ID>\n3. Check driver logs.",
        "expected": "- Image deleted from OpenNebula.\n- LINSTOR resource no longer exists.\n- Datastore log: Entering datastore rm / Exiting datastore rm successfully.",
        "linstor_cmd": "linstor resource list -r one-image-<DATAVOL_ID>",
        "log_cmd": "grep \"datastore rm\" /var/log/one/linstor_driver_datastore.log | tail -5",
        "dep": "TC-12",
    },
    {
        "id": "TC-17",
        "cat": "VM Lifecycle",
        "name": "VM Delete (Terminate)",
        "desc": "Terminate and delete the test VM. Verifies the LINSTOR driver cleans up all resources - disk, context, and symlinks.",
        "pre": "VM from TC-01 exists (any state).",
        "steps": "1. Terminate VM:\n   onevm terminate --hard <VM_ID>\n2. Wait for DONE state:\n   onevm show <VM_ID> | grep STATE\n3. Verify LINSTOR resource deleted:\n   linstor resource list -r one-vm-<VM_ID>-disk-0\n4. Check driver logs.",
        "expected": "- VM reaches DONE state.\n- LINSTOR resource one-vm-<VM_ID>-disk-0 no longer exists.\n- TM log: Entering tm delete / Exiting tm delete successfully.",
        "linstor_cmd": "linstor resource list -r one-vm-<VM_ID>-disk-0",
        "log_cmd": "grep \"delete\" /var/log/one/linstor_driver_tm.log | tail -10",
        "dep": "TC-01",
    },
    {
        "id": "TC-18",
        "cat": "Migration",
        "name": "VM Live Migration",
        "desc": "Live migrate a running VM between compute hosts. Verifies the LINSTOR driver activates on destination, migrates, and deactivates on source.",
        "pre": "VM is RUNNING. At least 2 compute hosts available.",
        "steps": "1. Note current host:\n   onevm show <VM_ID> | grep HOST\n2. Migrate VM:\n   onevm migrate --live <VM_ID> <DEST_HOST_ID>\n3. Wait for migration:\n   onevm show <VM_ID> | grep HOST\n4. Verify LINSTOR resource:\n   linstor resource list -r one-vm-<VM_ID>-disk-0\n5. Check driver logs.",
        "expected": "- VM running on new host without interruption.\n- LINSTOR resource: InUse on new host, old host deactivated.\n- TM log: premigrate and postmigrate entry/exit messages.",
        "linstor_cmd": "linstor resource list -r one-vm-<VM_ID>-disk-0",
        "log_cmd": "grep \"premigrate\\|postmigrate\" /var/log/one/linstor_driver_tm.log | tail -10",
        "dep": "TC-01",
    },
    {
        "id": "TC-19",
        "cat": "Encryption",
        "name": "VM Creation with Encryption",
        "desc": "Create a VM with disk encryption enabled. Verifies the LINSTOR driver creates the resource with LUKS layer.",
        "pre": "Template with ENCRYPTION_ENABLED=YES and ENCRYPTION_PASSPHRASE in CONTEXT.",
        "steps": "1. Create VM with encryption template:\n   onevm create <ENCRYPTED_TEMPLATE_ID>\n2. Wait for RUNNING state.\n3. Verify LINSTOR resource has LUKS layer:\n   linstor resource list -r one-vm-<VM_ID>-disk-0\n4. Verify LUKS in layer stack:\n   linstor volume list -r one-vm-<VM_ID>-disk-0",
        "expected": "- VM running with encrypted disk.\n- LINSTOR resource shows DRBD,LUKS,STORAGE in Layers.\n- TM log: Entering tm clone with encryption=True.",
        "linstor_cmd": "linstor resource list -r one-vm-<VM_ID>-disk-0",
        "log_cmd": "grep \"encryption\" /var/log/one/linstor_driver_tm.log | tail -5",
        "dep": "None",
    },
    {
        "id": "TC-20",
        "cat": "Monitoring",
        "name": "Datastore Monitor",
        "desc": "Verify the datastore monitor reports correct storage usage. Verifies the LINSTOR driver correctly queries storage pool capacity.",
        "pre": "LINSTOR controller online. Datastore configured.",
        "steps": "1. Check datastore info:\n   onedatastore show <DS_ID>\n2. Compare with LINSTOR data:\n   linstor storage-pool list -s data\n3. Check driver logs.",
        "expected": "- USED_MB, TOTAL_MB, FREE_MB values consistent with LINSTOR pool data.\n- Logs: Entering datastore monitor / Exiting datastore monitor with values.",
        "linstor_cmd": "linstor storage-pool list -s data",
        "log_cmd": "grep \"monitor\" /var/log/one/linstor_driver_datastore.log | tail -5",
        "dep": "None",
    },
]

for row_idx, tc in enumerate(test_cases, 2):
    values = [
        tc["id"], tc["cat"], tc["name"], tc["desc"],
        tc["pre"], tc["steps"], tc["expected"],
        tc["linstor_cmd"], tc["log_cmd"], tc["dep"],
    ]
    for col_idx, val in enumerate(values, 1):
        cell = ws.cell(row=row_idx, column=col_idx, value=val)
        cell.font = BODY_FONT
        cell.alignment = WRAP
        cell.border = THIN_BORDER

ws.auto_filter.ref = ws.dimensions
ws.freeze_panes = "A2"


# ════════════════════════════════════════════
# Sheet 2 – Test Execution Tracker
# ════════════════════════════════════════════
ws2 = wb.create_sheet("Execution Tracker")

tracker_headers = [
    "TC ID", "Test Case Name", "Execution Order",
    "Status\n(PASS/FAIL/SKIP/PENDING)", "VM ID Used", "Image ID Used",
    "LINSTOR Verified\n(Yes/No)", "Log Verified\n(Yes/No)",
    "Executed By", "Execution Date", "Notes / Defects",
]
tracker_widths = [8, 28, 14, 18, 12, 12, 16, 14, 14, 14, 35]

for col_idx, (header, width) in enumerate(zip(tracker_headers, tracker_widths), 1):
    cell = ws2.cell(row=1, column=col_idx, value=header)
    cell.font = HEADER_FONT
    cell.fill = HEADER_FILL
    cell.alignment = CENTER
    cell.border = THIN_BORDER
    ws2.column_dimensions[cell.column_letter].width = width

execution_order = [
    ("TC-01", "VM Creation from Image", 1),
    ("TC-02", "VM Snapshot Create", 2),
    ("TC-03", "Live Snapshot with Filesystem Freeze", 3),
    ("TC-04", "VM Snapshot Restore (Revert)", 4),
    ("TC-05", "VM Snapshot Delete", 5),
    ("TC-09", "Disk Resize (Increase Size)", 6),
    ("TC-10", "CPU and RAM Resize", 7),
    ("TC-06", "Save VM Disk as Image (cpds)", 8),
    ("TC-07", "Create VM from Saved Image", 9),
    ("TC-08", "Delete Saved Image", 10),
    ("TC-11", "Attach Additional Volume", 11),
    ("TC-13", "Volume Snapshot Create", 12),
    ("TC-14", "Volume Snapshot Revert", 13),
    ("TC-15", "Volume Snapshot Delete", 14),
    ("TC-12", "Detach Volume from VM", 15),
    ("TC-16", "Delete Volume (Image)", 16),
    ("TC-18", "VM Live Migration", 17),
    ("TC-19", "VM Creation with Encryption", 18),
    ("TC-20", "Datastore Monitor", 19),
    ("TC-17", "VM Delete (Terminate)", 20),
]

for row_idx, (tc_id, tc_name, order) in enumerate(execution_order, 2):
    ws2.cell(row=row_idx, column=1, value=tc_id).font = BODY_FONT
    ws2.cell(row=row_idx, column=2, value=tc_name).font = BODY_FONT
    ws2.cell(row=row_idx, column=3, value=order).font = BODY_FONT
    ws2.cell(row=row_idx, column=4, value="PENDING").font = BODY_FONT
    for col_idx in range(1, 12):
        cell = ws2.cell(row=row_idx, column=col_idx)
        cell.alignment = WRAP
        cell.border = THIN_BORDER

ws2.auto_filter.ref = ws2.dimensions
ws2.freeze_panes = "A2"


# ════════════════════════════════════════════
# Sheet 3 – Summary Dashboard
# ════════════════════════════════════════════
ws3 = wb.create_sheet("Summary")

ws3.column_dimensions["A"].width = 25
ws3.column_dimensions["B"].width = 15
ws3.column_dimensions["C"].width = 20

title_cell = ws3.cell(row=1, column=1, value="LINSTOR Driver Test Summary")
title_cell.font = Font(name="Calibri", bold=True, size=14)

ws3.cell(row=3, column=1, value="Test Environment").font = SECTION_FONT
ws3.cell(row=3, column=1).fill = SECTION_FILL
ws3.cell(row=3, column=2).fill = SECTION_FILL
ws3.cell(row=3, column=3).fill = SECTION_FILL

env_items = [
    ("OpenNebula Version", ""),
    ("LINSTOR Controller Version", "1.33.2"),
    ("Python-Linstor Version", ""),
    ("Frontend Host", ""),
    ("DRBD Nodes", "hercules-drbd-1 to 5"),
    ("Compute Hosts", ""),
    ("Resource Group", "OneRscGrp"),
    ("Storage Pool", "data (LVM_THIN)"),
    ("PlaceCount", ""),
    ("DisklessOnRemaining", ""),
    ("Test Date", ""),
    ("Tested By", ""),
]

for row_idx, (label, value) in enumerate(env_items, 4):
    ws3.cell(row=row_idx, column=1, value=label).font = BODY_FONT
    ws3.cell(row=row_idx, column=2, value=value).font = BODY_FONT
    ws3.cell(row=row_idx, column=1).border = THIN_BORDER
    ws3.cell(row=row_idx, column=2).border = THIN_BORDER

summary_row = len(env_items) + 5
ws3.cell(row=summary_row, column=1, value="Test Results Summary").font = SECTION_FONT
ws3.cell(row=summary_row, column=1).fill = SECTION_FILL
ws3.cell(row=summary_row, column=2).fill = SECTION_FILL
ws3.cell(row=summary_row, column=3).fill = SECTION_FILL

result_items = [
    ("Total Test Cases", 20),
    ("Passed", ""),
    ("Failed", ""),
    ("Skipped", ""),
    ("Pending", 20),
    ("Pass Rate (%)", ""),
]

for row_idx, (label, value) in enumerate(result_items, summary_row + 1):
    ws3.cell(row=row_idx, column=1, value=label).font = BODY_FONT
    ws3.cell(row=row_idx, column=2, value=value).font = BODY_FONT
    ws3.cell(row=row_idx, column=1).border = THIN_BORDER
    ws3.cell(row=row_idx, column=2).border = THIN_BORDER

cat_row = summary_row + len(result_items) + 2
ws3.cell(row=cat_row, column=1, value="Results by Category").font = SECTION_FONT
ws3.cell(row=cat_row, column=1).fill = SECTION_FILL
ws3.cell(row=cat_row, column=2).fill = SECTION_FILL
ws3.cell(row=cat_row, column=3).fill = SECTION_FILL

cat_headers = ["Category", "Total", "Passed"]
for col_idx, h in enumerate(cat_headers, 1):
    cell = ws3.cell(row=cat_row + 1, column=col_idx, value=h)
    cell.font = Font(name="Calibri", bold=True, size=10)
    cell.border = THIN_BORDER

categories = [
    ("VM Lifecycle", 3),
    ("Snapshot", 4),
    ("Image", 3),
    ("Disk", 1),
    ("Volume", 5),
    ("Migration", 1),
    ("Encryption", 1),
    ("Monitoring", 1),
]

for row_idx, (cat, count) in enumerate(categories, cat_row + 2):
    ws3.cell(row=row_idx, column=1, value=cat).font = BODY_FONT
    ws3.cell(row=row_idx, column=2, value=count).font = BODY_FONT
    ws3.cell(row=row_idx, column=3, value="").font = BODY_FONT
    ws3.cell(row=row_idx, column=1).border = THIN_BORDER
    ws3.cell(row=row_idx, column=2).border = THIN_BORDER
    ws3.cell(row=row_idx, column=3).border = THIN_BORDER


# ════════════════════════════════════════════
# Sheet 4 – Log File Locations
# ════════════════════════════════════════════
ws4 = wb.create_sheet("Log Files Reference")

ws4.column_dimensions["A"].width = 25
ws4.column_dimensions["B"].width = 50
ws4.column_dimensions["C"].width = 40

log_headers = ["Log Name", "File Path", "Check Command"]
for col_idx, h in enumerate(log_headers, 1):
    cell = ws4.cell(row=1, column=col_idx, value=h)
    cell.font = HEADER_FONT
    cell.fill = HEADER_FILL
    cell.alignment = CENTER
    cell.border = THIN_BORDER

log_entries = [
    ("TM Driver Log", "/var/log/one/linstor_driver_tm.log", "tail -f /var/log/one/linstor_driver_tm.log"),
    ("TM Driver Log (fallback)", "/tmp/linstor_driver_tm.log", "tail -f /tmp/linstor_driver_tm.log"),
    ("Datastore Driver Log", "/var/log/one/linstor_driver_datastore.log", "tail -f /var/log/one/linstor_driver_datastore.log"),
    ("Datastore Log (fallback)", "/tmp/linstor_driver_datastore.log", "tail -f /tmp/linstor_driver_datastore.log"),
    ("Per-VM Log", "/var/log/one/<VM_ID>.log", "tail -f /var/log/one/<VM_ID>.log"),
    ("OpenNebula Daemon Log", "/var/log/one/oned.log", "tail -f /var/log/one/oned.log"),
    ("Filter by VM ID", "", "grep \"<VM_ID>\" /var/log/one/linstor_driver_tm.log"),
    ("Filter by Operation", "", "grep \"snap_create\\|clone\\|delete\" /var/log/one/linstor_driver_tm.log"),
]

for row_idx, (name, path, cmd) in enumerate(log_entries, 2):
    ws4.cell(row=row_idx, column=1, value=name).font = BODY_FONT
    ws4.cell(row=row_idx, column=2, value=path).font = BODY_FONT
    ws4.cell(row=row_idx, column=3, value=cmd).font = BODY_FONT
    for col_idx in range(1, 4):
        ws4.cell(row=row_idx, column=col_idx).border = THIN_BORDER
        ws4.cell(row=row_idx, column=col_idx).alignment = WRAP

ws4.freeze_panes = "A2"


# ── Save ──
output_path = "/Users/shubhamchaturvedi/linstor/e2e-linstor-driver/LINSTOR_Driver_TestCases.xlsx"
wb.save(output_path)
print("Excel file created: " + output_path)
