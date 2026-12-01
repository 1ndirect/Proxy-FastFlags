"""JSON file selection, import and export."""

import dearpygui.dearpygui as dpg
import json
import os
import requests
import shutil
from tkinter import Tk
from tkinter import filedialog
import pyperclip


class ImportExportMixin:
    def import_latest_from_roblox(self, s, a):
        try:
            # Determine which URL to use based on ZFlag checkbox
            url = self.ZFLAG_URL if self.use_zflag_channel else self.ROBLOX_SETTINGS_URL
            
            r = requests.get(url, verify=False, timeout=15)
            r.raise_for_status()
            data = r.json()
            new_settings = data.get("applicationSettings", {})

            updated = 0
            added = 0
            original = self.settings.setdefault("originalApplicationSettings", {})
            app_settings = self.settings["applicationSettings"]
            disabled_flags = self.settings["disabledFlags"]

            for flag, new_value in new_settings.items():
                if flag in app_settings:
                    current_value = app_settings[flag]
                    location = "app"
                elif flag in disabled_flags:
                    current_value = disabled_flags[flag]
                    location = "disabled"
                else:
                    current_value = None
                    location = None

                if current_value is None:
                    app_settings[flag] = new_value
                    original[flag] = new_value
                    added += 1
                else:
                    orig_value = original.get(flag)
                    if str(current_value) == str(orig_value):
                        if location == "app":
                            app_settings[flag] = new_value
                        else:
                            disabled_flags[flag] = new_value
                        original[flag] = new_value
                        updated += 1

            self.save_json()
            self.update_enabled_flags_list()
            
            # Always clear cache and refresh the ApplicationSettings data, regardless of window state
            self.appsettings_flag_groups.clear()
            self.refresh_application_settings_list()
            
            self.show_feedback(f"Successfully added {added} new flags and refreshed {updated}.", [0, 255, 0])

        except Exception as e:
            self.show_feedback(f"Refresh failed: {str(e)}", [255, 0, 0])

    def show_clear_confirmation(self, s, a):
        if dpg.does_item_exist("clear_confirm_popup"):
            dpg.show_item("clear_confirm_popup")
            self.center_popup("clear_confirm_popup")
            return

        with dpg.window(label="Confirm Clear", modal=True, no_resize=True, no_close=True,
                        width=400, height=160, tag="clear_confirm_popup"):
            dpg.bind_item_theme("clear_confirm_popup", self.popup_theme)
            dpg.add_text("Are you sure you want to remove all modified flags?", wrap=370)
            dpg.add_spacer(height=20)
            with dpg.group(horizontal=True):
                dpg.add_spacer(width=85)
                dpg.add_button(label="Yes", width=80, callback=self.clear_all_fflags_confirmed)
                dpg.add_spacer(width=20)
                dpg.add_button(label="No", width=80, callback=lambda: dpg.delete_item("clear_confirm_popup"))
                dpg.add_spacer(width=80)
        self.center_popup("clear_confirm_popup")

    def select_json_file(self):
        was_visible = self.overlay_visible
        if was_visible:
            self.toggle_overlay()

        root = Tk()
        root.withdraw()
        file_path = filedialog.askopenfilename(filetypes=[("JSON files", "*.json")])
        root.destroy()

        if file_path:
            # Normalize paths for comparison
            file_path = os.path.abspath(file_path)
            file_path_dir = os.path.dirname(file_path)
            file_path_name = os.path.basename(file_path)
            base_name = os.path.splitext(file_path_name)[0]
            
            # Check reserved filenames (like config)
            reserved_lower = [name.lower() for name in self.RESERVED_FILENAMES]
            if base_name.lower() in reserved_lower:
                self.show_feedback(f"Cannot select reserved file: {base_name}", [255, 0, 0])
                if was_visible and not self.overlay_visible:
                    self.toggle_overlay()
                return
            
            # Get normalized paths for restricted directories
            app_dir = os.path.abspath(self.APP_DIR)
            presets_dir = os.path.abspath(self.presets_dir)
            custom_theme_dir = os.path.abspath(os.path.join(self.APP_DIR, "Custom theme"))
            temp_dir = os.path.abspath(".temp")
            current_json_path = os.path.abspath(self.JSON_PATH)
            
            # Check if the selected file is in a restricted directory
            # Allow if it's the currently used JSON file
            if file_path == current_json_path:
                pass  # Allow re-selecting the current file
            elif file_path_dir == presets_dir or file_path_dir.startswith(presets_dir + os.sep):
                self.show_feedback("Cannot select files from the presets folder!", [255, 0, 0])
                if was_visible and not self.overlay_visible:
                    self.toggle_overlay()
                return
            elif file_path_dir == custom_theme_dir or file_path_dir.startswith(custom_theme_dir + os.sep):
                self.show_feedback("Cannot select files from the Custom theme folder!", [255, 0, 0])
                if was_visible and not self.overlay_visible:
                    self.toggle_overlay()
                return
            elif file_path_dir == temp_dir or file_path_dir.startswith(temp_dir + os.sep):
                self.show_feedback("Cannot select files from the .temp folder!", [255, 0, 0])
                if was_visible and not self.overlay_visible:
                    self.toggle_overlay()
                return
            elif file_path_dir == app_dir and file_path_name.lower() == "config.json":
                self.show_feedback("Cannot select config.json!", [255, 0, 0])
                if was_visible and not self.overlay_visible:
                    self.toggle_overlay()
                return

            self.JSON_PATH = file_path
            
            # Save config properly
            try:
                with open("config.json", "r", encoding="utf-8") as f:
                    config = json.load(f)
                config["custom_json_path"] = self.JSON_PATH
                with open("config.json", "w", encoding="utf-8") as f:
                    json.dump(config, f, indent=4)
            except:
                pass
            
            self.load_json_data()
            self.update_enabled_flags_list()
            self.update_json_path_display()
            filename = os.path.basename(self.JSON_PATH)
            self.show_feedback(f"Selected {filename} successfully!", [0, 255, 0])
        else:
            self.show_feedback("Select File was cancelled.", [255, 0, 0])

        if was_visible and not self.overlay_visible:
            self.toggle_overlay()

    def toggle_always_on_top(self, s, a):
        self.ALWAYS_ON_TOP = a
        dpg.configure_viewport(0, always_on_top=a)
        
        # Save config properly
        try:
            with open("config.json", "r", encoding="utf-8") as f:
                config = json.load(f)
            config["always_on_top"] = a
            with open("config.json", "w", encoding="utf-8") as f:
                json.dump(config, f, indent=4)
        except:
            pass

    def show_rename_popup(self):
        if dpg.does_item_exist("rename_popup"):
            dpg.show_item("rename_popup")
            self.center_popup("rename_popup")
            return
        with dpg.window(label="Rename JSON File", modal=True, no_resize=True, no_close=True,
                        width=420, height=190, tag="rename_popup"):
            dpg.bind_item_theme("rename_popup", self.popup_theme)
            dpg.add_text("Enter new filename (without .json):")
            current_name = os.path.splitext(os.path.basename(self.JSON_PATH))[0]
            dpg.add_input_text(default_value=current_name, tag="rename_input", width=-1)
            with dpg.group(horizontal=True):
                dpg.add_button(label="Rename", callback=self.perform_rename)
                dpg.add_button(label="Cancel", callback=lambda: dpg.delete_item("rename_popup"))
            
            dpg.add_spacer(height=8)
            dpg.add_text("", tag="rename_feedback", color=[255, 0, 0])

        self.center_popup("rename_popup")

    def perform_rename(self):
        new_name = dpg.get_value("rename_input").strip()
        if not new_name:
            dpg.delete_item("rename_popup")
            return

        reserved_lower = [name.lower() for name in self.RESERVED_FILENAMES]
        if new_name.lower() in reserved_lower:
            self.show_rename_feedback(f"Cannot use reserved name: {new_name}", [255, 0, 0])
            return

        invalid_chars = r'\/:*?"<>|'
        if any(char in new_name for char in invalid_chars):
            self.show_rename_feedback(f"Invalid characters! Cannot use: {invalid_chars}", [255, 0, 0])
            return

        new_name += ".json"
        new_path = os.path.join(os.path.dirname(self.JSON_PATH), new_name)
        try:
            shutil.move(self.JSON_PATH, new_path)
            self.JSON_PATH = new_path
            with open("config.json", "w", encoding="utf-8") as f:
                json.dump({"custom_json_path": self.JSON_PATH, "always_on_top": self.ALWAYS_ON_TOP}, f)
            
            self.update_json_path_display()
            self.show_feedback(f"Renamed to {new_name} successfully!", [0, 255, 0])
            dpg.delete_item("rename_popup")
        except Exception as e:
            self.show_feedback(f"Rename failed: {e}", [255, 0, 0])
            dpg.delete_item("rename_popup")

    def show_json_import_popup(self):
        if dpg.does_item_exist("json_import_popup"):
            dpg.show_item("json_import_popup")
            self.center_popup("json_import_popup")
            return
        with dpg.window(label="Import JSON", modal=True, no_resize=True, no_close=True,
                        width=460, height=340, tag="json_import_popup"):
            dpg.bind_item_theme("json_import_popup", self.popup_theme)
            dpg.add_text("Paste JSON here:")
            dpg.add_input_text(multiline=True, width=-1, height=250, tag="json_input_text")
            with dpg.group(horizontal=True):
                dpg.add_button(label="Import", callback=self.import_json_from_input)
                dpg.add_button(label="Cancel", callback=lambda: dpg.delete_item("json_import_popup"))
        self.center_popup("json_import_popup")

    def import_json_from_input(self, s, a):
        content = dpg.get_value("json_input_text")
        try:
            data = json.loads(content)
            for k, v in data.items():
                if k in self.settings.get("disabledFlags", {}):
                    self.settings["disabledFlags"][k] = v
                else:
                    self.settings["applicationSettings"][k] = v
                if k not in self.settings.get("flagOrder", []):
                    self.settings.setdefault("flagOrder", []).append(k)
            self.save_json()
            self.update_enabled_flags_list()
            self.show_feedback("Import successful!", [0, 255, 0])
        except Exception as e:
            self.show_feedback(f"Import failed: {e}", [255, 0, 0])
        dpg.delete_item("json_import_popup")

    def export_json(self, s, a):
        try:
            export_data = {k: self.settings["applicationSettings"].get(k, self.settings["disabledFlags"].get(k, ""))
                           for k in self.settings.get("flagOrder", [])}
            pyperclip.copy(json.dumps(export_data, indent=4))
            self.show_feedback("Exported to clipboard!", [0, 255, 0])
        except Exception as e:
            self.show_feedback(f"Export failed: {e}", [255, 0, 0])
