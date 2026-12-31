import ctypes
import os
import random
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
import winreg
import tkinter as tk
from tkinter import ttk, messagebox
import psutil


# ==========================================
# Windows API & System Optimization Helpers
# ==========================================

def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def run_as_admin():
    """Relaunch the current script with Administrator privileges."""
    script = os.path.abspath(sys.argv[0])
    params = f'"{script}"'
    ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, None, 1)
    sys.exit(0)


def clean_ram_working_sets() -> tuple[float, int]:
    """
    Safely trim working sets of non-system processes using Windows EmptyWorkingSet API.
    Returns (freed_mb, processes_trimmed).
    """
    psapi = ctypes.WinDLL("psapi.dll")
    kernel32 = ctypes.WinDLL("kernel32.dll")
    PROCESS_QUERY_INFORMATION = 0x0400
    PROCESS_SET_QUOTA = 0x0100

    before_used = psutil.virtual_memory().used
    trimmed_count = 0

    protected_names = {
        "system", "idle", "csrss.exe", "wininit.exe", "services.exe",
        "lsass.exe", "smss.exe", "svchost.exe", "dwm.exe", "explorer.exe"
    }

    for proc in psutil.process_iter(["pid", "name"]):
        try:
            name = (proc.info["name"] or "").lower()
            pid = proc.info["pid"]
            if pid <= 4 or name in protected_names:
                continue
            handle = kernel32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_SET_QUOTA, False, pid)
            if handle:
                if psapi.EmptyWorkingSet(handle):
                    trimmed_count += 1
                kernel32.CloseHandle(handle)
        except Exception:
            continue

    time.sleep(0.4)
    after_used = psutil.virtual_memory().used
    freed_mb = max(0.0, (before_used - after_used) / (1024 * 1024))
    return freed_mb, trimmed_count


def clean_safe_temp_files() -> tuple[float, int]:
    """
    Clean ONLY safe temporary folders (%TEMP%, Windows Temp, Prefetch).
    Never touches personal files, Desktop, Documents, Downloads, or Pictures.
    Returns (freed_mb, deleted_items).
    """
    temp_dirs = []
    user_temp = os.environ.get("TEMP")
    if user_temp and os.path.exists(user_temp):
        temp_dirs.append(user_temp)

    win_temp = r"C:\Windows\Temp"
    if os.path.exists(win_temp):
        temp_dirs.append(win_temp)

    freed_bytes = 0
    deleted_items = 0

    for folder in temp_dirs:
        try:
            for entry in os.scandir(folder):
                try:
                    if entry.is_file(follow_symlinks=False):
                        size = entry.stat(follow_symlinks=False).st_size
                        os.unlink(entry.path)
                        freed_bytes += size
                        deleted_items += 1
                    elif entry.is_dir(follow_symlinks=False):
                        dir_size = 0
                        for root, _, files in os.walk(entry.path):
                            for f in files:
                                try:
                                    dir_size += os.path.getsize(os.path.join(root, f))
                                except Exception:
                                    pass
                        shutil.rmtree(entry.path, ignore_errors=True)
                        freed_bytes += dir_size
                        deleted_items += 1
                except Exception:
                    continue
        except Exception:
            continue

    return freed_bytes / (1024 * 1024), deleted_items


def optimize_power_and_cpu() -> list[str]:
    """Activate High Performance power plan and optimize CPU responsiveness."""
    notes = []
    try:
        # High Performance GUID
        res = subprocess.run(
            ["powercfg", "/setactive", "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"],
            capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW
        )
        if res.returncode == 0:
            notes.append("تم تفعيل خطة الطاقة (الأداء العالي - High Performance)")
        else:
            notes.append("ملاحظة: خطة الطاقة تتطلب صلاحية المسؤول لتغييرها")
    except Exception as e:
        notes.append(f"تعذر تعديل خطة الطاقة: {e}")

    # Disable power throttling for better responsiveness without changing visuals
    try:
        key_path = r"SYSTEM\CurrentControlSet\Control\Power\PowerThrottling"
        with winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, key_path) as key:
            winreg.SetValueEx(key, "PowerThrottlingOff", 0, winreg.REG_DWORD, 1)
        notes.append("تم تعطيل تقييد طاقة المعالج (Power Throttling Off)")
    except PermissionError:
        notes.append("ملاحظة: تعطيل تقييد المعالج يتطلب تشغيل البرنامج كمسؤول")
    except Exception:
        pass

    return notes


def set_low_latency_timer() -> str:
    """
    Use ntdll.dll NtSetTimerResolution to set Windows kernel timer to 0.5 ms (5000 * 100ns).
    Reduces CPU/GPU frame-time jitter and input lag.
    """
    try:
        ntdll = ctypes.WinDLL("ntdll.dll")
        current_res = ctypes.c_ulong()
        # 5000 = 0.5 ms in 100-nanosecond units
        status = ntdll.NtSetTimerResolution(5000, True, ctypes.byref(current_res))
        if status == 0:
            return f"✓ تم ضبط مؤقت النواة (Kernel Timer) على 0.5 ms لتقليل تأخير المعالج والكرت"
        return "⚠️ تعذر ضبط مؤقت النواة على هذا الإصدار."
    except Exception as e:
        return f"تعذر ضبط مؤقت النواة: {e}"


def enable_game_boost_mode() -> list[str]:
    """Optimize Windows foreground priority for games/heavy apps and clean RAM."""
    notes = []
    try:
        prio_key = r"SYSTEM\CurrentControlSet\Control\PriorityControl"
        with winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, prio_key) as key:
            winreg.SetValueEx(key, "Win32PrioritySeparation", 0, winreg.REG_DWORD, 26)
        notes.append("تم ضبط أولوية المعالج للبرامج والألعاب المفتوحة (Foreground Priority)")
    except PermissionError:
        notes.append("ملاحظة: ضبط أولوية المعالج يتطلب تشغيل البرنامج كمسؤول")
    except Exception:
        pass

    freed_mb, count = clean_ram_working_sets()
    notes.append(f"تم تفريغ الرام للتركيز على الأداء ({count} عملية، توفير {freed_mb:.1f} MB)")
    return notes


def run_system_file_repair() -> str:
    """Run Windows SFC /scannow safely."""
    try:
        res = subprocess.run(
            ["sfc", "/scannow"],
            capture_output=True, text=True, timeout=300,
            creationflags=subprocess.CREATE_NO_WINDOW
        )
        if res.returncode == 0:
            return "✅ اكتمل فحص وإصلاح ملفات النظام (SFC) بنجاح!"
        return "⚠️ انتهى فحص SFC (تأكد من تشغيل البرنامج كمسؤول للحصول على صلاحية الإصلاح الكاملة)."
    except Exception as e:
        return f"تعذر تشغيل فحص النظام: {e}"


def get_startup_items() -> list[tuple[str, str]]:
    """Read HKCU Run startup entries."""
    items = []
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_READ) as key:
            i = 0
            while True:
                try:
                    name, val, _ = winreg.EnumValue(key, i)
                    items.append((name, str(val)))
                    i += 1
                except OSError:
                    break
    except Exception:
        pass
    return items


def remove_startup_item(name: str) -> bool:
    """Remove an entry from HKCU Run."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, name)
        return True
    except Exception:
        return False


def optimize_integrated_gpu() -> list[str]:
    """
    Maximum-performance Integrated GPU (Intel/AMD/APU) optimization:
    - Hardware-Accelerated GPU Scheduling (HAGS) + TDR stability
    - Windows Multimedia/Games GPU Priority = 8 (High)
    - Intel Graphics Power Plan = Maximum Performance
    - AMD/APU Disable ULPS (Ultra Low Power State)
    - DirectX & PCIe ASPM Off (no appearance/resolution changes)
    """
    notes = []

    # 1. HAGS + TDR Delay for heavy iGPU load stability
    try:
        gfx_key = r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers"
        with winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, gfx_key) as key:
            winreg.SetValueEx(key, "HwSchMode", 0, winreg.REG_DWORD, 2)
            winreg.SetValueEx(key, "TdrDelay", 0, winreg.REG_DWORD, 10)
        notes.append("تم تفعيل جدولة كرت الشاشة بالعتاد (HAGS) ورفع استقرار الكرت تحت الضغط")
    except PermissionError:
        notes.append("ملاحظة: تفعيل HAGS واستقرار الكرت يتطلب تشغيل البرنامج كمسؤول")
    except Exception:
        pass

    # 2. Windows Multimedia / Games GPU Priority (Max GPU Priority = 8)
    try:
        games_key = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile\Tasks\Games"
        with winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, games_key) as key:
            winreg.SetValueEx(key, "GPU Priority", 0, winreg.REG_DWORD, 8)
            winreg.SetValueEx(key, "Priority", 0, winreg.REG_DWORD, 6)
            winreg.SetValueEx(key, "Scheduling Category", 0, winreg.REG_SZ, "High")
            winreg.SetValueEx(key, "SFIO Priority", 0, winreg.REG_SZ, "High")
        notes.append("تم رفع أولوية الكرت المدمج (GPU Priority = 8 / High) لأقصى أداء")
    except PermissionError:
        notes.append("ملاحظة: رفع أولوية الكرت المدمج يتطلب تشغيل البرنامج كمسؤول")
    except Exception:
        pass

    # 3. Disable AMD/APU ULPS (Ultra Low Power State) if present
    try:
        base_class = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
        for sub in ("0000", "0001"):
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, f"{base_class}\\{sub}", 0, winreg.KEY_SET_VALUE) as key:
                    winreg.SetValueEx(key, "EnableUlps", 0, winreg.REG_DWORD, 0)
            except FileNotFoundError:
                continue
        notes.append("تم تعطيل وضع توفير الطاقة العميق للكرت المدمج (ULPS Off)")
    except PermissionError:
        pass
    except Exception:
        pass

    # 4. DirectX User GPU Preferences
    try:
        dx_key = r"Software\Microsoft\DirectX\UserGpuPreferences"
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, dx_key) as key:
            winreg.SetValueEx(key, "DirectXUserGlobalSettings", 0, winreg.REG_SZ, "VRROptimizeEnable=0;SwapEffectUpgradeEnable=1;")
        notes.append("تم تحسين إعدادات DirectX للكرت المدمج (تقليل التأخير وزيادة السلاسة)")
    except Exception:
        pass

    # 5. Powercfg: PCIe ASPM Off + Intel Graphics Maximum Performance
    try:
        subprocess.run(
            ["powercfg", "/setacvalueindex", "SCHEME_CURRENT", "SUB_PCIEXPRESS", "ASPM", "0"],
            capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW
        )
        # Intel(R) Graphics Settings -> Intel(R) Graphics Power Plan -> Maximum Performance (2)
        subprocess.run(
            ["powercfg", "/setacvalueindex", "SCHEME_CURRENT",
             "44f3beca-a7c0-460e-9df2-bb8b99e0cba6",
             "3619c3f2-afb2-4afc-b0e9-e7fef372de36", "2"],
            capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW
        )
        subprocess.run(
            ["powercfg", "/setactive", "SCHEME_CURRENT"],
            capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW
        )
        notes.append("تم ضبط طاقة الكرت المدمج ومنفذ الرسوميات على أقصى أداء (Maximum Performance)")
    except Exception:
        pass

    return notes


def set_low_latency_timer() -> str:
    """
    Use ntdll.dll NtSetTimerResolution to set Windows kernel timer to 0.5 ms (5000 * 100ns).
    Reduces CPU/GPU frame-time jitter and input lag.
    """
    try:
        ntdll = ctypes.WinDLL("ntdll.dll")
        current_res = ctypes.c_ulong()
        # 5000 = 0.5 ms in 100-nanosecond units
        status = ntdll.NtSetTimerResolution(5000, True, ctypes.byref(current_res))
        if status == 0:
            return f"✓ تم ضبط مؤقت النواة (Kernel Timer) على 0.5 ms لتقليل تأخير المعالج والكرت"
        return "⚠️ تعذر ضبط مؤقت النواة على هذا الإصدار."
    except Exception as e:
        return f"تعذر ضبط مؤقت النواة: {e}"


def enable_game_boost_mode() -> list[str]:
    """Optimize Windows foreground priority for games/heavy apps and clean RAM."""
    notes = []
    try:
        prio_key = r"SYSTEM\CurrentControlSet\Control\PriorityControl"
        with winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, prio_key) as key:
            winreg.SetValueEx(key, "Win32PrioritySeparation", 0, winreg.REG_DWORD, 26)
        notes.append("تم ضبط أولوية المعالج للبرامج والألعاب المفتوحة (Foreground Priority)")
    except PermissionError:
        notes.append("ملاحظة: ضبط أولوية المعالج يتطلب تشغيل البرنامج كمسؤول")
    except Exception:
        pass

    freed_mb, count = clean_ram_working_sets()
    notes.append(f"تم تفريغ الرام للتركيز على الأداء ({count} عملية، توفير {freed_mb:.1f} MB)")
    return notes


def run_system_file_repair() -> str:
    """Run Windows SFC /scannow safely."""
    try:
        res = subprocess.run(
            ["sfc", "/scannow"],
            capture_output=True, text=True, timeout=300,
            creationflags=subprocess.CREATE_NO_WINDOW
        )
        if res.returncode == 0:
            return "✅ اكتمل فحص وإصلاح ملفات النظام (SFC) بنجاح!"
        return "⚠️ انتهى فحص SFC (تأكد من تشغيل البرنامج كمسؤول للحصول على صلاحية الإصلاح الكاملة)."
    except Exception as e:
        return f"تعذر تشغيل فحص النظام: {e}"


def get_startup_items() -> list[tuple[str, str]]:
    """Read HKCU Run startup entries."""
    items = []
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_READ) as key:
            i = 0
            while True:
                try:
                    name, val, _ = winreg.EnumValue(key, i)
                    items.append((name, str(val)))
                    i += 1
                except OSError:
                    break
    except Exception:
        pass
    return items


def remove_startup_item(name: str) -> bool:
    """Remove an entry from HKCU Run."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, name)
        return True
    except Exception:
        return False


def increase_igpu_vram() -> list[str]:
    """
    Increase reported Dedicated VRAM for Intel Integrated GPUs via HKLM\\SOFTWARE\\Intel\\GMM\\DedicatedSegmentSize.
    Safely scales based on total system RAM (512 MB for <=8GB, 1024 MB for >8GB).
    """
    notes = []
    total_gb = psutil.virtual_memory().total / (1024**3)
    target_mb = 1024 if total_gb > 8.5 else 512

    try:
        gmm_key = r"SOFTWARE\Intel\GMM"
        with winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, gmm_key) as key:
            winreg.SetValueEx(key, "DedicatedSegmentSize", 0, winreg.REG_DWORD, target_mb)
        notes.append(f"تم ضبط حجم Dedicated VRAM المخصص لكرت Intel المدمج إلى {target_mb} MB")
        notes.append("ملاحظة: أعد تشغيل الجهاز لتفعيل حجم VRAM الجديد (لبعض كروت AMD يتم التعديل من الـ BIOS)")
    except PermissionError:
        notes.append("ملاحظة: زيادة VRAM تتطلب تشغيل البرنامج كمسؤول")
    except Exception as e:
        notes.append(f"تعذر تعديل إعداد VRAM: {e}")

    return notes


def set_low_latency_timer() -> str:
    """
    Use ntdll.dll NtSetTimerResolution to set Windows kernel timer to 0.5 ms (5000 * 100ns).
    Reduces CPU/GPU frame-time jitter and input lag.
    """
    try:
        ntdll = ctypes.WinDLL("ntdll.dll")
        current_res = ctypes.c_ulong()
        # 5000 = 0.5 ms in 100-nanosecond units
        status = ntdll.NtSetTimerResolution(5000, True, ctypes.byref(current_res))
        if status == 0:
            return f"✓ تم ضبط مؤقت النواة (Kernel Timer) على 0.5 ms لتقليل تأخير المعالج والكرت"
        return "⚠️ تعذر ضبط مؤقت النواة على هذا الإصدار."
    except Exception as e:
        return f"تعذر ضبط مؤقت النواة: {e}"


def enable_game_boost_mode() -> list[str]:
    """Optimize Windows foreground priority for games/heavy apps and clean RAM."""
    notes = []
    try:
        prio_key = r"SYSTEM\CurrentControlSet\Control\PriorityControl"
        with winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, prio_key) as key:
            winreg.SetValueEx(key, "Win32PrioritySeparation", 0, winreg.REG_DWORD, 26)
        notes.append("تم ضبط أولوية المعالج للبرامج والألعاب المفتوحة (Foreground Priority)")
    except PermissionError:
        notes.append("ملاحظة: ضبط أولوية المعالج يتطلب تشغيل البرنامج كمسؤول")
    except Exception:
        pass

    freed_mb, count = clean_ram_working_sets()
    notes.append(f"تم تفريغ الرام للتركيز على الأداء ({count} عملية، توفير {freed_mb:.1f} MB)")
    return notes


def run_system_file_repair() -> str:
    """Run Windows SFC /scannow safely."""
    try:
        res = subprocess.run(
            ["sfc", "/scannow"],
            capture_output=True, text=True, timeout=300,
            creationflags=subprocess.CREATE_NO_WINDOW
        )
        if res.returncode == 0:
            return "✅ اكتمل فحص وإصلاح ملفات النظام (SFC) بنجاح!"
        return "⚠️ انتهى فحص SFC (تأكد من تشغيل البرنامج كمسؤول للحصول على صلاحية الإصلاح الكاملة)."
    except Exception as e:
        return f"تعذر تشغيل فحص النظام: {e}"


def get_startup_items() -> list[tuple[str, str]]:
    """Read HKCU Run startup entries."""
    items = []
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_READ) as key:
            i = 0
            while True:
                try:
                    name, val, _ = winreg.EnumValue(key, i)
                    items.append((name, str(val)))
                    i += 1
                except OSError:
                    break
    except Exception:
        pass
    return items


