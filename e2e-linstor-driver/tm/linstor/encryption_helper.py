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
            encryption_enabled = context.findtext("ENCRYPTION_ENABLED", "False").lower() == "true"
            passphrase_elem = context.find("ENCRYPTION_PASSPHRASE")
            if passphrase_elem is not None and passphrase_elem.text:
                encryption_passphrase = passphrase_elem.text

        return encryption_enabled, encryption_passphrase
    except Exception:
        return encryption_enabled, encryption_passphrase
