"""Preset creation, editing, import/export."""

import dearpygui.dearpygui as dpg
import keyboard
import time
import json
import os
import threading
import shutil
import pyperclip
import ctypes.wintypes


class PresetsMixin:
    # ====================== PRESET LOGIC ======================
    def _get_preset_path(self, preset_name):
        """Generates a safe file path for a preset while preserving original case."""
        safe_name = "".join(c for c in preset_name if c.isalnum() or c in (' ', '.', '_', '-')).rstrip()
        if not safe_name:
            safe_name = "untitled_preset_" + str(int(time.time()))
        return os.path.join(self.presets_dir, f"{safe_name}.json")

    def _get_temp_path(self, preset_name):
        """Returns path for temporary editing file in hidden folder"""
        self._create_hidden_temp_folder()
        safe_name = "".join(c for c in preset_name if c.isalnum() or c in (' ', '.', '_', '-')).rstrip()
        if not safe_name:
            safe_name = "untitled_preset_" + str(int(time.time()))
        return os.path.join(".temp", f"{safe_name}_temp.json")

    def _create_hidden_temp_folder(self):
        """Create .temp folder and set it as hidden on Windows"""
        folder_path = ".temp"
        if not os.path.exists(folder_path):
            os.makedirs(folder_path)
        
        if os.name == 'nt':  # Windows
            try:
                # 0x02 = FILE_ATTRIBUTE_HIDDEN
                ctypes.windll.kernel32.SetFileAttributesW(folder_path, 0x02)
            except:
                pass  # Fail silently if hiding fails

    def create_preset(self, sender, app_data):
        """Creates a new flag preset from current settings."""
        preset_name = dpg.get_value("new_preset_name_input").strip()
        if not preset_name:
            self.show_create_preset_feedback("Preset name cannot be empty!", [255, 0, 0])
            return

        if len(preset_name) > 32:
            self.show_create_preset_feedback("Exceeded 32 character limit!", [255, 0, 0])
            return

        invalid_chars = r'\/:*?"<>|'
        if any(char in preset_name for char in invalid_chars):
            self.show_create_preset_feedback(f"Invalid characters! Cannot use: {invalid_chars}", [255, 0, 0])
            return

        preset_path = self._get_preset_path(preset_name)

        preset_data = {
            "flagOrder": [],
            "disabledFlags": self.settings.get("disabledFlags", {}).copy(),
            "keybinds": self.keybinds.copy()
        }

        flag_order = self.settings.get("flagOrder", [])
        app_settings = self.settings.get("applicationSettings", {})
        disabled = self.settings.get("disabledFlags", {})

        values_dict = {}
        for flag in flag_order:
            value = app_settings.get(flag, disabled.get(flag, ""))
            values_dict[flag] = value

        preset_data["flagOrder"] = [values_dict]

        if os.path.exists(preset_path):
            if dpg.does_item_exist("create_preset_window"):
                dpg.delete_item("create_preset_window")
            threading.Timer(0.05, lambda pn=preset_name, pd=preset_data: self.show_preset_overwrite_confirmation(pn, pd, is_import=False)).start()
            return

        try:
            with open(preset_path, "w", encoding="utf-8") as f:
                json.dump(preset_data, f, indent=4)
            self.show_feedback(f"Preset '{preset_name}' created successfully!", [0, 255, 0])
            dpg.configure_item("create_preset_window", show=False)
            dpg.set_value("new_preset_name_input", "")  # Clear input after successful create
            self.refresh_presets_list()
        except Exception as e:
            self.show_feedback(f"Error creating preset: {e}", [255, 0, 0])

    def show_create_preset_window(self):
        if dpg.does_item_exist("create_preset_window"):
            dpg.show_item("create_preset_window")
            self.center_popup("create_preset_window")
            return

        with dpg.window(label="Create New Preset", modal=True, no_resize=True, no_close=True,
                        width=320, height=160, tag="create_preset_window"):
            dpg.bind_item_theme("create_preset_window", self.popup_theme)
            dpg.add_text("Enter preset name:")
            dpg.add_input_text(default_value="", tag="new_preset_name_input", width=-1)
            with dpg.group(horizontal=True):
                dpg.add_button(label="Create", callback=self.create_preset)
                dpg.add_button(label="Cancel", callback=self.cancel_create_preset)
            dpg.add_spacer(height=8)
            dpg.add_text("", tag="create_preset_feedback", color=[255, 0, 0])

        self.center_popup("create_preset_window")

    def cancel_create_preset(self, sender=None, app_data=None):
        """Cancel button for create preset - now clears the input text"""
        if dpg.does_item_exist("create_preset_window"):
            dpg.set_value("new_preset_name_input", "")
            dpg.configure_item("create_preset_window", show=False)

    def load_preset(self, sender, app_data, preset_name):
        preset_path = self._get_preset_path(preset_name)
        try:
            with open(preset_path, "r", encoding="utf-8") as f:
                preset_data = json.load(f)

            # First: Clear only modified flags (same logic as Clear Flags button)
            original = self.settings.get("originalApplicationSettings", {})
            app_settings = self.settings["applicationSettings"]
            disabled_flags = self.settings["disabledFlags"]
            flag_order = list(self.settings.get("flagOrder", []))

            for flag in flag_order:
                if flag in original:
                    app_settings[flag] = original[flag]
                    disabled_flags.pop(flag, None)
                else:
                    app_settings.pop(flag, None)
                    disabled_flags.pop(flag, None)
            self.keybinds.clear()
            self.settings["flagOrder"] = []

            # Then: Load the preset
            # Load flagOrder (list containing ONE dict with all flag:value pairs)
            loaded_flag_order = preset_data.get("flagOrder", [])
            values_dict = {}
            if loaded_flag_order and isinstance(loaded_flag_order[0], dict):
                values_dict = loaded_flag_order[0]

            # First put ALL flags from the preset into applicationSettings
            for flag, value in values_dict.items():
                self.settings["applicationSettings"][flag] = value
                if flag not in self.settings["flagOrder"]:
                    self.settings["flagOrder"].append(flag)

            # Then apply disabledFlags on top
            disabled = preset_data.get("disabledFlags", {})
            for flag, value in disabled.items():
                self.settings["applicationSettings"].pop(flag, None)
                self.settings["disabledFlags"][flag] = value
                if flag not in self.settings["flagOrder"]:
                    self.settings["flagOrder"].append(flag)

            # Load keybinds
            self.keybinds = preset_data.get("keybinds", {}).copy()

            self.save_json()
            self.update_enabled_flags_list()
            # Update all ApplicationSettings UI for flags that were modified
            for flag in self.settings.get("flagOrder", []):
                self.update_appsettings_modified_indicator_cached(flag)
            self.register_all_hotkeys()
            self.show_feedback(f"Preset '{preset_name}' loaded successfully!", [0, 255, 0])
        except Exception as e:
            self.show_feedback(f"Failed to load preset: {e}", [255, 0, 0])

    def delete_preset(self, sender, app_data, preset_name):
        """Show confirmation before deleting a preset"""
        def show_confirmation():
            if dpg.does_item_exist("preset_delete_confirm_popup"):
                dpg.delete_item("preset_delete_confirm_popup")
            
            with dpg.window(label="Confirm Delete", modal=True, no_resize=True, no_close=True,
                            width=400, height=160, tag="preset_delete_confirm_popup"):
                dpg.bind_item_theme("preset_delete_confirm_popup", self.popup_theme)
                dpg.add_text(f"Are you sure you want to delete {preset_name}?", wrap=370)
                dpg.add_spacer(height=20)
                with dpg.group(horizontal=True):
                    dpg.add_spacer(width=85)
                    dpg.add_button(label="Yes", width=80, callback=lambda s, a: self.confirm_delete_preset(preset_name))
                    dpg.add_spacer(width=20)
                    dpg.add_button(label="No", width=80, callback=self.cancel_delete_preset)
            self.center_popup("preset_delete_confirm_popup")
        
        threading.Timer(0.05, show_confirmation).start()

    def confirm_delete_preset(self, preset_name):
        """Actually delete the preset after confirmation"""
        if dpg.does_item_exist("preset_delete_confirm_popup"):
            dpg.delete_item("preset_delete_confirm_popup")
        
        preset_path = self._get_preset_path(preset_name)
        try:
            if os.path.exists(preset_path):
                os.remove(preset_path)
                self.show_feedback(f"Preset '{preset_name}' deleted.", [0, 255, 0])
                self.refresh_presets_list()
            else:
                self.show_feedback(f"Preset '{preset_name}' not found.", [255, 0, 0])
        except Exception as e:
            self.show_feedback(f"Error deleting preset: {e}", [255, 0, 0])
        
        # Re-show the presets window
        if dpg.does_item_exist("presets_window"):
            dpg.configure_item("presets_window", show=True)

    def cancel_delete_preset(self, sender=None, app_data=None):
        """Cancel the delete operation"""
        if dpg.does_item_exist("preset_delete_confirm_popup"):
            dpg.delete_item("preset_delete_confirm_popup")
        
        # Re-show the presets window
        if dpg.does_item_exist("presets_window"):
            dpg.configure_item("presets_window", show=True)

    def edit_preset(self, sender, app_data, preset_name):
        preset_path = self._get_preset_path(preset_name)
        temp_path = self._get_temp_path(preset_name)

        try:
            # If temp file already exists (from previous "No" choice), use it. Otherwise create from original.
            if os.path.exists(temp_path):
                load_path = temp_path
            else:
                if os.path.exists(preset_path):
                    shutil.copy2(preset_path, temp_path)
                    load_path = temp_path
                else:
                    self.show_feedback("Preset file not found!", [255, 0, 0])
                    return

            # Load from the correct path
            with open(load_path, "r", encoding="utf-8") as f:
                self.preset_edit_data = json.load(f)

            self.current_editing_preset = preset_name

            if dpg.does_item_exist("preset_edit_window"):
                dpg.delete_item("preset_edit_window")

            with dpg.window(label=f"Edit Preset", modal=True, no_resize=True, no_close=True,
                            width=540, height=560, tag="preset_edit_window"):
                dpg.bind_item_theme("preset_edit_window", self.popup_theme)

                dpg.add_text(f"{preset_name}'s Flag List")

                with dpg.group(horizontal=True):
                    dpg.add_input_text(callback=self.update_preset_flags_search, width=-72, tag="preset_flags_search_input", hint="Search")
                    dpg.add_button(label="Add Flag", callback=self.show_add_flag_to_preset)

                with dpg.child_window(tag="preset_flags_list", autosize_x=True, height=-30):
                    self._rebuild_preset_flags_list()

                with dpg.group(horizontal=True, parent="preset_edit_window"):
                    dpg.add_button(label="Save", width=100, callback=self.show_preset_save_confirmation)
                    dpg.add_button(label="Cancel", width=100, callback=self.cancel_preset_edit)
                    dpg.add_spacer(width=92)
                    dpg.add_button(label="Rename Preset", width=100, callback=self.rename_preset, user_data=preset_name)
                    dpg.add_button(label="Export Preset", width=100, callback=self.export_current_preset)

            self.center_popup("preset_edit_window")

        except Exception as e:
            self.show_feedback(f"Failed to open preset for editing: {e}", [255, 0, 0])
            self._cleanup_temp_file(preset_name)

    def update_preset_flags_search(self, sender, app_data):
        if dpg.does_item_exist("preset_flags_list"):
            self._rebuild_preset_flags_list(app_data)

    def cancel_preset_edit(self, sender, app_data):
        """Cancel editing - delete temp file"""
        if self.current_editing_preset:
            self._cleanup_temp_file(self.current_editing_preset)
        
        if dpg.does_item_exist("preset_edit_window"):
            dpg.delete_item("preset_edit_window")
        
        self.current_editing_preset = None
        self.preset_edit_data = None

    def _cleanup_temp_file(self, preset_name):
        """Delete temporary file"""
        temp_path = self._get_temp_path(preset_name)
        try:
            if os.path.exists(temp_path):
                os.remove(temp_path)
        except:
            pass

    def _save_preset_edit_data(self):
        """Save current preset_edit_data to temp file (real-time update)"""
        if not self.current_editing_preset or not self.preset_edit_data:
            return
        temp_path = self._get_temp_path(self.current_editing_preset)
        try:
            with open(temp_path, "w", encoding="utf-8") as f:
                json.dump(self.preset_edit_data, f, indent=4)
        except:
            pass

    def _rebuild_preset_flags_list(self, query=""):
        if not dpg.does_item_exist("preset_flags_list"):
            return
        dpg.delete_item("preset_flags_list", children_only=True)

        q = query.lower().strip() if query else ""

        loaded_flag_order = self.preset_edit_data.get("flagOrder", [])
        values_dict = {}
        if loaded_flag_order and isinstance(loaded_flag_order[0], dict):
            values_dict = loaded_flag_order[0]
        disabled = self.preset_edit_data.get("disabledFlags", {})
        keybinds = self.preset_edit_data.get("keybinds", {})

        for flag, val in values_dict.items():
            if q and q not in flag.lower():
                continue

            enabled = flag not in disabled
            kb = keybinds.get(flag, "none")

            with dpg.group(parent="preset_flags_list"):
                dpg.add_input_text(default_value=f"{flag}: {val}", readonly=True, width=-1, tag=f"preset_flag_label_{flag}")
                
                with dpg.group(horizontal=True):
                    self.create_edit_widget_for_preset_flag(flag, dpg.last_item())
                    dpg.add_button(label="Update Value", callback=self.update_preset_flag_value, user_data=flag)
                
                with dpg.group(horizontal=True):
                    dpg.add_checkbox(label="Enabled", default_value=enabled, 
                                     tag=f"preset_enabled_{flag}",
                                     callback=self.toggle_preset_enabled,
                                     user_data=flag)
                    dpg.add_button(label="Remove", callback=self.remove_preset_flag, user_data=flag)
                    dpg.add_button(label=f"Keybind: {kb}", callback=self.set_preset_keybind,
                                   user_data=flag, tag=f"preset_keybind_button_{flag}")
                    dpg.add_button(label="X", callback=self.clear_preset_keybind, user_data=flag, width=25,
                                   tag=f"preset_clear_keybind_button_{flag}", show=kb != "none")

            dpg.add_spacer(height=10, parent="preset_flags_list")

    def show_add_flag_to_preset(self, sender=None, app_data=None):
        """Closes edit preset, delays, then opens Available Flags list popup"""
        if dpg.does_item_exist("preset_edit_window"):
            dpg.delete_item("preset_edit_window")

        def open_add_flag_popup():
            if dpg.does_item_exist("add_flag_to_preset_popup"):
                dpg.delete_item("add_flag_to_preset_popup")

            with dpg.window(label="Add Flag", modal=True, no_resize=True, no_close=True,
                            width=420, height=520, tag="add_flag_to_preset_popup"):
                dpg.bind_item_theme("add_flag_to_preset_popup", self.popup_theme)

                dpg.add_text("Available Flags")
                dpg.add_input_text(callback=self.update_add_flag_search, width=-1, tag="add_flag_search_input", hint="Search")

                with dpg.child_window(tag="add_flag_available_list", height=380, autosize_x=True):
                    self._populate_add_flag_list("")

                with dpg.group(horizontal=True):
                    dpg.add_button(label="Cancel", callback=self.cancel_add_flag_popup)

            # Center after the window is fully built
            self.center_popup("add_flag_to_preset_popup")

        threading.Timer(0.05, open_add_flag_popup).start()

    def update_add_flag_search(self, sender, app_data):
        if dpg.does_item_exist("add_flag_available_list"):
            self._populate_add_flag_list(app_data)

    def _populate_add_flag_list(self, query=""):
        if not dpg.does_item_exist("add_flag_available_list"):
            return

        dpg.lock_mutex()
        try:
            dpg.delete_item("add_flag_available_list", children_only=True)

            q = query.lower().strip()
            current_flags = set()
            if self.preset_edit_data and self.preset_edit_data.get("flagOrder"):
                if isinstance(self.preset_edit_data["flagOrder"][0], dict):
                    current_flags = set(self.preset_edit_data["flagOrder"][0].keys())

            for flag in self.flags_list:
                if q in flag.lower() and flag not in current_flags:
                    dpg.add_button(label=flag, parent="add_flag_available_list",
                                   callback=self.select_flag_for_preset_add, user_data=flag)
        finally:
            dpg.unlock_mutex()

    def select_flag_for_preset_add(self, sender, app_data, flag):
        self.selected_flag_for_preset_add = flag

        # Close the available flags popup
        if dpg.does_item_exist("add_flag_to_preset_popup"):
            dpg.delete_item("add_flag_to_preset_popup")

        # Delay then open value setter
        def open_value_setter():
            if dpg.does_item_exist("preset_add_value_window"):
                dpg.delete_item("preset_add_value_window")

            with dpg.window(label=f"Selected Flag", modal=True, no_resize=True, no_close=True,
                            width=380, height=180, tag="preset_add_value_window"):
                dpg.bind_item_theme("preset_add_value_window", self.popup_theme)

                dpg.add_text(f"Flag: {flag}")

                # Determine initial value: from temp preset if exists, else from original settings
                values_dict = {}
                if self.preset_edit_data and self.preset_edit_data.get("flagOrder") and isinstance(self.preset_edit_data["flagOrder"][0], dict):
                    values_dict = self.preset_edit_data["flagOrder"][0]
                initial_val = values_dict.get(flag, "")

                if not initial_val:
                    initial_val = self.settings.get("originalApplicationSettings", {}).get(flag, "")

                if self.should_use_boolean_widget(flag):
                    bool_val = str(initial_val).lower() in ("true", "1")
                    dpg.add_button(label="True" if bool_val else "False", 
                                   tag="preset_add_bool_button", width=-1,
                                   callback=self.toggle_preset_add_bool_value)
                else:
                    dpg.add_input_text(default_value=str(initial_val), tag="preset_add_value_input", width=-1, hint="Value")

                with dpg.group(horizontal=True):
                    dpg.add_button(label="Set Value", callback=self.confirm_add_flag_to_preset)
                    dpg.add_button(label="Cancel", callback=self.cancel_preset_add_value)

            self.center_popup("preset_add_value_window")

        threading.Timer(0.05, open_value_setter).start()

    def toggle_preset_add_bool_value(self, sender, app_data):
        if dpg.does_item_exist("preset_add_bool_button"):
            current = dpg.get_item_label("preset_add_bool_button")
            dpg.set_item_label("preset_add_bool_button", "True" if current == "False" else "False")

    def cancel_preset_add_value(self, sender=None, app_data=None):
        if dpg.does_item_exist("preset_add_value_window"):
            dpg.delete_item("preset_add_value_window")
        # Re-open Add Flag popup (with available flags list) instead of Edit Preset
        def reopen_add_flag_popup():
            if self.current_editing_preset:
                self.show_add_flag_to_preset()
        threading.Timer(0.05, reopen_add_flag_popup).start()

    def confirm_add_flag_to_preset(self, sender=None, app_data=None):
        if not self.selected_flag_for_preset_add or not self.preset_edit_data:
            self.cancel_preset_add_value()
            return

        flag = self.selected_flag_for_preset_add

        if self.should_use_boolean_widget(flag) and dpg.does_item_exist("preset_add_bool_button"):
            new_val = dpg.get_item_label("preset_add_bool_button")
        elif dpg.does_item_exist("preset_add_value_input"):
            new_val = dpg.get_value("preset_add_value_input")
        else:
            new_val = ""

        if not new_val:
            new_val = "False" if self.should_use_boolean_widget(flag) else ""

        # Add to values_dict in flagOrder
        if self.preset_edit_data.get("flagOrder") and isinstance(self.preset_edit_data["flagOrder"][0], dict):
            values_dict = self.preset_edit_data["flagOrder"][0]
            values_dict[flag] = new_val
        else:
            self.preset_edit_data.setdefault("flagOrder", [{}])[0][flag] = new_val

        # Ensure it's not in disabledFlags initially
        self.preset_edit_data.setdefault("disabledFlags", {}).pop(flag, None)

        self._save_preset_edit_data()

        if dpg.does_item_exist("preset_add_value_window"):
            dpg.delete_item("preset_add_value_window")

        # Delay then re-open the edit preset window
        def reopen_edit_preset():
            if self.current_editing_preset:
                self.edit_preset(None, None, self.current_editing_preset)
        threading.Timer(0.05, reopen_edit_preset).start()

    def cancel_add_flag_popup(self, sender=None, app_data=None):
        if dpg.does_item_exist("add_flag_to_preset_popup"):
            dpg.delete_item("add_flag_to_preset_popup")
        # Re-open edit preset
        def reopen_edit():
            if self.current_editing_preset:
                self.edit_preset(None, None, self.current_editing_preset)
        threading.Timer(0.05, reopen_edit).start()

    def create_edit_widget_for_preset_flag(self, flag, parent):
        dpg.lock_mutex()
        try:
            values_dict = {}
            if self.preset_edit_data and self.preset_edit_data.get("flagOrder") and isinstance(self.preset_edit_data["flagOrder"][0], dict):
                values_dict = self.preset_edit_data["flagOrder"][0]
            val = values_dict.get(flag, "")

            if flag.startswith(("DFFlag", "FFlag", "SFFlag")):
                bool_val = str(val).lower() in ("true", "1")
                dpg.add_button(label="True" if bool_val else "False", 
                              tag=f"preset_bool_button_{flag}", 
                              width=-130,
                              callback=self.toggle_preset_bool_value, 
                              user_data=flag,
                              parent=parent)
            else:
                dpg.add_input_text(tag=f"preset_value_input_{flag}", 
                                  default_value="", 
                                  width=-130, 
                                  hint="New Value",
                                  parent=parent)
        finally:
            dpg.unlock_mutex()

    def toggle_preset_bool_value(self, sender, app_data, flag):
        if dpg.does_item_exist(f"preset_bool_button_{flag}"):
            current = dpg.get_item_label(f"preset_bool_button_{flag}")
            dpg.set_item_label(f"preset_bool_button_{flag}", "True" if current == "False" else "False")
        self._save_preset_edit_data()

    def toggle_preset_enabled(self, sender, app_data, flag):
        if not self.preset_edit_data or not self.current_editing_preset:
            return
        disabled = self.preset_edit_data.get("disabledFlags", {})

        if app_data:
            disabled.pop(flag, None)
        else:
            values_dict = {}
            if self.preset_edit_data.get("flagOrder") and isinstance(self.preset_edit_data["flagOrder"][0], dict):
                values_dict = self.preset_edit_data["flagOrder"][0]
            value = values_dict.get(flag, "")
            if value:
                disabled[flag] = value

        self._save_preset_edit_data()

    def update_preset_flag_value(self, sender, app_data, flag):
        if not self.preset_edit_data or not self.current_editing_preset:
            return

        disabled = self.preset_edit_data.get("disabledFlags", {})

        if dpg.does_item_exist(f"preset_bool_button_{flag}"):
            new_val = dpg.get_item_label(f"preset_bool_button_{flag}")
        else:
            new_val = dpg.get_value(f"preset_value_input_{flag}")

        if new_val is not None and str(new_val).strip() != "":
            if self.preset_edit_data.get("flagOrder") and isinstance(self.preset_edit_data["flagOrder"][0], dict):
                values_dict = self.preset_edit_data["flagOrder"][0]
                values_dict[flag] = new_val
            else:
                self.preset_edit_data.setdefault("flagOrder", [{}])[0][flag] = new_val

            if flag in disabled:
                disabled[flag] = new_val

            dpg.set_value(f"preset_flag_label_{flag}", f"{flag}: {new_val}")

            if dpg.does_item_exist(f"preset_value_input_{flag}"):
                dpg.set_value(f"preset_value_input_{flag}", "")

        self._save_preset_edit_data()

    def remove_preset_flag(self, sender, app_data, flag):
        if not self.preset_edit_data or not self.current_editing_preset:
            return

        dpg.lock_mutex()
        try:
            if self.preset_edit_data.get("flagOrder") and isinstance(self.preset_edit_data["flagOrder"][0], dict):
                values_dict = self.preset_edit_data["flagOrder"][0]
                values_dict.pop(flag, None)

            self.preset_edit_data.pop(flag, None)
            self.preset_edit_data.get("disabledFlags", {}).pop(flag, None)
            self.preset_edit_data.get("keybinds", {}).pop(flag, None)
        finally:
            dpg.unlock_mutex()

        self._save_preset_edit_data()
        self._rebuild_preset_flags_list()

    def set_preset_keybind(self, sender, app_data, flag):
        if self.is_setting_keybind or self.is_setting_preset_keybind:
            return
        self.is_setting_preset_keybind = True
        self.preset_keybind_being_set = flag
        dpg.configure_item(f"preset_keybind_button_{flag}", label="Keybind: waiting for input...")

        # Temporarily disable all main hotkeys while capturing preset keybind
        self.unregister_all_hotkeys()

        def capture_key():
            try:
                modifiers = []
                main_key = None
                while True:
                    event = keyboard.read_event(suppress=False)
                    if event.event_type == keyboard.KEY_DOWN:
                        key = event.name.upper()
                        if key in ["CTRL", "CONTROL", "SHIFT", "ALT"]:
                            if key == "CONTROL":
                                key = "CTRL"
                            if key not in modifiers:
                                modifiers.append(key)
                        else:
                            main_key = key
                            break
                keybind_str = " + ".join(sorted(modifiers) + [main_key]) if modifiers else main_key
                
                keybinds = self.preset_edit_data.get("keybinds", {})
                keybinds[flag] = keybind_str
                
                dpg.configure_item(f"preset_keybind_button_{flag}", label=f"Keybind: {keybind_str}")
                dpg.configure_item(f"preset_clear_keybind_button_{flag}", show=True)
                self._save_preset_edit_data()
            finally:
                self.is_setting_preset_keybind = False
                self.preset_keybind_being_set = None
                # Re-enable main hotkeys after capture is done
                self.register_all_hotkeys()

        threading.Thread(target=capture_key, daemon=True).start()

    def clear_preset_keybind(self, sender, app_data, flag):
        keybinds = self.preset_edit_data.get("keybinds", {})
        keybinds.pop(flag, None)
        dpg.configure_item(f"preset_keybind_button_{flag}", label="Keybind: none")
        dpg.configure_item(f"preset_clear_keybind_button_{flag}", show=False)
        self._save_preset_edit_data()

    def unregister_all_hotkeys(self):
        """Only used internally to clear hotkeys during preset keybind capture"""
        for handler in list(self.hotkey_handlers.values()):
            try:
                keyboard.unhook(handler)
            except:
                try:
                    keyboard.remove_hotkey(handler)
                except:
                    pass
        self.hotkey_handlers.clear()

    def show_preset_save_confirmation(self, sender=None, app_data=None):
        current_preset = self.current_editing_preset
        current_data = self.preset_edit_data

        if dpg.does_item_exist("preset_edit_window"):
            dpg.delete_item("preset_edit_window")

        def show_confirmation():
            if dpg.does_item_exist("preset_save_confirm_popup"):
                dpg.delete_item("preset_save_confirm_popup")

            with dpg.window(label="Confirm Save", modal=True, no_resize=True, no_close=True,
                            width=400, height=160, tag="preset_save_confirm_popup"):
                dpg.bind_item_theme("preset_save_confirm_popup", self.popup_theme)
                dpg.add_text("Are you sure you want to save the changes to this preset?", wrap=370)
                dpg.add_spacer(height=20)
                with dpg.group(horizontal=True):
                    dpg.add_spacer(width=85)
                    dpg.add_button(label="Yes", width=80, callback=lambda s, a: self.save_preset_changes(current_preset, current_data))
                    dpg.add_spacer(width=20)
                    dpg.add_button(label="No", width=80, callback=self.cancel_preset_save)
            self.center_popup("preset_save_confirm_popup")

        threading.Timer(0.05, show_confirmation).start()

    def save_preset_changes(self, preset_name, preset_data):
        if not preset_name or not preset_data:
            if dpg.does_item_exist("preset_save_confirm_popup"):
                dpg.delete_item("preset_save_confirm_popup")
            return

        preset_path = self._get_preset_path(preset_name)
        try:
            with open(preset_path, "w", encoding="utf-8") as f:
                json.dump(preset_data, f, indent=4)
            
            self._cleanup_temp_file(preset_name)

            self.show_feedback(f"Preset '{preset_name}' saved successfully!", [0, 255, 0])
        except Exception as e:
            self.show_feedback(f"Failed to save preset: {e}", [255, 0, 0])

        if dpg.does_item_exist("preset_save_confirm_popup"):
            dpg.delete_item("preset_save_confirm_popup")
        
        self.current_editing_preset = None
        self.preset_edit_data = None

    def cancel_preset_save(self, sender, app_data):
        """Closes confirmation and reopens the edit window with small delay"""
        if dpg.does_item_exist("preset_save_confirm_popup"):
            dpg.delete_item("preset_save_confirm_popup")

        if self.current_editing_preset and self.preset_edit_data:
            def reopen_edit():
                self.edit_preset(None, None, self.current_editing_preset)
            threading.Timer(0.05, reopen_edit).start()

    def export_current_preset(self, sender=None, app_data=None):
        """Exports the main preset file (not temp) by copying its content to clipboard"""
        if not self.current_editing_preset:
            self.show_feedback("No preset is currently being edited!", [255, 0, 0])
            return

        preset_path = self._get_preset_path(self.current_editing_preset)
        temp_path = self._get_temp_path(self.current_editing_preset)

        try:
            if not os.path.exists(preset_path):
                self.show_feedback(f"Preset file not found!", [255, 0, 0])
                return

            # Check if temp file exists and has different content
            if os.path.exists(temp_path):
                with open(preset_path, "r", encoding="utf-8") as f:
                    main_content = f.read()
                with open(temp_path, "r", encoding="utf-8") as f:
                    temp_content = f.read()

                if main_content != temp_content:
                    if dpg.does_item_exist("preset_edit_window"):
                        dpg.delete_item("preset_edit_window")
                    threading.Timer(0.05, lambda pn=self.current_editing_preset: self.show_export_unsaved_confirmation(pn)).start()
                    return

            # No unsaved changes or no temp file - export directly
            with open(preset_path, "r", encoding="utf-8") as f:
                content = f.read()
            pyperclip.copy(content)
            self.show_feedback(f"Preset '{self.current_editing_preset}' exported to clipboard!", [0, 255, 0])

        except Exception as e:
            self.show_feedback(f"Export failed: {e}", [255, 0, 0])

    def show_export_unsaved_confirmation(self, preset_name):
        if dpg.does_item_exist("preset_export_unsaved_popup"):
            dpg.delete_item("preset_export_unsaved_popup")

        with dpg.window(label="Unsaved Changes", modal=True, no_resize=True, no_close=True,
                        width=400, height=160, tag="preset_export_unsaved_popup"):
            dpg.bind_item_theme("preset_export_unsaved_popup", self.popup_theme)
            dpg.add_text(f"Unsaved changes detected. If you export now, you'll export an unedited version of {preset_name}'s .json content. Export anyway?", wrap=370)
            dpg.add_spacer(height=20)
            with dpg.group(horizontal=True):
                dpg.add_spacer(width=85)
                dpg.add_button(label="Yes", width=80, callback=lambda s, a: self.confirm_export_unsaved(preset_name))
                dpg.add_spacer(width=20)
                dpg.add_button(label="No", width=80, callback=self.cancel_export_unsaved)
                dpg.add_spacer(width=80)
        self.center_popup("preset_export_unsaved_popup")

    def confirm_export_unsaved(self, preset_name):
        if dpg.does_item_exist("preset_export_unsaved_popup"):
            dpg.delete_item("preset_export_unsaved_popup")

        preset_path = self._get_preset_path(preset_name)
        try:
            if os.path.exists(preset_path):
                with open(preset_path, "r", encoding="utf-8") as f:
                    content = f.read()
                pyperclip.copy(content)
                self.show_feedback(f"Preset '{preset_name}' exported to clipboard!", [0, 255, 0])
            else:
                self.show_feedback(f"Preset file not found!", [255, 0, 0])
        except Exception as e:
            self.show_feedback(f"Export failed: {e}", [255, 0, 0])

        # Re-open edit preset window after successful export
        if self.current_editing_preset == preset_name:
            def reopen_edit():
                self.edit_preset(None, None, preset_name)
            threading.Timer(0.05, reopen_edit).start()

    def cancel_export_unsaved(self, sender=None, app_data=None):
        if dpg.does_item_exist("preset_export_unsaved_popup"):
            dpg.delete_item("preset_export_unsaved_popup")

        # Re-open edit preset window with small delay
        if self.current_editing_preset:
            def reopen_edit():
                self.edit_preset(None, None, self.current_editing_preset)
            threading.Timer(0.05, reopen_edit).start()

    def refresh_presets_list(self):
        if not dpg.does_item_exist("presets_list_child"):
            return
        dpg.delete_item("presets_list_child", children_only=True)

        preset_files = [f for f in os.listdir(self.presets_dir) if f.endswith('.json')]
        if not preset_files:
            dpg.add_text("No presets found.", parent="presets_list_child")
            return

        for filename in preset_files:
            preset_name = os.path.splitext(filename)[0]
            with dpg.group(horizontal=True, parent="presets_list_child"):
                dpg.add_input_text(default_value=preset_name, readonly=True, width=-146, tag=f"preset_name_input_{preset_name}")
                dpg.add_button(label="Load", callback=self.load_preset, user_data=preset_name)
                dpg.add_button(label="Edit", callback=self.edit_preset, user_data=preset_name)
                dpg.add_button(label="Delete", callback=self.delete_preset, user_data=preset_name)
            dpg.add_separator(parent="presets_list_child")

    def show_import_preset_popup(self):
        if dpg.does_item_exist("import_preset_popup"):
            dpg.show_item("import_preset_popup")
            self.center_popup("import_preset_popup")
            return
        with dpg.window(label="Import Preset", modal=True, no_resize=True, no_close=True,
                        width=460, height=340, tag="import_preset_popup"):
            dpg.bind_item_theme("import_preset_popup", self.popup_theme)
            dpg.add_text("Paste Preset JSON here:")
            dpg.add_input_text(multiline=True, width=-1, height=250, tag="preset_import_text")
            with dpg.group(horizontal=True):
                dpg.add_button(label="Import", callback=self.import_preset_from_input)
                dpg.add_button(label="Cancel", callback=lambda: dpg.delete_item("import_preset_popup"))
        self.center_popup("import_preset_popup")

    def import_preset_from_input(self, sender, app_data):
        content = dpg.get_value("preset_import_text")
        try:
            data = json.loads(content)
            self.imported_preset_data = data
            if dpg.does_item_exist("import_preset_popup"):
                dpg.delete_item("import_preset_popup")
            threading.Timer(0.05, self.show_preset_name_popup_for_import).start()
        except Exception as e:
            self.show_feedback(f"Failed to parse preset JSON: {str(e)}", [255, 0, 0])

    def show_preset_name_popup_for_import(self):
        if dpg.does_item_exist("preset_name_popup"):
            dpg.show_item("preset_name_popup")
            self.center_popup("preset_name_popup")
            return

        with dpg.window(label="Import Preset", modal=True, no_resize=True, no_close=True,
                        width=320, height=160, tag="preset_name_popup"):
            dpg.bind_item_theme("preset_name_popup", self.popup_theme)
            dpg.add_text("Enter preset name:")
            dpg.add_input_text(default_value="", tag="import_preset_name_input", width=-1)
            with dpg.group(horizontal=True):
                dpg.add_button(label="Create", callback=self.create_preset_from_import)
                dpg.add_button(label="Cancel", callback=self.cancel_preset_name_for_import)
            dpg.add_spacer(height=8)
            dpg.add_text("", tag="import_preset_name_feedback", color=[255, 0, 0])

        self.center_popup("preset_name_popup")

    def create_preset_from_import(self, sender=None, app_data=None):
        preset_name = dpg.get_value("import_preset_name_input").strip()
        if not preset_name:
            self.show_import_preset_name_feedback("Preset name cannot be empty!", [255, 0, 0])
            return

        if len(preset_name) > 32:
            self.show_import_preset_name_feedback("Exceeded 32 character limit!", [255, 0, 0])
            return

        invalid_chars = r'\/:*?"<>|'
        if any(char in preset_name for char in invalid_chars):
            self.show_import_preset_name_feedback(f"Invalid characters! Cannot use: {invalid_chars}", [255, 0, 0])
            return

        preset_path = self._get_preset_path(preset_name)
        if os.path.exists(preset_path):
            if dpg.does_item_exist("preset_name_popup"):
                dpg.delete_item("preset_name_popup")
            threading.Timer(0.05, lambda pn=preset_name, pd=self.imported_preset_data: self.show_preset_overwrite_confirmation(pn, pd, is_import=True)).start()
            return

        try:
            with open(preset_path, "w", encoding="utf-8") as f:
                json.dump(self.imported_preset_data, f, indent=4)
            self.show_feedback(f"Preset '{preset_name}' imported successfully!", [0, 255, 0])
            dpg.set_value("import_preset_name_input", "")  # Clear input after successful import
        except Exception as e:
            self.show_feedback(f"Error creating preset: {e}", [255, 0, 0])

        if dpg.does_item_exist("preset_name_popup"):
            dpg.delete_item("preset_name_popup")
        self.imported_preset_data = None
        self.refresh_presets_list()

    def cancel_preset_name_for_import(self, sender, app_data):
        if dpg.does_item_exist("preset_name_popup"):
            dpg.delete_item("preset_name_popup")
        threading.Timer(0.05, self.show_import_preset_popup).start()

    def show_preset_overwrite_confirmation(self, preset_name, preset_data, is_import=False):
        self.overwrite_preset_name = preset_name
        self.overwrite_preset_data = preset_data
        self.overwrite_is_import = is_import

        if dpg.does_item_exist("preset_overwrite_popup"):
            dpg.delete_item("preset_overwrite_popup")

        with dpg.window(label="Confirm Overwrite", modal=True, no_resize=True, no_close=True,
                        width=400, height=160, tag="preset_overwrite_popup"):
            dpg.bind_item_theme("preset_overwrite_popup", self.popup_theme)
            dpg.add_text(f"There's already a preset named {preset_name}. Overwrite it?", wrap=370)
            dpg.add_spacer(height=20)
            with dpg.group(horizontal=True):
                dpg.add_spacer(width=85)
                dpg.add_button(label="Yes", width=80, callback=self.confirm_overwrite_preset)
                dpg.add_spacer(width=20)
                dpg.add_button(label="No", width=80, callback=self.cancel_overwrite_preset)
                dpg.add_spacer(width=80)
        self.center_popup("preset_overwrite_popup")

    def confirm_overwrite_preset(self, sender=None, app_data=None):
        if not self.overwrite_preset_name or not self.overwrite_preset_data:
            if dpg.does_item_exist("preset_overwrite_popup"):
                dpg.delete_item("preset_overwrite_popup")
            return

        preset_path = self._get_preset_path(self.overwrite_preset_name)
        try:
            with open(preset_path, "w", encoding="utf-8") as f:
                json.dump(self.overwrite_preset_data, f, indent=4)
            self.show_feedback(f"Preset '{self.overwrite_preset_name}' overwritten successfully!", [0, 255, 0])
        except Exception as e:
            self.show_feedback(f"Failed to overwrite preset: {e}", [255, 0, 0])

        if dpg.does_item_exist("preset_overwrite_popup"):
            dpg.delete_item("preset_overwrite_popup")

        self.refresh_presets_list()
        self.overwrite_preset_name = None
        self.overwrite_preset_data = None
        self.overwrite_is_import = False

    def cancel_overwrite_preset(self, sender, app_data):
        if dpg.does_item_exist("preset_overwrite_popup"):
            dpg.delete_item("preset_overwrite_popup")

        if self.overwrite_is_import:
            threading.Timer(0.05, self.show_preset_name_popup_for_import).start()
        else:
            threading.Timer(0.05, self.show_create_preset_window).start()

        self.overwrite_preset_name = None
        self.overwrite_preset_data = None
        self.overwrite_is_import = False

    # ====================== RENAME PRESET LOGIC ======================
    def rename_preset(self, sender, app_data, preset_name):
        if dpg.does_item_exist("preset_edit_window"):
            dpg.delete_item("preset_edit_window")

        def open_rename_popup():
            if dpg.does_item_exist("rename_preset_popup"):
                dpg.delete_item("rename_preset_popup")

            with dpg.window(label="Rename Preset", modal=True, no_resize=True, no_close=True,
                            width=420, height=190, tag="rename_preset_popup"):
                dpg.bind_item_theme("rename_preset_popup", self.popup_theme)
                dpg.add_text("Enter new preset name (without .json):")
                dpg.add_input_text(default_value="", tag="rename_preset_input", width=-1)
                with dpg.group(horizontal=True):
                    dpg.add_button(label="Rename", callback=lambda s, a: self.perform_preset_rename(preset_name))
                    dpg.add_button(label="Cancel", callback=lambda s, a: self.cancel_preset_rename(preset_name))
                dpg.add_spacer(height=8)
                dpg.add_text("", tag="rename_preset_feedback", color=[255, 0, 0])

            self.center_popup("rename_preset_popup")

        threading.Timer(0.05, open_rename_popup).start()

    def perform_preset_rename(self, old_preset_name):
        new_name = dpg.get_value("rename_preset_input").strip()
        if not new_name:
            self.show_rename_preset_feedback("Preset name cannot be empty!", [255, 0, 0])
            return

        if len(new_name) > 32:
            self.show_rename_preset_feedback("Exceeded 32 character limit!", [255, 0, 0])
            return

        invalid_chars = r'\/:*?"<>|'
        if any(char in new_name for char in invalid_chars):
            self.show_rename_preset_feedback(f"Invalid characters! Cannot use: {invalid_chars}", [255, 0, 0])
            return

        if new_name == old_preset_name:
            self.cancel_preset_rename(old_preset_name)
            return

        old_path = self._get_preset_path(old_preset_name)
        new_path = self._get_preset_path(new_name)

        if os.path.exists(new_path):
            if dpg.does_item_exist("rename_preset_popup"):
                dpg.delete_item("rename_preset_popup")
            threading.Timer(0.05, lambda: self.show_preset_rename_overwrite_confirmation(old_preset_name, new_name)).start()
            return

        try:
            # Rename main preset file
            if os.path.exists(old_path):
                shutil.move(old_path, new_path)
            # Rename temp file if it exists
            old_temp = self._get_temp_path(old_preset_name)
            new_temp = self._get_temp_path(new_name)
            if os.path.exists(old_temp):
                shutil.move(old_temp, new_temp)

            # Update current editing if active
            if self.current_editing_preset == old_preset_name:
                self.current_editing_preset = new_name

            self.show_feedback(f"Preset renamed from '{old_preset_name}' to '{new_name}' successfully!", [0, 255, 0])
            if dpg.does_item_exist("rename_preset_popup"):
                dpg.delete_item("rename_preset_popup")
            self.refresh_presets_list()

            # Reopen edit window with new name
            if self.current_editing_preset == new_name and self.preset_edit_data:
                def reopen_edit():
                    self.edit_preset(None, None, new_name)
                threading.Timer(0.05, reopen_edit).start()

        except Exception as e:
            self.show_feedback(f"Rename failed: {e}", [255, 0, 0])
            if dpg.does_item_exist("rename_preset_popup"):
                dpg.delete_item("rename_preset_popup")

    def show_preset_rename_overwrite_confirmation(self, old_name, new_name):
        if dpg.does_item_exist("preset_rename_overwrite_popup"):
            dpg.delete_item("preset_rename_overwrite_popup")

        with dpg.window(label="Confirm Overwrite", modal=True, no_resize=True, no_close=True,
                        width=400, height=160, tag="preset_rename_overwrite_popup"):
            dpg.bind_item_theme("preset_rename_overwrite_popup", self.popup_theme)
            dpg.add_text(f"A preset named '{old_name}' already exists. Overwrite it with '{new_name}'?", wrap=370)
            dpg.add_spacer(height=20)
            with dpg.group(horizontal=True):
                dpg.add_spacer(width=85)
                dpg.add_button(label="Yes", width=80, callback=lambda s, a: self.confirm_preset_rename_overwrite(old_name, new_name))
                dpg.add_spacer(width=20)
                dpg.add_button(label="No", width=80, callback=self.cancel_preset_rename_overwrite)
        self.center_popup("preset_rename_overwrite_popup")

    def confirm_preset_rename_overwrite(self, old_name, new_name):
        if dpg.does_item_exist("preset_rename_overwrite_popup"):
            dpg.delete_item("preset_rename_overwrite_popup")

        old_path = self._get_preset_path(old_name)
        new_path = self._get_preset_path(new_name)

        try:
            if os.path.exists(old_path):
                shutil.move(old_path, new_path)
            self.show_feedback(f"Preset renamed from '{old_name}' to '{new_name}' (overwritten).", [0, 255, 0])
            if self.current_editing_preset == old_name:
                self.current_editing_preset = new_name
            self.refresh_presets_list()
            if self.current_editing_preset == new_name:
                def reopen():
                    self.edit_preset(None, None, new_name)
                threading.Timer(0.05, reopen).start()
        except Exception as e:
            self.show_feedback(f"Rename failed: {e}", [255, 0, 0])

        if dpg.does_item_exist("rename_preset_popup"):
            dpg.delete_item("rename_preset_popup")

    def cancel_preset_rename_overwrite(self, sender=None, app_data=None):
        if dpg.does_item_exist("preset_rename_overwrite_popup"):
            dpg.delete_item("preset_rename_overwrite_popup")
        if dpg.does_item_exist("rename_preset_popup"):
            dpg.show_item("rename_preset_popup")
            self.center_popup("rename_preset_popup")

    def cancel_preset_rename(self, preset_name):
        if dpg.does_item_exist("rename_preset_popup"):
            dpg.delete_item("rename_preset_popup")
        if self.current_editing_preset:
            def reopen_edit():
                self.edit_preset(None, None, preset_name)
            threading.Timer(0.05, reopen_edit).start()