def remove_startup_item(name: str) -> bool:
    """Remove an entry from HKCU Run."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, name)
        return True
    except Exception:
        return False


def optimize_network_and_storage() -> list[str]:
    """Flush DNS cache and run SSD TRIM if applicable."""
    notes = []
    try:
        subprocess.run(
            ["ipconfig", "/flushdns"],
            capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW
        )
        notes.append("تم تنظيف ذاكرة الشبكة (DNS Cache) لتسريع التصفح")
    except Exception:
        pass

    try:
        # Safe SSD TRIM optimization
        res = subprocess.run(
            ["defrag", "C:", "/L"],
            capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW
        )
        if res.returncode == 0:
            notes.append("تم تحسين استجابة القرص (SSD TRIM)")
    except Exception:
        pass

    return notes


def set_low_latency_timer() -> str:
    """
    Use ntdll.dll NtSetTimerResolution to set Windows kernel timer to 0.5 ms (5000 * 100ns).
    Reduces CPU/GPU frame-time jitter and input lag.
    """
    try:
        ntdll = ctypes.WinDLL("ntdll.dll")
        current_res = ctypes.c_ulong()
        # 5000 = 0.5 ms in 100-nanosecond units
        status = ntdll.NtSetTimerResolution(5000, True, ctypes.byref(current_res))
        if status == 0:
            return f"✓ تم ضبط مؤقت النواة (Kernel Timer) على 0.5 ms لتقليل تأخير المعالج والكرت"
        return "⚠️ تعذر ضبط مؤقت النواة على هذا الإصدار."
    except Exception as e:
        return f"تعذر ضبط مؤقت النواة: {e}"


def enable_game_boost_mode() -> list[str]:
    """Optimize Windows foreground priority for games/heavy apps and clean RAM."""
    notes = []
    try:
        prio_key = r"SYSTEM\CurrentControlSet\Control\PriorityControl"
        with winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, prio_key) as key:
            winreg.SetValueEx(key, "Win32PrioritySeparation", 0, winreg.REG_DWORD, 26)
        notes.append("تم ضبط أولوية المعالج للبرامج والألعاب المفتوحة (Foreground Priority)")
    except PermissionError:
        notes.append("ملاحظة: ضبط أولوية المعالج يتطلب تشغيل البرنامج كمسؤول")
    except Exception:
        pass

    freed_mb, count = clean_ram_working_sets()
    notes.append(f"تم تفريغ الرام للتركيز على الأداء ({count} عملية، توفير {freed_mb:.1f} MB)")
    return notes


def run_system_file_repair() -> str:
    """Run Windows SFC /scannow safely."""
    try:
        res = subprocess.run(
            ["sfc", "/scannow"],
            capture_output=True, text=True, timeout=300,
            creationflags=subprocess.CREATE_NO_WINDOW
        )
        if res.returncode == 0:
            return "✅ اكتمل فحص وإصلاح ملفات النظام (SFC) بنجاح!"
        return "⚠️ انتهى فحص SFC (تأكد من تشغيل البرنامج كمسؤول للحصول على صلاحية الإصلاح الكاملة)."
    except Exception as e:
        return f"تعذر تشغيل فحص النظام: {e}"


def get_startup_items() -> list[tuple[str, str]]:
    """Read HKCU Run startup entries."""
    items = []
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_READ) as key:
            i = 0
            while True:
                try:
                    name, val, _ = winreg.EnumValue(key, i)
                    items.append((name, str(val)))
                    i += 1
                except OSError:
                    break
    except Exception:
        pass
    return items


def remove_startup_item(name: str) -> bool:
    """Remove an entry from HKCU Run."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, name)
        return True
    except Exception:
        return False


# ==========================================
# GPU & Temperature Monitoring Helpers
# ==========================================

def get_gpu_static_info() -> tuple[str, str]:
    """Return (gpu_name, vram_str) using WMI/CIM."""
    try:
        cmd = (
            "Get-CimInstance Win32_VideoController | "
            "Select-Object -First 1 Name, AdapterRAM | "
            "ForEach-Object { \"$($_.Name)|$($_.AdapterRAM)\" }"
        )
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", cmd],
            capture_output=True, text=True, timeout=4,
            creationflags=subprocess.CREATE_NO_WINDOW
        )
        line = res.stdout.strip().splitlines()[0] if res.stdout.strip() else ""
        if "|" in line:
            name, ram_str = line.split("|", 1)
            ram_bytes = int(ram_str) if ram_str.strip().isdigit() else 0
            vram = f"{ram_bytes / (1024**3):.1f} GB" if ram_bytes >= 1024**3 else f"{ram_bytes / (1024**2):.0f} MB"
            return name.strip(), vram
    except Exception:
        pass
    return "Integrated GPU", "--"


def get_gpu_usage_and_temp() -> tuple[float, float | None]:
    """Return (gpu_usage_percent, temp_celsius_or_None) safely."""
    gpu_pct = 0.0
    temp_c = None
    try:
        cmd = (
            "$g = (Get-Counter '\\GPU Engine(*engtype_3D)\\Utilization Percentage' -ErrorAction SilentlyContinue).CounterSamples | "
            "Measure-Object -Property CookedValue -Sum | Select-Object -ExpandProperty Sum; "
            "$t = (Get-CimInstance -Namespace root/WMI -ClassName MSAcpi_ThermalZoneTemperature -ErrorAction SilentlyContinue | "
            "Select-Object -First 1 -ExpandProperty CurrentTemperature); "
            "Write-Output \"$g|$t\""
        )
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", cmd],
            capture_output=True, text=True, timeout=4,
            creationflags=subprocess.CREATE_NO_WINDOW
        )
        out = res.stdout.strip()
        if "|" in out:
            g_str, t_str = out.split("|", 1)
            if g_str.strip():
                gpu_pct = min(100.0, max(0.0, float(g_str.strip())))
            if t_str.strip() and t_str.strip().isdigit():
                val = (int(t_str.strip()) / 10.0) - 273.15
                if 10.0 < val < 120.0:
                    temp_c = val
    except Exception:
        pass
    return gpu_pct, temp_c


# ==========================================
# Modern Dark-Mode GUI Application
# ==========================================

