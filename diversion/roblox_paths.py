"""Locating Roblox installs (registry / filesystem scan)."""

import winreg
from pathlib import Path
import os


_ROBLOX_PROCESS = 'RobloxPlayerBeta.exe'
_ROBLOX_STUDIO_PROCESS = 'RobloxStudioBeta.exe'


def _extract_exe_from_command(command):
    """Extract an executable path from a registry shell/open command string."""
    if not command:
        return None
    cmd = command.replace('\x00', '').strip()
    if not cmd:
        return None
    if cmd.startswith('"'):
        end_quote = cmd.find('"', 1)
        if end_quote <= 1:
            return None
        exe_str = cmd[1:end_quote]
    else:
        exe_str = cmd.split()[0] if cmd.split() else cmd
    p = Path(exe_str)
    if p.suffix.lower() in ('.exe', '.com', '.bat', '.cmd') and p.exists():
        return p
    return None


def _find_roblox_dirs():
    """Locate every RobloxPlayerBeta.exe and RobloxStudioBeta.exe installation.
    Scans Windows registry to find all Roblox-compatible launchers including
    Froststrap, Fishstrap, Bloxstrap, and standard Roblox."""
    found = []
    seen = set()

    def _add(path):
        key = str(path)
        if key not in seen:
            found.append(path)
            seen.add(key)
            return True
        return False

    def _scan_for_exe(root, max_depth):
        results = []
        def _has_roblox_exe(path):
            return (
                os.path.isfile(os.path.join(path, _ROBLOX_PROCESS))
                or os.path.isfile(os.path.join(path, _ROBLOX_STUDIO_PROCESS))
            )
        if root.is_dir() and _has_roblox_exe(root):
            results.append(root)
        def _recurse(path, depth):
            try:
                for entry in os.scandir(path):
                    if not entry.is_dir():
                        continue
                    entry_path = Path(entry.path)
                    if _has_roblox_exe(entry_path):
                        results.append(entry_path)
                    if depth < max_depth:
                        _recurse(entry_path, depth + 1)
            except OSError:
                pass
        if root.is_dir():
            _recurse(root, 1)
        return results

    def _check_player_path_key(key):
        for value_name, process_name in (('PlayerPath', _ROBLOX_PROCESS), ('StudioPath', _ROBLOX_STUDIO_PROCESS)):
            try:
                val, rtype = winreg.QueryValueEx(key, value_name)
            except OSError:
                continue
            if rtype != winreg.REG_SZ or not val:
                continue
            val = val.replace('\x00', '').strip()
            if not val:
                continue
            p = Path(val)
            if p.name.lower() == process_name.lower():
                p = p.parent
            if os.path.isfile(os.path.join(str(p), process_name)):
                _add(p)
            else:
                for d in _scan_for_exe(p, 1):
                    _add(d)

    # 1. Main Registry Search (finds Froststrap, Fishstrap, Bloxstrap, etc.)
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software') as hkey:
            i = 0
            while True:
                try:
                    name = winreg.EnumKey(hkey, i); i += 1
                except OSError:
                    break
                try:
                    with winreg.OpenKey(hkey, name) as sk:
                        _check_player_path_key(sk)
                        j = 0
                        while True:
                            try:
                                sub = winreg.EnumKey(sk, j); j += 1
                            except OSError:
                                break
                            try:
                                with winreg.OpenKey(sk, sub) as ssk:
                                    _check_player_path_key(ssk)
                            except (OSError, ValueError):
                                pass
                except OSError:
                    pass
    except OSError:
        pass

    # 2. MS Store Version
    for d in _scan_for_exe(Path(r'C:\XboxGames\Roblox'), 2):
        _add(d)

    # 3. Active Roblox Player (registry shell command)
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r'SOFTWARE\Classes\roblox-player\shell\open\command',
        ) as key:
            try:
                cmd, rtype = winreg.QueryValueEx(key, '')
                if rtype == winreg.REG_SZ and cmd:
                    exe_path = _extract_exe_from_command(cmd)
                    if exe_path is not None:
                        for d in _scan_for_exe(exe_path.parent, 2):
                            _add(d)
            except (OSError, ValueError):
                pass
    except OSError:
        pass

    # 4. Program Files (x86) Roblox
    for d in _scan_for_exe(Path(r'C:\Program Files (x86)\Roblox\Versions'), 2):
        _add(d)

    # 5. Regular Roblox (%LocalAppData%\Roblox\Versions)
    local_appdata = Path(os.environ.get('LOCALAPPDATA', ''))
    if local_appdata.exists():
        for d in _scan_for_exe(local_appdata / 'Roblox' / 'Versions', 1):
            _add(d)

    # 6. Active Studio (registry shell command)
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r'SOFTWARE\Classes\roblox-studio\shell\open\command',
        ) as key:
            try:
                cmd, rtype = winreg.QueryValueEx(key, '')
                if rtype == winreg.REG_SZ and cmd:
                    exe_path = _extract_exe_from_command(cmd)
                    if exe_path is not None:
                        for d in _scan_for_exe(exe_path.parent, 2):
                            _add(d)
            except (OSError, ValueError):
                pass
    except OSError:
        pass

    return found
