"""Application Settings list and value widgets."""

import dearpygui.dearpygui as dpg


class AppSettingsMixin:
    def refresh_application_settings_list(self, sender=None, app_data=None):
        """Completely rebuild the ApplicationSettings list - only called on initial load or manual refresh"""
        if not dpg.does_item_exist("appsettings_list"):
            return

        dpg.lock_mutex()
        try:
            # Clear the cache
            self.appsettings_flag_groups.clear()
            
            dpg.delete_item("appsettings_list", children_only=True)

            # Get all relevant data sources
            app_settings = self.settings.get("applicationSettings", {})
            disabled_flags = self.settings.get("disabledFlags", {})
            original = self.settings.get("originalApplicationSettings", {})
            
            # Start with all flags from original ApplicationSettings
            combined_settings = original.copy()
            
            # For enabled flags, ONLY include them if they exist in original
            for flag, value in app_settings.items():
                if flag in original:
                    combined_settings[flag] = value
            
            # For disabled flags, ONLY include them if they exist in original
            for flag, value in disabled_flags.items():
                if flag in original:
                    combined_settings[flag] = value

            if not combined_settings:
                dpg.add_text("No ApplicationSettings loaded.", parent="appsettings_list")
                return

            allowed_prefixes = ("DF", "FF", "FInt", "FS", "SF")
            
            # Process flags to handle suffixes
            processed_flags = {}
            # All known suffixes that indicate a variant flag
            suffixes_to_process = ["_PlaceFilter", "_UniverseFilter", "_IXP", "_DataCenterFilter"]
            
            # Track which base flags came from suffix conversion
            suffix_source_map = {}  # base_name -> original suffix flag name
            
            for flag in sorted(combined_settings.keys()):
                # Check if flag matches allowed prefixes
                if not any(flag.startswith(p) for p in allowed_prefixes):
                    continue
                # Skip flags starting with those prefixes
                if flag.startswith(("DFLog", "FLog")):
                    continue
                
                value = combined_settings[flag]
                
                # Check if this flag has a suffix we want to process
                has_suffix = False
                base_name = flag
                for suffix in suffixes_to_process:
                    if flag.endswith(suffix):
                        base_name = flag[:-len(suffix)]
                        has_suffix = True
                        break
                
                if has_suffix:
                    if self.convert_suffix_to_base:
                        # Convert: strip suffix and extract first value
                        if base_name not in processed_flags and base_name not in combined_settings:
                            if isinstance(value, str) and ";" in value:
                                first_value = value.split(";")[0]
                                processed_flags[base_name] = first_value
                            else:
                                processed_flags[base_name] = value
                        suffix_source_map[base_name] = flag
                    # If base flag already exists/processed, skip this suffix
                    elif self.show_suffix_in_appsettings:
                        # Keep as suffix flag - show in ApplicationSettings
                        processed_flags[flag] = value
                    # else: hide suffix flags (default behavior)
                else:
                    # No suffix, just add as is (but only if not already processed from a suffix)
                    if flag not in processed_flags:
                        processed_flags[flag] = value
            
            # Store the full flag list for filtering
            self.all_appsettings_flags = sorted(processed_flags.keys())

            # Create UI for all processed flags
            for flag in self.all_appsettings_flags:
                value = processed_flags[flag]
                
                # Determine if this flag is modified
                # For converted suffix flags, compare against the suffix original's first value
                if flag in suffix_source_map:
                    # This is a converted base flag - compare its value against the suffix's original first value
                    source_suffix_flag = suffix_source_map[flag]
                    suffix_orig = original.get(source_suffix_flag, "N/A")
                    if suffix_orig != "N/A" and isinstance(suffix_orig, str) and ";" in suffix_orig:
                        orig_first = suffix_orig.split(";")[0]
                    else:
                        orig_first = suffix_orig
                    is_modified = str(value) != str(orig_first) and orig_first != "N/A"
                else:
                    orig_val = original.get(flag, "N/A")
                    is_modified = str(value) != str(orig_val) and orig_val != "N/A"

                # Create a group for this flag row
                group_tag = f"appsettings_group_{flag}"
                with dpg.group(parent="appsettings_list", horizontal=True, tag=group_tag):
                    self.create_appsettings_value_widget(flag, value)
                    dpg.add_text(flag)
                    if is_modified:
                        dpg.add_text("*", color=self.get_asterisk_color(), tag=f"appsettings_asterisk_{flag}")
                
                # Store in cache with visibility flag
                self.appsettings_flag_groups[flag] = {
                    "group": group_tag,
                    "is_modified": is_modified,
                    "visible": True
                }
            
            # Apply initial filter
            self._apply_appsettings_filter()

        finally:
            dpg.unlock_mutex()

    def _apply_appsettings_filter(self):
        """Apply the current filter by showing/hiding groups - O(n) but very fast"""
        if not dpg.does_item_exist("appsettings_list"):
            return
        
        dpg.lock_mutex()
        try:
            q = self.appsettings_filter_query.lower().strip()
            cat = self.appsettings_category
            
            # Get original settings for value comparison
            original = self.settings.get("originalApplicationSettings", {})
            app_settings = self.settings.get("applicationSettings", {})
            disabled_flags = self.settings.get("disabledFlags", {})
            
            visible_count = 0
            
            for flag, cache_entry in self.appsettings_flag_groups.items():
                # Check if flag matches filter
                matches_filter = True
                
                # Get current value for this flag
                current_value = None
                if flag in app_settings:
                    current_value = str(app_settings[flag])
                elif flag in disabled_flags:
                    current_value = str(disabled_flags[flag])
                else:
                    current_value = str(original.get(flag, ""))
                
                # Check if query matches flag name OR flag value
                if q:
                    flag_matches = q in flag.lower()
                    value_matches = q in current_value.lower()
                    
                    if not (flag_matches or value_matches):
                        matches_filter = False
                
                # Apply category filter
                if matches_filter:
                    if cat == "dynamic" and not flag.startswith("DF"):
                        matches_filter = False
                    elif cat == "static" and not flag.startswith(("FF", "FInt", "FS", "SF")):
                        matches_filter = False
                
                group_tag = cache_entry["group"]
                if dpg.does_item_exist(group_tag):
                    if matches_filter:
                        dpg.show_item(group_tag)
                        cache_entry["visible"] = True
                        visible_count += 1
                    else:
                        dpg.hide_item(group_tag)
                        cache_entry["visible"] = False
            
            # Show "no flags" message if needed
            self._update_no_flags_message(visible_count)
        finally:
            dpg.unlock_mutex()

    def _update_no_flags_message(self, visible_count):
        """Show or hide the 'no flags match' message"""
        dpg.lock_mutex()
        try:
            no_flags_tag = "appsettings_no_flags_message"
            
            if visible_count == 0:
                if not dpg.does_item_exist(no_flags_tag):
                    dpg.add_text("No flags match the current filter.", 
                                 parent="appsettings_list", 
                                 tag=no_flags_tag)
                else:
                    dpg.show_item(no_flags_tag)
            else:
                if dpg.does_item_exist(no_flags_tag):
                    dpg.hide_item(no_flags_tag)
        finally:
            dpg.unlock_mutex()

    def update_appsettings_filter(self, sender, app_data):
        """Called when user types in the filter box - now instant!"""
        self.appsettings_filter_query = app_data.lower().strip() if app_data else ""
        self._apply_appsettings_filter()

    def clear_appsettings_filter(self, sender=None, app_data=None):
        """Clear button next to the filter input"""
        self.appsettings_filter_query = ""
        if dpg.does_item_exist("appsettings_filter_input"):
            dpg.set_value("appsettings_filter_input", "")
        self._apply_appsettings_filter()

    def set_appsettings_category(self, sender, app_data):
        """Radio buttons: Local / Dynamic / Static"""
        if app_data == "Local":
            self.appsettings_category = "local"
        elif app_data == "Dynamic":
            self.appsettings_category = "dynamic"
        elif app_data == "Static":
            self.appsettings_category = "static"
        self._apply_appsettings_filter()

    def update_flag_list(self, query=""):
        if not dpg.does_item_exist("available_flags_list"): 
            return

        dpg.lock_mutex()
        try:
            scroll_y = dpg.get_y_scroll("available_flags_list") if dpg.does_item_exist("available_flags_list") else 0.0

            dpg.delete_item("available_flags_list", children_only=True)
            q = query.lower()
            for flag in self.flags_list:
                if q in flag.lower():
                    dpg.add_button(label=flag, parent="available_flags_list",
                                   callback=self.select_flag, user_data=flag)

            if scroll_y > 0 and dpg.does_item_exist("available_flags_list"):
                dpg.set_y_scroll("available_flags_list", scroll_y)

        finally:
            dpg.unlock_mutex()

    def is_integer_flag(self, flag):
        if not flag:
            return False
        return flag.startswith(("DFInt", "FInt"))

    def create_appsettings_value_widget(self, flag, value=None):
        """Creates the value widget + +/- buttons"""
        if value is None:
            value = self.settings["applicationSettings"].get(flag, "")
            if value == "" and flag in self.settings.get("disabledFlags", {}):
                value = self.settings["disabledFlags"][flag]

        if self.is_integer_flag(flag):
            # Integer: wide value input + small + / - buttons
            dpg.add_input_text(default_value=str(value), width=150,
                               tag=f"appsettings_int_input_{flag}",
                               callback=self.update_appsettings_value,
                               user_data=flag)
            dpg.add_button(label="+", width=20,
                           callback=self.increment_appsettings_int,
                           user_data=flag)
            dpg.add_button(label="-", width=20,
                           callback=self.decrement_appsettings_int,
                           user_data=flag)

        elif self.should_use_boolean_widget(flag):
            # Boolean: wide True/False button (only for simple True/False values)
            bool_val = str(value).lower() in ("true", "1")
            dpg.add_button(label="True" if bool_val else "False",
                           tag=f"appsettings_bool_button_{flag}",
                           width=198.5,
                           callback=self.toggle_appsettings_bool,
                           user_data=flag)
        elif self.is_boolean_flag(flag):
            # Boolean flag name but complex value (e.g. PlaceFilter/UniverseFilter with semicolons)
            # Show as text input so the user can edit the full value
            dpg.add_input_text(default_value=str(value), width=198.5,
                               tag=f"appsettings_text_input_{flag}",
                               callback=self.update_appsettings_value,
                               user_data=flag)
        else:
            # Normal value: wide input
            dpg.add_input_text(default_value=str(value), width=198.5,
                               tag=f"appsettings_text_input_{flag}",
                               callback=self.update_appsettings_value,
                               user_data=flag)

    def update_appsettings_value(self, sender, app_data, flag):
        """Real-time save when user types in the input"""
        if app_data is None:
            return
        
        # Update settings
        self.settings["applicationSettings"][flag] = app_data
        self.settings["disabledFlags"].pop(flag, None)
        self.save_json()
        
        # Update enabled flags list
        self.update_enabled_flags_list()
        
        # Update the modified indicator using cache
        self.update_appsettings_modified_indicator_cached(flag)

    def increment_appsettings_int(self, sender, app_data, flag):
        try:
            current = 0
            if flag in self.settings["applicationSettings"]:
                current = int(self.settings["applicationSettings"].get(flag, 0))
            elif flag in self.settings["disabledFlags"]:
                current = int(self.settings["disabledFlags"].get(flag, 0))
            else:
                current = int(self.settings.get("originalApplicationSettings", {}).get(flag, 0))
            
            new_value = str(current + 1)
            
            self.settings["applicationSettings"][flag] = new_value
            self.settings["disabledFlags"].pop(flag, None)
            self.save_json()
            
            if dpg.does_item_exist(f"appsettings_int_input_{flag}"):
                dpg.set_value(f"appsettings_int_input_{flag}", new_value)
            
            self.update_enabled_flags_list()
            self.update_appsettings_modified_indicator_cached(flag)
        except:
            pass

    def decrement_appsettings_int(self, sender, app_data, flag):
        try:
            current = 0
            if flag in self.settings["applicationSettings"]:
                current = int(self.settings["applicationSettings"].get(flag, 0))
            elif flag in self.settings["disabledFlags"]:
                current = int(self.settings["disabledFlags"].get(flag, 0))
            else:
                current = int(self.settings.get("originalApplicationSettings", {}).get(flag, 0))
            
            new_value = str(current - 1)
            
            self.settings["applicationSettings"][flag] = new_value
            self.settings["disabledFlags"].pop(flag, None)
            self.save_json()
            
            if dpg.does_item_exist(f"appsettings_int_input_{flag}"):
                dpg.set_value(f"appsettings_int_input_{flag}", new_value)
            
            self.update_enabled_flags_list()
            self.update_appsettings_modified_indicator_cached(flag)
        except:
            pass

    def toggle_appsettings_bool(self, sender, app_data, flag):
        if dpg.does_item_exist(f"appsettings_bool_button_{flag}"):
            current = dpg.get_item_label(f"appsettings_bool_button_{flag}")
            new_label = "True" if current == "False" else "False"
            dpg.set_item_label(f"appsettings_bool_button_{flag}", new_label)
            
            self.settings["applicationSettings"][flag] = new_label
            self.settings["disabledFlags"].pop(flag, None)
            self.save_json()
            
            self.update_enabled_flags_list()
            self.update_appsettings_modified_indicator_cached(flag)

    def debounced_appsettings_refresh(self):
        """Refresh ApplicationSettings list after user stops typing"""
        if dpg.does_item_exist("appsettings_list"):
            # Store current scroll position
            scroll_y = dpg.get_y_scroll("appsettings_list") if dpg.does_item_exist("appsettings_list") else 0.0
            
            self.refresh_application_settings_list()
            
            # Restore scroll position
            if scroll_y > 0 and dpg.does_item_exist("appsettings_list"):
                dpg.set_y_scroll("appsettings_list", scroll_y)

    def update_appsettings_modified_indicator_cached(self, flag):
        """Update the modified indicator (*) and widget value using the cache - O(1) operation"""
        # Check if flag is in cache (i.e., currently displayed)
        if flag not in self.appsettings_flag_groups:
            return
        
        original = self.settings.get("originalApplicationSettings", {})
        
        # Get current value
        current_value = None
        if flag in self.settings["applicationSettings"]:
            current_value = self.settings["applicationSettings"][flag]
        elif flag in self.settings["disabledFlags"]:
            current_value = self.settings["disabledFlags"][flag]
        else:
            current_value = original.get(flag, "N/A")
        
        orig_val = original.get(flag, "N/A")
        is_modified = str(current_value) != str(orig_val) and orig_val != "N/A"
        
        cache_entry = self.appsettings_flag_groups[flag]
        was_modified = cache_entry["is_modified"]
        
        asterisk_tag = f"appsettings_asterisk_{flag}"
        group_tag = cache_entry["group"]
        
        # Update the widget value if it exists
        if self.is_integer_flag(flag):
            if dpg.does_item_exist(f"appsettings_int_input_{flag}"):
                dpg.set_value(f"appsettings_int_input_{flag}", str(current_value))
        elif self.is_boolean_flag(flag):
            if dpg.does_item_exist(f"appsettings_bool_button_{flag}"):
                bool_val = str(current_value).lower() in ("true", "1")
                dpg.set_item_label(f"appsettings_bool_button_{flag}", "True" if bool_val else "False")
        else:
            if dpg.does_item_exist(f"appsettings_text_input_{flag}"):
                dpg.set_value(f"appsettings_text_input_{flag}", str(current_value))
        
        # Update asterisk
        if is_modified and not was_modified:
            # Add asterisk
            if dpg.does_item_exist(group_tag):
                dpg.add_text("*", color=self.get_asterisk_color(), tag=asterisk_tag, parent=group_tag)
            cache_entry["is_modified"] = True
        elif not is_modified and was_modified:
            # Remove asterisk
            if dpg.does_item_exist(asterisk_tag):
                dpg.delete_item(asterisk_tag)
            cache_entry["is_modified"] = False
