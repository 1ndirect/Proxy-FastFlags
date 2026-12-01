"""Injecting/removing the Diversion CA certificate in Roblox cacert.pem files."""

import re
import warnings
from cryptography import x509
from cryptography.x509.oid import NameOID

from .roblox_paths import _find_roblox_dirs


_PEM_CERT_BLOCK_RE = re.compile(
    r'-----BEGIN CERTIFICATE-----\s*\n.*?\n\s*-----END CERTIFICATE-----',
    re.DOTALL,
)


def _normalize_newlines(text):
    return text.replace('\r\n', '\n').replace('\r', '\n')


def _normalize_pem_block(pem_block):
    return f"{_normalize_newlines(pem_block).strip()}\n"


def _is_diversion_ca_cert_block(pem_block):
    """Return True if pem_block is a Diversion/FlagBrowser self-signed CA cert."""
    try:
        from cryptography.utils import CryptographyDeprecationWarning
        with warnings.catch_warnings():
            warnings.filterwarnings(
                'ignore',
                category=CryptographyDeprecationWarning,
                message=r"Parsed a serial number which wasn't positive.*",
            )
            cert = x509.load_pem_x509_certificate(pem_block.encode('utf-8'))
        cn_attrs = cert.subject.get_attributes_for_oid(NameOID.COMMON_NAME)
        org_attrs = cert.subject.get_attributes_for_oid(NameOID.ORGANIZATION_NAME)
        cn = cn_attrs[0].value if cn_attrs else ''
        org = org_attrs[0].value if org_attrs else ''
        return (
            cert.subject == cert.issuer
            and (
                cn == 'Diversion Root CA'
                or 'lumyna.cc' in org
                or 'FlagBrowser' in org
                or 'Diversion' in cn
            )
        )
    except Exception:
        return False


def _upsert_diversion_ca_in_cacert(ca_file, ca_pem):
    """Ensure exactly one current Diversion CA exists in ca_file.
    Returns (changed, diversion_count_before, current_count_before).
    """
    existing = ca_file.read_text(encoding='utf-8', errors='replace') if ca_file.exists() else ''
    normalized_existing = _normalize_newlines(existing)
    normalized_current = _normalize_pem_block(ca_pem)

    # Strip all Diversion CA blocks
    parts = []
    last_end = 0
    diversion_count = 0
    current_count = 0

    for match in _PEM_CERT_BLOCK_RE.finditer(normalized_existing if existing else ''):
        parts.append((_normalize_newlines(existing) if existing else '')[last_end:match.start()])
        block = match.group(0)
        if _is_diversion_ca_cert_block(block):
            diversion_count += 1
            if _normalize_pem_block(block) == normalized_current:
                current_count += 1
        else:
            parts.append(block)
        last_end = match.end()
    parts.append((_normalize_newlines(existing) if existing else '')[last_end:])

    cleaned = ''.join(parts).rstrip('\n')
    updated = f'{cleaned}\n{normalized_current}' if cleaned else normalized_current

    changed = updated != normalized_existing
    if changed:
        ca_file.write_text(updated, encoding='utf-8')

    return changed, diversion_count, current_count


def _install_ca_into_roblox(ca_pem):
    """Ensure each Roblox ssl/cacert.pem has exactly one current Diversion CA cert.
    Scans all Roblox installations found via registry."""
    dirs = _find_roblox_dirs()
    if not dirs:
        return

    for d in dirs:
        ssl_dir = d / 'ssl'
        ssl_dir.mkdir(exist_ok=True)
        ca_file = ssl_dir / 'cacert.pem'
        try:
            changed, diversion_count, current_count = _upsert_diversion_ca_in_cacert(ca_file, ca_pem)
        except (PermissionError, OSError, UnicodeDecodeError):
            pass
