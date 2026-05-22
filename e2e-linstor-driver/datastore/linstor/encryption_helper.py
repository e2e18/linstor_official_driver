import xml.etree.ElementTree as ET

def get_encryption_params(driver):
    encryption_enabled = False
    encryption_passphrase = "cXdlcnR5JEAxMjM0"
    try:
        image_root = ET.fromstring(driver.image.xmlstr)
        template_elem = image_root.find("TEMPLATE")
        if template_elem is not None:
            encryption_enabled = template_elem.findtext("ENCRYPTION_ENABLED", "False").lower() == "true"
            encryption_passphrase = template_elem.findtext("PASSPHRASE", encryption_passphrase)
    except Exception:
        pass
    return encryption_enabled, encryption_passphrase
