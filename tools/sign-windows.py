# -*- coding: utf-8 -*-
"""使用 Windows SignerSign API 为 exe 添加 Authenticode 签名（不依赖 PowerShell/signtool）"""
import ctypes
from ctypes import wintypes
import sys

advapi32 = ctypes.WinDLL('advapi32', use_last_error=True)
crypt32 = ctypes.WinDLL('crypt32', use_last_error=True)
mssign32 = ctypes.WinDLL('mssign32', use_last_error=True)
wintrust = ctypes.WinDLL('wintrust', use_last_error=True)

DWORD = wintypes.DWORD
LPCWSTR = wintypes.LPCWSTR
HANDLE = wintypes.HANDLE
HRESULT = ctypes.c_long
BYTE = ctypes.c_ubyte

CERT_FIND_HASH = 0x10000
X509_ASN_ENCODING = 0x00000001
PKCS_7_ASN_ENCODING = 0x00010000
CERT_SHA1_HASH_PROP_ID = 3
CALG_SHA_256 = 0x0000800C
SIGNER_SUBJECT_FILE = 0x01
SIGNER_CERT_STORE = 0x02
SIGNER_CERT_POLICY_CHAIN = 0x00000002


class CERT_CONTEXT(ctypes.Structure):
    _fields_ = [
        ('dwCertEncodingType', DWORD),
        ('pbCertEncoded', ctypes.POINTER(BYTE)),
        ('cbCertEncoded', DWORD),
        ('pCertInfo', ctypes.c_void_p),
        ('hCertStore', HANDLE),
    ]


class CRYPT_HASH_BLOB(ctypes.Structure):
    _fields_ = [('cbData', DWORD), ('pbData', ctypes.POINTER(BYTE))]


class SIGNER_FILE_INFO(ctypes.Structure):
    _fields_ = [
        ('cbSize', DWORD),
        ('pwszFileName', LPCWSTR),
        ('hFile', HANDLE),
    ]


class SIGNER_SUBJECT_INFO(ctypes.Structure):
    _fields_ = [
        ('cbSize', DWORD),
        ('pdwIndex', ctypes.POINTER(DWORD)),
        ('dwSubjectChoice', DWORD),
        ('pSignerFileInfo', ctypes.POINTER(SIGNER_FILE_INFO)),
    ]


class SIGNER_CERT_STORE_INFO(ctypes.Structure):
    _fields_ = [
        ('cbSize', DWORD),
        ('pSigningCert', ctypes.POINTER(CERT_CONTEXT)),
        ('dwCertPolicy', DWORD),
        ('hCertStore', HANDLE),
    ]


class SIGNER_CERT(ctypes.Structure):
    _fields_ = [
        ('cbSize', DWORD),
        ('dwCertChoice', DWORD),
        ('pCertStoreInfo', ctypes.POINTER(SIGNER_CERT_STORE_INFO)),
        ('hwnd', wintypes.HWND),
    ]


class SIGNER_SIGNATURE_INFO(ctypes.Structure):
    _fields_ = [
        ('cbSize', DWORD),
        ('algidHash', DWORD),
        ('dwAttrChoice', DWORD),
        ('pAttrAuthcode', ctypes.c_void_p),
        ('psAuthenticated', ctypes.c_void_p),
        ('psUnauthenticated', ctypes.c_void_p),
    ]


class WINTRUST_FILE_INFO(ctypes.Structure):
    _fields_ = [
        ('cbStruct', DWORD),
        ('pcwszFilePath', LPCWSTR),
        ('hFile', HANDLE),
        ('pgKnownSubject', ctypes.c_void_p),
    ]


class WINTRUST_DATA(ctypes.Structure):
    _fields_ = [
        ('cbStruct', DWORD),
        ('pPolicyCallbackData', ctypes.c_void_p),
        ('pSIPClientData', ctypes.c_void_p),
        ('dwUIChoice', DWORD),
        ('fdwRevocationChecks', DWORD),
        ('dwUnionChoice', DWORD),
        ('pFile', ctypes.POINTER(WINTRUST_FILE_INFO)),
        ('dwStateAction', DWORD),
        ('hWVTStateData', HANDLE),
        ('pwszURLReference', LPCWSTR),
        ('dwProvFlags', DWORD),
        ('dwUIContext', DWORD),
    ]


class GUID(ctypes.Structure):
    _fields_ = [
        ('Data1', DWORD),
        ('Data2', wintypes.WORD),
        ('Data3', wintypes.WORD),
        ('Data4', BYTE * 8),
    ]


crypt32.CertOpenSystemStoreW.argtypes = [HANDLE, LPCWSTR]
crypt32.CertOpenSystemStoreW.restype = HANDLE
crypt32.CertCloseStore.argtypes = [HANDLE, DWORD]
crypt32.CertCloseStore.restype = wintypes.BOOL
crypt32.CertFindCertificateInStore.argtypes = [
    HANDLE, DWORD, DWORD, DWORD, ctypes.c_void_p, ctypes.POINTER(CERT_CONTEXT)
]
crypt32.CertFindCertificateInStore.restype = ctypes.POINTER(CERT_CONTEXT)
crypt32.CertGetCertificateContextProperty.argtypes = [
    ctypes.POINTER(CERT_CONTEXT), DWORD, ctypes.c_void_p, ctypes.POINTER(DWORD)
]
crypt32.CertGetCertificateContextProperty.restype = wintypes.BOOL

