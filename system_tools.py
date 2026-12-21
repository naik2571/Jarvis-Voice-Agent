import os
import time
import winreg
from pathlib import Path
import glob
import subprocess

_START_APPS_CACHE: dict[str, str] = {}
_START_APPS_TS: float = 0.0
_START_APPS_TTL: float = 600.0  # 10 min cache avoids spawning PowerShell on every lookup

def _get_start_apps() -> dict[str, str]:
    global _START_APPS_CACHE, _START_APPS_TS
    now = time.time()
    if _START_APPS_CACHE and (now - _START_APPS_TS) < _START_APPS_TTL:
        return _START_APPS_CACHE
    cmd = 'powershell -NoProfile -Command "$apps = Get-StartApps; foreach ($app in $apps) { Write-Output ($app.Name + \"|\" + $app.AppID) }"'
    res = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=15)
    apps_dict = {}
    if res.stdout:
        for line in res.stdout.strip().split('\n'):
            if '|' in line:
                name, appid = line.split('|', 1)
                apps_dict[name.strip().lower()] = appid.strip()
    if apps_dict:
        _START_APPS_CACHE = apps_dict
        _START_APPS_TS = now
    return apps_dict

def find_and_launch_app(app_name: str) -> bool:
    """Scans the Windows Start Menu and Desktop for the requested app shortcut and launches it."""
    app_name_lower = app_name.lower().strip()
    
    # 1. Try Windows UWP AppID Search with Damerau-Levenshtein FUZZY TYPO MATCHING (cached)!
    try:
        from plan_compiler import fuzzy_match
        apps_dict = _get_start_apps()
        if apps_dict:
            matched_name, score = fuzzy_match(app_name_lower, list(apps_dict.keys()), min_similarity=0.55)
            if matched_name and score >= 0.55:
                target_appid = apps_dict[matched_name]
                subprocess.Popen(f'explorer shell:AppsFolder\\{target_appid}', shell=True)
                return True
    except Exception:
        pass
    
    # 2. Common Start Menu & Desktop shortcut paths (Legacy apps)
    paths = [
        os.environ.get('PROGRAMDATA', 'C:\\ProgramData') + r"\Microsoft\Windows\Start Menu\Programs\**\*.lnk",
        os.environ.get('APPDATA', '') + r"\Microsoft\Windows\Start Menu\Programs\**\*.lnk",
        os.environ.get('USERPROFILE', '') + r"\Desktop\*.lnk",
        os.environ.get('PUBLIC', 'C:\\Users\\Public') + r"\Desktop\*.lnk"
    ]
    
    for path in paths:
        if not path or "\\**\\" not in path and not os.path.exists(os.path.dirname(path)):
            continue
            
        for lnk in glob.glob(path, recursive=True):
            filename = os.path.basename(lnk).lower()
            # If the spoken app name is part of the shortcut name (e.g. "photoshop" in "Adobe Photoshop.lnk")
            if app_name_lower in filename.replace('.lnk', ''):
                subprocess.Popen(f'start "" "{lnk}"', shell=True)
                return True
    return False

def get_installed_apps() -> str:
    """Scans the Windows Registry to find installed applications."""
    apps = set()
    registry_keys = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall")
    ]
    
    for hkey, subkey_path in registry_keys:
        try:
            with winreg.OpenKey(hkey, subkey_path) as key:
                for i in range(winreg.QueryInfoKey(key)[0]):
                    try:
                        subkey_name = winreg.EnumKey(key, i)
                        with winreg.OpenKey(key, subkey_name) as subkey:
                            try:
                                app_name = winreg.QueryValueEx(subkey, "DisplayName")[0]
                                apps.add(app_name)
                            except OSError:
                                pass
                    except OSError:
                        pass
        except OSError:
            pass
            
    return ", ".join(sorted(list(apps)))

def scan_workspace(workspace_path: str) -> str:
    """Scans the given workspace for code files and returns a tree structure."""
    path = Path(workspace_path)
    if not path.exists():
        return "Workspace path not found."
        
    tree = []
    for ext in ['*.cs', '*.unity', '*.py', '*.js', '*.html']:
        for file in path.rglob(ext):
            tree.append(str(file.relative_to(path)))
            
    return "\n".join(tree) if tree else "No relevant files found in workspace."

def find_file(filename: str) -> str:
    """Searches common Windows folders for a file."""
    search_dirs = [
        Path.home() / 'Documents',
        Path.home() / 'Downloads',
        Path.home() / 'Desktop'
    ]
    
    for search_dir in search_dirs:
        if not search_dir.exists():
            continue
        # Case insensitive search
        for file in search_dir.rglob('*'):
            if filename.lower() in file.name.lower():
                return str(file.absolute())
    return "File not found."