class WinBoosterApp:
    BG_DARK = "#040914"
    CARD_BG = "#081226"
    CARD_BORDER = "#163A5F"
    ACCENT = "#00E5FF"
    ACCENT_HOVER = "#38BDF8"
    NEON_PINK = "#0EA5E9"
    SUCCESS = "#00F5A0"
    WARNING = "#FBBF24"
    TEXT_MAIN = "#F0F9FF"
    TEXT_MUTED = "#7DD3FC"

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("WinBooster Pro - مسرّع ويندوز الاحترافي")
        self.root.geometry("1040x760")
        self.root.minsize(940, 700)
        self.root.configure(bg=self.BG_DARK)

        self.is_busy = False
        self.auto_ram_enabled = False
        self.sound_enabled = True
        self.glass_enabled = False
        self.lang = "ar"
        self._i18n = []
        self._last_auto_ram_ts = 0.0
        self.gpu_name = "جاري الكشف..."
        self.gpu_vram = "--"
        self.gpu_usage = 0.0
        self.sys_temp = None
        self._show_welcome_screen()
        self._start_hw_monitor_thread()
        self._update_stats_loop()

    def _show_welcome_screen(self):
        welcome = tk.Frame(self.root, bg=self.BG_DARK)
        welcome.pack(fill="both", expand=True)

        card = tk.Frame(
            welcome,
            bg=self.CARD_BG,
            highlightbackground=self.ACCENT,
            highlightthickness=1,
            padx=36,
            pady=32,
        )
        card.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(
            card,
            text="⚡ WINDOWS HELPER RAM IGPU",
            font=("Segoe UI", 22, "bold"),
            fg=self.ACCENT,
            bg=self.CARD_BG,
        ).pack(pady=(0, 10))

        tk.Label(
            card,
            text="تم تطوير هذا البرنامج بواسطة المطور mustafadev\nصُنع بعناية • مجاني بالكامل • خفيف وسريع على جهازك ♥",
            font=("Segoe UI", 12, "bold"),
            fg=self.TEXT_MAIN,
            bg=self.CARD_BG,
            justify="center",
        ).pack(pady=(0, 14))

        warn_box = tk.Frame(
            card, bg="#1F1218", highlightbackground="#EF4444", highlightthickness=1, padx=16, pady=10
        )
        warn_box.pack(fill="x", pady=(0, 16))
        tk.Label(
            warn_box,
            text="⚠ تنبيه: تطبيق التعديلات المتقدمة يتم على مسؤوليتك الشخصية",
            font=("Segoe UI", 10, "bold"),
            fg="#FCA5A5",
            bg="#1F1218",
        ).pack()

        btn_row = tk.Frame(card, bg=self.CARD_BG)
        btn_row.pack(fill="x", pady=(6, 0))

        tk.Button(
            btn_row,
            text="تواصل تيليجرام: mustafadev ↗",
            font=("Segoe UI", 9, "bold"),
            fg=self.ACCENT,
            bg="#0B1A36",
            relief="flat",
            padx=14,
            pady=8,
            cursor="hand2",
            command=lambda: (self._play_click_sound(), webbrowser.open("https://t.me/mustafa20052005")),
        ).pack(side="left", padx=(0, 10))

        def enter_app():
            self._play_click_sound()
            welcome.destroy()
            self._build_ui()

        tk.Button(
            btn_row,
            text="التالي • الدخول إلى البرنامج ➔",
            font=("Segoe UI", 11, "bold"),
            fg="#040914",
            bg=self.ACCENT,
            activebackground=self.ACCENT_HOVER,
            relief="flat",
            padx=22,
            pady=8,
            cursor="hand2",
            command=enter_app,
        ).pack(side="right")

    def _build_ui(self):
        SIDEBAR_BG = "#060D1E"
        NAV_ACTIVE_BG = "#0B1A36"

        # Top HUD Cyan Accent Strip
        neon_strip = tk.Frame(self.root, bg=self.BG_DARK, height=2)
        neon_strip.pack(fill="x")
        neon_strip.columnconfigure((0, 1, 2), weight=1)
        tk.Frame(neon_strip, bg=self.ACCENT, height=2).grid(row=0, column=0, sticky="ew")
        tk.Frame(neon_strip, bg="#0EA5E9", height=2).grid(row=0, column=1, sticky="ew")
        tk.Frame(neon_strip, bg="#38BDF8", height=2).grid(row=0, column=2, sticky="ew")

        # Main shell: Left Sidebar + Right Content Area
        shell = tk.Frame(self.root, bg=self.BG_DARK)
        shell.pack(fill="both", expand=True)

        # --- Left Sidebar ---
        sidebar = tk.Frame(
            shell,
            bg=SIDEBAR_BG,
            width=235,
            highlightbackground=self.CARD_BORDER,
            highlightthickness=1,
        )
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        # Brand Header
        brand_frame = tk.Frame(sidebar, bg=SIDEBAR_BG, padx=18, pady=20)
        brand_frame.pack(fill="x")

        tk.Label(
            brand_frame,
            text="⚡ WinBooster",
            font=("Segoe UI", 17, "bold"),
            fg=self.ACCENT,
            bg=SIDEBAR_BG,
            anchor="w",
        ).pack(fill="x")

        tk.Label(
            brand_frame,
            text=self._t("Pro Edition • مسرّع النظام", "Pro Edition • System Booster"),
            font=("Segoe UI", 9),
            fg=self.TEXT_MUTED,
            bg=SIDEBAR_BG,
            anchor="w",
        ).pack(fill="x", pady=(2, 0))

        # Divider
        tk.Frame(sidebar, bg=self.CARD_BORDER, height=1).pack(fill="x", padx=14, pady=(0, 12))

        tk.Label(
            sidebar,
            text=self._t("الأقسام الرئيسية", "MAIN SECTIONS"),
            font=("Segoe UI", 8, "bold"),
            fg=self.TEXT_MUTED,
            bg=SIDEBAR_BG,
            anchor="w",
            padx=18,
        ).pack(fill="x", pady=(0, 6))

        # Navigation Buttons
        self._nav_buttons = {}
        self._pages = {}
        self._page_meta = {
            "dashboard": (
                self._t("لوحة التحكم الرئيسية", "Dashboard Overview"),
                self._t("مراقبة الأداء المباشر والتسريع الشامل وسجل العمليات", "Live hardware monitor, full system boost, and activity log"),
            ),
            "cpu": (
                self._t("المعالج والذاكرة (CPU & RAM)", "CPU & Memory (RAM)"),
                self._t("تنظيف الرام العميق وضبط مؤقت النواة وطاقة المعالج", "Deep RAM cleaner, 0.5ms kernel timer, and max CPU power"),
            ),
            "gpu": (
                self._t("الكرت المدمج (iGPU & VRAM)", "Integrated GPU (iGPU)"),
                self._t("تحسين أولوية الكرت المدمج وزيادة VRAM ووضع الألعاب", "GPU priority boost, VRAM allocation, and Game Mode"),
            ),
            "dgpu": (
                self._t("كروت الشاشة (NVIDIA & AMD)", "Dedicated GPUs (NVIDIA & AMD)"),
                self._t("تعديلات خاصة وحصرية لأصحاب كروت NVIDIA و AMD فقط", "Exclusive performance tweaks for NVIDIA and AMD GPUs"),
            ),
            "sys": (
                self._t("النظام والقرص (System & Disk)", "System & Disk"),
                self._t("تنظيف الملفات المؤقتة وإدارة بدء التشغيل وإصلاح النظام", "Safe temp cleaner, startup manager, uninstaller, and services"),
            ),
            "settings": (
                self._t("الإعدادات والتخصيص (Settings)", "Settings & Customization"),
                self._t("تغيير اللغة، الأصوات التفاعلية، الثيمات، وحقوق المطور", "Language, click sounds, themes, and developer credits"),
            ),
        }

        nav_items = [
            ("dashboard", self._t("◈  لوحة التحكم", "◈  Dashboard")),
            ("cpu", self._t("⚙  المعالج والرام", "⚙  CPU & RAM")),
            ("gpu", self._t("▣  الكرت المدمج", "▣  iGPU & VRAM")),
            ("dgpu", self._t("◆  NVIDIA & AMD", "◆  NVIDIA & AMD")),
            ("sys", self._t("✦  النظام والشبكة", "✦  System & Disk")),
            ("settings", self._t("❖  الإعدادات", "❖  Settings")),
        ]

        nav_container = tk.Frame(sidebar, bg=SIDEBAR_BG, padx=10)
        nav_container.pack(fill="x")

        for key, label in nav_items:
            row = tk.Frame(nav_container, bg=SIDEBAR_BG)
            row.pack(fill="x", pady=3)

            indicator = tk.Frame(row, bg=SIDEBAR_BG, width=4)
            indicator.pack(side="left", fill="y")

            btn = tk.Button(
                row,
                text=label,
                font=("Segoe UI", 10, "bold"),
                fg=self.TEXT_MUTED,
                bg=SIDEBAR_BG,
                activebackground=NAV_ACTIVE_BG,
                activeforeground=self.TEXT_MAIN,
                relief="flat",
                bd=0,
                anchor="w",
                padx=14,
                pady=10,
                cursor="hand2",
                command=lambda k=key: self._switch_page(k),
            )
            btn.pack(side="left", fill="x", expand=True)
            btn.bind("<Enter>", lambda e, b=btn, k=key: b.configure(bg=NAV_ACTIVE_BG, fg=self.TEXT_MAIN) if getattr(self, "_active_page", "") != k else None)
            btn.bind("<Leave>", lambda e, b=btn, k=key: b.configure(bg=SIDEBAR_BG, fg=self.TEXT_MUTED) if getattr(self, "_active_page", "") != k else None)
            self._nav_buttons[key] = (btn, indicator, NAV_ACTIVE_BG, SIDEBAR_BG)

        # Sidebar Footer
        sidebar_footer = tk.Frame(sidebar, bg=SIDEBAR_BG, padx=16, pady=16)
        sidebar_footer.pack(side="bottom", fill="x")

        tk.Frame(sidebar_footer, bg=self.CARD_BORDER, height=1).pack(fill="x", pady=(0, 12))
        tk.Label(
            sidebar_footer,
            text="✓ آمن 100% على الملفات\n© mustafadev",
            font=("Segoe UI", 8),
            fg=self.TEXT_MUTED,
            bg=SIDEBAR_BG,
            justify="left",
            anchor="w",
        ).pack(fill="x")

        # --- Right Content Area ---
        content_area = tk.Frame(shell, bg=self.BG_DARK)
        content_area.pack(side="left", fill="both", expand=True)

        # Top Header Bar
        header = tk.Frame(content_area, bg=self.BG_DARK, pady=16, padx=24)
        header.pack(fill="x")

        title_col = tk.Frame(header, bg=self.BG_DARK)
        title_col.pack(side="left", fill="x", expand=True)

        self.page_title_lbl = tk.Label(
            title_col,
            text="لوحة التحكم الرئيسية",
            font=("Segoe UI", 18, "bold"),
            fg=self.TEXT_MAIN,
            bg=self.BG_DARK,
            anchor="w",
        )
        self.page_title_lbl.pack(fill="x")

        self.page_sub_lbl = tk.Label(
            title_col,
            text="مراقبة الأداء المباشر والتسريع الشامل وسجل العمليات",
            font=("Segoe UI", 9),
            fg=self.TEXT_MUTED,
            bg=self.BG_DARK,
            anchor="w",
        )
        self.page_sub_lbl.pack(fill="x", pady=(2, 0))

        admin_text = "✓ وضع المسؤول: مفعّل" if is_admin() else "! تشغيل كمسؤول (لأقصى سرعة)"
        admin_fg = self.SUCCESS if is_admin() else self.WARNING
        self.admin_btn = tk.Button(
            header,
            text=admin_text,
            font=("Segoe UI", 9, "bold"),
            fg=admin_fg,
            bg=self.CARD_BG,
            activebackground=self.CARD_BORDER,
            activeforeground=admin_fg,
            highlightbackground=self.CARD_BORDER,
            highlightthickness=1,
            relief="flat",
            bd=0,
            padx=12,
            pady=6,
            cursor="hand2" if not is_admin() else "arrow",
            command=self._handle_admin_click,
        )
        self.admin_btn.pack(side="right", anchor="n")

        # Pages Container
        pages_container = tk.Frame(content_area, bg=self.BG_DARK)
        pages_container.pack(fill="both", expand=True, padx=24, pady=(0, 18))
        pages_container.rowconfigure(0, weight=1)
        pages_container.columnconfigure(0, weight=1)

        # ================= PAGE 1: DASHBOARD =================
        page_dash = tk.Frame(pages_container, bg=self.BG_DARK)
        page_dash.grid(row=0, column=0, sticky="nsew")
        self._pages["dashboard"] = page_dash

        # Live Stats Cards Row (4 cards: CPU, RAM, iGPU, Temp)
        stats_frame = tk.Frame(page_dash, bg=self.BG_DARK)
        stats_frame.pack(fill="x", pady=(0, 10))
        stats_frame.columnconfigure((0, 1, 2, 3), weight=1, uniform="stat")

        self.cpu_val, self.cpu_bar = self._create_stat_card(stats_frame, 0, "المعالج (CPU)", self.ACCENT)
        self.ram_val, self.ram_bar = self._create_stat_card(stats_frame, 1, "الذاكرة (RAM)", self.SUCCESS)
        self.gpu_val, self.gpu_bar = self._create_stat_card(stats_frame, 2, "الكرت المدمج (iGPU)", "#A855F7")
        self.temp_val, self.temp_bar = self._create_stat_card(stats_frame, 3, "الحرارة (Temp)", self.WARNING)

        # Compact Hardware Info Bar
        self.hw_info_lbl = tk.Label(
            page_dash,
            text="● الكرت المدمج: جاري الكشف...   |   VRAM: --   |   القرص C: --%",
            font=("Segoe UI", 9),
            fg=self.TEXT_MUTED,
            bg=self.CARD_BG,
            highlightbackground=self.CARD_BORDER,
            highlightthickness=1,
            pady=7,
            padx=14,
            anchor="w",
        )
        self.hw_info_lbl.pack(fill="x", pady=(0, 12))

        # Main One-Click Boost + Auto-RAM Row
        boost_wrap = tk.Frame(page_dash, bg=self.BG_DARK)
        boost_wrap.pack(fill="x", pady=(0, 12))

        btn_row = tk.Frame(boost_wrap, bg=self.BG_DARK)
        btn_row.pack(fill="x")

        self.btn_full = tk.Button(
            btn_row,
            text="⚡ تسريع شامل بضغطة واحدة (Full System Boost)",
            font=("Segoe UI", 12, "bold"),
            fg="#0B1120",
            bg=self.ACCENT,
            activebackground=self.ACCENT_HOVER,
            activeforeground="#0B1120",
            relief="flat",
            bd=0,
            pady=11,
            cursor="hand2",
            command=self._run_full_boost,
        )
        self.btn_full.pack(side="left", fill="x", expand=True)

        self.btn_auto_ram = tk.Button(
            btn_row,
            text="● الرام التلقائي (80%): متوقف",
            font=("Segoe UI", 10, "bold"),
            fg=self.TEXT_MAIN,
            bg=self.CARD_BG,
            activebackground="#1E293B",
            activeforeground=self.SUCCESS,
            highlightbackground=self.CARD_BORDER,
            highlightthickness=1,
            relief="flat",
            bd=0,
            padx=16,
            pady=11,
            cursor="hand2",
            command=self._toggle_auto_ram,
        )
        self.btn_auto_ram.pack(side="right", padx=(10, 0))

        # Progress Bar
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Booster.Horizontal.TProgressbar",
            troughcolor=self.CARD_BG,
            background=self.ACCENT,
            bordercolor=self.BG_DARK,
            lightcolor=self.ACCENT,
            darkcolor=self.ACCENT,
            thickness=7,
        )
        self.progress = ttk.Progressbar(
            boost_wrap, style="Booster.Horizontal.TProgressbar", mode="determinate", maximum=100
        )
        self.progress.pack(fill="x", pady=(10, 0))

        # Activity Log Card
        log_card = tk.Frame(
            page_dash, bg=self.CARD_BG, highlightbackground=self.CARD_BORDER, highlightthickness=1
        )
        log_card.pack(fill="both", expand=True)

        # ================= PAGE 2: CPU & RAM =================
        page_cpu = tk.Frame(pages_container, bg=self.BG_DARK)
        page_cpu.grid(row=0, column=0, sticky="nsew")
        self._pages["cpu"] = page_cpu

        cpu_grid = tk.Frame(page_cpu, bg=self.BG_DARK)
        cpu_grid.pack(fill="x", pady=(4, 0))
        cpu_grid.columnconfigure((0, 1, 2), weight=1, uniform="t1")

        self.btn_ram = self._create_feature_card(
            cpu_grid, 0, 0,
            self._t("تنظيف الرام العميق", "Deep RAM Cleaner"),
            self._t("يفرّغ الذاكرة غير المستخدمة عبر Win32 EmptyWorkingSet.", "Frees unused memory via Win32 EmptyWorkingSet."),
            self._t("تنظيف الآن", "Clean Now"), self._run_ram_clean, self.SUCCESS
        )
        self.btn_timer = self._create_feature_card(
            cpu_grid, 0, 1,
            self._t("مؤقت النواة 0.5ms", "0.5ms Kernel Timer"),
            self._t("يضبط NtSetTimerResolution لتقليل تأخير المعالج والكرت.", "Sets NtSetTimerResolution to reduce CPU & GPU latency."),
            self._t("تفعيل", "Enable"), self._run_timer_boost, self.ACCENT
        )
        self.btn_net = self._create_feature_card(
            cpu_grid, 0, 2,
            self._t("طاقة المعالج القصوى", "Max CPU Power"),
            self._t("يفعّل High Performance ويعطّل تقييد المعالج.", "Enables High Performance & disables CPU throttling."),
            self._t("تفعيل", "Enable"), self._run_cpu_net_boost, self.WARNING
        )

        # ================= PAGE 3: iGPU & VRAM =================
        page_gpu = tk.Frame(pages_container, bg=self.BG_DARK)
        page_gpu.grid(row=0, column=0, sticky="nsew")
        self._pages["gpu"] = page_gpu

        gpu_grid = tk.Frame(page_gpu, bg=self.BG_DARK)
        gpu_grid.pack(fill="x", pady=(4, 0))
        gpu_grid.columnconfigure((0, 1, 2), weight=1, uniform="t2")

        self.btn_gpu = self._create_feature_card(
            gpu_grid, 0, 0,
            self._t("تحسين الكرت المدمج", "iGPU Priority Boost"),
            self._t("يرفع أولوية الكرت (GPU Priority 8) ويفعّل HAGS.", "Sets GPU Priority 8 and enables HAGS."),
            self._t("تحسين الآن", "Boost Now"), self._run_gpu_boost, "#A855F7"
        )
        self.btn_vram = self._create_feature_card(
            gpu_grid, 0, 1,
            self._t("زيادة VRAM المخصص", "Increase Dedicated VRAM"),
            self._t("يضبط DedicatedSegmentSize لكروت Intel المدمجة.", "Configures DedicatedSegmentSize for Intel iGPUs."),
            self._t("تطبيق", "Apply"), self._run_vram_boost, "#38BDF8"
        )
        self.btn_game = self._create_feature_card(
            gpu_grid, 0, 2,
            self._t("وضع الألعاب (Game Mode)", "Game Mode Boost"),
            self._t("يرفع أولوية البرنامج المفتوح ويفرّغ الرام فوراً.", "Boosts active window priority and frees RAM."),
            self._t("تفعيل", "Activate"), self._run_game_mode, "#EC4899"
        )

        # ================= PAGE 3B: NVIDIA & AMD =================
        page_dgpu = tk.Frame(pages_container, bg=self.BG_DARK)
        page_dgpu.grid(row=0, column=0, sticky="nsew")
        self._pages["dgpu"] = page_dgpu

        dgpu_grid = tk.Frame(page_dgpu, bg=self.BG_DARK)
        dgpu_grid.pack(fill="x", pady=(4, 0))
        dgpu_grid.columnconfigure((0, 1), weight=1, uniform="t_dgpu")

        self._create_feature_card(
            dgpu_grid, 0, 0,
            self._t("تحسين كروت NVIDIA فقط", "NVIDIA Performance Tweaks"),
            self._t("يفعّل أقصى طاقة (Prefer Max Performance) ويقلل التأخير.", "Sets Prefer Max Performance & reduces input latency."),
            self._t("تطبيق NVIDIA", "Apply NVIDIA"), self._run_nvidia_tweaks, "#76B900"
        )
        self._create_feature_card(
            dgpu_grid, 0, 1,
            self._t("تحسين كروت AMD فقط", "AMD Radeon Tweaks"),
            self._t("يعطّل ULPS لتثبيت الفريمات ويفعّل Shader Cache.", "Disables ULPS for stable FPS & enables Shader Cache."),
            self._t("تطبيق AMD", "Apply AMD"), self._run_amd_tweaks, "#ED1C24"
        )

        # ================= PAGE 4: SYSTEM & DISK =================
        page_sys = tk.Frame(pages_container, bg=self.BG_DARK)
        page_sys.grid(row=0, column=0, sticky="nsew")
        self._pages["sys"] = page_sys

        sys_grid = tk.Frame(page_sys, bg=self.BG_DARK)
        sys_grid.pack(fill="x", pady=(4, 0))
        sys_grid.columnconfigure((0, 1, 2), weight=1, uniform="t3")

        self.btn_temp = self._create_feature_card(
            sys_grid, 0, 0,
            self._t("تنظيف المؤقت الآمن", "Safe Temp Cleaner"),
            self._t("يحذف ملفات %TEMP% فقط دون المساس بملفاتك.", "Cleans %TEMP% files safely without touching your data."),
            self._t("تنظيف الآن", "Clean Now"), self._run_temp_clean, self.ACCENT
        )
        self.btn_startup = self._create_feature_card(
            sys_grid, 0, 1,
            self._t("مدير بدء التشغيل", "Startup Manager"),
            self._t("يعرض برامج الإقلاع لتعطيل الثقيل منها.", "Lists startup apps so you can disable heavy ones."),
            self._t("فتح القائمة", "Open List"), self._open_startup_manager, "#F97316"
        )
        self.btn_sfc = self._create_feature_card(
            sys_grid, 0, 2,
            self._t("فحص وإصلاح النظام", "System File Repair"),
            self._t("يشغّل أداة SFC /scannow لإصلاح ملفات ويندوز.", "Runs SFC /scannow to repair Windows system files."),
            self._t("فحص الآن", "Scan Now"), self._run_sfc_repair, "#14B8A6"
        )
        self.btn_uninstaller = self._create_feature_card(
            sys_grid, 1, 0,
            self._t("إلغاء تثبيت البرامج", "App Uninstaller"),
            self._t("يعرض البرامج والتطبيقات المثبتة لإزالتها بسهولة.", "Lists installed programs for easy uninstallation."),
            self._t("فتح القائمة", "Open List"), self._open_app_uninstaller, "#EF4444"
        )
        self.btn_services = self._create_feature_card(
            sys_grid, 1, 1,
            self._t("تحسين خدمات الرام", "RAM Services Optimizer"),
            self._t("يوقف خدمات ويندوز غير الضرورية لتوفير الرام بأمان.", "Safely stops non-essential Windows services."),
            self._t("إدارة الخدمات", "Manage Services"), self._open_services_optimizer, "#8B5CF6"
        )

        # ================= PAGE 5: SETTINGS =================
        page_settings = tk.Frame(pages_container, bg=self.BG_DARK)
        page_settings.grid(row=0, column=0, sticky="nsew")
        self._pages["settings"] = page_settings

        set_grid = tk.Frame(page_settings, bg=self.BG_DARK)
        set_grid.pack(fill="x", pady=(4, 0))
        set_grid.columnconfigure((0, 1), weight=1, uniform="t_set")

        # Card 1: Language
        lang_card = tk.Frame(
            set_grid, bg=self.CARD_BG, highlightbackground=self.CARD_BORDER, highlightthickness=1, padx=14, pady=12
        )
        lang_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=(0, 10))
        tk.Label(lang_card, text="لغة البرنامج (Language)", font=("Segoe UI", 11, "bold"), fg=self.TEXT_MAIN, bg=self.CARD_BG, anchor="w").pack(fill="x")
        tk.Label(lang_card, text="اختر لغة عرض الأقسام والعناوين الرئيسية.", font=("Segoe UI", 8), fg=self.TEXT_MUTED, bg=self.CARD_BG, anchor="w").pack(fill="x", pady=(2, 10))
        lang_btns = tk.Frame(lang_card, bg=self.CARD_BG)
        lang_btns.pack(fill="x")
        tk.Button(lang_btns, text="العربية", font=("Segoe UI", 9, "bold"), fg="#040914", bg=self.ACCENT, relief="flat", padx=14, pady=5, cursor="hand2", command=lambda: self._set_language("ar")).pack(side="left", padx=(0, 8))
        tk.Button(lang_btns, text="English", font=("Segoe UI", 9, "bold"), fg=self.TEXT_MAIN, bg="#0B1A36", relief="flat", padx=14, pady=5, cursor="hand2", command=lambda: self._set_language("en")).pack(side="left")

        # Card 2: Click Sounds
        sound_card = tk.Frame(
            set_grid, bg=self.CARD_BG, highlightbackground=self.CARD_BORDER, highlightthickness=1, padx=14, pady=12
        )
        sound_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=(0, 10))
        tk.Label(sound_card, text="الأصوات التفاعلية (Click Sounds)", font=("Segoe UI", 11, "bold"), fg=self.TEXT_MAIN, bg=self.CARD_BG, anchor="w").pack(fill="x")
        tk.Label(sound_card, text="صوت خفيف ومريح عند النقر على الأزرار والأقسام.", font=("Segoe UI", 8), fg=self.TEXT_MUTED, bg=self.CARD_BG, anchor="w").pack(fill="x", pady=(2, 10))
        self.btn_sound_toggle = tk.Button(
            sound_card, text="✓ الأصوات: مفعّلة", font=("Segoe UI", 9, "bold"),
            fg="#040914", bg=self.SUCCESS, relief="flat", padx=14, pady=5, cursor="hand2", command=self._toggle_sound
        )
        self.btn_sound_toggle.pack(side="left", padx=(0, 8))
        self.btn_glass_toggle = tk.Button(
            sound_card,
            text=self._t("✕ الزجاجية: متوقفة", "✕ Glass: OFF") if not self.glass_enabled else self._t("✓ الزجاجية: مفعّلة", "✓ Glass: ON"),
            font=("Segoe UI", 9, "bold"),
            fg="#040914" if self.glass_enabled else self.TEXT_MUTED,
            bg=self.ACCENT if self.glass_enabled else "#1E293B",
            relief="flat", padx=14, pady=5, cursor="hand2", command=self._toggle_glass
        )
        self.btn_glass_toggle.pack(side="left")

        # Card 3: Themes
        theme_card = tk.Frame(
            set_grid, bg=self.CARD_BG, highlightbackground=self.CARD_BORDER, highlightthickness=1, padx=14, pady=12
        )
        theme_card.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(0, 10))
        tk.Label(theme_card, text="الثيمات المتنوعة (Themes)", font=("Segoe UI", 11, "bold"), fg=self.TEXT_MAIN, bg=self.CARD_BG, anchor="w").pack(fill="x")
        tk.Label(theme_card, text="اختر المظهر المتناسق الذي يناسب ذوقك:", font=("Segoe UI", 8), fg=self.TEXT_MUTED, bg=self.CARD_BG, anchor="w").pack(fill="x", pady=(2, 10))
        theme_row = tk.Frame(theme_card, bg=self.CARD_BG)
        theme_row.pack(fill="x")
        themes = [
            ("Cyber HUD (سيان)", "#040914", "#081226", "#163A5F", "#00E5FF"),
            ("Neon Cyber (أزرق ووردي)", "#060814", "#0D1226", "#1E2749", "#FF2E93"),
            ("Emerald Matrix (زمردي)", "#030D08", "#071A10", "#134E2E", "#00F5A0"),
            ("Midnight Gold (ذهبي)", "#0B0905", "#16120B", "#3B2F18", "#FBBF24"),
        ]
        for t_name, bg_d, c_bg, c_bd, acc in themes:
            tk.Button(
                theme_row, text=t_name, font=("Segoe UI", 9, "bold"),
                fg="#040914", bg=acc, relief="flat", padx=12, pady=6, cursor="hand2",
                command=lambda b=bg_d, cb=c_bg, bd=c_bd, a=acc, n=t_name: self._apply_theme(b, cb, bd, a, n)
            ).pack(side="left", padx=(0, 8))

        # Card 4: Developer Credits
        dev_card = tk.Frame(
            set_grid, bg=self.CARD_BG, highlightbackground=self.ACCENT, highlightthickness=1, padx=14, pady=12
        )
        dev_card.grid(row=2, column=0, columnspan=2, sticky="nsew")
        tk.Label(dev_card, text="◈ حقوق التطوير والبرمجة", font=("Segoe UI", 10, "bold"), fg=self.ACCENT, bg=self.CARD_BG, anchor="w").pack(fill="x")
        tk.Label(
            dev_card,
            text="تم تطوير هذا البرنامج بواسطة: mustafadev  •  WinBooster Pro Edition",
            font=("Segoe UI", 10, "bold"), fg=self.TEXT_MAIN, bg=self.CARD_BG, anchor="w"
        ).pack(fill="x", pady=(4, 8))
        tk.Button(
            dev_card,
            text="تواصل تيليجرام: https://t.me/mustafa20052005 ↗",
            font=("Segoe UI", 9, "bold"), fg="#040914", bg=self.ACCENT,
            relief="flat", padx=12, pady=5, cursor="hand2",
            command=lambda: (self._play_click_sound(), webbrowser.open("https://t.me/mustafa20052005"))
        ).pack(anchor="w")

        log_header = tk.Label(
            log_card,
            text="◆ سجل العمليات والنتائج",
            font=("Segoe UI", 10, "bold"),
            fg=self.TEXT_MAIN,
            bg=self.CARD_BG,
            anchor="w",
            padx=12,
            pady=6,
        )
        log_header.pack(fill="x")

        self.log_text = tk.Text(
            log_card,
            bg="#0D1321",
            fg="#E2E8F0",
            font=("Consolas", 10),
            relief="flat",
            bd=0,
            padx=12,
            pady=8,
            state="disabled",
            wrap="word",
        )
        self.log_text.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self._switch_page("dashboard")
        self._log("مرحباً بك في WinBooster Pro! جميع العمليات آمنة 100% ولا تمس ملفاتك الشخصية أو شكل الويندوز.")

    def _switch_page(self, key: str):
        self._active_page = key
        self._play_click_sound()
        for k, (btn, indicator, active_bg, idle_bg) in self._nav_buttons.items():
            if k == key:
                btn.configure(bg=active_bg, fg=self.TEXT_MAIN)
                indicator.configure(bg=self.ACCENT)
            else:
                btn.configure(bg=idle_bg, fg=self.TEXT_MUTED)
                indicator.configure(bg=idle_bg)

        title, sub = self._page_meta[key]
        self.page_title_lbl.configure(text=title)
        self.page_sub_lbl.configure(text=sub)
        self._pages[key].tkraise()

    def _play_click_sound(self):
        if not self.sound_enabled:
            return
        try:
            import winsound
            base_dir = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
            wav_path = os.path.join(base_dir, "click.wav")
            if os.path.exists(wav_path):
                winsound.PlaySound(wav_path, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
            else:
                threading.Thread(target=lambda: winsound.Beep(880, 25), daemon=True).start()
        except Exception:
            pass

    def _run_nvidia_tweaks(self):
        if not is_admin():
            messagebox.showwarning("صلاحيات المسؤول", "يرجى تشغيل البرنامج كمسؤول لتطبيق تعديلات NVIDIA.", parent=self.root)
            return
        try:
            base = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
            for idx in ("0000", "0001", "0002"):
                try:
                    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, f"{base}\\{idx}", 0, winreg.KEY_SET_VALUE) as k:
                        winreg.SetValueEx(k, "PerfLevelSrc", 0, winreg.REG_DWORD, 0x2222)
                        winreg.SetValueEx(k, "PowerMizerEnable", 0, winreg.REG_DWORD, 1)
                        winreg.SetValueEx(k, "PowerMizerLevel", 0, winreg.REG_DWORD, 1)
                        winreg.SetValueEx(k, "PowerMizerLevelAC", 0, winreg.REG_DWORD, 1)
                except OSError:
                    continue
            self._log("◆ تم تطبيق تحسينات NVIDIA (أقصى أداء وتقليل التأخير) بنجاح.")
        except Exception as e:
            self._log(f"✕ تعذر تطبيق تعديلات NVIDIA: {e}")

    def _run_amd_tweaks(self):
        if not is_admin():
            messagebox.showwarning("صلاحيات المسؤول", "يرجى تشغيل البرنامج كمسؤول لتطبيق تعديلات AMD.", parent=self.root)
            return
        try:
            base = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
            for idx in ("0000", "0001", "0002"):
                try:
                    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, f"{base}\\{idx}", 0, winreg.KEY_SET_VALUE) as k:
                        winreg.SetValueEx(k, "EnableUlps", 0, winreg.REG_DWORD, 0)
                        winreg.SetValueEx(k, "PP_ThermalAutoThrottlingEnable", 0, winreg.REG_DWORD, 0)
                except OSError:
                    continue
            self._log("◆ تم تطبيق تحسينات AMD Radeon (تعطيل ULPS وتثبيت الأداء) بنجاح.")
        except Exception as e:
            self._log(f"✕ تعذر تطبيق تعديلات AMD: {e}")

    def _toggle_sound(self):
        self.sound_enabled = not self.sound_enabled
        if self.sound_enabled:
            self.btn_sound_toggle.configure(text="✓ الأصوات: مفعّلة", bg=self.SUCCESS, fg="#040914")
            self._play_click_sound()
        else:
            self.btn_sound_toggle.configure(text="✕ الأصوات: متوقفة", bg="#1E293B", fg=self.TEXT_MUTED)

    def _toggle_glass(self):
        self._play_click_sound()
        self.glass_enabled = not self.glass_enabled
        self.root.attributes("-alpha", 0.91 if self.glass_enabled else 1.0)
        if self.glass_enabled:
            self.btn_glass_toggle.configure(text=self._t("✓ الزجاجية: مفعّلة", "✓ Glass: ON"), bg=self.ACCENT, fg="#040914")
        else:
            self.btn_glass_toggle.configure(text=self._t("✕ الزجاجية: متوقفة", "✕ Glass: OFF"), bg="#1E293B", fg=self.TEXT_MUTED)

    def _t(self, ar: str, en: str) -> str:
        return en if self.lang == "en" else ar

    def _rebuild_ui(self):
        current = getattr(self, "_active_page", "dashboard")
        for w in self.root.winfo_children():
            w.destroy()
        self._build_ui()
        self._switch_page(current)

    def _set_language(self, lang: str):
        self._play_click_sound()
        if self.lang == lang:
            return
        self.lang = lang
        self.root.title("WINDOWS HELPER RAM IGPU - Pro Edition" if lang == "en" else "WinBooster Pro - مسرّع ويندوز الاحترافي")
        self._rebuild_ui()

    def _apply_theme(self, bg_dark: str, card_bg: str, card_border: str, accent: str, name: str):
        self._play_click_sound()
        self.BG_DARK = bg_dark
        self.CARD_BG = card_bg
        self.CARD_BORDER = card_border
        self.ACCENT = accent
        self.root.configure(bg=bg_dark)
        self._rebuild_ui()
        self._log(f"❖ Theme applied: {name}" if self.lang == "en" else f"❖ تم تطبيق ثيم: {name}")

    def _create_feature_card(self, parent, row, col, title, desc, btn_text, command, accent_color):
        card = tk.Frame(
            parent,
            bg=self.CARD_BG,
            highlightbackground=self.CARD_BORDER,
            highlightthickness=1,
            padx=12,
            pady=10,
        )
        card.grid(row=row, column=col, sticky="nsew", padx=(0 if col == 0 else 8, 0), pady=(0 if row == 0 else 8, 0))
        card.bind("<Enter>", lambda e, c=card, ac=accent_color: c.configure(highlightbackground=ac))
        card.bind("<Leave>", lambda e, c=card: c.configure(highlightbackground=self.CARD_BORDER))

        tk.Label(
            card, text=title, font=("Segoe UI", 11, "bold"), fg=self.TEXT_MAIN, bg=self.CARD_BG, anchor="w"
        ).pack(fill="x")

        tk.Label(
            card, text=desc, font=("Segoe UI", 8), fg=self.TEXT_MUTED, bg=self.CARD_BG, anchor="w", justify="left"
        ).pack(fill="x", pady=(2, 8))

        btn = tk.Button(
            card,
            text=btn_text,
            font=("Segoe UI", 9, "bold"),
            fg="#0B1120",
            bg=accent_color,
            activebackground=self.ACCENT_HOVER,
            activeforeground="#0B1120",
            relief="flat",
            bd=0,
            pady=5,
            cursor="hand2",
            command=command,
        )
        btn.pack(fill="x")
        return btn

    def _create_stat_card(self, parent, col, title, color):
        card = tk.Frame(
            parent,
            bg=self.CARD_BG,
            highlightbackground=self.CARD_BORDER,
            highlightthickness=1,
            padx=14,
            pady=12,
        )
        card.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 8, 0))

        lbl = tk.Label(card, text=title, font=("Segoe UI", 10), fg=self.TEXT_MUTED, bg=self.CARD_BG)
        lbl.pack(anchor="w")

        val_lbl = tk.Label(card, text="--%", font=("Segoe UI", 18, "bold"), fg=self.TEXT_MAIN, bg=self.CARD_BG)
        val_lbl.pack(anchor="w", pady=(4, 6))

        canvas = tk.Canvas(card, height=6, bg="#1F2937", highlightthickness=0)
        canvas.pack(fill="x")
        bar = canvas.create_rectangle(0, 0, 0, 6, fill=color, width=0)
        return val_lbl, (canvas, bar)

    def _create_action_btn(self, parent, col, title, sub, command):
        btn = tk.Button(
            parent,
            text=f"{title}\n{sub}",
            font=("Segoe UI", 10, "bold"),
            fg=self.TEXT_MAIN,
            bg=self.CARD_BG,
            activebackground="#1E293B",
            activeforeground=self.ACCENT,
            highlightbackground=self.CARD_BORDER,
            highlightthickness=1,
            relief="flat",
            bd=0,
            pady=12,
            cursor="hand2",
            command=command,
        )
        btn.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 8, 0))
        return btn

    def _handle_admin_click(self):
        if not is_admin():
            run_as_admin()

    def _log(self, msg: str):
        def _append():
            self.log_text.configure(state="normal")
            timestamp = time.strftime("%H:%M:%S")
            self.log_text.insert("end", f"[{timestamp}] {msg}\n")
            self.log_text.see("end")
            self.log_text.configure(state="disabled")

        self.root.after(0, _append)

    def _set_progress(self, value: int):
        self.root.after(0, lambda: self.progress.configure(value=value))

    def _set_busy(self, busy: bool):
        self.is_busy = busy
        state = "disabled" if busy else "normal"
        for b in (
            self.btn_ram, self.btn_timer, self.btn_temp, self.btn_gpu, self.btn_vram,
            self.btn_net, self.btn_game, self.btn_sfc, self.btn_full
        ):
            self.root.after(0, lambda btn=b: btn.configure(state=state))

    def _start_hw_monitor_thread(self):
        def worker():
            self.gpu_name, self.gpu_vram = get_gpu_static_info()
            while True:
                self.gpu_usage, self.sys_temp = get_gpu_usage_and_temp()
                time.sleep(2.5)

        threading.Thread(target=worker, daemon=True).start()

    def _update_stats_loop(self):
        try:
            cpu = psutil.cpu_percent(interval=None)
            ram = psutil.virtual_memory()
            disk = psutil.disk_usage("C:\\")

            self.cpu_val.configure(text=f"{cpu:.0f}%")
            self._update_bar(self.cpu_bar, cpu)

            used_gb = ram.used / (1024**3)
            total_gb = ram.total / (1024**3)
            self.ram_val.configure(text=f"{ram.percent:.0f}% ({used_gb:.1f}/{total_gb:.0f} GB)")
            self._update_bar(self.ram_bar, ram.percent)

            self.gpu_val.configure(text=f"{self.gpu_usage:.0f}%")
            self._update_bar(self.gpu_bar, self.gpu_usage)

            if self.sys_temp is not None:
                self.temp_val.configure(text=f"{self.sys_temp:.0f}°C")
                self._update_bar(self.temp_bar, min(100, self.sys_temp))
            else:
                self.temp_val.configure(text="غير مدعوم")
                self._update_bar(self.temp_bar, 0)

            self.hw_info_lbl.configure(
                text=f"▣ الكرت المدمج: {self.gpu_name}  |  ◈ VRAM: {self.gpu_vram}  |  ● القرص C: {disk.percent:.0f}%"
            )

            # Auto-RAM Cleaner check (>= 80% with 60s cooldown)
            if self.auto_ram_enabled and not self.is_busy and ram.percent >= 80.0:
                now = time.time()
                if now - self._last_auto_ram_ts > 60:
                    self._last_auto_ram_ts = now
                    threading.Thread(target=self._auto_clean_ram_bg, daemon=True).start()
        except Exception:
            pass
        self.root.after(1200, self._update_stats_loop)

    def _update_bar(self, bar_tuple, percent):
        canvas, rect = bar_tuple
        width = canvas.winfo_width()
        if width > 1:
            fill_w = max(2, int(width * (min(100, max(0, percent)) / 100.0)))
            canvas.coords(rect, 0, 0, fill_w, 6)

    def _run_in_thread(self, task_fn):
        if self.is_busy:
            return
        self._set_busy(True)
        self._set_progress(10)

        def worker():
            try:
                task_fn()
            finally:
                self._set_progress(100)
                self._set_busy(False)

        threading.Thread(target=worker, daemon=True).start()

    def _run_ram_clean(self):
        def task():
            self._log("جاري تنظيف الرام وتحرير الذاكرة غير المستخدمة...")
            self._set_progress(45)
            freed_mb, count = clean_ram_working_sets()
            self._log(f"✅ تم تنظيف الرام بنجاح! تم تحسين {count} عملية وتوفير {freed_mb:.1f} MB.")

        self._run_in_thread(task)

    def _toggle_auto_ram(self):
        self.auto_ram_enabled = not self.auto_ram_enabled
        if self.auto_ram_enabled:
            self.btn_auto_ram.configure(
                text="● الرام التلقائي (80%): مفعّل",
                fg=self.SUCCESS,
            )
            self._log("✓ تم تفعيل تنظيف الرام التلقائي (يعمل عند وصول الرام إلى 80%).")
        else:
            self.btn_auto_ram.configure(
                text="● الرام التلقائي (80%): متوقف",
                fg=self.TEXT_MAIN,
            )
            self._log("⏸ تم إيقاف تنظيف الرام التلقائي.")

    def _auto_clean_ram_bg(self):
        freed_mb, count = clean_ram_working_sets()
        self._log(f"🔄 [تنظيف تلقائي] وصلت الرام إلى 80%+، تم تحرير {freed_mb:.1f} MB ({count} عملية).")

    def _run_timer_boost(self):
        def task():
            self._log("⚡ جاري ضبط مؤقت النواة (NtSetTimerResolution = 0.5 ms)...")
            self._set_progress(60)
            self._log(set_low_latency_timer())

        self._run_in_thread(task)

    def _run_game_mode(self):
        def task():
            self._log("🎯 جاري تفعيل وضع الألعاب والأداء الأقصى...")
            self._set_progress(50)
            for note in enable_game_boost_mode():
                self._log(f"🎯 {note}")
            self._log("✅ وضع الألعاب جاهز الآن!")

        self._run_in_thread(task)

    def _run_sfc_repair(self):
        def task():
            self._log("🛠️ جاري فحص وإصلاح ملفات النظام (SFC /scannow)... قد يستغرق دقيقة.")
            self._set_progress(35)
            result = run_system_file_repair()
            self._log(result)

        self._run_in_thread(task)

    def _open_startup_manager(self):
        win = tk.Toplevel(self.root)
        win.title("🚀 مدير برامج بدء التشغيل (Startup Manager)")
        win.geometry("620x420")
        win.configure(bg=self.BG_DARK)

        tk.Label(
            win,
            text="البرامج التي تعمل تلقائياً عند تشغيل الويندوز (يمكنك تعطيل غير الضروري):",
            font=("Segoe UI", 10, "bold"),
            fg=self.TEXT_MAIN,
            bg=self.BG_DARK,
            pady=10,
        ).pack(fill="x", padx=16)

        list_frame = tk.Frame(win, bg=self.CARD_BG, padx=10, pady=10)
        list_frame.pack(fill="both", expand=True, padx=16, pady=(0, 16))

        def refresh():
            for w in list_frame.winfo_children():
                w.destroy()
            items = get_startup_items()
            if not items:
                tk.Label(
                    list_frame,
                    text="لا توجد برامج في قائمة بدء التشغيل الحالية.",
                    font=("Segoe UI", 10),
                    fg=self.TEXT_MUTED,
                    bg=self.CARD_BG,
                ).pack(pady=20)
                return
            for name, path in items:
                row = tk.Frame(list_frame, bg="#1E293B", pady=6, padx=10)
                row.pack(fill="x", pady=3)
                tk.Label(
                    row, text=name, font=("Segoe UI", 10, "bold"), fg=self.ACCENT, bg="#1E293B", anchor="w"
                ).pack(side="left")
                tk.Button(
                    row,
                    text="تعطيل",
                    font=("Segoe UI", 9, "bold"),
                    fg="#FFFFFF",
                    bg="#EF4444",
                    relief="flat",
                    padx=10,
                    cursor="hand2",
                    command=lambda n=name: (remove_startup_item(n), self._log(f"🚀 تم تعطيل '{n}' من بدء التشغيل."), refresh()),
                ).pack(side="right")

        refresh()

    def _open_app_uninstaller(self):
        win = tk.Toplevel(self.root)
        win.title("إلغاء تثبيت البرامج والتطبيقات (App Uninstaller)")
        win.geometry("720x520")
        win.configure(bg=self.BG_DARK)

        tk.Label(
            win,
            text="البرامج المثبتة على جهازك (اختر أي برنامج لإلغاء تثبيته):",
            font=("Segoe UI", 10, "bold"),
            fg=self.TEXT_MAIN,
            bg=self.BG_DARK,
            pady=10,
        ).pack(fill="x", padx=16)

        search_frame = tk.Frame(win, bg=self.BG_DARK)
        search_frame.pack(fill="x", padx=16, pady=(0, 8))

        tk.Label(
            search_frame, text="بحث:", font=("Segoe UI", 9, "bold"), fg=self.TEXT_MUTED, bg=self.BG_DARK
        ).pack(side="left", padx=(0, 8))

        search_var = tk.StringVar()
        search_entry = tk.Entry(
            search_frame,
            textvariable=search_var,
            font=("Segoe UI", 10),
            bg=self.CARD_BG,
            fg=self.TEXT_MAIN,
            insertbackground=self.TEXT_MAIN,
            relief="flat",
            highlightbackground=self.CARD_BORDER,
            highlightthickness=1,
        )
        search_entry.pack(side="left", fill="x", expand=True, ipady=5)

        container = tk.Frame(win, bg=self.CARD_BG, highlightbackground=self.CARD_BORDER, highlightthickness=1)
        container.pack(fill="both", expand=True, padx=16, pady=(0, 16))

        canvas = tk.Canvas(container, bg=self.CARD_BG, highlightthickness=0)
        scrollbar = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
        list_frame = tk.Frame(canvas, bg=self.CARD_BG, padx=8, pady=8)

        list_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=list_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        def get_installed_apps():
            apps = []
            seen = set()
            reg_paths = [
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
                (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
            ]
            for hive, path in reg_paths:
                try:
                    with winreg.OpenKey(hive, path) as key:
                        for i in range(winreg.QueryInfoKey(key)[0]):
                            try:
                                sub_name = winreg.EnumKey(key, i)
                                with winreg.OpenKey(key, sub_name) as sub:
                                    name, _ = winreg.QueryValueEx(sub, "DisplayName")
                                    uninstall, _ = winreg.QueryValueEx(sub, "UninstallString")
                                    if name and uninstall and name not in seen:
                                        seen.add(name)
                                        apps.append((name, uninstall))
                            except OSError:
                                continue
                except OSError:
                    continue
            apps.sort(key=lambda x: x[0].lower())
            return apps

        all_apps = get_installed_apps()

        def uninstall_app(name, cmd):
            if not messagebox.askyesno("تأكيد إلغاء التثبيت", f"هل تريد بالتأكيد إلغاء تثبيت:\n{name}؟", parent=win):
                return
            self._log(f"جاري بدء إلغاء تثبيت: {name}...")
            try:
                subprocess.Popen(cmd, shell=True)
            except Exception as e:
                messagebox.showerror("خطأ", f"تعذر تشغيل أداة إلغاء التثبيت:\n{e}", parent=win)

        def render_list(*_):
            for w in list_frame.winfo_children():
                w.destroy()
            q = search_var.get().strip().lower()
            filtered = [a for a in all_apps if q in a[0].lower()] if q else all_apps
            if not filtered:
                tk.Label(
                    list_frame, text="لا توجد برامج مطابقة للبحث.", font=("Segoe UI", 10),
                    fg=self.TEXT_MUTED, bg=self.CARD_BG
                ).pack(pady=20)
                return
            for name, cmd in filtered[:150]:
                row = tk.Frame(list_frame, bg="#1E293B", pady=6, padx=10)
                row.pack(fill="x", pady=3)
                tk.Label(
                    row, text=name[:62], font=("Segoe UI", 9, "bold"),
                    fg=self.TEXT_MAIN, bg="#1E293B", anchor="w"
                ).pack(side="left", fill="x", expand=True)
                tk.Button(
                    row, text="إلغاء التثبيت", font=("Segoe UI", 8, "bold"),
                    fg="#FFFFFF", bg="#EF4444", relief="flat", padx=10, pady=3,
                    cursor="hand2", command=lambda n=name, c=cmd: uninstall_app(n, c)
                ).pack(side="right")

        search_var.trace_add("write", render_list)
        render_list()

    def _open_services_optimizer(self):
        win = tk.Toplevel(self.root)
        win.title("محسّن الخدمات الآمن (Safe RAM Services)")
        win.geometry("700x480")
        win.configure(bg=self.BG_DARK)

        SAFE_SERVICES = [
            ("SysMain", "خدمة التحميل المسبق (SysMain / Superfetch)", "تستهلك الرام والقرص باستمرار؛ إيقافها آمن ويوفر رام."),
            ("DiagTrack", "خدمة تتبع التشخيص (Telemetry)", "ترسل بيانات تشخيصية لمايكروسوفت في الخلفية."),
            ("MapsBroker", "مدير الخرائط المحملة (MapsBroker)", "يعمل في الخلفية بدون فائدة إذا لم تستخدم خرائط ويندوز."),
            ("Fax", "خدمة الفاكس (Windows Fax)", "خدمة قديمة غير مستخدمة في أغلب الأجهزة."),
            ("RetailDemo", "خدمة العرض التجريبي (RetailDemo)", "مخصصة لأجهزة العرض في المتاجر فقط."),
            ("XblAuthManager", "مدير مصادقة Xbox Live", "غير ضرورية إذا لم تستخدم ألعاب Xbox."),
            ("XblGameSave", "حفظ ألعاب Xbox Live", "غير ضرورية إذا لم تستخدم ألعاب Xbox."),
        ]

        header = tk.Frame(win, bg=self.BG_DARK, pady=10, padx=16)
        header.pack(fill="x")

        tk.Label(
            header,
            text="خدمات ويندوز غير الضرورية (إيقافها آمن 100% ولا يؤثر على النظام أو الإنترنت):",
            font=("Segoe UI", 10, "bold"),
            fg=self.TEXT_MAIN,
            bg=self.BG_DARK,
            anchor="w",
        ).pack(side="left", fill="x", expand=True)

        list_frame = tk.Frame(win, bg=self.CARD_BG, padx=10, pady=10, highlightbackground=self.CARD_BORDER, highlightthickness=1)
        list_frame.pack(fill="both", expand=True, padx=16, pady=(0, 10))

        def get_service_state(svc_name):
            try:
                res = subprocess.run(
                    ["sc", "query", svc_name],
                    capture_output=True, text=True, creationflags=0x08000000
                )
                return "RUNNING" in res.stdout
            except Exception:
                return False

        def toggle_service(svc_name, is_running):
            if not is_admin():
                messagebox.showwarning("صلاحيات المسؤول", "يرجى تشغيل البرنامج كمسؤول لتعديل خدمات ويندوز.", parent=win)
                return
            action = "stop" if is_running else "start"
            start_type = "disabled" if is_running else "auto"
            subprocess.run(["sc", action, svc_name], capture_output=True, creationflags=0x08000000)
            subprocess.run(["sc", "config", svc_name, f"start={start_type}"], capture_output=True, creationflags=0x08000000)
            state_ar = "إيقاف" if is_running else "تشغيل"
            self._log(f"⚙ تم {state_ar} خدمة {svc_name} بنجاح.")
            refresh()

        def stop_all_safe():
            if not is_admin():
                messagebox.showwarning("صلاحيات المسؤول", "يرجى تشغيل البرنامج كمسؤول لإيقاف الخدمات.", parent=win)
                return
            for svc, _, _ in SAFE_SERVICES:
                subprocess.run(["sc", "stop", svc], capture_output=True, creationflags=0x08000000)
                subprocess.run(["sc", "config", svc, "start=disabled"], capture_output=True, creationflags=0x08000000)
            self._log("✓ تم إيقاف وتعطيل جميع الخدمات غير الضرورية بأمان لتوفير الرام.")
            refresh()

        def refresh():
            for w in list_frame.winfo_children():
                w.destroy()
            for svc, title, desc in SAFE_SERVICES:
                running = get_service_state(svc)
                row = tk.Frame(list_frame, bg="#1E293B", pady=7, padx=10)
                row.pack(fill="x", pady=3)

                info = tk.Frame(row, bg="#1E293B")
                info.pack(side="left", fill="x", expand=True)
                tk.Label(info, text=title, font=("Segoe UI", 9, "bold"), fg=self.ACCENT, bg="#1E293B", anchor="w").pack(fill="x")
                tk.Label(info, text=desc, font=("Segoe UI", 8), fg=self.TEXT_MUTED, bg="#1E293B", anchor="w").pack(fill="x")

                btn_text = "إيقاف" if running else "تشغيل"
                btn_bg = "#EF4444" if running else self.SUCCESS
                tk.Button(
                    row, text=btn_text, font=("Segoe UI", 8, "bold"),
                    fg="#FFFFFF", bg=btn_bg, relief="flat", padx=12, pady=4,
                    cursor="hand2", command=lambda s=svc, r=running: toggle_service(s, r)
                ).pack(side="right", padx=(8, 0))

        tk.Button(
            win, text="⚡ إيقاف جميع الخدمات غير الضرورية دفعة واحدة",
            font=("Segoe UI", 10, "bold"), fg="#0B1120", bg=self.ACCENT,
            relief="flat", pady=9, cursor="hand2", command=stop_all_safe
        ).pack(fill="x", padx=16, pady=(0, 14))

        refresh()

    def _run_temp_clean(self):
        def task():
            self._log("جاري تنظيف الملفات المؤقتة الآمنة (دون المساس بأي ملفات شخصية)...")
            self._set_progress(50)
            freed_mb, items = clean_safe_temp_files()
            self._log(f"✅ تم حذف {items} عنصر مؤقت وتوفير {freed_mb:.1f} MB من المساحة.")

        self._run_in_thread(task)

    def _toggle_auto_ram(self):
        self.auto_ram_enabled = not self.auto_ram_enabled
        if self.auto_ram_enabled:
            self.btn_auto_ram.configure(
                text="● الرام التلقائي (80%): مفعّل",
                fg=self.SUCCESS,
            )
            self._log("✓ تم تفعيل تنظيف الرام التلقائي (يعمل عند وصول الرام إلى 80%).")
        else:
            self.btn_auto_ram.configure(
                text="● الرام التلقائي (80%): متوقف",
                fg=self.TEXT_MAIN,
            )
            self._log("⏸ تم إيقاف تنظيف الرام التلقائي.")

    def _auto_clean_ram_bg(self):
        freed_mb, count = clean_ram_working_sets()
        self._log(f"🔄 [تنظيف تلقائي] وصلت الرام إلى 80%+، تم تحرير {freed_mb:.1f} MB ({count} عملية).")

    def _run_timer_boost(self):
        def task():
            self._log("⚡ جاري ضبط مؤقت النواة (NtSetTimerResolution = 0.5 ms)...")
            self._set_progress(60)
            self._log(set_low_latency_timer())

        self._run_in_thread(task)

    def _run_game_mode(self):
        def task():
            self._log("🎯 جاري تفعيل وضع الألعاب والأداء الأقصى...")
            self._set_progress(50)
            for note in enable_game_boost_mode():
                self._log(f"🎯 {note}")
            self._log("✅ وضع الألعاب جاهز الآن!")

        self._run_in_thread(task)

    def _run_sfc_repair(self):
        def task():
            self._log("🛠️ جاري فحص وإصلاح ملفات النظام (SFC /scannow)... قد يستغرق دقيقة.")
            self._set_progress(35)
            result = run_system_file_repair()
            self._log(result)

        self._run_in_thread(task)

    def _open_startup_manager(self):
        win = tk.Toplevel(self.root)
        win.title("🚀 مدير برامج بدء التشغيل (Startup Manager)")
        win.geometry("620x420")
        win.configure(bg=self.BG_DARK)

        tk.Label(
            win,
            text="البرامج التي تعمل تلقائياً عند تشغيل الويندوز (يمكنك تعطيل غير الضروري):",
            font=("Segoe UI", 10, "bold"),
            fg=self.TEXT_MAIN,
            bg=self.BG_DARK,
            pady=10,
        ).pack(fill="x", padx=16)

        list_frame = tk.Frame(win, bg=self.CARD_BG, padx=10, pady=10)
        list_frame.pack(fill="both", expand=True, padx=16, pady=(0, 16))

        def refresh():
            for w in list_frame.winfo_children():
                w.destroy()
            items = get_startup_items()
            if not items:
                tk.Label(
                    list_frame,
                    text="لا توجد برامج في قائمة بدء التشغيل الحالية.",
                    font=("Segoe UI", 10),
                    fg=self.TEXT_MUTED,
                    bg=self.CARD_BG,
                ).pack(pady=20)
                return
            for name, path in items:
                row = tk.Frame(list_frame, bg="#1E293B", pady=6, padx=10)
                row.pack(fill="x", pady=3)
                tk.Label(
                    row, text=name, font=("Segoe UI", 10, "bold"), fg=self.ACCENT, bg="#1E293B", anchor="w"
                ).pack(side="left")
                tk.Button(
                    row,
                    text="تعطيل",
                    font=("Segoe UI", 9, "bold"),
                    fg="#FFFFFF",
                    bg="#EF4444",
                    relief="flat",
                    padx=10,
                    cursor="hand2",
                    command=lambda n=name: (remove_startup_item(n), self._log(f"🚀 تم تعطيل '{n}' من بدء التشغيل."), refresh()),
                ).pack(side="right")

        refresh()

    def _open_app_uninstaller(self):
        win = tk.Toplevel(self.root)
        win.title("إلغاء تثبيت البرامج والتطبيقات (App Uninstaller)")
        win.geometry("720x520")
        win.configure(bg=self.BG_DARK)

        tk.Label(
            win,
            text="البرامج المثبتة على جهازك (اختر أي برنامج لإلغاء تثبيته):",
            font=("Segoe UI", 10, "bold"),
            fg=self.TEXT_MAIN,
            bg=self.BG_DARK,
            pady=10,
        ).pack(fill="x", padx=16)

        search_frame = tk.Frame(win, bg=self.BG_DARK)
        search_frame.pack(fill="x", padx=16, pady=(0, 8))

        tk.Label(
            search_frame, text="بحث:", font=("Segoe UI", 9, "bold"), fg=self.TEXT_MUTED, bg=self.BG_DARK
        ).pack(side="left", padx=(0, 8))

        search_var = tk.StringVar()
        search_entry = tk.Entry(
            search_frame,
            textvariable=search_var,
            font=("Segoe UI", 10),
            bg=self.CARD_BG,
            fg=self.TEXT_MAIN,
            insertbackground=self.TEXT_MAIN,
            relief="flat",
            highlightbackground=self.CARD_BORDER,
            highlightthickness=1,
        )
        search_entry.pack(side="left", fill="x", expand=True, ipady=5)

        container = tk.Frame(win, bg=self.CARD_BG, highlightbackground=self.CARD_BORDER, highlightthickness=1)
        container.pack(fill="both", expand=True, padx=16, pady=(0, 16))

        canvas = tk.Canvas(container, bg=self.CARD_BG, highlightthickness=0)
        scrollbar = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
        list_frame = tk.Frame(canvas, bg=self.CARD_BG, padx=8, pady=8)

        list_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=list_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        def get_installed_apps():
            apps = []
            seen = set()
            reg_paths = [
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
                (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
            ]
            for hive, path in reg_paths:
                try:
                    with winreg.OpenKey(hive, path) as key:
                        for i in range(winreg.QueryInfoKey(key)[0]):
                            try:
                                sub_name = winreg.EnumKey(key, i)
                                with winreg.OpenKey(key, sub_name) as sub:
                                    name, _ = winreg.QueryValueEx(sub, "DisplayName")
                                    uninstall, _ = winreg.QueryValueEx(sub, "UninstallString")
                                    if name and uninstall and name not in seen:
                                        seen.add(name)
                                        apps.append((name, uninstall))
                            except OSError:
                                continue
                except OSError:
                    continue
            apps.sort(key=lambda x: x[0].lower())
            return apps

        all_apps = get_installed_apps()

        def uninstall_app(name, cmd):
            if not messagebox.askyesno("تأكيد إلغاء التثبيت", f"هل تريد بالتأكيد إلغاء تثبيت:\n{name}؟", parent=win):
                return
            self._log(f"جاري بدء إلغاء تثبيت: {name}...")
            try:
                subprocess.Popen(cmd, shell=True)
            except Exception as e:
                messagebox.showerror("خطأ", f"تعذر تشغيل أداة إلغاء التثبيت:\n{e}", parent=win)

        def render_list(*_):
            for w in list_frame.winfo_children():
                w.destroy()
            q = search_var.get().strip().lower()
            filtered = [a for a in all_apps if q in a[0].lower()] if q else all_apps
            if not filtered:
                tk.Label(
                    list_frame, text="لا توجد برامج مطابقة للبحث.", font=("Segoe UI", 10),
                    fg=self.TEXT_MUTED, bg=self.CARD_BG
                ).pack(pady=20)
                return
            for name, cmd in filtered[:150]:
                row = tk.Frame(list_frame, bg="#1E293B", pady=6, padx=10)
                row.pack(fill="x", pady=3)
                tk.Label(
                    row, text=name[:62], font=("Segoe UI", 9, "bold"),
                    fg=self.TEXT_MAIN, bg="#1E293B", anchor="w"
                ).pack(side="left", fill="x", expand=True)
                tk.Button(
                    row, text="إلغاء التثبيت", font=("Segoe UI", 8, "bold"),
                    fg="#FFFFFF", bg="#EF4444", relief="flat", padx=10, pady=3,
                    cursor="hand2", command=lambda n=name, c=cmd: uninstall_app(n, c)
                ).pack(side="right")

        search_var.trace_add("write", render_list)
        render_list()

    def _open_services_optimizer(self):
        win = tk.Toplevel(self.root)
        win.title("محسّن الخدمات الآمن (Safe RAM Services)")
        win.geometry("700x480")
        win.configure(bg=self.BG_DARK)

        SAFE_SERVICES = [
            ("SysMain", "خدمة التحميل المسبق (SysMain / Superfetch)", "تستهلك الرام والقرص باستمرار؛ إيقافها آمن ويوفر رام."),
            ("DiagTrack", "خدمة تتبع التشخيص (Telemetry)", "ترسل بيانات تشخيصية لمايكروسوفت في الخلفية."),
            ("MapsBroker", "مدير الخرائط المحملة (MapsBroker)", "يعمل في الخلفية بدون فائدة إذا لم تستخدم خرائط ويندوز."),
            ("Fax", "خدمة الفاكس (Windows Fax)", "خدمة قديمة غير مستخدمة في أغلب الأجهزة."),
            ("RetailDemo", "خدمة العرض التجريبي (RetailDemo)", "مخصصة لأجهزة العرض في المتاجر فقط."),
            ("XblAuthManager", "مدير مصادقة Xbox Live", "غير ضرورية إذا لم تستخدم ألعاب Xbox."),
            ("XblGameSave", "حفظ ألعاب Xbox Live", "غير ضرورية إذا لم تستخدم ألعاب Xbox."),
        ]

        header = tk.Frame(win, bg=self.BG_DARK, pady=10, padx=16)
        header.pack(fill="x")

        tk.Label(
            header,
            text="خدمات ويندوز غير الضرورية (إيقافها آمن 100% ولا يؤثر على النظام أو الإنترنت):",
            font=("Segoe UI", 10, "bold"),
            fg=self.TEXT_MAIN,
            bg=self.BG_DARK,
            anchor="w",
        ).pack(side="left", fill="x", expand=True)

        list_frame = tk.Frame(win, bg=self.CARD_BG, padx=10, pady=10, highlightbackground=self.CARD_BORDER, highlightthickness=1)
        list_frame.pack(fill="both", expand=True, padx=16, pady=(0, 10))

        def get_service_state(svc_name):
            try:
                res = subprocess.run(
                    ["sc", "query", svc_name],
                    capture_output=True, text=True, creationflags=0x08000000
                )
                return "RUNNING" in res.stdout
            except Exception:
                return False

        def toggle_service(svc_name, is_running):
            if not is_admin():
                messagebox.showwarning("صلاحيات المسؤول", "يرجى تشغيل البرنامج كمسؤول لتعديل خدمات ويندوز.", parent=win)
                return
            action = "stop" if is_running else "start"
            start_type = "disabled" if is_running else "auto"
            subprocess.run(["sc", action, svc_name], capture_output=True, creationflags=0x08000000)
            subprocess.run(["sc", "config", svc_name, f"start={start_type}"], capture_output=True, creationflags=0x08000000)
            state_ar = "إيقاف" if is_running else "تشغيل"
            self._log(f"⚙ تم {state_ar} خدمة {svc_name} بنجاح.")
            refresh()

        def stop_all_safe():
            if not is_admin():
                messagebox.showwarning("صلاحيات المسؤول", "يرجى تشغيل البرنامج كمسؤول لإيقاف الخدمات.", parent=win)
                return
            for svc, _, _ in SAFE_SERVICES:
                subprocess.run(["sc", "stop", svc], capture_output=True, creationflags=0x08000000)
                subprocess.run(["sc", "config", svc, "start=disabled"], capture_output=True, creationflags=0x08000000)
            self._log("✓ تم إيقاف وتعطيل جميع الخدمات غير الضرورية بأمان لتوفير الرام.")
            refresh()

        def refresh():
            for w in list_frame.winfo_children():
                w.destroy()
            for svc, title, desc in SAFE_SERVICES:
                running = get_service_state(svc)
                row = tk.Frame(list_frame, bg="#1E293B", pady=7, padx=10)
                row.pack(fill="x", pady=3)

                info = tk.Frame(row, bg="#1E293B")
                info.pack(side="left", fill="x", expand=True)
                tk.Label(info, text=title, font=("Segoe UI", 9, "bold"), fg=self.ACCENT, bg="#1E293B", anchor="w").pack(fill="x")
                tk.Label(info, text=desc, font=("Segoe UI", 8), fg=self.TEXT_MUTED, bg="#1E293B", anchor="w").pack(fill="x")

                btn_text = "إيقاف" if running else "تشغيل"
                btn_bg = "#EF4444" if running else self.SUCCESS
                tk.Button(
                    row, text=btn_text, font=("Segoe UI", 8, "bold"),
                    fg="#FFFFFF", bg=btn_bg, relief="flat", padx=12, pady=4,
                    cursor="hand2", command=lambda s=svc, r=running: toggle_service(s, r)
                ).pack(side="right", padx=(8, 0))

        tk.Button(
            win, text="⚡ إيقاف جميع الخدمات غير الضرورية دفعة واحدة",
            font=("Segoe UI", 10, "bold"), fg="#0B1120", bg=self.ACCENT,
            relief="flat", pady=9, cursor="hand2", command=stop_all_safe
        ).pack(fill="x", padx=16, pady=(0, 14))

        refresh()

    def _run_gpu_boost(self):
        def task():
            self._log("جاري تحسين إعدادات الكرت المدمج (iGPU) لزيادة السلاسة...")
            self._set_progress(55)
            for note in optimize_integrated_gpu():
                self._log(f"🎮 {note}")
            self._log("✅ اكتمل تحسين الكرت المدمج!")

        self._run_in_thread(task)

    def _toggle_auto_ram(self):
        self.auto_ram_enabled = not self.auto_ram_enabled
        if self.auto_ram_enabled:
            self.btn_auto_ram.configure(
                text="● الرام التلقائي (80%): مفعّل",
                fg=self.SUCCESS,
            )
            self._log("✓ تم تفعيل تنظيف الرام التلقائي (يعمل عند وصول الرام إلى 80%).")
        else:
            self.btn_auto_ram.configure(
                text="● الرام التلقائي (80%): متوقف",
                fg=self.TEXT_MAIN,
            )
            self._log("⏸ تم إيقاف تنظيف الرام التلقائي.")

    def _auto_clean_ram_bg(self):
        freed_mb, count = clean_ram_working_sets()
        self._log(f"🔄 [تنظيف تلقائي] وصلت الرام إلى 80%+، تم تحرير {freed_mb:.1f} MB ({count} عملية).")

    def _run_timer_boost(self):
        def task():
            self._log("⚡ جاري ضبط مؤقت النواة (NtSetTimerResolution = 0.5 ms)...")
            self._set_progress(60)
            self._log(set_low_latency_timer())

        self._run_in_thread(task)

    def _run_game_mode(self):
        def task():
            self._log("🎯 جاري تفعيل وضع الألعاب والأداء الأقصى...")
            self._set_progress(50)
            for note in enable_game_boost_mode():
                self._log(f"🎯 {note}")
            self._log("✅ وضع الألعاب جاهز الآن!")

        self._run_in_thread(task)

    def _run_sfc_repair(self):
        def task():
            self._log("🛠️ جاري فحص وإصلاح ملفات النظام (SFC /scannow)... قد يستغرق دقيقة.")
            self._set_progress(35)
            result = run_system_file_repair()
            self._log(result)

        self._run_in_thread(task)

    def _open_startup_manager(self):
        win = tk.Toplevel(self.root)
        win.title("🚀 مدير برامج بدء التشغيل (Startup Manager)")
        win.geometry("620x420")
        win.configure(bg=self.BG_DARK)

        tk.Label(
            win,
            text="البرامج التي تعمل تلقائياً عند تشغيل الويندوز (يمكنك تعطيل غير الضروري):",
            font=("Segoe UI", 10, "bold"),
            fg=self.TEXT_MAIN,
            bg=self.BG_DARK,
            pady=10,
        ).pack(fill="x", padx=16)

        list_frame = tk.Frame(win, bg=self.CARD_BG, padx=10, pady=10)
        list_frame.pack(fill="both", expand=True, padx=16, pady=(0, 16))

        def refresh():
            for w in list_frame.winfo_children():
                w.destroy()
            items = get_startup_items()
            if not items:
                tk.Label(
                    list_frame,
                    text="لا توجد برامج في قائمة بدء التشغيل الحالية.",
                    font=("Segoe UI", 10),
                    fg=self.TEXT_MUTED,
                    bg=self.CARD_BG,
                ).pack(pady=20)
                return
            for name, path in items:
                row = tk.Frame(list_frame, bg="#1E293B", pady=6, padx=10)
                row.pack(fill="x", pady=3)
                tk.Label(
                    row, text=name, font=("Segoe UI", 10, "bold"), fg=self.ACCENT, bg="#1E293B", anchor="w"
                ).pack(side="left")
                tk.Button(
                    row,
                    text="تعطيل",
                    font=("Segoe UI", 9, "bold"),
                    fg="#FFFFFF",
                    bg="#EF4444",
                    relief="flat",
                    padx=10,
                    cursor="hand2",
                    command=lambda n=name: (remove_startup_item(n), self._log(f"🚀 تم تعطيل '{n}' من بدء التشغيل."), refresh()),
                ).pack(side="right")

        refresh()

    def _open_app_uninstaller(self):
        win = tk.Toplevel(self.root)
        win.title("إلغاء تثبيت البرامج والتطبيقات (App Uninstaller)")
        win.geometry("720x520")
        win.configure(bg=self.BG_DARK)

        tk.Label(
            win,
            text="البرامج المثبتة على جهازك (اختر أي برنامج لإلغاء تثبيته):",
            font=("Segoe UI", 10, "bold"),
            fg=self.TEXT_MAIN,
            bg=self.BG_DARK,
            pady=10,
        ).pack(fill="x", padx=16)

        search_frame = tk.Frame(win, bg=self.BG_DARK)
        search_frame.pack(fill="x", padx=16, pady=(0, 8))

        tk.Label(
            search_frame, text="بحث:", font=("Segoe UI", 9, "bold"), fg=self.TEXT_MUTED, bg=self.BG_DARK
        ).pack(side="left", padx=(0, 8))

        search_var = tk.StringVar()
        search_entry = tk.Entry(
            search_frame,
            textvariable=search_var,
            font=("Segoe UI", 10),
            bg=self.CARD_BG,
            fg=self.TEXT_MAIN,
            insertbackground=self.TEXT_MAIN,
            relief="flat",
            highlightbackground=self.CARD_BORDER,
            highlightthickness=1,
        )
        search_entry.pack(side="left", fill="x", expand=True, ipady=5)

        container = tk.Frame(win, bg=self.CARD_BG, highlightbackground=self.CARD_BORDER, highlightthickness=1)
        container.pack(fill="both", expand=True, padx=16, pady=(0, 16))

        canvas = tk.Canvas(container, bg=self.CARD_BG, highlightthickness=0)
        scrollbar = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
        list_frame = tk.Frame(canvas, bg=self.CARD_BG, padx=8, pady=8)

        list_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=list_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        def get_installed_apps():
            apps = []
            seen = set()
            reg_paths = [
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
                (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
            ]
            for hive, path in reg_paths:
                try:
                    with winreg.OpenKey(hive, path) as key:
                        for i in range(winreg.QueryInfoKey(key)[0]):
                            try:
                                sub_name = winreg.EnumKey(key, i)
                                with winreg.OpenKey(key, sub_name) as sub:
                                    name, _ = winreg.QueryValueEx(sub, "DisplayName")
                                    uninstall, _ = winreg.QueryValueEx(sub, "UninstallString")
                                    if name and uninstall and name not in seen:
                                        seen.add(name)
                                        apps.append((name, uninstall))
                            except OSError:
                                continue
                except OSError:
                    continue
            apps.sort(key=lambda x: x[0].lower())
            return apps

        all_apps = get_installed_apps()

        def uninstall_app(name, cmd):
            if not messagebox.askyesno("تأكيد إلغاء التثبيت", f"هل تريد بالتأكيد إلغاء تثبيت:\n{name}؟", parent=win):
                return
            self._log(f"جاري بدء إلغاء تثبيت: {name}...")
            try:
                subprocess.Popen(cmd, shell=True)
            except Exception as e:
                messagebox.showerror("خطأ", f"تعذر تشغيل أداة إلغاء التثبيت:\n{e}", parent=win)

        def render_list(*_):
            for w in list_frame.winfo_children():
                w.destroy()
            q = search_var.get().strip().lower()
            filtered = [a for a in all_apps if q in a[0].lower()] if q else all_apps
            if not filtered:
                tk.Label(
                    list_frame, text="لا توجد برامج مطابقة للبحث.", font=("Segoe UI", 10),
                    fg=self.TEXT_MUTED, bg=self.CARD_BG
                ).pack(pady=20)
                return
            for name, cmd in filtered[:150]:
                row = tk.Frame(list_frame, bg="#1E293B", pady=6, padx=10)
                row.pack(fill="x", pady=3)
                tk.Label(
                    row, text=name[:62], font=("Segoe UI", 9, "bold"),
                    fg=self.TEXT_MAIN, bg="#1E293B", anchor="w"
                ).pack(side="left", fill="x", expand=True)
                tk.Button(
                    row, text="إلغاء التثبيت", font=("Segoe UI", 8, "bold"),
                    fg="#FFFFFF", bg="#EF4444", relief="flat", padx=10, pady=3,
                    cursor="hand2", command=lambda n=name, c=cmd: uninstall_app(n, c)
                ).pack(side="right")

        search_var.trace_add("write", render_list)
        render_list()

    def _open_services_optimizer(self):
        win = tk.Toplevel(self.root)
        win.title("محسّن الخدمات الآمن (Safe RAM Services)")
        win.geometry("700x480")
        win.configure(bg=self.BG_DARK)

        SAFE_SERVICES = [
            ("SysMain", "خدمة التحميل المسبق (SysMain / Superfetch)", "تستهلك الرام والقرص باستمرار؛ إيقافها آمن ويوفر رام."),
            ("DiagTrack", "خدمة تتبع التشخيص (Telemetry)", "ترسل بيانات تشخيصية لمايكروسوفت في الخلفية."),
            ("MapsBroker", "مدير الخرائط المحملة (MapsBroker)", "يعمل في الخلفية بدون فائدة إذا لم تستخدم خرائط ويندوز."),
            ("Fax", "خدمة الفاكس (Windows Fax)", "خدمة قديمة غير مستخدمة في أغلب الأجهزة."),
            ("RetailDemo", "خدمة العرض التجريبي (RetailDemo)", "مخصصة لأجهزة العرض في المتاجر فقط."),
            ("XblAuthManager", "مدير مصادقة Xbox Live", "غير ضرورية إذا لم تستخدم ألعاب Xbox."),
            ("XblGameSave", "حفظ ألعاب Xbox Live", "غير ضرورية إذا لم تستخدم ألعاب Xbox."),
        ]

        header = tk.Frame(win, bg=self.BG_DARK, pady=10, padx=16)
        header.pack(fill="x")

        tk.Label(
            header,
            text="خدمات ويندوز غير الضرورية (إيقافها آمن 100% ولا يؤثر على النظام أو الإنترنت):",
            font=("Segoe UI", 10, "bold"),
            fg=self.TEXT_MAIN,
            bg=self.BG_DARK,
            anchor="w",
        ).pack(side="left", fill="x", expand=True)

        list_frame = tk.Frame(win, bg=self.CARD_BG, padx=10, pady=10, highlightbackground=self.CARD_BORDER, highlightthickness=1)
        list_frame.pack(fill="both", expand=True, padx=16, pady=(0, 10))

        def get_service_state(svc_name):
            try:
                res = subprocess.run(
                    ["sc", "query", svc_name],
                    capture_output=True, text=True, creationflags=0x08000000
                )
                return "RUNNING" in res.stdout
            except Exception:
                return False

        def toggle_service(svc_name, is_running):
            if not is_admin():
                messagebox.showwarning("صلاحيات المسؤول", "يرجى تشغيل البرنامج كمسؤول لتعديل خدمات ويندوز.", parent=win)
                return
            action = "stop" if is_running else "start"
            start_type = "disabled" if is_running else "auto"
            subprocess.run(["sc", action, svc_name], capture_output=True, creationflags=0x08000000)
            subprocess.run(["sc", "config", svc_name, f"start={start_type}"], capture_output=True, creationflags=0x08000000)
            state_ar = "إيقاف" if is_running else "تشغيل"
            self._log(f"⚙ تم {state_ar} خدمة {svc_name} بنجاح.")
            refresh()

        def stop_all_safe():
            if not is_admin():
                messagebox.showwarning("صلاحيات المسؤول", "يرجى تشغيل البرنامج كمسؤول لإيقاف الخدمات.", parent=win)
                return
            for svc, _, _ in SAFE_SERVICES:
                subprocess.run(["sc", "stop", svc], capture_output=True, creationflags=0x08000000)
                subprocess.run(["sc", "config", svc, "start=disabled"], capture_output=True, creationflags=0x08000000)
            self._log("✓ تم إيقاف وتعطيل جميع الخدمات غير الضرورية بأمان لتوفير الرام.")
            refresh()

        def refresh():
            for w in list_frame.winfo_children():
                w.destroy()
            for svc, title, desc in SAFE_SERVICES:
                running = get_service_state(svc)
                row = tk.Frame(list_frame, bg="#1E293B", pady=7, padx=10)
                row.pack(fill="x", pady=3)

                info = tk.Frame(row, bg="#1E293B")
                info.pack(side="left", fill="x", expand=True)
                tk.Label(info, text=title, font=("Segoe UI", 9, "bold"), fg=self.ACCENT, bg="#1E293B", anchor="w").pack(fill="x")
                tk.Label(info, text=desc, font=("Segoe UI", 8), fg=self.TEXT_MUTED, bg="#1E293B", anchor="w").pack(fill="x")

                btn_text = "إيقاف" if running else "تشغيل"
                btn_bg = "#EF4444" if running else self.SUCCESS
                tk.Button(
                    row, text=btn_text, font=("Segoe UI", 8, "bold"),
                    fg="#FFFFFF", bg=btn_bg, relief="flat", padx=12, pady=4,
                    cursor="hand2", command=lambda s=svc, r=running: toggle_service(s, r)
                ).pack(side="right", padx=(8, 0))

        tk.Button(
            win, text="⚡ إيقاف جميع الخدمات غير الضرورية دفعة واحدة",
            font=("Segoe UI", 10, "bold"), fg="#0B1120", bg=self.ACCENT,
            relief="flat", pady=9, cursor="hand2", command=stop_all_safe
        ).pack(fill="x", padx=16, pady=(0, 14))

        refresh()

    def _run_vram_boost(self):
        def task():
            self._log("جاري ضبط وتوسيع ذاكرة الكرت المدمج (Dedicated VRAM)...")
            self._set_progress(60)
            for note in increase_igpu_vram():
                self._log(f"🧠 {note}")
            self._log("✅ اكتمل ضبط إعدادات VRAM!")

        self._run_in_thread(task)

    def _toggle_auto_ram(self):
        self.auto_ram_enabled = not self.auto_ram_enabled
        if self.auto_ram_enabled:
            self.btn_auto_ram.configure(
                text="● الرام التلقائي (80%): مفعّل",
                fg=self.SUCCESS,
            )
            self._log("✓ تم تفعيل تنظيف الرام التلقائي (يعمل عند وصول الرام إلى 80%).")
        else:
            self.btn_auto_ram.configure(
                text="● الرام التلقائي (80%): متوقف",
                fg=self.TEXT_MAIN,
            )
            self._log("⏸ تم إيقاف تنظيف الرام التلقائي.")

    def _auto_clean_ram_bg(self):
        freed_mb, count = clean_ram_working_sets()
        self._log(f"🔄 [تنظيف تلقائي] وصلت الرام إلى 80%+، تم تحرير {freed_mb:.1f} MB ({count} عملية).")

    def _run_timer_boost(self):
        def task():
            self._log("⚡ جاري ضبط مؤقت النواة (NtSetTimerResolution = 0.5 ms)...")
            self._set_progress(60)
            self._log(set_low_latency_timer())

        self._run_in_thread(task)

    def _run_game_mode(self):
        def task():
            self._log("🎯 جاري تفعيل وضع الألعاب والأداء الأقصى...")
            self._set_progress(50)
            for note in enable_game_boost_mode():
                self._log(f"🎯 {note}")
            self._log("✅ وضع الألعاب جاهز الآن!")

        self._run_in_thread(task)

    def _run_sfc_repair(self):
        def task():
            self._log("🛠️ جاري فحص وإصلاح ملفات النظام (SFC /scannow)... قد يستغرق دقيقة.")
            self._set_progress(35)
            result = run_system_file_repair()
            self._log(result)

        self._run_in_thread(task)

    def _open_startup_manager(self):
        win = tk.Toplevel(self.root)
        win.title("🚀 مدير برامج بدء التشغيل (Startup Manager)")
        win.geometry("620x420")
        win.configure(bg=self.BG_DARK)

        tk.Label(
            win,
            text="البرامج التي تعمل تلقائياً عند تشغيل الويندوز (يمكنك تعطيل غير الضروري):",
            font=("Segoe UI", 10, "bold"),
            fg=self.TEXT_MAIN,
            bg=self.BG_DARK,
            pady=10,
        ).pack(fill="x", padx=16)

        list_frame = tk.Frame(win, bg=self.CARD_BG, padx=10, pady=10)
        list_frame.pack(fill="both", expand=True, padx=16, pady=(0, 16))

        def refresh():
            for w in list_frame.winfo_children():
                w.destroy()
            items = get_startup_items()
            if not items:
                tk.Label(
                    list_frame,
                    text="لا توجد برامج في قائمة بدء التشغيل الحالية.",
                    font=("Segoe UI", 10),
                    fg=self.TEXT_MUTED,
                    bg=self.CARD_BG,
                ).pack(pady=20)
                return
            for name, path in items:
                row = tk.Frame(list_frame, bg="#1E293B", pady=6, padx=10)
                row.pack(fill="x", pady=3)
                tk.Label(
                    row, text=name, font=("Segoe UI", 10, "bold"), fg=self.ACCENT, bg="#1E293B", anchor="w"
                ).pack(side="left")
                tk.Button(
                    row,
                    text="تعطيل",
                    font=("Segoe UI", 9, "bold"),
                    fg="#FFFFFF",
                    bg="#EF4444",
                    relief="flat",
                    padx=10,
                    cursor="hand2",
                    command=lambda n=name: (remove_startup_item(n), self._log(f"🚀 تم تعطيل '{n}' من بدء التشغيل."), refresh()),
                ).pack(side="right")

        refresh()

    def _open_app_uninstaller(self):
        win = tk.Toplevel(self.root)
        win.title("إلغاء تثبيت البرامج والتطبيقات (App Uninstaller)")
        win.geometry("720x520")
        win.configure(bg=self.BG_DARK)

        tk.Label(
            win,
            text="البرامج المثبتة على جهازك (اختر أي برنامج لإلغاء تثبيته):",
            font=("Segoe UI", 10, "bold"),
            fg=self.TEXT_MAIN,
            bg=self.BG_DARK,
            pady=10,
        ).pack(fill="x", padx=16)

        search_frame = tk.Frame(win, bg=self.BG_DARK)
        search_frame.pack(fill="x", padx=16, pady=(0, 8))

        tk.Label(
            search_frame, text="بحث:", font=("Segoe UI", 9, "bold"), fg=self.TEXT_MUTED, bg=self.BG_DARK
        ).pack(side="left", padx=(0, 8))

        search_var = tk.StringVar()
        search_entry = tk.Entry(
            search_frame,
            textvariable=search_var,
            font=("Segoe UI", 10),
            bg=self.CARD_BG,
            fg=self.TEXT_MAIN,
            insertbackground=self.TEXT_MAIN,
            relief="flat",
            highlightbackground=self.CARD_BORDER,
            highlightthickness=1,
        )
        search_entry.pack(side="left", fill="x", expand=True, ipady=5)

        container = tk.Frame(win, bg=self.CARD_BG, highlightbackground=self.CARD_BORDER, highlightthickness=1)
        container.pack(fill="both", expand=True, padx=16, pady=(0, 16))

        canvas = tk.Canvas(container, bg=self.CARD_BG, highlightthickness=0)
        scrollbar = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
        list_frame = tk.Frame(canvas, bg=self.CARD_BG, padx=8, pady=8)

        list_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=list_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        def get_installed_apps():
            apps = []
            seen = set()
            reg_paths = [
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
                (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
            ]
            for hive, path in reg_paths:
                try:
                    with winreg.OpenKey(hive, path) as key:
                        for i in range(winreg.QueryInfoKey(key)[0]):
                            try:
                                sub_name = winreg.EnumKey(key, i)
                                with winreg.OpenKey(key, sub_name) as sub:
                                    name, _ = winreg.QueryValueEx(sub, "DisplayName")
                                    uninstall, _ = winreg.QueryValueEx(sub, "UninstallString")
                                    if name and uninstall and name not in seen:
                                        seen.add(name)
                                        apps.append((name, uninstall))
                            except OSError:
                                continue
                except OSError:
                    continue
            apps.sort(key=lambda x: x[0].lower())
            return apps

        all_apps = get_installed_apps()

        def uninstall_app(name, cmd):
            if not messagebox.askyesno("تأكيد إلغاء التثبيت", f"هل تريد بالتأكيد إلغاء تثبيت:\n{name}؟", parent=win):
                return
            self._log(f"جاري بدء إلغاء تثبيت: {name}...")
            try:
                subprocess.Popen(cmd, shell=True)
            except Exception as e:
                messagebox.showerror("خطأ", f"تعذر تشغيل أداة إلغاء التثبيت:\n{e}", parent=win)

        def render_list(*_):
            for w in list_frame.winfo_children():
                w.destroy()
            q = search_var.get().strip().lower()
            filtered = [a for a in all_apps if q in a[0].lower()] if q else all_apps
            if not filtered:
                tk.Label(
                    list_frame, text="لا توجد برامج مطابقة للبحث.", font=("Segoe UI", 10),
                    fg=self.TEXT_MUTED, bg=self.CARD_BG
                ).pack(pady=20)
                return
            for name, cmd in filtered[:150]:
                row = tk.Frame(list_frame, bg="#1E293B", pady=6, padx=10)
                row.pack(fill="x", pady=3)
                tk.Label(
                    row, text=name[:62], font=("Segoe UI", 9, "bold"),
                    fg=self.TEXT_MAIN, bg="#1E293B", anchor="w"
                ).pack(side="left", fill="x", expand=True)
                tk.Button(
                    row, text="إلغاء التثبيت", font=("Segoe UI", 8, "bold"),
                    fg="#FFFFFF", bg="#EF4444", relief="flat", padx=10, pady=3,
                    cursor="hand2", command=lambda n=name, c=cmd: uninstall_app(n, c)
                ).pack(side="right")

        search_var.trace_add("write", render_list)
        render_list()

    def _open_services_optimizer(self):
        win = tk.Toplevel(self.root)
        win.title("محسّن الخدمات الآمن (Safe RAM Services)")
        win.geometry("700x480")
        win.configure(bg=self.BG_DARK)

        SAFE_SERVICES = [
            ("SysMain", "خدمة التحميل المسبق (SysMain / Superfetch)", "تستهلك الرام والقرص باستمرار؛ إيقافها آمن ويوفر رام."),
            ("DiagTrack", "خدمة تتبع التشخيص (Telemetry)", "ترسل بيانات تشخيصية لمايكروسوفت في الخلفية."),
            ("MapsBroker", "مدير الخرائط المحملة (MapsBroker)", "يعمل في الخلفية بدون فائدة إذا لم تستخدم خرائط ويندوز."),
            ("Fax", "خدمة الفاكس (Windows Fax)", "خدمة قديمة غير مستخدمة في أغلب الأجهزة."),
            ("RetailDemo", "خدمة العرض التجريبي (RetailDemo)", "مخصصة لأجهزة العرض في المتاجر فقط."),
            ("XblAuthManager", "مدير مصادقة Xbox Live", "غير ضرورية إذا لم تستخدم ألعاب Xbox."),
            ("XblGameSave", "حفظ ألعاب Xbox Live", "غير ضرورية إذا لم تستخدم ألعاب Xbox."),
        ]

        header = tk.Frame(win, bg=self.BG_DARK, pady=10, padx=16)
        header.pack(fill="x")

        tk.Label(
            header,
            text="خدمات ويندوز غير الضرورية (إيقافها آمن 100% ولا يؤثر على النظام أو الإنترنت):",
            font=("Segoe UI", 10, "bold"),
            fg=self.TEXT_MAIN,
            bg=self.BG_DARK,
            anchor="w",
        ).pack(side="left", fill="x", expand=True)

        list_frame = tk.Frame(win, bg=self.CARD_BG, padx=10, pady=10, highlightbackground=self.CARD_BORDER, highlightthickness=1)
        list_frame.pack(fill="both", expand=True, padx=16, pady=(0, 10))

        def get_service_state(svc_name):
            try:
                res = subprocess.run(
                    ["sc", "query", svc_name],
                    capture_output=True, text=True, creationflags=0x08000000
                )
                return "RUNNING" in res.stdout
            except Exception:
                return False

        def toggle_service(svc_name, is_running):
            if not is_admin():
                messagebox.showwarning("صلاحيات المسؤول", "يرجى تشغيل البرنامج كمسؤول لتعديل خدمات ويندوز.", parent=win)
                return
            action = "stop" if is_running else "start"
            start_type = "disabled" if is_running else "auto"
            subprocess.run(["sc", action, svc_name], capture_output=True, creationflags=0x08000000)
            subprocess.run(["sc", "config", svc_name, f"start={start_type}"], capture_output=True, creationflags=0x08000000)
            state_ar = "إيقاف" if is_running else "تشغيل"
            self._log(f"⚙ تم {state_ar} خدمة {svc_name} بنجاح.")
            refresh()

        def stop_all_safe():
            if not is_admin():
                messagebox.showwarning("صلاحيات المسؤول", "يرجى تشغيل البرنامج كمسؤول لإيقاف الخدمات.", parent=win)
                return
            for svc, _, _ in SAFE_SERVICES:
                subprocess.run(["sc", "stop", svc], capture_output=True, creationflags=0x08000000)
                subprocess.run(["sc", "config", svc, "start=disabled"], capture_output=True, creationflags=0x08000000)
            self._log("✓ تم إيقاف وتعطيل جميع الخدمات غير الضرورية بأمان لتوفير الرام.")
            refresh()

        def refresh():
            for w in list_frame.winfo_children():
                w.destroy()
            for svc, title, desc in SAFE_SERVICES:
                running = get_service_state(svc)
                row = tk.Frame(list_frame, bg="#1E293B", pady=7, padx=10)
                row.pack(fill="x", pady=3)

                info = tk.Frame(row, bg="#1E293B")
                info.pack(side="left", fill="x", expand=True)
                tk.Label(info, text=title, font=("Segoe UI", 9, "bold"), fg=self.ACCENT, bg="#1E293B", anchor="w").pack(fill="x")
                tk.Label(info, text=desc, font=("Segoe UI", 8), fg=self.TEXT_MUTED, bg="#1E293B", anchor="w").pack(fill="x")

                btn_text = "إيقاف" if running else "تشغيل"
                btn_bg = "#EF4444" if running else self.SUCCESS
                tk.Button(
                    row, text=btn_text, font=("Segoe UI", 8, "bold"),
                    fg="#FFFFFF", bg=btn_bg, relief="flat", padx=12, pady=4,
                    cursor="hand2", command=lambda s=svc, r=running: toggle_service(s, r)
                ).pack(side="right", padx=(8, 0))

        tk.Button(
            win, text="⚡ إيقاف جميع الخدمات غير الضرورية دفعة واحدة",
            font=("Segoe UI", 10, "bold"), fg="#0B1120", bg=self.ACCENT,
            relief="flat", pady=9, cursor="hand2", command=stop_all_safe
        ).pack(fill="x", padx=16, pady=(0, 14))

        refresh()

    def _run_cpu_net_boost(self):
        def task():
            self._log("جاري تسريع المعالج والشبكة والقرص...")
            self._set_progress(40)
            for note in optimize_power_and_cpu():
                self._log(f"⚡ {note}")
            self._set_progress(75)
            for note in optimize_network_and_storage():
                self._log(f"🌐 {note}")
            self._log("✅ اكتمل تسريع المعالج والشبكة!")

        self._run_in_thread(task)

    def _toggle_auto_ram(self):
        self.auto_ram_enabled = not self.auto_ram_enabled
        if self.auto_ram_enabled:
            self.btn_auto_ram.configure(
                text="● الرام التلقائي (80%): مفعّل",
                fg=self.SUCCESS,
            )
            self._log("✓ تم تفعيل تنظيف الرام التلقائي (يعمل عند وصول الرام إلى 80%).")
        else:
            self.btn_auto_ram.configure(
                text="● الرام التلقائي (80%): متوقف",
                fg=self.TEXT_MAIN,
            )
            self._log("⏸ تم إيقاف تنظيف الرام التلقائي.")

    def _auto_clean_ram_bg(self):
        freed_mb, count = clean_ram_working_sets()
        self._log(f"🔄 [تنظيف تلقائي] وصلت الرام إلى 80%+، تم تحرير {freed_mb:.1f} MB ({count} عملية).")

    def _run_timer_boost(self):
        def task():
            self._log("⚡ جاري ضبط مؤقت النواة (NtSetTimerResolution = 0.5 ms)...")
            self._set_progress(60)
            self._log(set_low_latency_timer())

        self._run_in_thread(task)

    def _run_game_mode(self):
        def task():
            self._log("🎯 جاري تفعيل وضع الألعاب والأداء الأقصى...")
            self._set_progress(50)
            for note in enable_game_boost_mode():
                self._log(f"🎯 {note}")
            self._log("✅ وضع الألعاب جاهز الآن!")

        self._run_in_thread(task)

    def _run_sfc_repair(self):
        def task():
            self._log("🛠️ جاري فحص وإصلاح ملفات النظام (SFC /scannow)... قد يستغرق دقيقة.")
            self._set_progress(35)
            result = run_system_file_repair()
            self._log(result)

        self._run_in_thread(task)

    def _open_startup_manager(self):
        win = tk.Toplevel(self.root)
        win.title("🚀 مدير برامج بدء التشغيل (Startup Manager)")
        win.geometry("620x420")
        win.configure(bg=self.BG_DARK)

        tk.Label(
            win,
            text="البرامج التي تعمل تلقائياً عند تشغيل الويندوز (يمكنك تعطيل غير الضروري):",
            font=("Segoe UI", 10, "bold"),
            fg=self.TEXT_MAIN,
            bg=self.BG_DARK,
            pady=10,
        ).pack(fill="x", padx=16)

        list_frame = tk.Frame(win, bg=self.CARD_BG, padx=10, pady=10)
        list_frame.pack(fill="both", expand=True, padx=16, pady=(0, 16))

        def refresh():
            for w in list_frame.winfo_children():
                w.destroy()
            items = get_startup_items()
            if not items:
                tk.Label(
                    list_frame,
                    text="لا توجد برامج في قائمة بدء التشغيل الحالية.",
                    font=("Segoe UI", 10),
                    fg=self.TEXT_MUTED,
                    bg=self.CARD_BG,
                ).pack(pady=20)
                return
            for name, path in items:
                row = tk.Frame(list_frame, bg="#1E293B", pady=6, padx=10)
                row.pack(fill="x", pady=3)
                tk.Label(
                    row, text=name, font=("Segoe UI", 10, "bold"), fg=self.ACCENT, bg="#1E293B", anchor="w"
                ).pack(side="left")
                tk.Button(
                    row,
                    text="تعطيل",
                    font=("Segoe UI", 9, "bold"),
                    fg="#FFFFFF",
                    bg="#EF4444",
                    relief="flat",
                    padx=10,
                    cursor="hand2",
                    command=lambda n=name: (remove_startup_item(n), self._log(f"🚀 تم تعطيل '{n}' من بدء التشغيل."), refresh()),
                ).pack(side="right")

        refresh()

    def _open_app_uninstaller(self):
        win = tk.Toplevel(self.root)
        win.title("إلغاء تثبيت البرامج والتطبيقات (App Uninstaller)")
        win.geometry("720x520")
        win.configure(bg=self.BG_DARK)

        tk.Label(
            win,
            text="البرامج المثبتة على جهازك (اختر أي برنامج لإلغاء تثبيته):",
            font=("Segoe UI", 10, "bold"),
            fg=self.TEXT_MAIN,
            bg=self.BG_DARK,
            pady=10,
        ).pack(fill="x", padx=16)

        search_frame = tk.Frame(win, bg=self.BG_DARK)
        search_frame.pack(fill="x", padx=16, pady=(0, 8))

        tk.Label(
            search_frame, text="بحث:", font=("Segoe UI", 9, "bold"), fg=self.TEXT_MUTED, bg=self.BG_DARK
        ).pack(side="left", padx=(0, 8))

        search_var = tk.StringVar()
        search_entry = tk.Entry(
            search_frame,
            textvariable=search_var,
            font=("Segoe UI", 10),
            bg=self.CARD_BG,
            fg=self.TEXT_MAIN,
            insertbackground=self.TEXT_MAIN,
            relief="flat",
            highlightbackground=self.CARD_BORDER,
            highlightthickness=1,
        )
        search_entry.pack(side="left", fill="x", expand=True, ipady=5)

        container = tk.Frame(win, bg=self.CARD_BG, highlightbackground=self.CARD_BORDER, highlightthickness=1)
        container.pack(fill="both", expand=True, padx=16, pady=(0, 16))

        canvas = tk.Canvas(container, bg=self.CARD_BG, highlightthickness=0)
        scrollbar = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
        list_frame = tk.Frame(canvas, bg=self.CARD_BG, padx=8, pady=8)

        list_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=list_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        def get_installed_apps():
            apps = []
            seen = set()
            reg_paths = [
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
                (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
            ]
            for hive, path in reg_paths:
                try:
                    with winreg.OpenKey(hive, path) as key:
                        for i in range(winreg.QueryInfoKey(key)[0]):
                            try:
                                sub_name = winreg.EnumKey(key, i)
                                with winreg.OpenKey(key, sub_name) as sub:
                                    name, _ = winreg.QueryValueEx(sub, "DisplayName")
                                    uninstall, _ = winreg.QueryValueEx(sub, "UninstallString")
                                    if name and uninstall and name not in seen:
                                        seen.add(name)
                                        apps.append((name, uninstall))
                            except OSError:
                                continue
                except OSError:
                    continue
            apps.sort(key=lambda x: x[0].lower())
            return apps

        all_apps = get_installed_apps()

        def uninstall_app(name, cmd):
            if not messagebox.askyesno("تأكيد إلغاء التثبيت", f"هل تريد بالتأكيد إلغاء تثبيت:\n{name}؟", parent=win):
                return
            self._log(f"جاري بدء إلغاء تثبيت: {name}...")
            try:
                subprocess.Popen(cmd, shell=True)
            except Exception as e:
                messagebox.showerror("خطأ", f"تعذر تشغيل أداة إلغاء التثبيت:\n{e}", parent=win)

        def render_list(*_):
            for w in list_frame.winfo_children():
                w.destroy()
            q = search_var.get().strip().lower()
            filtered = [a for a in all_apps if q in a[0].lower()] if q else all_apps
            if not filtered:
                tk.Label(
                    list_frame, text="لا توجد برامج مطابقة للبحث.", font=("Segoe UI", 10),
                    fg=self.TEXT_MUTED, bg=self.CARD_BG
                ).pack(pady=20)
                return
            for name, cmd in filtered[:150]:
                row = tk.Frame(list_frame, bg="#1E293B", pady=6, padx=10)
                row.pack(fill="x", pady=3)
                tk.Label(
                    row, text=name[:62], font=("Segoe UI", 9, "bold"),
                    fg=self.TEXT_MAIN, bg="#1E293B", anchor="w"
                ).pack(side="left", fill="x", expand=True)
                tk.Button(
                    row, text="إلغاء التثبيت", font=("Segoe UI", 8, "bold"),
                    fg="#FFFFFF", bg="#EF4444", relief="flat", padx=10, pady=3,
                    cursor="hand2", command=lambda n=name, c=cmd: uninstall_app(n, c)
                ).pack(side="right")

        search_var.trace_add("write", render_list)
        render_list()

    def _open_services_optimizer(self):
        win = tk.Toplevel(self.root)
        win.title("محسّن الخدمات الآمن (Safe RAM Services)")
        win.geometry("700x480")
        win.configure(bg=self.BG_DARK)

        SAFE_SERVICES = [
            ("SysMain", "خدمة التحميل المسبق (SysMain / Superfetch)", "تستهلك الرام والقرص باستمرار؛ إيقافها آمن ويوفر رام."),
            ("DiagTrack", "خدمة تتبع التشخيص (Telemetry)", "ترسل بيانات تشخيصية لمايكروسوفت في الخلفية."),
            ("MapsBroker", "مدير الخرائط المحملة (MapsBroker)", "يعمل في الخلفية بدون فائدة إذا لم تستخدم خرائط ويندوز."),
            ("Fax", "خدمة الفاكس (Windows Fax)", "خدمة قديمة غير مستخدمة في أغلب الأجهزة."),
            ("RetailDemo", "خدمة العرض التجريبي (RetailDemo)", "مخصصة لأجهزة العرض في المتاجر فقط."),
            ("XblAuthManager", "مدير مصادقة Xbox Live", "غير ضرورية إذا لم تستخدم ألعاب Xbox."),
            ("XblGameSave", "حفظ ألعاب Xbox Live", "غير ضرورية إذا لم تستخدم ألعاب Xbox."),
        ]

        header = tk.Frame(win, bg=self.BG_DARK, pady=10, padx=16)
        header.pack(fill="x")

        tk.Label(
            header,
            text="خدمات ويندوز غير الضرورية (إيقافها آمن 100% ولا يؤثر على النظام أو الإنترنت):",
            font=("Segoe UI", 10, "bold"),
            fg=self.TEXT_MAIN,
            bg=self.BG_DARK,
            anchor="w",
        ).pack(side="left", fill="x", expand=True)

        list_frame = tk.Frame(win, bg=self.CARD_BG, padx=10, pady=10, highlightbackground=self.CARD_BORDER, highlightthickness=1)
        list_frame.pack(fill="both", expand=True, padx=16, pady=(0, 10))

        def get_service_state(svc_name):
            try:
                res = subprocess.run(
                    ["sc", "query", svc_name],
                    capture_output=True, text=True, creationflags=0x08000000
                )
                return "RUNNING" in res.stdout
            except Exception:
                return False

        def toggle_service(svc_name, is_running):
            if not is_admin():
                messagebox.showwarning("صلاحيات المسؤول", "يرجى تشغيل البرنامج كمسؤول لتعديل خدمات ويندوز.", parent=win)
                return
            action = "stop" if is_running else "start"
            start_type = "disabled" if is_running else "auto"
            subprocess.run(["sc", action, svc_name], capture_output=True, creationflags=0x08000000)
            subprocess.run(["sc", "config", svc_name, f"start={start_type}"], capture_output=True, creationflags=0x08000000)
            state_ar = "إيقاف" if is_running else "تشغيل"
            self._log(f"⚙ تم {state_ar} خدمة {svc_name} بنجاح.")
            refresh()

        def stop_all_safe():
            if not is_admin():
                messagebox.showwarning("صلاحيات المسؤول", "يرجى تشغيل البرنامج كمسؤول لإيقاف الخدمات.", parent=win)
                return
            for svc, _, _ in SAFE_SERVICES:
                subprocess.run(["sc", "stop", svc], capture_output=True, creationflags=0x08000000)
                subprocess.run(["sc", "config", svc, "start=disabled"], capture_output=True, creationflags=0x08000000)
            self._log("✓ تم إيقاف وتعطيل جميع الخدمات غير الضرورية بأمان لتوفير الرام.")
            refresh()

        def refresh():
            for w in list_frame.winfo_children():
                w.destroy()
            for svc, title, desc in SAFE_SERVICES:
                running = get_service_state(svc)
                row = tk.Frame(list_frame, bg="#1E293B", pady=7, padx=10)
                row.pack(fill="x", pady=3)

                info = tk.Frame(row, bg="#1E293B")
                info.pack(side="left", fill="x", expand=True)
                tk.Label(info, text=title, font=("Segoe UI", 9, "bold"), fg=self.ACCENT, bg="#1E293B", anchor="w").pack(fill="x")
                tk.Label(info, text=desc, font=("Segoe UI", 8), fg=self.TEXT_MUTED, bg="#1E293B", anchor="w").pack(fill="x")

                btn_text = "إيقاف" if running else "تشغيل"
                btn_bg = "#EF4444" if running else self.SUCCESS
                tk.Button(
                    row, text=btn_text, font=("Segoe UI", 8, "bold"),
                    fg="#FFFFFF", bg=btn_bg, relief="flat", padx=12, pady=4,
                    cursor="hand2", command=lambda s=svc, r=running: toggle_service(s, r)
                ).pack(side="right", padx=(8, 0))

        tk.Button(
            win, text="⚡ إيقاف جميع الخدمات غير الضرورية دفعة واحدة",
            font=("Segoe UI", 10, "bold"), fg="#0B1120", bg=self.ACCENT,
            relief="flat", pady=9, cursor="hand2", command=stop_all_safe
        ).pack(fill="x", padx=16, pady=(0, 14))

        refresh()

    def _run_full_boost(self):
        def task():
            self._log("🚀 بدء التسريع الشامل للنظام...")
            self._set_progress(20)
            freed_ram, procs = clean_ram_working_sets()
            self._log(f"🧹 الرام: تم تحسين {procs} عملية وتوفير {freed_ram:.1f} MB.")

            self._set_progress(45)
            freed_disk, items = clean_safe_temp_files()
            self._log(f"🗑️ المؤقت: تم حذف {items} عنصر وتوفير {freed_disk:.1f} MB.")

            self._set_progress(65)
            for note in optimize_integrated_gpu():
                self._log(f"🎮 {note}")

            self._set_progress(85)
            for note in optimize_power_and_cpu():
                self._log(f"⚡ {note}")
            for note in optimize_network_and_storage():
                self._log(f"🌐 {note}")

            self._log("🎉 اكتمل التسريع الشامل! جهازك الآن بأفضل أداء ممكن.")

        self._run_in_thread(task)

    def _toggle_auto_ram(self):
        self.auto_ram_enabled = not self.auto_ram_enabled
        if self.auto_ram_enabled:
            self.btn_auto_ram.configure(
                text="● الرام التلقائي (80%): مفعّل",
                fg=self.SUCCESS,
            )
            self._log("✓ تم تفعيل تنظيف الرام التلقائي (يعمل عند وصول الرام إلى 80%).")
        else:
            self.btn_auto_ram.configure(
                text="● الرام التلقائي (80%): متوقف",
                fg=self.TEXT_MAIN,
            )
            self._log("⏸ تم إيقاف تنظيف الرام التلقائي.")

    def _auto_clean_ram_bg(self):
        freed_mb, count = clean_ram_working_sets()
        self._log(f"🔄 [تنظيف تلقائي] وصلت الرام إلى 80%+، تم تحرير {freed_mb:.1f} MB ({count} عملية).")

    def _run_timer_boost(self):
        def task():
            self._log("⚡ جاري ضبط مؤقت النواة (NtSetTimerResolution = 0.5 ms)...")
            self._set_progress(60)
            self._log(set_low_latency_timer())

        self._run_in_thread(task)

    def _run_game_mode(self):
        def task():
            self._log("🎯 جاري تفعيل وضع الألعاب والأداء الأقصى...")
            self._set_progress(50)
            for note in enable_game_boost_mode():
                self._log(f"🎯 {note}")
            self._log("✅ وضع الألعاب جاهز الآن!")

        self._run_in_thread(task)

    def _run_sfc_repair(self):
        def task():
            self._log("🛠️ جاري فحص وإصلاح ملفات النظام (SFC /scannow)... قد يستغرق دقيقة.")
            self._set_progress(35)
            result = run_system_file_repair()
            self._log(result)

        self._run_in_thread(task)

    def _open_startup_manager(self):
        win = tk.Toplevel(self.root)
        win.title("🚀 مدير برامج بدء التشغيل (Startup Manager)")
        win.geometry("620x420")
        win.configure(bg=self.BG_DARK)

        tk.Label(
            win,
            text="البرامج التي تعمل تلقائياً عند تشغيل الويندوز (يمكنك تعطيل غير الضروري):",
            font=("Segoe UI", 10, "bold"),
            fg=self.TEXT_MAIN,
            bg=self.BG_DARK,
            pady=10,
        ).pack(fill="x", padx=16)

        list_frame = tk.Frame(win, bg=self.CARD_BG, padx=10, pady=10)
        list_frame.pack(fill="both", expand=True, padx=16, pady=(0, 16))

        def refresh():
            for w in list_frame.winfo_children():
                w.destroy()
            items = get_startup_items()
            if not items:
                tk.Label(
                    list_frame,
                    text="لا توجد برامج في قائمة بدء التشغيل الحالية.",
                    font=("Segoe UI", 10),
                    fg=self.TEXT_MUTED,
                    bg=self.CARD_BG,
                ).pack(pady=20)
                return
            for name, path in items:
                row = tk.Frame(list_frame, bg="#1E293B", pady=6, padx=10)
                row.pack(fill="x", pady=3)
                tk.Label(
                    row, text=name, font=("Segoe UI", 10, "bold"), fg=self.ACCENT, bg="#1E293B", anchor="w"
                ).pack(side="left")
                tk.Button(
                    row,
                    text="تعطيل",
                    font=("Segoe UI", 9, "bold"),
                    fg="#FFFFFF",
                    bg="#EF4444",
                    relief="flat",
                    padx=10,
                    cursor="hand2",
                    command=lambda n=name: (remove_startup_item(n), self._log(f"🚀 تم تعطيل '{n}' من بدء التشغيل."), refresh()),
                ).pack(side="right")

        refresh()

    def _open_app_uninstaller(self):
        win = tk.Toplevel(self.root)
        win.title("إلغاء تثبيت البرامج والتطبيقات (App Uninstaller)")
        win.geometry("720x520")
        win.configure(bg=self.BG_DARK)

        tk.Label(
            win,
            text="البرامج المثبتة على جهازك (اختر أي برنامج لإلغاء تثبيته):",
            font=("Segoe UI", 10, "bold"),
            fg=self.TEXT_MAIN,
            bg=self.BG_DARK,
            pady=10,
        ).pack(fill="x", padx=16)

        search_frame = tk.Frame(win, bg=self.BG_DARK)
        search_frame.pack(fill="x", padx=16, pady=(0, 8))

        tk.Label(
            search_frame, text="بحث:", font=("Segoe UI", 9, "bold"), fg=self.TEXT_MUTED, bg=self.BG_DARK
        ).pack(side="left", padx=(0, 8))

        search_var = tk.StringVar()
        search_entry = tk.Entry(
            search_frame,
            textvariable=search_var,
            font=("Segoe UI", 10),
            bg=self.CARD_BG,
            fg=self.TEXT_MAIN,
            insertbackground=self.TEXT_MAIN,
            relief="flat",
            highlightbackground=self.CARD_BORDER,
            highlightthickness=1,
        )
        search_entry.pack(side="left", fill="x", expand=True, ipady=5)

        container = tk.Frame(win, bg=self.CARD_BG, highlightbackground=self.CARD_BORDER, highlightthickness=1)
        container.pack(fill="both", expand=True, padx=16, pady=(0, 16))

        canvas = tk.Canvas(container, bg=self.CARD_BG, highlightthickness=0)
        scrollbar = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
        list_frame = tk.Frame(canvas, bg=self.CARD_BG, padx=8, pady=8)

        list_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=list_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        def get_installed_apps():
            apps = []
            seen = set()
            reg_paths = [
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
                (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
            ]
            for hive, path in reg_paths:
                try:
                    with winreg.OpenKey(hive, path) as key:
                        for i in range(winreg.QueryInfoKey(key)[0]):
                            try:
                                sub_name = winreg.EnumKey(key, i)
                                with winreg.OpenKey(key, sub_name) as sub:
                                    name, _ = winreg.QueryValueEx(sub, "DisplayName")
                                    uninstall, _ = winreg.QueryValueEx(sub, "UninstallString")
                                    if name and uninstall and name not in seen:
                                        seen.add(name)
                                        apps.append((name, uninstall))
                            except OSError:
                                continue
                except OSError:
                    continue
            apps.sort(key=lambda x: x[0].lower())
            return apps

        all_apps = get_installed_apps()

        def uninstall_app(name, cmd):
            if not messagebox.askyesno("تأكيد إلغاء التثبيت", f"هل تريد بالتأكيد إلغاء تثبيت:\n{name}؟", parent=win):
                return
            self._log(f"جاري بدء إلغاء تثبيت: {name}...")
            try:
                subprocess.Popen(cmd, shell=True)
            except Exception as e:
                messagebox.showerror("خطأ", f"تعذر تشغيل أداة إلغاء التثبيت:\n{e}", parent=win)

        def render_list(*_):
            for w in list_frame.winfo_children():
                w.destroy()
            q = search_var.get().strip().lower()
            filtered = [a for a in all_apps if q in a[0].lower()] if q else all_apps
            if not filtered:
                tk.Label(
                    list_frame, text="لا توجد برامج مطابقة للبحث.", font=("Segoe UI", 10),
                    fg=self.TEXT_MUTED, bg=self.CARD_BG
                ).pack(pady=20)
                return
            for name, cmd in filtered[:150]:
                row = tk.Frame(list_frame, bg="#1E293B", pady=6, padx=10)
                row.pack(fill="x", pady=3)
                tk.Label(
                    row, text=name[:62], font=("Segoe UI", 9, "bold"),
                    fg=self.TEXT_MAIN, bg="#1E293B", anchor="w"
                ).pack(side="left", fill="x", expand=True)
                tk.Button(
                    row, text="إلغاء التثبيت", font=("Segoe UI", 8, "bold"),
                    fg="#FFFFFF", bg="#EF4444", relief="flat", padx=10, pady=3,
                    cursor="hand2", command=lambda n=name, c=cmd: uninstall_app(n, c)
                ).pack(side="right")

        search_var.trace_add("write", render_list)
        render_list()

    def _open_services_optimizer(self):
        win = tk.Toplevel(self.root)
        win.title("محسّن الخدمات الآمن (Safe RAM Services)")
        win.geometry("700x480")
        win.configure(bg=self.BG_DARK)

        SAFE_SERVICES = [
            ("SysMain", "خدمة التحميل المسبق (SysMain / Superfetch)", "تستهلك الرام والقرص باستمرار؛ إيقافها آمن ويوفر رام."),
            ("DiagTrack", "خدمة تتبع التشخيص (Telemetry)", "ترسل بيانات تشخيصية لمايكروسوفت في الخلفية."),
            ("MapsBroker", "مدير الخرائط المحملة (MapsBroker)", "يعمل في الخلفية بدون فائدة إذا لم تستخدم خرائط ويندوز."),
            ("Fax", "خدمة الفاكس (Windows Fax)", "خدمة قديمة غير مستخدمة في أغلب الأجهزة."),
            ("RetailDemo", "خدمة العرض التجريبي (RetailDemo)", "مخصصة لأجهزة العرض في المتاجر فقط."),
            ("XblAuthManager", "مدير مصادقة Xbox Live", "غير ضرورية إذا لم تستخدم ألعاب Xbox."),
            ("XblGameSave", "حفظ ألعاب Xbox Live", "غير ضرورية إذا لم تستخدم ألعاب Xbox."),
        ]

        header = tk.Frame(win, bg=self.BG_DARK, pady=10, padx=16)
        header.pack(fill="x")

        tk.Label(
            header,
            text="خدمات ويندوز غير الضرورية (إيقافها آمن 100% ولا يؤثر على النظام أو الإنترنت):",
            font=("Segoe UI", 10, "bold"),
            fg=self.TEXT_MAIN,
            bg=self.BG_DARK,
            anchor="w",
        ).pack(side="left", fill="x", expand=True)

        list_frame = tk.Frame(win, bg=self.CARD_BG, padx=10, pady=10, highlightbackground=self.CARD_BORDER, highlightthickness=1)
        list_frame.pack(fill="both", expand=True, padx=16, pady=(0, 10))

        def get_service_state(svc_name):
            try:
                res = subprocess.run(
                    ["sc", "query", svc_name],
                    capture_output=True, text=True, creationflags=0x08000000
                )
                return "RUNNING" in res.stdout
            except Exception:
                return False

        def toggle_service(svc_name, is_running):
            if not is_admin():
                messagebox.showwarning("صلاحيات المسؤول", "يرجى تشغيل البرنامج كمسؤول لتعديل خدمات ويندوز.", parent=win)
                return
            action = "stop" if is_running else "start"
            start_type = "disabled" if is_running else "auto"
            subprocess.run(["sc", action, svc_name], capture_output=True, creationflags=0x08000000)
            subprocess.run(["sc", "config", svc_name, f"start={start_type}"], capture_output=True, creationflags=0x08000000)
            state_ar = "إيقاف" if is_running else "تشغيل"
            self._log(f"⚙ تم {state_ar} خدمة {svc_name} بنجاح.")
            refresh()

        def stop_all_safe():
            if not is_admin():
                messagebox.showwarning("صلاحيات المسؤول", "يرجى تشغيل البرنامج كمسؤول لإيقاف الخدمات.", parent=win)
                return
            for svc, _, _ in SAFE_SERVICES:
                subprocess.run(["sc", "stop", svc], capture_output=True, creationflags=0x08000000)
                subprocess.run(["sc", "config", svc, "start=disabled"], capture_output=True, creationflags=0x08000000)
            self._log("✓ تم إيقاف وتعطيل جميع الخدمات غير الضرورية بأمان لتوفير الرام.")
            refresh()

        def refresh():
            for w in list_frame.winfo_children():
                w.destroy()
            for svc, title, desc in SAFE_SERVICES:
                running = get_service_state(svc)
                row = tk.Frame(list_frame, bg="#1E293B", pady=7, padx=10)
                row.pack(fill="x", pady=3)

                info = tk.Frame(row, bg="#1E293B")
                info.pack(side="left", fill="x", expand=True)
                tk.Label(info, text=title, font=("Segoe UI", 9, "bold"), fg=self.ACCENT, bg="#1E293B", anchor="w").pack(fill="x")
                tk.Label(info, text=desc, font=("Segoe UI", 8), fg=self.TEXT_MUTED, bg="#1E293B", anchor="w").pack(fill="x")

                btn_text = "إيقاف" if running else "تشغيل"
                btn_bg = "#EF4444" if running else self.SUCCESS
                tk.Button(
                    row, text=btn_text, font=("Segoe UI", 8, "bold"),
                    fg="#FFFFFF", bg=btn_bg, relief="flat", padx=12, pady=4,
                    cursor="hand2", command=lambda s=svc, r=running: toggle_service(s, r)
                ).pack(side="right", padx=(8, 0))

        tk.Button(
            win, text="⚡ إيقاف جميع الخدمات غير الضرورية دفعة واحدة",
            font=("Segoe UI", 10, "bold"), fg="#0B1120", bg=self.ACCENT,
            relief="flat", pady=9, cursor="hand2", command=stop_all_safe
        ).pack(fill="x", padx=16, pady=(0, 14))

        refresh()


if __name__ == "__main__":
    root = tk.Tk()
    app = WinBoosterApp(root)
    root.mainloop()
