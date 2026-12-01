"""Main window and tab/window construction."""

import dearpygui.dearpygui as dpg
import json
import os
import requests
import threading
import shutil


class WindowsMixin:
    def setup_gui(self):
        dpg.create_context()
        self.create_themes()

        dpg.create_viewport(
            title=self.overlay_title,
            width=self.screen_width,
            height=self.screen_height,
            x_pos=0, y_pos=0,
            resizable=True,
            always_on_top=self.always_on_top,
            clear_color=[0, 0, 0, 0],
            decorated=False
        )

        self.create_main_window()
        self.create_flag_browser_window()
        self.create_presets_window()
        self.create_customize_window()
        self.create_application_settings_window()
        self.create_proxy_window()

        with dpg.item_handler_registry(tag="path_click_handler") as handler:
            dpg.add_item_clicked_handler(callback=self.copy_full_path_to_clipboard)
        dpg.bind_item_handler_registry("json_path_input", "path_click_handler")

    def create_main_window(self):
        with dpg.window(label="Main", tag="main_window",
                        no_title_bar=True, no_background=True,
                        no_move=True, no_resize=True, no_scrollbar=True,
                        no_collapse=True, no_close=True):
            with dpg.menu_bar():
                with dpg.menu(label="Menu"):
                    dpg.add_menu_item(label="Flag Browser", 
                                      callback=lambda: dpg.configure_item("flag_browser_window", show=not dpg.is_item_shown("flag_browser_window")))
                    dpg.add_menu_item(label="Presets", 
                                      callback=lambda: dpg.configure_item("presets_window", show=not dpg.is_item_shown("presets_window")))
                    dpg.add_menu_item(label="Customize", 
                                      callback=lambda: dpg.configure_item("customize_window", show=not dpg.is_item_shown("customize_window")))
                    dpg.add_menu_item(label="ApplicationSettings", 
                                      callback=lambda: dpg.configure_item("application_settings_window", show=not dpg.is_item_shown("application_settings_window")))
                    dpg.add_menu_item(label="Proxy", 
                                      callback=lambda: dpg.configure_item("proxy_window", show=not dpg.is_item_shown("proxy_window")))
                    dpg.add_menu_item(label=f"Toggle Overlay ({self.hotkey})", callback=self.toggle_overlay, tag="toggle_overlay_menu_item")
                    dpg.add_menu_item(label="Exit", callback=self.clean_exit)

    def create_flag_browser_window(self):
        with dpg.window(label="Flag Browser - lumyna.cc", tag="flag_browser_window",
                width=480, height=655, pos=[100, 100], show=False, 
                no_collapse=False, no_close=False, min_size=[310, 426] if not self.remove_size_limit else [1, 1]):
            dpg.bind_item_theme("flag_browser_window", self.flag_browser_theme)
            
            with dpg.tab_bar():
                with dpg.tab(label="Flag Browser"):
                    with dpg.child_window(tag="main_content", autosize_x=True, height=-23, no_scrollbar=True):
                        dpg.add_text("Available Flags")
                        with dpg.group(horizontal=True):
                            dpg.add_input_text(callback=self.update_search, width=-75, tag="search_input", hint="Search")
                        
                        with dpg.child_window(tag="available_flags_list", resizable_y=True, autosize_x=True, height=190):
                            self.update_flag_list()

                        dpg.add_spacer(height=8)
                        dpg.add_text("Selected Flag: None", tag="selected_flag_text")
                        
                        with dpg.group(horizontal=True, tag="value_group"):
                            dpg.add_input_text(tag="flag_value_input", width=-150, hint="Value")
                        
                        dpg.add_button(label="Set Value", callback=self.set_flag_value)

                        dpg.add_spacer(height=10)
                        dpg.add_separator()

                        with dpg.group(horizontal=True):
                            dpg.add_text("Modified Flags")
                            dpg.add_input_text(hint="Search", callback=self.update_modified_search,
                                               width=-89, tag="modified_search_input")
                            dpg.add_button(label="Toggle All", callback=self.toggle_all_modified, width=80)

                        with dpg.child_window(tag="enabled_flags_list", autosize_x=True, autosize_y=True):
                            self.update_enabled_flags_list()

                with dpg.tab(label="Settings"):
                    dpg.add_spacer(height=8)
                    dpg.add_input_text(label="JSON Path", default_value="", readonly=True,
                                       tag="json_path_input", width=-75, no_horizontal_scroll=True, enabled=False)
                    
                    with dpg.group(horizontal=True):
                        dpg.add_button(label="Select File", callback=self.select_json_file)
                        dpg.add_button(label="Rename JSON", callback=self.show_rename_popup)
                    
                    dpg.add_spacer(height=12)
                    dpg.add_separator()
                    dpg.add_spacer(height=12)
                    
                    dpg.add_checkbox(label="AlwaysOnTop Enabled", default_value=self.ALWAYS_ON_TOP,
                                     callback=self.toggle_always_on_top, tag="always_on_top_checkbox")
                    
                    dpg.add_checkbox(label="Automatically set VariableReloading",
                                     default_value=self.auto_variable_reloading,
                                     callback=self.toggle_auto_variable_reloading,
                                     tag="auto_variable_reloading_checkbox")
                    
                    # Toggle Overlay Keybind
                    with dpg.group(horizontal=True):
                        dpg.add_text("Toggle Overlay Keybind:")
                        dpg.add_button(label=f"{self.hotkey}", tag="toggle_overlay_keybind_button",
                                       callback=self.set_toggle_overlay_keybind)
                        dpg.add_button(label="X", callback=self.clear_toggle_overlay_keybind, width=25,
                                       tag="clear_toggle_keybind_button", show=(self.hotkey != self.default_hotkey))
                    
                    dpg.add_spacer(height=12)
                    dpg.add_separator()
                    dpg.add_spacer(height=12)
                    
                    dpg.add_button(label="Import JSON", callback=self.show_json_import_popup)
                    dpg.add_button(label="Export JSON", callback=self.export_json)
                    dpg.add_button(label="Refresh ApplicationSettings", callback=self.import_latest_from_roblox)
                    dpg.add_button(label="Clear Flags", callback=self.show_clear_confirmation)
                    
                    dpg.add_spacer(height=8)
                    dpg.add_text("", tag="json_feedback")
                    dpg.add_separator()
                
                # Developer Options tab - only shown when EnableRAT is True
                if self.enable_rat:
                    with dpg.tab(label="Developer Options"):
                        dpg.add_spacer(height=8)
                        dpg.add_text("Developer Options", color=dpg.mvThemeCol_Text)
                        dpg.add_spacer(height=8)
                        dpg.add_separator()
                        dpg.add_spacer(height=8)
                        
                        # Share theme with ApplicationSettings checkmark
                        dpg.add_checkbox(label="Share theme with ApplicationSettings window", 
                                        tag="share_theme_checkbox",
                                        default_value=getattr(self, 'share_theme_with_appsettings', False),
                                        callback=self.toggle_share_theme)
                        
                        # ZFlag checkmark
                        dpg.add_checkbox(label="Use ZFlag Channel in ApplicationSettings", 
                                        tag="zflag_channel_checkbox",
                                        default_value=self.use_zflag_channel,
                                        callback=self.toggle_zflag_channel)
                        
                        # Remove size limit checkmark
                        dpg.add_checkbox(label="Remove Flag Browser size limit",
                                        tag="remove_size_limit_checkbox",
                                        default_value=self.remove_size_limit,
                                        callback=self.toggle_remove_size_limit)
                        
                        # Show suffix flags in ApplicationSettings checkmark
                        dpg.add_checkbox(label="Show suffix flags in ApplicationSettings",
                                        tag="show_suffix_appsettings_checkbox",
                                        default_value=self.show_suffix_in_appsettings,
                                        callback=self.toggle_show_suffix_in_appsettings)
                        
                        # Convert suffix flags to base flags checkmark
                        dpg.add_checkbox(label="Convert suffix flags to base flags (_PlaceFilter, _UniverseFilter)",
                                        tag="convert_suffix_checkbox",
                                        default_value=self.convert_suffix_to_base,
                                        callback=self.toggle_convert_suffix)
                        dpg.add_spacer(height=8)
                        
                        dpg.add_separator()
                        dpg.add_spacer(height=8)
                        
                        # Fetch Flags button
                        dpg.add_button(label="Fetch Latest Flags", callback=self.fetch_flags_manual, width=-1)
                        dpg.add_text("", tag="fetch_flags_feedback", color=[0, 255, 0])
                        dpg.add_spacer(height=12)
                        dpg.add_separator()
                        dpg.add_spacer(height=8)
                        
                        # Reset to Default button
                        dpg.add_button(label="Reset to Default JSON", callback=self.reset_to_default_json, width=-1)
                        dpg.add_text("", tag="reset_json_feedback", color=[0, 255, 0])
                        dpg.add_spacer(height=12)
                        dpg.add_separator()
                        dpg.add_spacer(height=8)

            with dpg.group(horizontal=True):
                dpg.add_spacer(width=7)
                dpg.add_text("© 2026 Flag Browser | Made by lumyna.cc", 
                             tag="footer_text", 
                             color=self.footer_colors.get(self.current_theme, [140, 140, 140]))

    def fetch_flags_manual(self, sender=None, app_data=None):
        """Manually fetch flags from GitHub"""
        try:
            self.fetch_flags()
            self.update_flag_list()
            self.show_developer_feedback("fetch_flags_feedback", "Flags fetched successfully!", [0, 255, 0])
        except Exception as e:
            self.show_developer_feedback("fetch_flags_feedback", f"Failed to fetch flags: {e}", [255, 0, 0])

    def reset_to_default_json(self, sender=None, app_data=None):
        """Reset the JSON file to default settings"""
        try:
            # Backup current JSON with the previous file's name and content
            old_json_path = self.JSON_PATH
            if os.path.exists(old_json_path):
                backup_name = os.path.splitext(os.path.basename(old_json_path))[0]
                backup_path = os.path.join(os.path.dirname(old_json_path), f"{backup_name}.json.backup")
                shutil.copy2(old_json_path, backup_path)
            
            # Determine which URL to use based on ZFlag checkbox
            url = self.ZFLAG_URL if self.use_zflag_channel else self.ROBLOX_SETTINGS_URL
            
            # Fetch latest settings from the appropriate URL
            r = requests.get(url, verify=False, timeout=15)
            data = r.json()
            app = data.get("applicationSettings", {})
            
            app_settings = app.copy()
            
            # Inject DynamicVariableReloading if auto-reloading is enabled
            if self.auto_variable_reloading:
                app_settings[self.VARIABLE_RELOADING_FLAG] = "1"
            
            default_data = {
                "applicationSettings": app_settings,
                "disabledFlags": {},
                "keybinds": {},
                "flagOrder": [],
                "originalApplicationSettings": app.copy()
            }
            
            # Remove the old JSON file if it exists
            if os.path.exists(old_json_path):
                os.remove(old_json_path)
            
            # Reset JSON path to default (fiddler.json)
            self.JSON_PATH = self.DEFAULT_JSON_PATH
            
            # Write the new default JSON file
            with open(self.JSON_PATH, "w", encoding="utf-8") as f:
                json.dump(default_data, f, indent=4)
            
            # Reset config.json to clear the custom_json_path
            try:
                config = {}
                if os.path.exists("config.json"):
                    with open("config.json", "r", encoding="utf-8") as f:
                        config = json.load(f)
                config["custom_json_path"] = ""  # Clear the custom path
                with open("config.json", "w", encoding="utf-8") as f:
                    json.dump(config, f, indent=4)
            except:
                pass
            
            # Reload the data
            self.load_json_data()
            self.update_enabled_flags_list()
            self.update_json_path_display()
            self.appsettings_flag_groups.clear()
            self.refresh_application_settings_list()
            
            channel_name = "ZFlag" if self.use_zflag_channel else "default"
            self.show_developer_feedback("reset_json_feedback", f"JSON reset to {channel_name} default successfully! Backup created.", [0, 255, 0])
        except Exception as e:
            self.show_developer_feedback("reset_json_feedback", f"Reset failed: {e}", [255, 0, 0])

    def clear_temp_cache(self, sender=None, app_data=None):
        """Clear the .temp folder cache"""
        try:
            if os.path.exists(".temp"):
                shutil.rmtree(".temp", ignore_errors=True)
                os.makedirs(".temp", exist_ok=True)
                self._create_hidden_temp_folder()
                self.show_developer_feedback("clear_cache_feedback", "Temp cache cleared successfully!", [0, 255, 0])
            else:
                self.show_developer_feedback("clear_cache_feedback", "No temp cache found.", [255, 255, 0])
        except Exception as e:
            self.show_developer_feedback("clear_cache_feedback", f"Failed to clear cache: {e}", [255, 0, 0])

    def open_logs_folder(self, sender=None, app_data=None):
        """Open the logs folder (creates logs directory if needed)"""
        logs_dir = os.path.join(self.APP_DIR, "logs")
        os.makedirs(logs_dir, exist_ok=True)
        os.startfile(logs_dir)

    def reload_json_data(self, sender=None, app_data=None):
        """Reload JSON data from disk"""
        try:
            self.load_json_data()
            self.update_enabled_flags_list()
            self.appsettings_flag_groups.clear()
            self.refresh_application_settings_list()
            self.refresh_presets_list()
            self.show_developer_feedback("reload_json_feedback", "JSON data reloaded successfully!", [0, 255, 0])
        except Exception as e:
            self.show_developer_feedback("reload_json_feedback", f"Failed to reload: {e}", [255, 0, 0])

    def show_developer_feedback(self, tag, message, color):
        """Show feedback message in Developer Options tab"""
        if dpg.does_item_exist(tag):
            dpg.set_value(tag, message)
            dpg.configure_item(tag, color=color)
            threading.Timer(3.0, lambda: dpg.set_value(tag, "") if dpg.does_item_exist(tag) else None).start()

    def create_presets_window(self):
        with dpg.window(label="Presets", tag="presets_window",
                        width=350, height=500, pos=[600, 100], show=False,
                        no_collapse=False, no_close=False):
            dpg.bind_item_theme("presets_window", self.presets_theme)
            
            dpg.add_text("Saved Presets")
            dpg.add_button(label="Create New Preset", callback=self.show_create_preset_window, width=-1)
            dpg.add_button(label="Import Preset", callback=self.show_import_preset_popup, width=-1)
            
            with dpg.child_window(tag="presets_list_child", autosize_x=True, autosize_y=True):
                pass
            
            self.refresh_presets_list()

    def create_customize_window(self):
        with dpg.window(label="Customize", tag="customize_window",
                        width=270, height=450, pos=[600, 100], show=False,
                        no_collapse=False, no_close=False):
            dpg.bind_item_theme("customize_window", self.customize_theme)
            
            dpg.add_text("Theme Selection")
            dpg.add_spacer(height=10)
            
            dpg.add_radio_button(items=["Pink Theme (default)", "iM sO gReEn", "OG Flag Browser", "Custom theme"], 
                                default_value="Pink Theme (default)" if self.current_theme == "pink" else "iM sO gReEn" if self.current_theme == "iM sO gReEn" else "OG Flag Browser" if self.current_theme == "og_flagbrowser" else "Custom theme",
                                callback=self.theme_radio_callback, 
                                tag="theme_radio")

            with dpg.group(tag="custom_apply_group", show=(self.current_theme == "custom_user")):
                dpg.add_button(label="Apply Custom Theme Changes", callback=self.apply_custom_theme_changes, width=-1)

            with dpg.group(tag="custom_user_color_section", show=(self.current_theme == "custom_user")):
                dpg.add_separator()
                dpg.add_text("Custom theme colors")
                dpg.add_spacer(height=8)

                color_list = [
                    ("WindowBg", dpg.mvThemeCol_WindowBg),
                    ("ChildBg", dpg.mvThemeCol_ChildBg),
                    ("PopupBg", dpg.mvThemeCol_PopupBg),
                    ("Border", dpg.mvThemeCol_Border),
                    ("Text", dpg.mvThemeCol_Text),
                    ("TextDisabled", dpg.mvThemeCol_TextDisabled),
                    ("Tab", dpg.mvThemeCol_Tab),
                    ("TabHovered", dpg.mvThemeCol_TabHovered),
                    ("TabActive", dpg.mvThemeCol_TabActive),
                    ("Button", dpg.mvThemeCol_Button),
                    ("ButtonHovered", dpg.mvThemeCol_ButtonHovered),
                    ("ButtonActive", dpg.mvThemeCol_ButtonActive),
                    ("FrameBg", dpg.mvThemeCol_FrameBg),
                    ("FrameBgHovered", dpg.mvThemeCol_FrameBgHovered),
                    ("FrameBgActive", dpg.mvThemeCol_FrameBgActive),
                    ("TitleBg", dpg.mvThemeCol_TitleBg),
                    ("TitleBgActive", dpg.mvThemeCol_TitleBgActive),
                    ("TitleBgCollapsed", dpg.mvThemeCol_TitleBgCollapsed),
                    ("ScrollbarBg", dpg.mvThemeCol_ScrollbarBg),
                    ("ScrollbarGrab", dpg.mvThemeCol_ScrollbarGrab),
                    ("ScrollbarGrabHovered", dpg.mvThemeCol_ScrollbarGrabHovered),
                    ("ScrollbarGrabActive", dpg.mvThemeCol_ScrollbarGrabActive),
                    ("CheckMark", dpg.mvThemeCol_CheckMark),
                    ("SliderGrab", dpg.mvThemeCol_SliderGrab),
                    ("SliderGrabActive", dpg.mvThemeCol_SliderGrabActive),
                    ("ResizeGrip", dpg.mvThemeCol_ResizeGrip),
                    ("ResizeGripHovered", dpg.mvThemeCol_ResizeGripHovered),
                    ("ResizeGripActive", dpg.mvThemeCol_ResizeGripActive),
                    ("Separator", dpg.mvThemeCol_Separator),
                ]

                for label_text, col_const in color_list:
                    default_val = self.custom_user_theme_colors.get(col_const, [255, 255, 255])
                    dpg.add_color_edit(label=label_text, default_value=default_val,
                                       tag=f"custom_color_{col_const}",
                                       no_alpha=True,
                                       no_inputs=True)

                dpg.add_separator()
                dpg.add_text("Feedback & Footer Colors")
                dpg.add_spacer(height=8)

                dpg.add_color_edit(label="FeedbackSuccess", default_value=self.custom_feedback_success,
                                   tag="custom_feedback_success", no_alpha=True, no_inputs=True)

                dpg.add_color_edit(label="FeedbackFail", default_value=self.custom_feedback_fail,
                                   tag="custom_feedback_fail", no_alpha=True, no_inputs=True)

                dpg.add_color_edit(label="Footer", default_value=self.custom_footer_color,
                                   tag="custom_footer_color", no_alpha=True, no_inputs=True)

    def create_application_settings_window(self):
        with dpg.window(label="ApplicationSettings", tag="application_settings_window",
                        width=600, height=435, pos=[300, 150], show=False,
                        no_collapse=False, no_close=False):
            dpg.bind_item_theme("application_settings_window", self.og_flagbrowser2_theme)
            
            # Filter row
            with dpg.group(horizontal=True):
                dpg.add_input_text(tag="appsettings_filter_input",
                                   hint="filter",
                                   width=-200,
                                   callback=self.update_appsettings_filter)
                dpg.add_button(label="Clear", 
                               callback=self.clear_appsettings_filter,
                              )

            # Radio buttons
            dpg.add_radio_button(items=["Local", "Dynamic", "Static"],
                                 default_value="Local",
                                 callback=self.set_appsettings_category,
                                 tag="appsettings_category_radio",
                                 horizontal=True)

            # Flag list
            with dpg.child_window(tag="appsettings_list", 
                                  autosize_x=True, 
                                  autosize_y=True):
                pass
            
            # Apply item spacing style directly so it persists through theme changes
            with dpg.theme() as appsettings_spacing_theme:
                with dpg.theme_component(dpg.mvAll):
                    dpg.add_theme_style(dpg.mvStyleVar_ItemSpacing, 4, 4)
            dpg.bind_item_theme("appsettings_list", appsettings_spacing_theme)
            
            # Initial load
            self.refresh_application_settings_list()
