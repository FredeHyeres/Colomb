"""zone_notification.py — Icône de Colomb dans la zone de notification de
Windows (près de l'horloge), quand Colomb tourne sans fenêtre (pythonw.exe).

- clic sur l'icône : ouvre Colomb dans le navigateur ;
- clic droit : menu « Ouvrir Colomb », « Dossier des journaux »,
  « Quitter Colomb » ;
- fin de la session Windows ou arrêt de l'ordinateur (WM_ENDSESSION) :
  arrêt propre de Colomb, comme « Quitter Colomb » ;
- l'Explorateur Windows redémarre (message « TaskbarCreated ») : l'icône est
  remise.

Une fenêtre cachée, de classe « ColombZoneNotification », reçoit ces messages
(une fenêtre « message seulement » ne recevrait pas ceux de fin de session).
Ses commandes WM_COMMAND (ID_OUVRIR, ID_JOURNAUX, ID_QUITTER) servent aussi
aux tests. Si l'icône ne peut pas être affichée (pas de barre des tâches),
Colomb tourne quand même : la fenêtre cachée reste, pour la fin de session.

Win32 seulement, avec ctypes : aucune dépendance.
"""
import ctypes
import logging
import threading
from ctypes import wintypes
from pathlib import Path
from typing import Callable, Dict, Optional

log = logging.getLogger("colomb.icone")

CLASSE = "ColombZoneNotification"
ID_OUVRIR, ID_JOURNAUX, ID_QUITTER = 1001, 1002, 1003

WM_NULL, WM_DESTROY, WM_CLOSE = 0x0000, 0x0002, 0x0010
WM_QUERYENDSESSION, WM_ENDSESSION = 0x0011, 0x0016
WM_CONTEXTMENU, WM_COMMAND = 0x007B, 0x0111
WM_LBUTTONUP, WM_RBUTTONUP = 0x0202, 0x0205
WM_ICONE = 0x8000 + 1                       # WM_APP + 1
NIN_SELECT, NIN_KEYSELECT = 0x0400, 0x0401
NIM_ADD, NIM_DELETE, NIM_SETVERSION = 0, 2, 4
NIF_MESSAGE, NIF_ICON, NIF_TIP, NIF_SHOWTIP = 0x01, 0x02, 0x04, 0x80
NOTIFYICON_VERSION_4 = 4
MF_STRING, MF_SEPARATOR = 0x0000, 0x0800
TPM_RIGHTBUTTON, TPM_NONOTIFY, TPM_RETURNCMD = 0x0002, 0x0080, 0x0100
IMAGE_ICON, LR_LOADFROMFILE = 1, 0x0010
SM_CXSMICON, SM_CYSMICON = 49, 50
IDI_APPLICATION = 32512
ERROR_CLASS_ALREADY_EXISTS = 1410

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)


class WNDCLASSW(ctypes.Structure):
    _fields_ = [("style", wintypes.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int), ("hInstance", wintypes.HINSTANCE), ("hIcon", wintypes.HICON),
                ("hCursor", wintypes.HANDLE), ("hbrBackground", wintypes.HBRUSH),
                ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR)]


class GUID(ctypes.Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD),
                ("Data4", ctypes.c_ubyte * 8)]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND), ("uID", wintypes.UINT),
                ("uFlags", wintypes.UINT), ("uCallbackMessage", wintypes.UINT), ("hIcon", wintypes.HICON),
                ("szTip", wintypes.WCHAR * 128), ("dwState", wintypes.DWORD), ("dwStateMask", wintypes.DWORD),
                ("szInfo", wintypes.WCHAR * 256), ("uVersion", wintypes.UINT),
                ("szInfoTitle", wintypes.WCHAR * 64), ("dwInfoFlags", wintypes.DWORD), ("guidItem", GUID),
                ("hBalloonIcon", wintypes.HICON)]


