"""Flag selection, editing and enabled-flag list."""

import dearpygui.dearpygui as dpg


class FlagsMixin:
    def update_search(self, s, data):
        self.update_flag_list(data)

    def update_modified_search(self, s, data):
        self.modified_search_query = data.lower() if data else ""
        self.update_enabled_flags_list()

    def is_boolean_flag(self, flag):
        if not flag:
            return False
        return flag.startswith(("DFFlag", "FFlag", "SFFlag"))

    def get_effective_value(self, flag):
        app_settings = self.settings.get("applicationSettings", {})
        disabled_flags = self.settings.get("disabledFlags", {})
        original = self.settings.get("originalApplicationSettings", {})
        
        if flag in app_settings:
            return app_settings[flag]
        if flag in disabled_flags:
            return disabled_flags[flag]
        if flag in original:
            return original[flag]
        return ""

    def should_use_boolean_widget(self, flag):
        if not self.is_boolean_flag(flag):
            return False
        value = str(self.get_effective_value(flag)).strip()
        if ";" in value or len(value.split()) > 1 or (value.isdigit() and len(value) > 2):
            return False
        return True

    def replace_value_widget(self):
        dpg.lock_mutex()
        try:
            if not dpg.does_item_exist("value_group"):
                return
            dpg.delete_item("value_group", children_only=True)

            if self.selected_flag and self.should_use_boolean_widget(self.selected_flag):
                dpg.add_button(label="False", tag="flag_value_bool_button", width=-150,
                               callback=self.toggle_bool_value, parent="value_group")
            else:
                dpg.add_input_text(tag="flag_value_input", width=-150, hint="Value", parent="value_group")
        finally:
            dpg.unlock_mutex()

    def toggle_bool_value(self, sender, app_data):
        if dpg.does_item_exist("flag_value_bool_button"):
            current = dpg.get_item_label("flag_value_bool_button")
            dpg.set_item_label("flag_value_bool_button", "True" if current == "False" else "False")

    def select_flag(self, s, a, flag):
        self.selected_flag = flag
        dpg.set_value("selected_flag_text", f"Selected Flag: {flag}")
        self.replace_value_widget()

        current_val = self.get_effective_value(flag)

        dpg.lock_mutex()
        try:
            if self.should_use_boolean_widget(flag) and dpg.does_item_exist("flag_value_bool_button"):
                if flag not in self.settings.get("originalApplicationSettings", {}):
                    dpg.set_item_label("flag_value_bool_button", "False")
                else:
                    bool_val = str(current_val).lower() in ("true", "1")
                    dpg.set_item_label("flag_value_bool_button", "True" if bool_val else "False")
            elif dpg.does_item_exist("flag_value_input"):
                dpg.set_value("flag_value_input", str(current_val))
        finally:
            dpg.unlock_mutex()

    def set_flag_value(self, s, a):
        if self.selected_flag:
            if self.should_use_boolean_widget(self.selected_flag) and dpg.does_item_exist("flag_value_bool_button"):
                val = dpg.get_item_label("flag_value_bool_button")
            elif dpg.does_item_exist("flag_value_input"):
                val = dpg.get_value("flag_value_input")
            else:
                val = ""

            self.save_flag(self.selected_flag, val)
            
            dpg.lock_mutex()
            try:
                dpg.delete_item("value_group", children_only=True)
                dpg.add_input_text(tag="flag_value_input", width=-150, hint="Value", parent="value_group")
            finally:
                dpg.unlock_mutex()
            
            self.selected_flag = None
            dpg.set_value("selected_flag_text", "Selected Flag: None")

    def create_edit_widget_for_flag(self, flag, parent):
        dpg.lock_mutex()
        try:
            if self.should_use_boolean_widget(flag):
                current_val = self.get_effective_value(flag)
                bool_val = str(current_val).lower() in ("true", "1")
                dpg.add_button(label="True" if bool_val else "False", 
                              tag=f"edit_bool_button_{flag}", 
                              width=-130,
                              callback=self.toggle_edit_bool_value, 
                              user_data=flag,
                              parent=parent)
            else:
                dpg.add_input_text(tag=f"edit_value_{flag}", 
                                  default_value="", 
                                  width=-130, 
                                  hint="New Value",
                                  parent=parent)
        finally:
            dpg.unlock_mutex()

    def toggle_edit_bool_value(self, sender, app_data, flag):
        if dpg.does_item_exist(f"edit_bool_button_{flag}"):
            current = dpg.get_item_label(f"edit_bool_button_{flag}")
            dpg.set_item_label(f"edit_bool_button_{flag}", "True" if current == "False" else "False")

    def toggle_all_modified(self, s, a):
        app_settings = self.settings.get("applicationSettings", {})
        disabled_flags = self.settings.get("disabledFlags", {})
        flag_order = self.settings.get("flagOrder", [])

        has_disabled = any(f in disabled_flags for f in flag_order)

        if has_disabled:
            for flag in list(flag_order):
                if flag in disabled_flags:
                    app_settings[flag] = disabled_flags.pop(flag)
        else:
            for flag in list(flag_order):
                if flag in app_settings:
                    disabled_flags[flag] = app_settings.pop(flag)

        self.save_json()
        self.update_enabled_flags_list()

    def update_enabled_flags_list(self):
        if not dpg.does_item_exist("enabled_flags_list"): 
            return

        dpg.lock_mutex()
        try:
            scroll_y = dpg.get_y_scroll("enabled_flags_list") if dpg.does_item_exist("enabled_flags_list") else 0.0

            dpg.delete_item("enabled_flags_list", children_only=True)
            flag_order = self.settings.setdefault("flagOrder", [])

            search = self.modified_search_query

            for index, flag in enumerate(flag_order):
                if search and search not in flag.lower():
                    continue

                enabled = flag in self.settings.get("applicationSettings", {})
                val = self.get_effective_value(flag)
                kb = self.keybinds.get(flag, "none")
                has_keybind = flag in self.keybinds

                with dpg.group(parent="enabled_flags_list"):
                    dpg.add_input_text(default_value=f"{flag}: {val}", readonly=True, width=-1)
                    
                    with dpg.group(horizontal=True):
                        self.create_edit_widget_for_flag(flag, dpg.last_item())
                        dpg.add_button(label="Update Value", callback=self.update_flag_value, user_data=flag)
                    
                    with dpg.group(horizontal=True):
                        dpg.add_checkbox(label="Enabled", default_value=enabled,
                                         callback=self.toggle_flag_visibility, user_data=flag)
                        dpg.add_button(label="Remove", callback=self.remove_flag, user_data=flag)
                        dpg.add_button(label=f"Keybind: {kb}", callback=self.set_keybind,
                                       user_data=flag, tag=f"keybind_button_{flag}")
                        dpg.add_button(label="X", callback=self.clear_keybind, user_data=flag, width=25,
                                       tag=f"clear_keybind_button_{flag}", show=has_keybind)

                if index < len(flag_order) - 1:
                    dpg.add_spacer(height=10, parent="enabled_flags_list")

            dpg.set_y_scroll("enabled_flags_list", scroll_y)
        finally:
            dpg.unlock_mutex()

    def update_flag_value(self, s, a, flag):
        if self.should_use_boolean_widget(flag) and dpg.does_item_exist(f"edit_bool_button_{flag}"):
            new_val = dpg.get_item_label(f"edit_bool_button_{flag}")
        else:
            new_val = dpg.get_value(f"edit_value_{flag}")

        if new_val is not None and str(new_val).strip() != "":
            if flag in self.settings.get("applicationSettings", {}):
                self.settings["applicationSettings"][flag] = new_val
            else:
                self.settings["disabledFlags"][flag] = new_val
            self.save_json()
            self.update_enabled_flags_list()
            self.update_appsettings_modified_indicator_cached(flag)

    def save_flag(self, name, value):
        if name not in self.settings.get("flagOrder", []):
            self.settings.setdefault("flagOrder", []).append(name)
        if name in self.settings.get("disabledFlags", {}):
            self.settings["disabledFlags"][name] = value
        else:
            self.settings["applicationSettings"][name] = value
        self.save_json()
        self.update_enabled_flags_list()
        # Update ApplicationSettings window if the flag is displayed there
        self.update_appsettings_modified_indicator_cached(name)

    def _toggle_flag_internal(self, flag):
        if flag in self.settings.get("applicationSettings", {}):
            self.settings["disabledFlags"][flag] = self.settings["applicationSettings"].pop(flag)
        else:
            self.settings["applicationSettings"][flag] = self.settings["disabledFlags"].pop(flag)
        if flag not in self.settings.get("flagOrder", []):
            self.settings.setdefault("flagOrder", []).append(flag)
        self.update_appsettings_modified_indicator_cached(flag)

    def toggle_flag_visibility(self, s, a, flag):
        self._toggle_flag_internal(flag)
        self.save_json()
        self.update_enabled_flags_list()

    def batch_toggle_flags(self, flags):
        if not flags:
            return
        for flag in flags:
            self._toggle_flag_internal(flag)
        self.save_json()
        self.update_enabled_flags_list()

    def remove_flag(self, s, a, flag):
        original = self.settings.get("originalApplicationSettings", {})
        app_settings = self.settings["applicationSettings"]
        disabled_flags = self.settings["disabledFlags"]

        if flag in original:
            app_settings[flag] = original[flag]
            disabled_flags.pop(flag, None)
        else:
            app_settings.pop(flag, None)
            disabled_flags.pop(flag, None)

        self.keybinds.pop(flag, None)
        if flag in self.settings.get("flagOrder", []):
            self.settings["flagOrder"].remove(flag)

        self.save_json()
        self.update_enabled_flags_list()
        self.update_appsettings_modified_indicator_cached(flag)
        self.register_all_hotkeys()

        self.show_feedback(f"Removed '{flag}' (restored original if available)", [0, 255, 0])

    def clear_all_fflags_confirmed(self, s, a):
        dpg.delete_item("clear_confirm_popup")
        if not self.settings.get("flagOrder"):
            self.show_feedback("No modified flags to clear.", [255, 0, 0])
            return

        original = self.settings.get("originalApplicationSettings", {})
        app_settings = self.settings["applicationSettings"]
        disabled_flags = self.settings["disabledFlags"]
        flag_order = list(self.settings.get("flagOrder", []))

        cleared = 0
        for flag in flag_order:
            if flag in original:
                app_settings[flag] = original[flag]
                disabled_flags.pop(flag, None)
            else:
                app_settings.pop(flag, None)
                disabled_flags.pop(flag, None)
            self.keybinds.pop(flag, None)
            cleared += 1
            self.update_appsettings_modified_indicator_cached(flag)

        self.settings["flagOrder"] = []
        self.save_json()
        self.update_enabled_flags_list()
        self.register_all_hotkeys()

        self.show_feedback(f"Cleared {cleared} modified flags successfully.", [0, 255, 0])
