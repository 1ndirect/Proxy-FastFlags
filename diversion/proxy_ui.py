"""Proxy window, certificate handling and Roblox patching."""

from pathlib import Path
import ssl
from cryptography import x509
from cryptography.x509.oid import NameOID
import subprocess
import dearpygui.dearpygui as dpg
import time
import json
import os
import requests
import threading
import shutil

from .cacert import _install_ca_into_roblox


class ProxyUIMixin:
    def create_proxy_window(self):
        with dpg.window(label="Network Capture", tag="proxy_window",
                        width=500, height=650, pos=[350, 100], show=False,
                        no_collapse=False, no_close=False):
            dpg.bind_item_theme("proxy_window", self.flag_browser_theme)
            
            # Network Capture status
            with dpg.group(horizontal=True):
                dpg.add_text("Network Capture:")
                dpg.add_text("Stopped", tag="proxy_status_text", color=self.get_feedback_color([255, 0, 0]))
            
            dpg.add_spacer(height=10)
            
            dpg.add_spacer(height=5)
            
            # Fallback DNS configuration
            dpg.add_text("Fallback DNS:")
            with dpg.group(horizontal=True):
                dpg.add_input_text(default_value=self.proxy_settings.get("fallback_dns", "1.1.1.1"),
                                 tag="proxy_fallback_dns_input",
                                 width=-120,
                                 callback=self._on_fallback_dns_changed)
                dpg.add_button(label="Use Default", callback=self._reset_fallback_dns, width=110)
            

            
            # File paths (auto-managed)
            dpg.add_text("CA Certificate:")
            ca_display = self.proxy_settings["ca_cert_path"] or "Auto-managed"
            dpg.add_input_text(default_value=ca_display, 
                             tag="ca_cert_path_display", 
                             readonly=True, 
                             width=-1)
            
            dpg.add_spacer(height=5)
            
            dpg.add_text("CA Key:")
            key_display = self.proxy_settings["ca_key_path"] or "Auto-managed"
            dpg.add_input_text(default_value=key_display, 
                             tag="ca_key_path_display", 
                             readonly=True, 
                             width=-1)
            
            dpg.add_spacer(height=10)
            dpg.add_separator()
            dpg.add_spacer(height=10)
            
            # Reset Certificate button (regenerate + reinstall everything)
            dpg.add_button(label="Reset Certificate", 
                          callback=self._reset_certificates, width=-1)
            dpg.add_text("", tag="cert_gen_feedback")

            
            dpg.add_spacer(height=10)
            dpg.add_separator()
            dpg.add_spacer(height=10)
            
            # Control buttons
            with dpg.group(horizontal=True):
                dpg.add_button(label="Start Capture", 
                             callback=self.toggle_proxy, 
                             tag="proxy_start_button",
                             width=120)
                dpg.add_button(label="Clear Logs", 
                             callback=self.clear_proxy_logs,
                             width=100)
            
            dpg.add_text("", tag="proxy_feedback")
            
            dpg.add_spacer(height=10)
            dpg.add_separator()
            dpg.add_spacer(height=10)
            
            # Statistics
            with dpg.group(horizontal=True):
                dpg.add_text("Intercepted:", tag="intercepted_count_text", color=self.get_feedback_color([0, 255, 0]))
                dpg.add_text("0", tag="intercepted_count")
                dpg.add_text("  |  ")
                dpg.add_text("Pass-through:", tag="passthrough_count_text")
                dpg.add_text("0", tag="passthrough_count")
            
            dpg.add_spacer(height=10)
            
            # Logs
            dpg.add_text("Request Logs:")
            with dpg.child_window(tag="proxy_logs_list", autosize_x=True, height=200):
                dpg.add_text("No logs yet", tag="no_logs_text")

    def _save_proxy_settings(self):
        """Save proxy settings to config.json"""
        try:
            config = {}
            if os.path.exists("config.json"):
                with open("config.json", "r", encoding="utf-8") as f:
                    config = json.load(f)
            config["roblox_cacert_path"] = self.proxy_settings.get("roblox_cacert_path", "")
            config["roblox_versions_dir"] = self.proxy_settings.get("roblox_versions_dir", "")
            config["ca_cert_path"] = self.proxy_settings.get("ca_cert_path", "")
            config["ca_key_path"] = self.proxy_settings.get("ca_key_path", "")
            config["fallback_dns"] = self.proxy_settings.get("fallback_dns", "1.1.1.1")
            with open("config.json", "w", encoding="utf-8") as f:
                json.dump(config, f, indent=4)
        except Exception as e:
            print(f"Error saving proxy settings: {e}")

    def _delete_all_diversion_certs_from_store(self):
        """Delete ALL Diversion/FlagBrowser certs from the Windows trusted root store.
        Returns (deleted_count, error_message_or_None)"""
        deleted_count = 0
        try:
            # Delete by CN "Diversion Root CA" to catch all old + current certs
            for _ in range(20):
                result = subprocess.run(
                    ['certutil', '-delstore', 'Root', 'Diversion Root CA'],
                    capture_output=True, text=True,
                    creationflags=subprocess.CREATE_NO_WINDOW
                )
                stdout_lower = result.stdout.lower()
                if result.returncode == 0 and ("deleted" in stdout_lower or "succeeded" in stdout_lower):
                    deleted_count += 1
                else:
                    break
            
            # Also try the old serial-based deletion if we have a current cert
            cert_path = self.proxy_settings.get("ca_cert_path", "")
            if cert_path and os.path.exists(cert_path):
                try:
                    with open(cert_path, 'rb') as f:
                        cert_data = f.read()
                    cert_obj = x509.load_pem_x509_certificate(cert_data)
                    serial_hex = format(cert_obj.serial_number, 'x')
                    for _ in range(20):
                        result = subprocess.run(
                            ['certutil', '-delstore', 'Root', serial_hex],
                            capture_output=True, text=True,
                            creationflags=subprocess.CREATE_NO_WINDOW
                        )
                        stdout_lower = result.stdout.lower()
                        if result.returncode == 0 and ("deleted" in stdout_lower or "succeeded" in stdout_lower):
                            deleted_count += 1
                        else:
                            break
                except:
                    pass
        except Exception as e:
            return deleted_count, str(e)
        
        return deleted_count, None

    def _kill_roblox(self):
        """Force-close all RobloxPlayerBeta.exe instances.
        Certificate changes while Roblox is running would cause TLS failures."""
        try:
            subprocess.run(
                ['taskkill', '/F', '/IM', 'RobloxPlayerBeta.exe'],
                capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW
            )
        except:
            pass

    def _find_roblox_version_folders(self):
        """Auto-detect all Roblox/Bloxstrap-fork version folders containing ssl/cacert.pem"""
        seen_paths = set()
        results = []
        
        # Collect all Versions directories to scan
        versions_dirs = []
        
        # 1. Default Roblox path
        default_versions = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Roblox', 'Versions')
        if os.path.exists(default_versions):
            versions_dirs.append(default_versions)
        
        # 2. User-selected Versions directory (supports Froststrap, Fishstrap, etc.)
        user_versions = self.proxy_settings.get("roblox_versions_dir", "")
        if user_versions and os.path.exists(user_versions):
            if os.path.normpath(user_versions) not in [os.path.normpath(d) for d in versions_dirs]:
                versions_dirs.append(user_versions)
        
        # 3. Backward compat: derive from old roblox_cacert_path
        user_cacert = self.proxy_settings.get("roblox_cacert_path", "")
        if user_cacert and os.path.exists(user_cacert):
            try:
                ssl_dir = os.path.dirname(user_cacert)
                version_dir = os.path.dirname(ssl_dir)
                derived_versions = os.path.dirname(version_dir)
                if os.path.basename(version_dir).startswith('version-') and os.path.exists(derived_versions):
                    if os.path.normpath(derived_versions) not in [os.path.normpath(d) for d in versions_dirs]:
                        versions_dirs.append(derived_versions)
            except:
                pass
        
        # Scan all Versions directories
        for versions_dir in versions_dirs:
            try:
                for entry in os.listdir(versions_dir):
                    full_path = os.path.join(versions_dir, entry)
                    norm = os.path.normpath(full_path)
                    if norm in seen_paths:
                        continue
                    if os.path.isdir(full_path) and entry.startswith('version-'):
                        cacert_path = os.path.join(full_path, 'ssl', 'cacert.pem')
                        if os.path.exists(cacert_path):
                            mtime = os.path.getmtime(full_path)
                            results.append((mtime, full_path, cacert_path, entry))
                            seen_paths.add(norm)
            except:
                pass
        
        results.sort(reverse=True)  # Newest first
        return results

    
    def _get_clean_original_cacert(self):
        """Get a clean original cacert.pem (without any FlagBrowser certs) from the best source"""
        source_path = None
        
        # Try user-selected Versions directory first - use the most recently modified version
        versions_dir = self.proxy_settings.get("roblox_versions_dir", "")
        if versions_dir and os.path.exists(versions_dir):
            version_folders = self._find_version_folders_in(versions_dir)
            if version_folders:
                # Sort by version folder mtime (newest first) to pick the freshest cacert.pem
                version_folders.sort(
                    key=lambda x: os.path.getmtime(os.path.dirname(os.path.dirname(x[0]))),
                    reverse=True
                )
                source_path = version_folders[0][0]
        
        # Fall back to auto-detect
        if not source_path:
            roblox_folders = self._find_roblox_version_folders()
            if roblox_folders:
                source_path = roblox_folders[0][2]  # cacert_path from newest version
        
        if not source_path:
            return None, "Could not find Roblox's cacert.pem. Select Versions folder first."
        
        try:
            with open(source_path, 'r', encoding='utf-8') as f:
                content = f.read().rstrip()
            
            # Strip any existing Diversion/FlagBrowser certs from the content
            clean = content
            idx = 0
            while idx < len(clean):
                begin = clean.find("-----BEGIN CERTIFICATE-----", idx)
                if begin == -1:
                    break
                end = clean.find("-----END CERTIFICATE-----", begin)
                if end == -1:
                    break
                end += len("-----END CERTIFICATE-----")
                
                cert_block = clean[begin:end]
                try:
                    cert_der = ssl.PEM_cert_to_DER_cert(cert_block)
                    cert_obj = x509.load_der_x509_certificate(cert_der)
                    
                    # Check org name (covers both old "FlagBrowser" and current "lumyna.cc")
                    org_attrs = cert_obj.subject.get_attributes_for_oid(NameOID.ORGANIZATION_NAME)
                    org_name = org_attrs[0].value if org_attrs else ""
                    
                    # Check common name for "Diversion Root CA"
                    cn_attrs = cert_obj.subject.get_attributes_for_oid(NameOID.COMMON_NAME)
                    cn_name = cn_attrs[0].value if cn_attrs else ""
                    
                    is_ours = (
                        (org_name and ("FlagBrowser" in org_name or "lumyna.cc" in org_name))
                        or ("Diversion" in cn_name)
                    )
                    
                    if is_ours:
                        remove_start = begin
                        if remove_start > 0 and clean[remove_start - 1] == '\n':
                            remove_start -= 1
                        clean = clean[:remove_start] + clean[end:]
                        continue
                except:
                    pass
                idx = end
            
            return clean.rstrip(), None
        except Exception as e:
            return None, f"Error reading cacert.pem: {e}"

    
    def _build_modified_cacert(self):
        """Build modified cacert.pem with our CA appended, save to Modifications/ssl/"""
        cert_path = self.proxy_settings.get("ca_cert_path", "")
        if not cert_path or not os.path.exists(cert_path):
            return False, "No CA certificate found. Generate one first."
        
        try:
            with open(cert_path, 'r', encoding='utf-8') as f:
                ca_content = f.read().strip()
        except Exception as e:
            return False, f"Error reading CA cert: {e}"
        
        original_content, error = self._get_clean_original_cacert()
        if original_content is None:
            return False, error
        
        # Build final: original + our CA
        modified = original_content + "\n" + ca_content + "\n"
        
        mods_ssl_dir = os.path.join(self.APP_DIR, "Modifications", "ssl")
        os.makedirs(mods_ssl_dir, exist_ok=True)
        mod_cacert_path = os.path.join(mods_ssl_dir, "cacert.pem")
        
        try:
            with open(mod_cacert_path, 'w', encoding='utf-8') as f:
                f.write(modified)
            return True, mod_cacert_path
        except PermissionError:
            return False, "Permission denied! Run as Admin."
        except Exception as e:
            return False, f"Error writing modifications: {e}"

    
    def _apply_modifications(self):
        """Apply Modifications/ssl/cacert.pem to all version folders in the selected Versions directory."""
        mod_cacert = os.path.join(self.APP_DIR, "Modifications", "ssl", "cacert.pem")
        if not os.path.exists(mod_cacert):
            return False, "No modifications to apply. Install CA to Roblox first."
        
        versions_dir = self.proxy_settings.get("roblox_versions_dir", "")
        applied = []
        errors = []
        
        if versions_dir and os.path.exists(versions_dir):
            # Apply to ALL version-*/ssl/cacert.pem in the selected Versions folder
            version_folders = self._find_version_folders_in(versions_dir)
            
            if not version_folders:
                return False, "No version folders found in selected Versions directory."
            
            for cacert_path, ver_name in version_folders:
                try:
                    shutil.copy2(mod_cacert, cacert_path)
                    applied.append(ver_name)
                except Exception as e:
                    errors.append(f"{ver_name}: {e}")
        else:
            # No custom path - fall back to auto-detected Roblox paths
            for _, folder_path, cacert_path, version_name in self._find_roblox_version_folders():
                try:
                    shutil.copy2(mod_cacert, cacert_path)
                    applied.append(version_name)
                except Exception as e:
                    errors.append(f"{version_name}: {e}")
        
        if applied:
            return True, f"Applied to {len(applied)} version(s)"
        if errors:
            return False, f"Failed to apply: {'; '.join(errors)}"
        return False, "No Roblox version folders found to apply to."

    
    def _find_version_folders_in(self, versions_dir):
        """Find all version-*/ssl/cacert.pem paths within a specific Versions directory.
        Returns list of (cacert_path, version_name) tuples."""
        results = []
        try:
            for entry in os.listdir(versions_dir):
                full_path = os.path.join(versions_dir, entry)
                if os.path.isdir(full_path) and entry.startswith('version-'):
                    cacert_path = os.path.join(full_path, 'ssl', 'cacert.pem')
                    if os.path.exists(cacert_path):
                        results.append((cacert_path, entry))
        except:
            pass
        return results

    def toggle_proxy(self, sender=None, app_data=None):
        """Start or stop network capture"""
        if not self.proxy.running:
            # Start capture
            ca_cert = self.proxy_settings["ca_cert_path"]
            ca_key = self.proxy_settings["ca_key_path"]
            # Always use the flag browser's JSON path
            json_path = self.JSON_PATH
            
            if not json_path or not os.path.exists(json_path):
                self.show_proxy_feedback("Please select a valid JSON file to serve!", [255, 0, 0])
                return
            
            # Check if CA cert is configured
            if not ca_cert or not ca_key or not os.path.exists(ca_cert) or not os.path.exists(ca_key):
                self.show_proxy_feedback("No CA certificate configured. Generate one first.", [255, 255, 0])
                return
            
            # Auto-inject CA into all Roblox installations before starting
            try:
                ca_pem = Path(ca_cert).read_text(encoding='utf-8')
                _install_ca_into_roblox(ca_pem)
            except Exception:
                pass
            
            fallback_dns = self.proxy_settings.get("fallback_dns", "1.1.1.1")
            success, message = self.proxy.start(443, json_path, ca_cert, ca_key, fallback_dns=fallback_dns)
            
            if success:
                dpg.set_value("proxy_status_text", "Active")
                dpg.configure_item("proxy_status_text", color=self.get_feedback_color([0, 255, 0]))
                dpg.set_item_label("proxy_start_button", "Stop Capture")
                self.show_proxy_feedback(message, [0, 255, 0])
                
                # Wire up cacert protection callback and reset state
                self.proxy.on_client_version_callback = self._on_client_version_passthrough
                self._cacert_protection_active = False
                self._cacert_protection_intercept_count = 0
                
                # Start updating stats
                self._start_proxy_stats_updater()
            else:
                self.show_proxy_feedback(message, [255, 0, 0])
        else:
            # Stop capture
            success, message = self.proxy.stop()
            
            if success:
                dpg.set_value("proxy_status_text", "Stopped")
                dpg.configure_item("proxy_status_text", color=self.get_feedback_color([255, 0, 0]))
                dpg.set_item_label("proxy_start_button", "Start Capture")
                self.show_proxy_feedback(message, [255, 0, 0])

    def _on_fallback_dns_changed(self, sender=None, app_data=None):
        """Update fallback DNS setting"""
        if app_data:
            self.proxy_settings["fallback_dns"] = app_data.strip()
            self._save_proxy_settings()

    
    def _reset_fallback_dns(self, sender=None, app_data=None):
        """Reset fallback DNS to default (1.1.1.1)"""
        self.proxy_settings["fallback_dns"] = "1.1.1.1"
        if dpg.does_item_exist("proxy_fallback_dns_input"):
            dpg.set_value("proxy_fallback_dns_input", "1.1.1.1")
        self._save_proxy_settings()

    def _on_client_version_passthrough(self):
        """Called from the proxy when a /client-version/ request passes through.
        Starts the cacert protection loop that continuously checks and reapplies
        the Diversion cert to all Roblox installations until 10 settings interceptions occur."""
        if self._cacert_protection_active:
            return  # Already running
        
        # Need CA cert to inject
        cert_path = self.proxy_settings.get("ca_cert_path", "")
        if not cert_path or not os.path.exists(cert_path):
            return
        
        # Record the interception count at the moment /client-version/ was seen
        self._cacert_protection_active = True
        self._cacert_protection_base_count = self.proxy.intercepted_count if self.proxy else 0
        
        def protection_loop():
            try:
                ca_pem = Path(cert_path).read_text(encoding='utf-8')
                while self._cacert_protection_active and self.proxy and self.proxy.running:
                    # Check if we've exceeded 10 interceptions since activation
                    current_intercepts = self.proxy.intercepted_count
                    since_activation = current_intercepts - self._cacert_protection_base_count
                    if since_activation >= 10:
                        self._cacert_protection_active = False
                        if self.proxy:
                            self.proxy.add_log("[SYSTEM] Cacert protection ended (10 interceptions reached)")
                        break
                    
                    # Re-inject CA into all Roblox installations (registry-based)
                    try:
                        _install_ca_into_roblox(ca_pem)
                    except:
                        pass
                    
                    time.sleep(0.5)  # Check every 0.5 seconds
            except:
                pass
            finally:
                self._cacert_protection_active = False
        
        thread = threading.Thread(target=protection_loop, daemon=True)
        thread.start()
        if self.proxy:
            self.proxy.add_log("[SYSTEM] Cacert protection started (watching all Roblox installations)")

    def _strip_our_certs_from_content(self, content):
        """Strip any Diversion/FlagBrowser certificates from cacert.pem content string."""
        clean = content
        idx = 0
        while idx < len(clean):
            begin = clean.find("-----BEGIN CERTIFICATE-----", idx)
            if begin == -1:
                break
            end = clean.find("-----END CERTIFICATE-----", begin)
            if end == -1:
                break
            end += len("-----END CERTIFICATE-----")
            
            cert_block = clean[begin:end]
            try:
                cert_der = ssl.PEM_cert_to_DER_cert(cert_block)
                cert_obj = x509.load_der_x509_certificate(cert_der)
                
                org_attrs = cert_obj.subject.get_attributes_for_oid(NameOID.ORGANIZATION_NAME)
                org_name = org_attrs[0].value if org_attrs else ""
                cn_attrs = cert_obj.subject.get_attributes_for_oid(NameOID.COMMON_NAME)
                cn_name = cn_attrs[0].value if cn_attrs else ""
                
                is_ours = (
                    (org_name and ("FlagBrowser" in org_name or "lumyna.cc" in org_name))
                    or ("Diversion" in cn_name)
                )
                
                if is_ours:
                    remove_start = begin
                    if remove_start > 0 and clean[remove_start - 1] == '\n':
                        remove_start -= 1
                    clean = clean[:remove_start] + clean[end:]
                    continue
            except:
                pass
            idx = end
        
        return clean.rstrip()

    def clear_proxy_logs(self, sender=None, app_data=None):
        """Clear proxy logs"""
        self.proxy.clear_logs()
        if dpg.does_item_exist("proxy_logs_list"):
            dpg.delete_item("proxy_logs_list", children_only=True)
            dpg.add_text("No logs yet", parent="proxy_logs_list", tag="no_logs_text")

    def _start_proxy_stats_updater(self):
        """Request an immediate refresh; do not start a DPG worker thread."""
        self._next_proxy_ui_refresh = 0.0
        self._last_rendered_proxy_logs = None

    def _update_proxy_stats_ui(self):
        """Run only from run(), on DearPyGui's main/render thread."""
        if not self.proxy or not self.proxy.running:
            return
        if not dpg.does_item_exist("proxy_window"):
            return

        if dpg.does_item_exist("intercepted_count"):
            dpg.set_value("intercepted_count", str(self.proxy.intercepted_count))
        if dpg.does_item_exist("passthrough_count"):
            dpg.set_value("passthrough_count", str(self.proxy.passthrough_count))

        logs = self.proxy.get_logs()
        display_logs = tuple(logs[-50:])
        if display_logs == self._last_rendered_proxy_logs:
            return
        self._last_rendered_proxy_logs = display_logs

        if not dpg.does_item_exist("proxy_logs_list"):
            return
        dpg.delete_item("proxy_logs_list", children_only=True)
        if not logs:
            dpg.add_text("No logs yet", parent="proxy_logs_list")
            return

        for log in reversed(display_logs):
            log_text = log if isinstance(log, str) else (
                f"[{log.get('timestamp','')}] {log.get('method','')} {log.get('url','')}"
            )
            if "[SETTINGS]" in log_text:
                color = self.get_feedback_color([0, 255, 0])
            elif "[GAMEJOIN]" in log_text:
                color = [80, 160, 255]
            elif "[HANDSHAKE_FAIL]" in log_text or "[ERROR]" in log_text or "Error" in log_text:
                color = self.get_feedback_color([255, 0, 0])
            elif "[SYSTEM]" in log_text:
                color = [255, 200, 50]
            else:
                color = [180, 180, 180]
            dpg.add_text(log_text, color=color, parent="proxy_logs_list")

    def toggle_zflag_channel(self, sender, app_data):
        """Toggle between normal and ZFlag channel URLs"""
        self.use_zflag_channel = app_data
        self._save_developer_options_config()
        
        # Save the preference to config
        try:
            with open("config.json", "r", encoding="utf-8") as f:
                config = json.load(f)
            config["use_zflag_channel"] = str(self.use_zflag_channel)
            with open("config.json", "w", encoding="utf-8") as f:
                json.dump(config, f, indent=4)
        except:
            pass
        
        # Fetch new settings from the selected URL
        url = self.ZFLAG_URL if self.use_zflag_channel else self.ROBLOX_SETTINGS_URL
        
        try:
            r = requests.get(url, verify=False, timeout=15)
            r.raise_for_status()
            data = r.json()
            new_settings = data.get("applicationSettings", {})
            
            # Update originalApplicationSettings with new channel values
            self.settings["originalApplicationSettings"] = new_settings.copy()
            
            # Rebuild applicationSettings: start with new channel's flags,
            # then overlay user-modified values (from flagOrder) on top.
            # This removes channel-exclusive unmodified flags from the list.
            flag_order = self.settings.get("flagOrder", [])
            disabled_flags = self.settings.get("disabledFlags", {})
            old_app_settings = self.settings.get("applicationSettings", {})
            
            # Start fresh with new channel flags
            new_app_settings = new_settings.copy()
            
            # Restore user-modified flags (flagOrder tracks what user touched)
            for flag in flag_order:
                if flag in old_app_settings:
                    # User had this enabled - keep the user's value
                    new_app_settings[flag] = old_app_settings[flag]
                # disabled flags stay in disabledFlags, no action needed
            
            self.settings["applicationSettings"] = new_app_settings
            
            # Save and refresh
            self.save_json()
            
            # Refresh ApplicationSettings window
            self.appsettings_flag_groups.clear()
            if dpg.does_item_exist("appsettings_list"):
                self.refresh_application_settings_list()
            
            # Refresh modified flags list
            self.update_enabled_flags_list()
            
            channel_name = "ZFlag" if self.use_zflag_channel else "default"
            self.show_feedback(f"Switched to {channel_name} channel successfully!", [0, 255, 0])
            
        except Exception as e:
            # Revert checkbox if fetch fails
            self.use_zflag_channel = not self.use_zflag_channel
            if dpg.does_item_exist("zflag_channel_checkbox"):
                dpg.set_value("zflag_channel_checkbox", self.use_zflag_channel)
            self.show_feedback(f"Failed to switch channel: {str(e)}", [255, 0, 0])
