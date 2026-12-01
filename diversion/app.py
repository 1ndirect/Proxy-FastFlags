"""FlagBrowserOverlay: the main application class (core state, config, JSON, run loop)."""

import traceback
from pathlib import Path
from cryptography import x509
from cryptography.hazmat.primitives import serialization
import subprocess
import sys
from datetime import datetime
from datetime import timezone
import dearpygui.dearpygui as dpg
import win32gui
import win32con
import keyboard
import time
import json
import os
import requests
import shutil
from tkinter import Tk
from collections import defaultdict

from .presets import PresetsMixin
from .themes import ThemesMixin
from .ui_helpers import UIHelpersMixin
from .windows import WindowsMixin
from .proxy_ui import ProxyUIMixin
from .appsettings import AppSettingsMixin
from .flags import FlagsMixin
from .hotkeys import HotkeysMixin
from .import_export import ImportExportMixin
from .cacert import _install_ca_into_roblox
from .proxy import ProxySettings
import urllib3


urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class FlagBrowserOverlay(PresetsMixin, ThemesMixin, UIHelpersMixin, WindowsMixin, ProxyUIMixin, AppSettingsMixin, FlagsMixin, HotkeysMixin, ImportExportMixin):
    def resource_path(self, relative_path):
        """Get absolute path to resource, works for dev and for PyInstaller"""
        try:
            # PyInstaller creates a temp folder and stores path in _MEIPASS
            base_path = sys._MEIPASS
        except Exception:
            base_path = os.path.abspath(".")
        
        return os.path.join(base_path, relative_path)

    def get_app_dir(self):
        """Get the directory where the .exe is located (not temp folder)"""
        if getattr(sys, 'frozen', False):
            # Running as compiled .exe
            return os.path.dirname(sys.executable)
        else:
            # Running as script
            return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # project root (parent of the 'diversion' package)

    def __init__(self):
        root = Tk()
        root.withdraw()
        self.screen_width = root.winfo_screenwidth()
        self.screen_height = root.winfo_screenheight()
        root.destroy()

        self.overlay_visible = True
        self.overlay_title = "Flag Browser - lumyna.cc"
        self.hotkey = "Insert"
        self.default_hotkey = "Insert"
        self.transparency = 230
        self.always_on_top = True

        # CHANGE THIS LINE:
        self.APP_DIR = self.get_app_dir()  # Use get_app_dir() instead of os.path.dirname(os.path.abspath(__file__))
        self.DEFAULT_JSON_PATH = os.path.join(self.APP_DIR, "fiddler.json")
        self.FLAGS_URL = "https://raw.githubusercontent.com/MaximumADHD/Roblox-Client-Tracker/refs/heads/roblox/FVariables.txt"
        self.ROBLOX_SETTINGS_URL = "https://clientsettingscdn.roblox.com/v2/settings/application/PCDesktopClient"

        self.JSON_PATH = self.DEFAULT_JSON_PATH
        self.ALWAYS_ON_TOP = False
        self.flags_list = []
        self.settings = {}
        self.keybinds = {}
        self.selected_flag = None
        self.is_setting_keybind = False
        self.is_setting_toggle_keybind = False
        self.is_setting_preset_keybind = False
        self.modified_search_query = ""
        self.enable_rat = False  # Developer Options
        self.share_theme_with_appsettings = False
        self.remove_size_limit = False  # Remove flag browser size limit
        self.convert_suffix_to_base = False  # Convert suffix flags (_PlaceFilter etc.) to base flags
        self.show_suffix_in_appsettings = False  # Show suffix flags in ApplicationSettings window
        # Binary flags order: share_theme[0], use_zflag[1], remove_size_limit[2], show_suffix[3], convert_suffix[4]
        self.auto_variable_reloading = True  # Automatically set DFIntSecondsBetweenDynamicVariableReloading to 1
        
        # ApplicationSettings
        self.appsettings_filter_query = ""
        self.appsettings_category = "local"   # "local", "dynamic", "static"
        self.appsettings_refresh_timer = None
        
        self.use_zflag_channel = False
        self.ZFLAG_URL = "https://clientsettingscdn.roblox.com/v2/settings/application/PCDesktopClient/bucket/zflag"

        self.appsettings_flag_groups = {}
        self.all_appsettings_flags = []

        self.notification_timer = None
        self.hotkey_handlers = {}

        self.keybind_pressed = {}

        self.rename_notification_timer = None
        self.create_preset_feedback_timer = None
        self.import_preset_name_feedback_timer = None

        self.RESERVED_FILENAMES = ["config"]

        self.presets_dir = "presets"
        os.makedirs(self.presets_dir, exist_ok=True)

        self.current_editing_preset = None
        self.preset_edit_data = None
        self.preset_keybind_being_set = None

        self.selected_flag_for_preset_add = None

        self.imported_preset_data = None
        self.overwrite_preset_name = None
        self.overwrite_preset_data = None
        self.overwrite_is_import = False

        # Theme system
        self.current_theme = "pink"
        self.custom_theme_path = None
        self.flag_browser_theme = None
        self.presets_theme = None
        self.customize_theme = None
        self.popup_theme = None
        self.other_windows_themes = {}

        # Footer text color per theme
        self.footer_colors = {
            "pink": [180, 60, 120],
            "default": [140, 140, 140],
            "iM sO gReEn": [60, 180, 80]
        }
        
        # Proxy settings
        self.proxy = ProxySettings()
        self.proxy_running = False
        # All DearPyGui calls must execute from run()'s render thread.
        self._next_proxy_ui_refresh = 0.0
        self._next_path_ui_refresh = 0.0
        self._proxy_feedback_hide_at = None
        self._last_rendered_proxy_logs = None
        self.proxy_settings = {
            "ca_cert_path": "",
            "ca_key_path": "",
            "roblox_cacert_path": "",
            "roblox_versions_dir": "",
            "fallback_dns": "1.1.1.1"
        }
        self._cacert_protection_active = False
        self._cacert_protection_intercept_count = 0

        # Custom user theme data
        self.custom_user_theme = None
        self.custom_user_theme_color_items = {}
        self.custom_user_theme_colors = {
            dpg.mvThemeCol_WindowBg: [255, 230, 235],
            dpg.mvThemeCol_ChildBg: [255, 240, 245],
            dpg.mvThemeCol_PopupBg: [255, 230, 235],
            dpg.mvThemeCol_Border: [230, 180, 190],
            dpg.mvThemeCol_Text: [80, 30, 60],
            dpg.mvThemeCol_TextDisabled: [160, 120, 130],
            dpg.mvThemeCol_Tab: [255, 200, 210],
            dpg.mvThemeCol_TabHovered: [255, 180, 200],
            dpg.mvThemeCol_TabActive: [255, 160, 190],
            dpg.mvThemeCol_Button: [255, 190, 200],
            dpg.mvThemeCol_ButtonHovered: [255, 160, 180],
            dpg.mvThemeCol_ButtonActive: [255, 130, 160],
            dpg.mvThemeCol_FrameBg: [255, 220, 230],
            dpg.mvThemeCol_FrameBgHovered: [255, 190, 210],
            dpg.mvThemeCol_FrameBgActive: [255, 160, 180],
            dpg.mvThemeCol_TitleBg: [255, 190, 200],
            dpg.mvThemeCol_TitleBgActive: [255, 160, 180],
            dpg.mvThemeCol_TitleBgCollapsed: [255, 160, 180],
            dpg.mvThemeCol_ScrollbarBg: [51, 51, 55],
            dpg.mvThemeCol_ScrollbarGrab: [255, 180, 200],
            dpg.mvThemeCol_ScrollbarGrabHovered: [255, 150, 180],
            dpg.mvThemeCol_ScrollbarGrabActive: [255, 130, 160],
            dpg.mvThemeCol_CheckMark: [255, 110, 160],
            dpg.mvThemeCol_SliderGrab: [255, 150, 190],
            dpg.mvThemeCol_SliderGrabActive: [255, 120, 160],
            dpg.mvThemeCol_ResizeGrip: [255, 160, 190],
            dpg.mvThemeCol_ResizeGripHovered: [255, 130, 170],
            dpg.mvThemeCol_ResizeGripActive: [255, 100, 150],
            dpg.mvThemeCol_Separator: [78, 78, 78],
        }

        # Extra custom colors for Feedback and Footer (not mvThemeCol)
        self.custom_feedback_success = [0, 255, 0]
        self.custom_feedback_fail = [255, 0, 0]
        self.custom_footer_color = [180, 60, 120]

        self.load_test_config()
        self.create_default_json_if_needed()
        self.load_json_data()
        self.fetch_flags()

        # Auto-setup certificates on first launch
        self._ensure_certificates()

        self.setup_gui()
        self.start_key_listener()

    # ====================== AUTO CERTIFICATE SETUP ======================
    def _ensure_certificates(self):
        """Auto-setup certificates on first launch or validate existing ones.
        
        On first launch (no CA cert exists):
          1. Generate CA cert + key in APP_DIR/certs/
          2. Install CA to Windows machine root store via certutil
          3. Build modified cacert.pem and apply to all Roblox installations
        
        On subsequent launches:
          - Validate existing certs exist
          - Reuse cached certs without regeneration
          - Re-apply to Roblox if needed
        """
        try:
            cert_dir = os.path.join(self.APP_DIR, "certs")
            os.makedirs(cert_dir, exist_ok=True)
            
            cert_path = os.path.join(cert_dir, "ca_cert.pem")
            key_path = os.path.join(cert_dir, "ca_key.pem")
            
            # Step 1: Generate CA cert + key (skips if valid certs exist)
            need_generate = True
            if os.path.exists(cert_path) and os.path.exists(key_path):
                try:
                    from cryptography.hazmat.primitives.serialization import load_pem_private_key
                    with open(cert_path, 'rb') as f:
                        existing_ca = x509.load_pem_x509_certificate(f.read())
                    with open(key_path, 'rb') as f:
                        existing_key = load_pem_private_key(f.read(), password=None)
                    
                    # Check validity
                    now = datetime.now(timezone.utc)
                    not_before = existing_ca.not_valid_before_utc if hasattr(existing_ca, 'not_valid_before_utc') else existing_ca.not_valid_before.replace(tzinfo=timezone.utc)
                    not_after = existing_ca.not_valid_after_utc if hasattr(existing_ca, 'not_valid_after_utc') else existing_ca.not_valid_after.replace(tzinfo=timezone.utc)
                    
                    if not_before <= now <= not_after and (not_after - now).days > 30:
                        # Verify key matches cert
                        cert_pub = existing_ca.public_key().public_bytes(
                            serialization.Encoding.DER,
                            serialization.PublicFormat.SubjectPublicKeyInfo,
                        )
                        key_pub = existing_key.public_key().public_bytes(
                            serialization.Encoding.DER,
                            serialization.PublicFormat.SubjectPublicKeyInfo,
                        )
                        if cert_pub == key_pub:
                            need_generate = False
                except Exception:
                    pass
            
            if need_generate:
                success, message = self.proxy.generate_ca_cert(cert_path, key_path)
                if not success:
                    print(f"[Anti Flag] CA generation failed: {message}")
                    return
            
            # Store in proxy_settings
            self.proxy_settings["ca_cert_path"] = cert_path
            self.proxy_settings["ca_key_path"] = key_path
            
            # Step 2: Check if CA is in Windows root store, install if not
            try:
                verify_result = subprocess.run(
                    ['certutil', '-verifystore', 'Root', 'Diversion Root CA'],
                    capture_output=True, text=True,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                    timeout=10,
                )
                ca_in_store = verify_result.returncode == 0
            except Exception:
                ca_in_store = False
            
            if not ca_in_store:
                self.proxy.install_ca_cert_windows(cert_path)
            
            # Step 3: Inject CA into all Roblox ssl/cacert.pem files (registry-based)
            try:
                ca_pem = Path(cert_path).read_text(encoding='utf-8')
                _install_ca_into_roblox(ca_pem)
            except Exception:
                pass
            
            # Save cert paths to config
            self._save_proxy_settings()
            
        except Exception as e:
            # Certificate setup failures should not crash the app
            print(f"[Anti Flag] Certificate auto-setup error (non-fatal): {e}")
            traceback.print_exc()

    def _reset_certificates(self, sender=None, app_data=None):
        """Reset all certificates: delete existing, regenerate, reinstall.
        This is the 'Reset Certificate' button handler."""
        try:
            # Stop proxy first if running
            if self.proxy.running:
                self.proxy.stop()
            
            cert_dir = os.path.join(self.APP_DIR, "certs")
            
            # Delete all old Diversion certs from Windows root store
            self._delete_all_diversion_certs_from_store()
            
            # Delete existing cert files
            if os.path.exists(cert_dir):
                shutil.rmtree(cert_dir, ignore_errors=True)
            
            # Re-run auto-setup
            self._ensure_certificates()
            
            # Update UI
            if dpg.does_item_exist("ca_cert_path_display"):
                dpg.set_value("ca_cert_path_display", self.proxy_settings.get("ca_cert_path", ""))
            if dpg.does_item_exist("ca_key_path_display"):
                dpg.set_value("ca_key_path_display", self.proxy_settings.get("ca_key_path", ""))
            
            self.show_proxy_feedback("Certificates reset successfully!", [0, 255, 0], tag="cert_gen_feedback")
        except Exception as e:
            self.show_proxy_feedback(f"Reset failed: {e}", [255, 0, 0], tag="cert_gen_feedback")

    # ====================== CONFIG ======================
    def load_test_config(self):
        CONFIG_FILE = "config.json"
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                config = json.load(f)
                self.JSON_PATH = config.get("custom_json_path") or self.DEFAULT_JSON_PATH
                self.ALWAYS_ON_TOP = config.get("always_on_top", False)
                self.custom_theme_path = config.get("custom_theme_path")
                
                # Load proxy settings from config
                if "roblox_versions_dir" in config and config["roblox_versions_dir"]:
                    self.proxy_settings["roblox_versions_dir"] = config["roblox_versions_dir"]
                elif "roblox_cacert_path" in config and config["roblox_cacert_path"]:
                    # Backward compat: derive Versions dir from old cacert.pem path
                    old_path = config["roblox_cacert_path"]
                    try:
                        ssl_dir = os.path.dirname(old_path)
                        version_dir = os.path.dirname(ssl_dir)
                        versions_dir = os.path.dirname(version_dir)
                        if os.path.basename(version_dir).startswith('version-'):
                            self.proxy_settings["roblox_versions_dir"] = versions_dir
                    except:
                        pass
                if "roblox_cacert_path" in config:
                    self.proxy_settings["roblox_cacert_path"] = config["roblox_cacert_path"]
                if "ca_cert_path" in config:
                    self.proxy_settings["ca_cert_path"] = config["ca_cert_path"]
                if "ca_key_path" in config:
                    self.proxy_settings["ca_key_path"] = config["ca_key_path"]
                if "fallback_dns" in config:
                    self.proxy_settings["fallback_dns"] = config["fallback_dns"]
                
                # Load auto variable reloading setting
                self.auto_variable_reloading = config.get("auto_variable_reloading", True)
                
                # Load EnableRAT and parse the binary flags
                enable_rat_raw = config.get("EnableRAT", "False")
                if isinstance(enable_rat_raw, str):
                    # Check if there's a binary suffix like {010}
                    if "{" in enable_rat_raw and "}" in enable_rat_raw:
                        # Extract the boolean part and the binary part
                        brace_start = enable_rat_raw.index("{")
                        brace_end = enable_rat_raw.index("}")
                        enable_rat_str = enable_rat_raw[:brace_start].strip()
                        binary_flags = enable_rat_raw[brace_start+1:brace_end]
                        
                        self.enable_rat = enable_rat_str.lower() == "true"
                        
                        # Parse binary flags (5 bits: share_theme, use_zflag, remove_size_limit, show_suffix, convert_suffix)
                        if len(binary_flags) >= 3:
                            self.share_theme_with_appsettings = (binary_flags[0] == "1")
                            self.use_zflag_channel = (binary_flags[1] == "1")
                            self.remove_size_limit = (binary_flags[2] == "1")
                            self.show_suffix_in_appsettings = (binary_flags[3] == "1") if len(binary_flags) >= 4 else False
                            self.convert_suffix_to_base = (binary_flags[4] == "1") if len(binary_flags) >= 5 else False
                        else:
                            self.share_theme_with_appsettings = False
                            self.use_zflag_channel = False
                            self.remove_size_limit = False
                            self.show_suffix_in_appsettings = False
                            self.convert_suffix_to_base = False
                    else:
                        self.enable_rat = enable_rat_raw.lower() == "true"
                        # Also try to load from old format for backwards compatibility
                        self.use_zflag_channel = str(config.get("use_zflag_channel", "False")).lower() == "true"
                        self.share_theme_with_appsettings = False
                        self.remove_size_limit = False
                else:
                    # If EnableRAT is a boolean (old format)
                    self.enable_rat = bool(enable_rat_raw)
                    self.use_zflag_channel = str(config.get("use_zflag_channel", "False")).lower() == "true"
                    self.share_theme_with_appsettings = False
                    self.remove_size_limit = False
                
                loaded_hotkey = config.get("toggle_overlay_keybind", "Insert")
                # Normalize the hotkey format (ensure spaces around +)
                if " + " in loaded_hotkey:
                    parts = [p.strip() for p in loaded_hotkey.split("+")]
                    self.hotkey = " + ".join(parts)
                elif "+" in loaded_hotkey:
                    parts = [p.strip() for p in loaded_hotkey.split("+")]
                    self.hotkey = " + ".join(parts)
                else:
                    self.hotkey = loaded_hotkey.strip()

                # Load saved theme
                saved_theme = config.get("theme")
                if saved_theme:
                    if isinstance(saved_theme, str):
                        theme_lower = saved_theme.lower()
                        if theme_lower == "pink":
                            self.current_theme = "pink"
                        elif theme_lower == "default":
                            self.current_theme = "default"
                        elif "green" in theme_lower:
                            self.current_theme = "iM sO gReEn"
                        elif "og" in theme_lower or "flagbrowser" in theme_lower:
                            self.current_theme = "og_flagbrowser"
                        elif theme_lower == "custom_user":
                            self.current_theme = "custom_user"
                        else:
                            self.current_theme = "pink"
                    else:
                        # If theme is not string, assume custom was last used
                        self.current_theme = "custom_user"

                # Load custom theme if path exists
                if self.custom_theme_path and os.path.exists(self.custom_theme_path):
                    try:
                        with open(self.custom_theme_path, "r", encoding="utf-8") as f:
                            custom_data = json.load(f)
                        for col_name, col_value in custom_data.items():
                            try:
                                if col_name.startswith("mvThemeCol_"):
                                    col_const = getattr(dpg, col_name)
                                    if col_const in self.custom_user_theme_colors:
                                        self.custom_user_theme_colors[col_const] = col_value
                                elif col_name == "custom_feedback_success":
                                    self.custom_feedback_success = col_value
                                elif col_name == "custom_feedback_fail":
                                    self.custom_feedback_fail = col_value
                                elif col_name == "custom_footer_color":
                                    self.custom_footer_color = col_value
                            except:
                                pass
                    except:
                        pass
        else:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump({
                    "custom_json_path": "",
                    "always_on_top": self.ALWAYS_ON_TOP,
                    "theme": "Pink",
                    "custom_theme_path": "",
                }, f, indent=4)

    def create_default_json_if_needed(self):
        if not os.path.exists(self.JSON_PATH):
            try:
                r = requests.get(self.ROBLOX_SETTINGS_URL, verify=False, timeout=15)
                data = r.json()
                app = data.get("applicationSettings", {})
                
                # Process the applicationSettings to handle suffixes
                processed_app = {}
                suffixes_to_check = ["_IXP", "_PlaceFilter", "_UniverseFilter"]
                
                for flag, value in app.items():
                    has_suffix = False
                    base_name = flag
                    for suffix in suffixes_to_check:
                        if flag.endswith(suffix):
                            base_name = flag[:-len(suffix)]
                            has_suffix = True
                            break
                    
                    if has_suffix:
                        if self.convert_suffix_to_base:
                            # Convert: strip suffix and extract first value
                            if base_name not in processed_app:
                                if isinstance(value, str) and ";" in value:
                                    first_value = value.split(";")[0]
                                    processed_app[base_name] = first_value
                                else:
                                    processed_app[base_name] = value
                            # If base flag exists, skip this suffix
                        else:
                            # Keep as suffix flag - don't convert
                            processed_app[flag] = value
                    else:
                        # No suffix, just add as is
                        processed_app[flag] = value
                
                # Inject DynamicVariableReloading if auto-reloading is enabled
                if self.auto_variable_reloading:
                    processed_app[self.VARIABLE_RELOADING_FLAG] = "1"
                
                default = {
                    "applicationSettings": processed_app.copy(),
                    "disabledFlags": {},
                    "keybinds": {},
                    "flagOrder": [],
                    "originalApplicationSettings": app.copy()
                }
                with open(self.JSON_PATH, "w", encoding="utf-8") as f:
                    json.dump(default, f, indent=4)
            except:
                with open(self.JSON_PATH, "w", encoding="utf-8") as f:
                    json.dump({"applicationSettings": {}, "disabledFlags": {}, "keybinds": {}, "flagOrder": [], "originalApplicationSettings": {}}, f, indent=4)

    def load_json_data(self):
        try:
            with open(self.JSON_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
        except:
            data = {}
        data.setdefault("applicationSettings", {})
        data.setdefault("disabledFlags", {})
        data.setdefault("keybinds", {})
        data.setdefault("flagOrder", [])
        data.setdefault("originalApplicationSettings", {})
        self.settings = data
        self.keybinds = data.get("keybinds", {})
        # Enforce auto variable reloading after loading
        self._enforce_auto_variable_reloading()

    def save_json(self):
        # Enforce auto variable reloading before saving
        self._enforce_auto_variable_reloading()
        save_data = self.settings.copy()
        save_data["keybinds"] = self.keybinds.copy()
        save_data["flagOrder"] = [f for f in save_data.get("flagOrder", []) 
                                  if f in save_data.get("applicationSettings", {}) or f in save_data.get("disabledFlags", {})]
        with open(self.JSON_PATH, "w", encoding="utf-8") as f:
            json.dump(save_data, f, indent=4)

    VARIABLE_RELOADING_FLAG = "DFIntSecondsBetweenDynamicVariableReloading"

    
    def _enforce_auto_variable_reloading(self):
        """When auto_variable_reloading is enabled, force the flag to 1 and remove from user-editable areas"""
        flag = self.VARIABLE_RELOADING_FLAG
        if self.auto_variable_reloading:
            # Set the flag to 1 in applicationSettings
            self.settings.get("applicationSettings", {})[flag] = "1"
            # Remove from flagOrder (not a user-modified flag)
            flag_order = self.settings.get("flagOrder", [])
            while flag in flag_order:
                flag_order.remove(flag)
            # Remove from disabledFlags
            self.settings.get("disabledFlags", {}).pop(flag, None)
            # Remove from keybinds
            self.keybinds.pop(flag, None)
        else:
            # When disabled, just leave the flag as-is - user can modify or remove it freely
            pass

    
    def toggle_auto_variable_reloading(self, sender, app_data):
        """Toggle auto variable reloading checkbox"""
        self.auto_variable_reloading = app_data
        self._enforce_auto_variable_reloading()
        self.save_json()
        self.update_enabled_flags_list()
        # Save to config.json
        try:
            config = {}
            if os.path.exists("config.json"):
                with open("config.json", "r", encoding="utf-8") as f:
                    config = json.load(f)
            config["auto_variable_reloading"] = app_data
            with open("config.json", "w", encoding="utf-8") as f:
                json.dump(config, f, indent=4)
        except:
            pass

    # ====================== CUSTOM THEME FOLDER & FILE ======================
    def get_custom_theme_path(self):
        custom_dir = os.path.join(self.APP_DIR, "Custom theme")
        os.makedirs(custom_dir, exist_ok=True)
        return os.path.join(custom_dir, "custom theme.json")

    def save_custom_theme_to_file(self):
        custom_path = self.get_custom_theme_path()
        custom_data = {}
        for col_const, color in self.custom_user_theme_colors.items():
            col_name = None
            for name in dir(dpg):
                if getattr(dpg, name, None) == col_const and name.startswith("mvThemeCol_"):
                    col_name = name
                    break
            if col_name:
                custom_data[col_name] = color

        # Save extra custom colors (FeedbackSuccess, FeedbackFail, Footer)
        custom_data["custom_feedback_success"] = self.custom_feedback_success
        custom_data["custom_feedback_fail"] = self.custom_feedback_fail
        custom_data["custom_footer_color"] = self.custom_footer_color

        try:
            with open(custom_path, "w", encoding="utf-8") as f:
                json.dump(custom_data, f, indent=4)
            self.custom_theme_path = custom_path
        except:
            pass

    def load_custom_theme_from_file(self):
        if not self.custom_theme_path or not os.path.exists(self.custom_theme_path):
            return
        try:
            with open(self.custom_theme_path, "r", encoding="utf-8") as f:
                custom_data = json.load(f)
            for col_name, col_value in custom_data.items():
                try:
                    if col_name.startswith("mvThemeCol_"):
                        col_const = getattr(dpg, col_name)
                        if col_const in self.custom_user_theme_colors:
                            self.custom_user_theme_colors[col_const] = col_value
                    elif col_name == "custom_feedback_success":
                        self.custom_feedback_success = col_value
                    elif col_name == "custom_feedback_fail":
                        self.custom_feedback_fail = col_value
                    elif col_name == "custom_footer_color":
                        self.custom_footer_color = col_value
                except:
                    pass
        except:
            pass

    # ====================== ARCHIVED LOGIC (Hello there! It's me, Shaw! If you're seeing this, I archived this part to use later in a future feature idk) ======================
    def fetch_flags_archived(self):
        """Fully archived version containing all previous GitHub + suffix + originalApplicationSettings logic.
        You can copy this method later when you want to implement the advanced feature."""
        try:
            r = requests.get(self.FLAGS_URL, verify=False, timeout=10)
            lines = r.text.split("\n")
            source_flags = []
            for line in lines:
                if line.startswith(("[C++]", "[Lua]")) and " " in line:
                    flag = line.split(" ", 1)[1].strip()
                    if not flag.startswith(("DFLog", "FLog")):
                        source_flags.append(flag)

            official_set = set(source_flags)
            original = self.settings.get("originalApplicationSettings", {})
            suffix_map = defaultdict(list)

            for key in original:
                if "_" in key:
                    base = key.rsplit("_", 1)[0]
                    if base in official_set:
                        suffix_map[base].append(key)

            resolved = []
            seen = set()
            for base in sorted(official_set):
                if base not in seen:
                    resolved.append(base)
                    seen.add(base)
                for full in suffix_map.get(base, []):
                    if full not in seen:
                        resolved.append(full)
                        seen.add(full)

            final_flags = []
            for flag in resolved:
                if "_" not in flag:
                    base = flag
                    base_in_original = base in original
                    variations = suffix_map.get(base, [])
                    has_variations_in_original = any(var in original for var in variations)
                    if base_in_original or not has_variations_in_original:
                        final_flags.append(base)
                else:
                    final_flags.append(flag)

            return final_flags
        except Exception as e:
            print(f"Error in archived fetch_flags: {e}")
            return []

    # ====================== ACTIVE SIMPLE LOGIC (This is the non-archived part that is different from the archived that I added) ======================
    def fetch_flags(self):
        """Simple active logic:
        - Only show base flags from GitHub (FVariables.txt)
        - Do NOT show any suffixed flags (_Anything)
        - No interaction with originalApplicationSettings for filtering"""
        try:
            r = requests.get(self.FLAGS_URL, verify=False, timeout=10)
            lines = r.text.split("\n")
            flags = []
            for line in lines:
                if line.startswith(("[C++]", "[Lua]")) and " " in line:
                    flag = line.split(" ", 1)[1].strip()
                    if not flag.startswith(("DFLog", "FLog")) and "_" not in flag:
                        flags.append(flag)

            self.flags_list = sorted(flags)

        except Exception as e:
            print(f"Error fetching flags: {e}")
            self.flags_list = []

    def toggle_overlay(self):
        self.overlay_visible = not self.overlay_visible
        hwnd = win32gui.FindWindow(None, self.overlay_title)
        if hwnd:
            win32gui.ShowWindow(hwnd, win32con.SW_SHOW if self.overlay_visible else win32con.SW_HIDE)

    def make_window_clickable(self):
        hwnd = win32gui.FindWindow(None, self.overlay_title)
        if hwnd:
            style = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
            win32gui.SetWindowLong(hwnd, win32con.GWL_EXSTYLE,
                                   (style | win32con.WS_EX_LAYERED) & ~win32con.WS_EX_TRANSPARENT)
            win32gui.SetLayeredWindowAttributes(hwnd, 0, self.transparency, win32con.LWA_ALPHA)

    def start_key_listener(self):
        pass

    def cleanup_temp_folder(self):
        """Clean up all temporary files on exit"""
        try:
            if os.path.exists(".temp"):
                shutil.rmtree(".temp", ignore_errors=True)
        except:
            pass

    def save_config_with_theme(self):
        """Save config including current theme and custom theme path"""
        # Read existing config first to preserve proxy paths and other settings
        config = {}
        try:
            if os.path.exists("config.json"):
                with open("config.json", "r", encoding="utf-8") as f:
                    config = json.load(f)
        except:
            pass
        
        # Update with current settings
        config["custom_json_path"] = self.JSON_PATH
        config["always_on_top"] = self.ALWAYS_ON_TOP
        config["custom_theme_path"] = self.custom_theme_path or ""
        config["toggle_overlay_keybind"] = self.hotkey
        config["auto_variable_reloading"] = self.auto_variable_reloading
        
        # Ensure proxy paths are saved
        config["roblox_cacert_path"] = self.proxy_settings.get("roblox_cacert_path", config.get("roblox_cacert_path", ""))
        config["roblox_versions_dir"] = self.proxy_settings.get("roblox_versions_dir", config.get("roblox_versions_dir", ""))
        config["ca_cert_path"] = self.proxy_settings.get("ca_cert_path", config.get("ca_cert_path", ""))
        config["ca_key_path"] = self.proxy_settings.get("ca_key_path", config.get("ca_key_path", ""))

        # Build binary flags string
        binary_flags = ""
        binary_flags += "1" if self.share_theme_with_appsettings else "0"
        binary_flags += "1" if self.use_zflag_channel else "0"
        binary_flags += "1" if self.remove_size_limit else "0"
        binary_flags += "1" if self.show_suffix_in_appsettings else "0"
        binary_flags += "1" if self.convert_suffix_to_base else "0"

        if self.enable_rat:
            # EnableRAT is True
            if binary_flags != "00000":
                config["EnableRAT"] = f"True {{{binary_flags}}}"
            else:
                config["EnableRAT"] = "True"
        else:
            # EnableRAT is False
            if binary_flags != "00000":
                config["EnableRAT"] = f"False {{{binary_flags}}}"
            else:
                config["EnableRAT"] = "False"

        if self.current_theme == "custom_user":
            config["theme"] = "custom_user"
            self.save_custom_theme_to_file()
        else:
            if self.current_theme == "pink":
                config["theme"] = "Pink"
            elif self.current_theme == "default":
                config["theme"] = "default"
            elif self.current_theme == "iM sO gReEn":
                config["theme"] = "iM sO gReEn"
            elif self.current_theme == "og_flagbrowser":
                config["theme"] = "og_flagbrowser"
            else:
                config["theme"] = "Pink"

        try:
            with open("config.json", "w", encoding="utf-8") as f:
                json.dump(config, f, indent=4)
        except:
            pass

    def clean_exit(self):
        # Stop proxy if running (this also removes hosts file entries)
        if self.proxy.running:
            self.proxy.stop()
        # Always try to remove hosts entries on exit as safety net
        try:
            self.proxy._remove_hosts_entries()
        except:
            pass
        
        self.cleanup_temp_folder()
        self.save_json()
        self.save_config_with_theme()
        keyboard.unhook_all()
        dpg.stop_dearpygui()

    def run(self):
        dpg.setup_dearpygui()
        dpg.show_viewport()
        dpg.set_primary_window("main_window", True)
        self.make_window_clickable()

        # Apply the loaded theme after GUI is created
        if self.current_theme == "custom_user":
            self.set_theme("custom_user")
        elif self.current_theme == "iM sO gReEn":
            self.set_theme("iM sO gReEn")
        elif self.current_theme == "og_flagbrowser":
            self.set_theme("og_flagbrowser")
        elif self.current_theme == "default":
            self.set_theme("default")
        else:
            self.set_theme("pink")

        # Keep every DearPyGui call on this render thread.
        self._next_path_ui_refresh = 0.0
        self._next_proxy_ui_refresh = 0.0
        self.register_all_hotkeys()

        while dpg.is_dearpygui_running():
            now = time.monotonic()

            if now >= self._next_path_ui_refresh:
                self._next_path_ui_refresh = now + 0.15
                try:
                    if dpg.does_item_exist("json_path_input"):
                        self.update_json_path_display()
                except Exception:
                    pass

            if self.proxy and self.proxy.running and now >= self._next_proxy_ui_refresh:
                self._next_proxy_ui_refresh = now + 0.50
                try:
                    self._update_proxy_stats_ui()
                except Exception:
                    traceback.print_exc()

            if self._proxy_feedback_hide_at and now >= self._proxy_feedback_hide_at:
                self._proxy_feedback_hide_at = None
                try:
                    if dpg.does_item_exist("proxy_feedback"):
                        dpg.set_value("proxy_feedback", "")
                except Exception:
                    pass

            dpg.render_dearpygui_frame()
            time.sleep(1/60)  # Cap at 60 FPS to prevent CPU spin

        dpg.destroy_context()

    def path_update_loop(self):
        while dpg.is_dearpygui_running():
            try:
                if dpg.does_item_exist("json_path_input"):
                    self.update_json_path_display()
            except:
                pass
            time.sleep(0.15)
