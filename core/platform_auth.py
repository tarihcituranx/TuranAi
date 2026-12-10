"""Kayıtlı gizli değeri göstermeden önce geçerli işletim sistemi hesabını doğrular."""
from __future__ import annotations

import ctypes
import ctypes.util
import os


class AuthenticationUnavailable(RuntimeError):
    """Bu oturumda yerel parola doğrulaması kullanılamıyor."""


def verify_password(platform: str, password: str) -> bool:
    if not password or "\x00" in password:
        return False
    try:
        if platform == "windows":
            return _verify_windows_password(password)
        if platform in {"linux", "macos"}:
            return _verify_pam_password(platform, password)
    except (OSError, KeyError, AttributeError, UnicodeError, ctypes.ArgumentError) as exc:
        raise AuthenticationUnavailable from exc
    raise AuthenticationUnavailable


def _verify_windows_password(password: str) -> bool:
    from ctypes import wintypes

    name_sam_compatible = 2
    logon_network = 3
    logon_provider_default = 0
    get_username = ctypes.WinDLL("secur32").GetUserNameExW
    get_username.argtypes = (ctypes.c_int, wintypes.LPWSTR, ctypes.POINTER(wintypes.ULONG))
    get_username.restype = wintypes.BOOLEAN
    account = ctypes.create_unicode_buffer(1024)
    size = wintypes.ULONG(len(account))
    if not get_username(name_sam_compatible, account, ctypes.byref(size)):
        raise AuthenticationUnavailable
    domain, separator, user = account.value.partition("\\")
    if not separator or not domain or not user:
        raise AuthenticationUnavailable

    logon_user = ctypes.WinDLL("advapi32").LogonUserW
    logon_user.argtypes = (
        wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
        ctypes.POINTER(wintypes.HANDLE),
    )
    logon_user.restype = wintypes.BOOL
    token = wintypes.HANDLE()
    if not logon_user(user, domain, password, logon_network, logon_provider_default, ctypes.byref(token)):
        return False
    close_handle = ctypes.WinDLL("kernel32").CloseHandle
    close_handle.argtypes = (wintypes.HANDLE,)
    close_handle(token)
    return True


class _PamMessage(ctypes.Structure):
    _fields_ = [("style", ctypes.c_int), ("message", ctypes.c_char_p)]


class _PamResponse(ctypes.Structure):
    _fields_ = [("response", ctypes.c_void_p), ("return_code", ctypes.c_int)]


_PamConversation = ctypes.CFUNCTYPE(
    ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.POINTER(_PamMessage)),
    ctypes.POINTER(ctypes.POINTER(_PamResponse)), ctypes.c_void_p,
)


class _PamCallback(ctypes.Structure):
    _fields_ = [("conversation", _PamConversation), ("data", ctypes.c_void_p)]


def _verify_pam_password(platform: str, password: str) -> bool:
    import pwd

    pam_success = 0
    pam_conversation_error = 6 if platform == "macos" else 19
    pam_disallow_empty_password = 1
    pam_password_prompt, pam_user_prompt, pam_error_message, pam_information = 1, 2, 3, 4

    pam_path = ctypes.util.find_library("pam")
    if not pam_path:
        raise AuthenticationUnavailable
    pam = ctypes.CDLL(pam_path)
    libc = ctypes.CDLL(None)
    libc.calloc.argtypes = (ctypes.c_size_t, ctypes.c_size_t)
    libc.calloc.restype = ctypes.c_void_p
    libc.strdup.argtypes = (ctypes.c_char_p,)
    libc.strdup.restype = ctypes.c_void_p
    libc.free.argtypes = (ctypes.c_void_p,)
    libc.free.restype = None

    user = os.fsencode(pwd.getpwuid(os.getuid()).pw_name)
    secret = password.encode("utf-8")
    answered = False

    @_PamConversation
    def converse(count, messages, responses, _data):
        nonlocal answered
        if not 0 < count <= 32:
            return pam_conversation_error
        memory = libc.calloc(count, ctypes.sizeof(_PamResponse))
        if not memory:
            return pam_conversation_error
        array = ctypes.cast(memory, ctypes.POINTER(_PamResponse))
        for index in range(count):
            style = messages[index].contents.style
            if style in (pam_error_message, pam_information):
                continue
            if style == pam_user_prompt:
                reply = libc.strdup(user)
            elif style == pam_password_prompt and not answered:
                reply = libc.strdup(secret)
                answered = True
            else:
                reply = None
            if not reply:
                for previous in range(index):
                    libc.free(array[previous].response)
                libc.free(memory)
                return pam_conversation_error
            array[index].response = reply
        responses[0] = array
        return pam_success

    pam.pam_start.argtypes = (
        ctypes.c_char_p, ctypes.c_char_p, ctypes.POINTER(_PamCallback), ctypes.POINTER(ctypes.c_void_p),
    )
    pam.pam_authenticate.argtypes = (ctypes.c_void_p, ctypes.c_int)
    pam.pam_acct_mgmt.argtypes = (ctypes.c_void_p, ctypes.c_int)
    pam.pam_end.argtypes = (ctypes.c_void_p, ctypes.c_int)
    handle = ctypes.c_void_p()
    callback = _PamCallback(converse, None)
    status = pam.pam_start(b"login", user, ctypes.byref(callback), ctypes.byref(handle))
    if status != pam_success:
        raise AuthenticationUnavailable
    try:
        status = pam.pam_authenticate(handle, pam_disallow_empty_password)
        if status != pam_success or not answered:
            return False
        status = pam.pam_acct_mgmt(handle, 0)
        return status == pam_success
    finally:
        pam.pam_end(handle, status)