mssign32.SignerSign.argtypes = [
    ctypes.POINTER(SIGNER_SUBJECT_INFO),
    ctypes.POINTER(SIGNER_CERT),
    ctypes.POINTER(SIGNER_SIGNATURE_INFO),
    ctypes.c_void_p,
    LPCWSTR,
    ctypes.c_void_p,
    ctypes.c_void_p,
    ctypes.c_void_p,
]
mssign32.SignerSign.restype = HRESULT
mssign32.SignerFreeSignerContext.argtypes = [ctypes.c_void_p]
mssign32.SignerFreeSignerContext.restype = HRESULT

wintrust.WinVerifyTrust.argtypes = [HANDLE, ctypes.POINTER(GUID), ctypes.c_void_p]
wintrust.WinVerifyTrust.restype = ctypes.c_long


def find_cert(thumbprint_hex):
    store = crypt32.CertOpenSystemStoreW(None, 'MY')
    if not store:
        raise RuntimeError('无法打开当前用户证书存储: %s' % ctypes.get_last_error())
    raw = bytes.fromhex(thumbprint_hex)
    blob = CRYPT_HASH_BLOB(len(raw), (BYTE * len(raw)).from_buffer_copy(raw))
    cert = crypt32.CertFindCertificateInStore(
        store, X509_ASN_ENCODING | PKCS_7_ASN_ENCODING, 0, CERT_FIND_HASH,
        ctypes.byref(blob), None,
    )
    if not cert:
        crypt32.CertCloseStore(store, 0)
        raise RuntimeError('证书存储中未找到指纹为 %s 的证书' % thumbprint_hex)
    return store, cert


def sign_file(path, thumbprint_hex, timestamp_url='http://timestamp.digicert.com'):
    store, cert = find_cert(thumbprint_hex)
    try:
        file_info = SIGNER_FILE_INFO()
        file_info.cbSize = ctypes.sizeof(SIGNER_FILE_INFO)
        file_info.pwszFileName = path
        file_info.hFile = None

        index = DWORD(0)
        subject = SIGNER_SUBJECT_INFO()
        subject.cbSize = ctypes.sizeof(SIGNER_SUBJECT_INFO)
        subject.pdwIndex = ctypes.pointer(index)
        subject.dwSubjectChoice = SIGNER_SUBJECT_FILE
        subject.pSignerFileInfo = ctypes.pointer(file_info)

        store_info = SIGNER_CERT_STORE_INFO()
        store_info.cbSize = ctypes.sizeof(SIGNER_CERT_STORE_INFO)
        store_info.pSigningCert = cert
        store_info.dwCertPolicy = SIGNER_CERT_POLICY_CHAIN
        store_info.hCertStore = store

        signer_cert = SIGNER_CERT()
        signer_cert.cbSize = ctypes.sizeof(SIGNER_CERT)
        signer_cert.dwCertChoice = SIGNER_CERT_STORE
        signer_cert.pCertStoreInfo = ctypes.pointer(store_info)
        signer_cert.hwnd = None

        sig_info = SIGNER_SIGNATURE_INFO()
        sig_info.cbSize = ctypes.sizeof(SIGNER_SIGNATURE_INFO)
        sig_info.algidHash = CALG_SHA_256
        sig_info.dwAttrChoice = 0  # SIGNER_NO_ATTR
        sig_info.pAttrAuthcode = None
        sig_info.psAuthenticated = None
        sig_info.psUnauthenticated = None

        hr = mssign32.SignerSign(
            ctypes.byref(subject), ctypes.byref(signer_cert), ctypes.byref(sig_info),
            None, timestamp_url or None, None, None, None,
        )
        return hr & 0xFFFFFFFF
    finally:
        crypt32.CertCloseStore(store, 0)


def verify_file(path):
    guid = GUID(0x00AAC56B, 0xCD44, 0x11D0, (BYTE * 8)(0x8C, 0xC2, 0x00, 0xC0, 0x4F, 0xC2, 0x95, 0xEE))
    fi = WINTRUST_FILE_INFO()
    fi.cbStruct = ctypes.sizeof(WINTRUST_FILE_INFO)
    fi.pcwszFilePath = path

    wd = WINTRUST_DATA()
    wd.cbStruct = ctypes.sizeof(WINTRUST_DATA)
    wd.dwUIChoice = 2      # WTD_UI_NONE
    wd.fdwRevocationChecks = 0
    wd.dwUnionChoice = 1   # WTD_CHOICE_FILE
    wd.pFile = ctypes.pointer(fi)
    wd.dwStateAction = 1   # WTD_STATEACTION_VERIFY
    wd.dwProvFlags = 0x00000010 | 0x00001000  # REVOCATION_CHECK_CHAIN_EXCLUDE_ROOT? + CACHE_ONLY_URL_RETRIEVAL

    status = wintrust.WinVerifyTrust(None, ctypes.byref(guid), ctypes.byref(wd))
    # 释放状态数据
    wd.dwStateAction = 2  # WTD_STATEACTION_CLOSE
    wintrust.WinVerifyTrust(None, ctypes.byref(guid), ctypes.byref(wd))
    return status & 0xFFFFFFFF


if __name__ == '__main__':
    action = sys.argv[1]
    path = sys.argv[2]
    if action == 'sign':
        tp = sys.argv[3] if len(sys.argv) > 3 else '3f70d8564bcbd01b405e0e087e5c66a3136f61a0'
        ts = sys.argv[4] if len(sys.argv) > 4 else 'http://timestamp.digicert.com'
        hr = sign_file(path, tp, ts)
        print('SignerSign HRESULT = 0x%08X' % hr)
        sys.exit(0 if hr == 0 else 1)
    elif action == 'verify':
        st = verify_file(path)
        print('WinVerifyTrust status = 0x%08X' % st)
        sys.exit(0 if st in (0, 0x800B0109, 0x80092003) else 1)