def _api():
    """Fonctions Win32, avec leurs types (indispensables en 64 bits)."""
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    types = {
        (user32, "RegisterClassW"): (wintypes.ATOM, [ctypes.POINTER(WNDCLASSW)]),
        (user32, "CreateWindowExW"): (wintypes.HWND, [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR,
                                                     wintypes.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                                     ctypes.c_int, wintypes.HWND, wintypes.HMENU,
                                                     wintypes.HINSTANCE, wintypes.LPVOID]),
        (user32, "DefWindowProcW"): (LRESULT, [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]),
        (user32, "DestroyWindow"): (wintypes.BOOL, [wintypes.HWND]),
        (user32, "GetMessageW"): (wintypes.BOOL, [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT,
                                                 wintypes.UINT]),
        (user32, "TranslateMessage"): (wintypes.BOOL, [ctypes.POINTER(wintypes.MSG)]),
        (user32, "DispatchMessageW"): (LRESULT, [ctypes.POINTER(wintypes.MSG)]),
        (user32, "PostMessageW"): (wintypes.BOOL, [wintypes.HWND, wintypes.UINT, wintypes.WPARAM,
                                                  wintypes.LPARAM]),
        (user32, "PostQuitMessage"): (None, [ctypes.c_int]),
        (user32, "RegisterWindowMessageW"): (wintypes.UINT, [wintypes.LPCWSTR]),
        (user32, "CreatePopupMenu"): (wintypes.HMENU, []),
        (user32, "AppendMenuW"): (wintypes.BOOL, [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t,
                                                 wintypes.LPCWSTR]),
        (user32, "TrackPopupMenu"): (wintypes.BOOL, [wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int,
                                                    ctypes.c_int, wintypes.HWND, wintypes.LPVOID]),
        (user32, "DestroyMenu"): (wintypes.BOOL, [wintypes.HMENU]),
        (user32, "SetForegroundWindow"): (wintypes.BOOL, [wintypes.HWND]),
        (user32, "GetCursorPos"): (wintypes.BOOL, [ctypes.POINTER(wintypes.POINT)]),
        (user32, "GetSystemMetrics"): (ctypes.c_int, [ctypes.c_int]),
        (user32, "LoadImageW"): (wintypes.HANDLE, [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT,
                                                  ctypes.c_int, ctypes.c_int, wintypes.UINT]),
        (user32, "LoadIconW"): (wintypes.HICON, [wintypes.HINSTANCE, ctypes.c_void_p]),
        (user32, "DestroyIcon"): (wintypes.BOOL, [wintypes.HICON]),
        (shell32, "Shell_NotifyIconW"): (wintypes.BOOL, [wintypes.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]),
        (kernel32, "GetModuleHandleW"): (wintypes.HMODULE, [wintypes.LPCWSTR]),
    }
    for (dll, nom), (resultat, arguments) in types.items():
        fonction = getattr(dll, nom)
        fonction.restype, fonction.argtypes = resultat, arguments
    return user32, shell32, kernel32


class IconeColomb:
    """textes : infobulle, ouvrir, journaux, quitter (dans la langue de Colomb).
    Les fonctions sont appelées depuis le fil de l'icône ; fin_de_session doit
    attendre (quelques secondes au plus) que Colomb soit arrêté : Windows peut
    couper le processus dès qu'elle a rendu la main."""

    def __init__(self, textes: Dict[str, str], icone: Optional[Path], ouvrir: Callable[[], None],
                 ouvrir_journaux: Callable[[], None], quitter: Callable[[], None],
                 fin_de_session: Callable[[], None]):
        self.textes, self.icone = textes, icone
        self.actions = {ID_OUVRIR: ouvrir, ID_JOURNAUX: ouvrir_journaux, ID_QUITTER: quitter}
        self.fin_de_session = fin_de_session
        self.hwnd = None
        self.affichee = False
        self._version4 = False
        self._hicon = None
        self._icone_chargee = False                       # à libérer (pas l'icône de Windows)
        self._pret = threading.Event()
        self._procedure_c = WNDPROC(self._procedure)      # gardée en vie : appelée par Windows
        self._fil = threading.Thread(target=self._boucle, name="zone-notification", daemon=True)

    # ── Depuis le fil principal ──
    def demarrer(self, delai: float = 5.0) -> bool:
        """Crée la fenêtre cachée et l'icône ; True si l'icône est affichée."""
        self._fil.start()
        self._pret.wait(delai)
        return self.affichee

    def arreter(self, delai: float = 5.0) -> None:
        if self.hwnd:
            self._user32.PostMessageW(self.hwnd, WM_CLOSE, 0, 0)
        self._fil.join(delai)

    # ── Fil de l'icône ──
    def _boucle(self):
        try:
            self._user32, self._shell32, kernel32 = _api()
            instance = kernel32.GetModuleHandleW(None)
            classe = WNDCLASSW(lpfnWndProc=self._procedure_c, hInstance=instance, lpszClassName=CLASSE)
            if not self._user32.RegisterClassW(ctypes.byref(classe)) and \
                    ctypes.get_last_error() != ERROR_CLASS_ALREADY_EXISTS:
                raise ctypes.WinError(ctypes.get_last_error())
            self._taskbar_created = self._user32.RegisterWindowMessageW("TaskbarCreated")
            self.hwnd = self._user32.CreateWindowExW(0, CLASSE, "Colomb", 0, 0, 0, 0, 0, None, None,
                                                    instance, None)
            if not self.hwnd:
                raise ctypes.WinError(ctypes.get_last_error())
            self._hicon = self._charger_icone(instance)
            self._ajouter()
        except Exception:
            log.warning("Fenêtre de l'icône impossible à créer", exc_info=True)
            self._pret.set()
            return
        self._pret.set()
        message = wintypes.MSG()
        while self._user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            self._user32.TranslateMessage(ctypes.byref(message))
            self._user32.DispatchMessageW(ctypes.byref(message))

    def _charger_icone(self, instance):
        if self.icone is not None and Path(self.icone).is_file():
            largeur = self._user32.GetSystemMetrics(SM_CXSMICON)
            hauteur = self._user32.GetSystemMetrics(SM_CYSMICON)
            hicon = self._user32.LoadImageW(None, str(self.icone), IMAGE_ICON, largeur, hauteur, LR_LOADFROMFILE)
            if hicon:
                self._icone_chargee = True
                return hicon
        return self._user32.LoadIconW(None, IDI_APPLICATION)

    def _donnees(self, drapeaux: int) -> NOTIFYICONDATAW:
        donnees = NOTIFYICONDATAW()
        donnees.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        donnees.hWnd, donnees.uID, donnees.uFlags = self.hwnd, 1, drapeaux
        return donnees

    def _ajouter(self):
        donnees = self._donnees(NIF_MESSAGE | NIF_ICON | NIF_TIP | NIF_SHOWTIP)
        donnees.uCallbackMessage, donnees.hIcon = WM_ICONE, self._hicon
        donnees.szTip = self.textes.get("infobulle", "Colomb")[:127]
        self.affichee = bool(self._shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(donnees)))
        if self.affichee:
            donnees.uVersion = NOTIFYICON_VERSION_4
            self._version4 = bool(self._shell32.Shell_NotifyIconW(NIM_SETVERSION, ctypes.byref(donnees)))
            log.info("Icône affichée près de l'horloge")
        else:
            log.warning("Icône impossible à afficher (pas de barre des tâches ?)")

    def _retirer(self):
        if self.affichee:
            self._shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(self._donnees(0)))
            self.affichee = False
        if self._hicon and self._icone_chargee:
            self._user32.DestroyIcon(self._hicon)
            self._hicon = None

    def _menu(self):
        menu = self._user32.CreatePopupMenu()
        try:
            self._user32.AppendMenuW(menu, MF_STRING, ID_OUVRIR, self.textes["ouvrir"])
            self._user32.AppendMenuW(menu, MF_STRING, ID_JOURNAUX, self.textes["journaux"])
            self._user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
            self._user32.AppendMenuW(menu, MF_STRING, ID_QUITTER, self.textes["quitter"])
            point = wintypes.POINT()
            self._user32.GetCursorPos(ctypes.byref(point))
            # Sans cela, le menu ne se ferme pas quand on clique ailleurs.
            self._user32.SetForegroundWindow(self.hwnd)
            choix = self._user32.TrackPopupMenu(menu, TPM_RIGHTBUTTON | TPM_NONOTIFY | TPM_RETURNCMD,
                                                point.x, point.y, 0, self.hwnd, None)
            self._user32.PostMessageW(self.hwnd, WM_NULL, 0, 0)
        finally:
            self._user32.DestroyMenu(menu)
        if choix:
            self._commande(choix)

    def _commande(self, identifiant: int):
        action = self.actions.get(identifiant)
        if action is None:
            return
        try:
            action()
        except Exception:
            log.error("Commande de l'icône en échec (%s)", identifiant, exc_info=True)

    def _procedure(self, hwnd, message, wparam, lparam):
        try:
            if message == WM_ICONE:
                evenement = lparam & 0xFFFF
                if self._version4:
                    if evenement in (NIN_SELECT, NIN_KEYSELECT):
                        self._commande(ID_OUVRIR)
                    elif evenement == WM_CONTEXTMENU:
                        self._menu()
                elif evenement == WM_LBUTTONUP:
                    self._commande(ID_OUVRIR)
                elif evenement == WM_RBUTTONUP:
                    self._menu()
                return 0
            if message == WM_COMMAND:
                self._commande(wparam & 0xFFFF)
                return 0
            if message == WM_QUERYENDSESSION:
                return 1                                   # Colomb ne s'y oppose jamais
            if message == WM_ENDSESSION:
                if wparam:
                    log.info("Fin de la session Windows : arrêt de Colomb")
                    self.fin_de_session()
                return 0
            if message == self._taskbar_created:           # l'Explorateur a redémarré
                self._ajouter()
                return 0
            if message == WM_CLOSE:
                self._user32.DestroyWindow(hwnd)
                return 0
            if message == WM_DESTROY:
                self._retirer()
                self._user32.PostQuitMessage(0)
                return 0
        except Exception:
            log.error("Message Windows %s mal traité", message, exc_info=True)
        return self._user32.DefWindowProcW(hwnd, message, wparam, lparam)
