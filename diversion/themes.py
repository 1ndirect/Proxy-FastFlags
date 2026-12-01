"""Theme creation/switching and customize-window toggles."""

import dearpygui.dearpygui as dpg
import threading


class ThemesMixin:
    # ====================== THEME SYSTEM ======================
    def create_themes(self):
        # Pink theme (default)
        with dpg.theme() as self.pink_theme:
            with dpg.theme_component(dpg.mvAll):
                dpg.add_theme_color(dpg.mvThemeCol_WindowBg, (255, 230, 235))
                dpg.add_theme_color(dpg.mvThemeCol_ChildBg, (255, 240, 245))
                dpg.add_theme_color(dpg.mvThemeCol_PopupBg, (255, 230, 235))
                dpg.add_theme_color(dpg.mvThemeCol_Border, (230, 180, 190))
                dpg.add_theme_color(dpg.mvThemeCol_Text, (80, 30, 60))
                dpg.add_theme_color(dpg.mvThemeCol_TextDisabled, (160, 120, 130))
                dpg.add_theme_color(dpg.mvThemeCol_Tab, (255, 200, 210))
                dpg.add_theme_color(dpg.mvThemeCol_TabHovered, (255, 180, 200))
                dpg.add_theme_color(dpg.mvThemeCol_TabActive, (255, 160, 190))
                dpg.add_theme_color(dpg.mvThemeCol_Button, (255, 190, 200))
                dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, (255, 160, 180))
                dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, (255, 130, 160))
                dpg.add_theme_color(dpg.mvThemeCol_FrameBg, (255, 220, 230))
                dpg.add_theme_color(dpg.mvThemeCol_FrameBgHovered, (255, 190, 210))
                dpg.add_theme_color(dpg.mvThemeCol_FrameBgActive, (255, 160, 180))
                dpg.add_theme_color(dpg.mvThemeCol_TitleBg, (255, 190, 200))
                dpg.add_theme_color(dpg.mvThemeCol_TitleBgActive, (255, 160, 180))
                dpg.add_theme_color(dpg.mvThemeCol_TitleBgCollapsed, (255, 160, 180))
                dpg.add_theme_color(dpg.mvThemeCol_ScrollbarBg, (51, 51, 55))
                dpg.add_theme_color(dpg.mvThemeCol_ScrollbarGrab, (255, 180, 200))
                dpg.add_theme_color(dpg.mvThemeCol_ScrollbarGrabHovered, (255, 150, 180))
                dpg.add_theme_color(dpg.mvThemeCol_ScrollbarGrabActive, (255, 130, 160))
                dpg.add_theme_color(dpg.mvThemeCol_CheckMark, (255, 110, 160))
                dpg.add_theme_color(dpg.mvThemeCol_SliderGrab, (255, 150, 190))
                dpg.add_theme_color(dpg.mvThemeCol_SliderGrabActive, (255, 120, 160))
                dpg.add_theme_color(dpg.mvThemeCol_ResizeGrip, (255, 160, 190))
                dpg.add_theme_color(dpg.mvThemeCol_ResizeGripHovered, (255, 130, 170))
                dpg.add_theme_color(dpg.mvThemeCol_ResizeGripActive, (255, 100, 150))
                dpg.add_theme_color(dpg.mvThemeCol_Separator, (78, 78, 78))

        # Default theme
        with dpg.theme() as self.default_theme:
            with dpg.theme_component(dpg.mvAll):
                dpg.add_theme_color(dpg.mvThemeCol_WindowBg, (25, 25, 25))
                dpg.add_theme_color(dpg.mvThemeCol_ChildBg, (30, 30, 35))
                dpg.add_theme_color(dpg.mvThemeCol_PopupBg, (25, 25, 25))
                dpg.add_theme_color(dpg.mvThemeCol_Border, (60, 60, 60))
                dpg.add_theme_color(dpg.mvThemeCol_Text, (255, 255, 255))
                dpg.add_theme_color(dpg.mvThemeCol_TextDisabled, (128, 128, 128))
                dpg.add_theme_color(dpg.mvThemeCol_Tab, (45, 45, 50))
                dpg.add_theme_color(dpg.mvThemeCol_TabHovered, (60, 60, 70))
                dpg.add_theme_color(dpg.mvThemeCol_TabActive, (35, 35, 45))
                dpg.add_theme_color(dpg.mvThemeCol_Button, (60, 60, 70))
                dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, (80, 80, 90))
                dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, (40, 40, 50))
                dpg.add_theme_color(dpg.mvThemeCol_FrameBg, (35, 35, 40))
                dpg.add_theme_color(dpg.mvThemeCol_FrameBgHovered, (45, 45, 55))
                dpg.add_theme_color(dpg.mvThemeCol_FrameBgActive, (30, 30, 40))
                dpg.add_theme_color(dpg.mvThemeCol_TitleBg, (30, 30, 35))
                dpg.add_theme_color(dpg.mvThemeCol_TitleBgActive, (40, 72, 119))
                dpg.add_theme_color(dpg.mvThemeCol_TitleBgCollapsed, (30, 30, 35))
                dpg.add_theme_color(dpg.mvThemeCol_ScrollbarBg, (20, 20, 25))
                dpg.add_theme_color(dpg.mvThemeCol_ScrollbarGrab, (70, 70, 80))
                dpg.add_theme_color(dpg.mvThemeCol_ScrollbarGrabHovered, (90, 90, 100))
                dpg.add_theme_color(dpg.mvThemeCol_ScrollbarGrabActive, (50, 50, 60))

        # iM sO gReEn theme
        with dpg.theme() as self.green_theme:
            with dpg.theme_component(dpg.mvAll):
                dpg.add_theme_color(dpg.mvThemeCol_WindowBg, (215, 252, 222))
                dpg.add_theme_color(dpg.mvThemeCol_ChildBg, (240, 255, 245))
                dpg.add_theme_color(dpg.mvThemeCol_PopupBg, (215, 252, 222))
                dpg.add_theme_color(dpg.mvThemeCol_Border, (180, 230, 190))
                dpg.add_theme_color(dpg.mvThemeCol_Text, (30, 80, 60))
                dpg.add_theme_color(dpg.mvThemeCol_TextDisabled, (120, 160, 130))
                dpg.add_theme_color(dpg.mvThemeCol_Tab, (166, 255, 145))
                dpg.add_theme_color(dpg.mvThemeCol_TabHovered, (123, 255, 92))
                dpg.add_theme_color(dpg.mvThemeCol_TabActive, (123, 255, 92))
                dpg.add_theme_color(dpg.mvThemeCol_Button, (166, 255, 145))
                dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, (123, 255, 92))
                dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, (76, 255, 33))
                dpg.add_theme_color(dpg.mvThemeCol_FrameBg, (215, 252, 222))
                dpg.add_theme_color(dpg.mvThemeCol_FrameBgHovered, (195, 250, 205))
                dpg.add_theme_color(dpg.mvThemeCol_FrameBgActive, (144, 252, 164))
                dpg.add_theme_color(dpg.mvThemeCol_TitleBg, (166, 255, 145))
                dpg.add_theme_color(dpg.mvThemeCol_TitleBgActive, (123, 255, 92))
                dpg.add_theme_color(dpg.mvThemeCol_TitleBgCollapsed, (123, 255, 92))
                dpg.add_theme_color(dpg.mvThemeCol_ScrollbarGrab, (180, 255, 200))
                dpg.add_theme_color(dpg.mvThemeCol_ScrollbarGrabHovered, (150, 255, 180))
                dpg.add_theme_color(dpg.mvThemeCol_ScrollbarGrabActive, (76, 255, 33))
                dpg.add_theme_color(dpg.mvThemeCol_Header, (200, 255, 210))
                dpg.add_theme_color(dpg.mvThemeCol_HeaderHovered, (170, 255, 190))
                dpg.add_theme_color(dpg.mvThemeCol_HeaderActive, (140, 255, 170))
                dpg.add_theme_color(dpg.mvThemeCol_CheckMark, (49, 255, 0))
                dpg.add_theme_color(dpg.mvThemeCol_SliderGrab, (150, 255, 190))
                dpg.add_theme_color(dpg.mvThemeCol_SliderGrabActive, (120, 255, 160))
                dpg.add_theme_color(dpg.mvThemeCol_ResizeGrip, (166, 255, 145))
                dpg.add_theme_color(dpg.mvThemeCol_ResizeGripHovered, (123, 255, 92))
                dpg.add_theme_color(dpg.mvThemeCol_ResizeGripActive, (76, 255, 33))

        # OG Flag Browser
        with dpg.theme() as self.og_flagbrowser_theme:
            with dpg.theme_component(dpg.mvAll):
                dpg.add_theme_color(dpg.mvThemeCol_WindowBg, (25, 25, 25))
                dpg.add_theme_color(dpg.mvThemeCol_PopupBg, (25, 25, 25))
                dpg.add_theme_color(dpg.mvThemeCol_TitleBg, (10, 10, 10))
                dpg.add_theme_color(dpg.mvThemeCol_TitleBgActive, (40, 72, 119))
                dpg.add_theme_color(dpg.mvThemeCol_TitleBgCollapsed, (10, 10, 10))
                dpg.add_theme_color(dpg.mvThemeCol_Tab, (50, 82, 129))
                dpg.add_theme_color(dpg.mvThemeCol_TabHovered, (40, 72, 119))
                dpg.add_theme_color(dpg.mvThemeCol_TabActive, (30, 62, 109))
                dpg.add_theme_color(dpg.mvThemeCol_Button, (45, 88, 142))
                dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, (67, 147, 247))
                dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, (15, 58, 112))
                dpg.add_theme_color(dpg.mvThemeCol_FrameBg, (35, 61, 98))
                dpg.add_theme_color(dpg.mvThemeCol_CheckMark, (65, 150, 250))
                dpg.add_theme_color(dpg.mvThemeCol_ResizeGrip, (30, 45, 65))
                dpg.add_theme_color(dpg.mvThemeCol_ResizeGripHovered, (25, 40, 60))
                dpg.add_theme_color(dpg.mvThemeCol_ResizeGripActive, (15, 30, 50))

        # OG Flag Browser 2 (exclusive for ApplicationSettings window - same colors as OG Flag Browser with small differences -w-)
        with dpg.theme() as self.og_flagbrowser2_theme:
            with dpg.theme_component(dpg.mvAll):
                dpg.add_theme_color(dpg.mvThemeCol_WindowBg, (25, 25, 25))
                dpg.add_theme_color(dpg.mvThemeCol_ChildBg, (30, 48, 72))
                dpg.add_theme_color(dpg.mvThemeCol_PopupBg, (25, 25, 25))
                dpg.add_theme_color(dpg.mvThemeCol_TitleBg, (10, 10, 10))
                dpg.add_theme_color(dpg.mvThemeCol_TitleBgActive, (40, 72, 119))
                dpg.add_theme_color(dpg.mvThemeCol_TitleBgCollapsed, (10, 10, 10))
                dpg.add_theme_color(dpg.mvThemeCol_Tab, (50, 82, 129))
                dpg.add_theme_color(dpg.mvThemeCol_TabHovered, (40, 72, 119))
                dpg.add_theme_color(dpg.mvThemeCol_TabActive, (30, 62, 109))
                dpg.add_theme_color(dpg.mvThemeCol_Button, (45, 88, 142))
                dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, (67, 147, 247))
                dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, (15, 58, 112))
                dpg.add_theme_color(dpg.mvThemeCol_FrameBg, (35, 61, 98))
                dpg.add_theme_color(dpg.mvThemeCol_CheckMark, (65, 150, 250))
                dpg.add_theme_color(dpg.mvThemeCol_ResizeGrip, (30, 45, 65))
                dpg.add_theme_color(dpg.mvThemeCol_ResizeGripHovered, (25, 40, 60))
                dpg.add_theme_color(dpg.mvThemeCol_ResizeGripActive, (15, 30, 50))

        # ====================== USER CUSTOM THEME ======================
        with dpg.theme() as self.custom_user_theme:
            with dpg.theme_component(dpg.mvAll):
                for col_constant, default_color in self.custom_user_theme_colors.items():
                    self.custom_user_theme_color_items[col_constant] = dpg.add_theme_color(
                        col_constant, default_color, category=dpg.mvThemeCat_Core
                    )

        # Set initial themes
        self.flag_browser_theme = self.pink_theme
        self.presets_theme = self.pink_theme
        self.customize_theme = self.pink_theme
        self.popup_theme = self.pink_theme

    def apply_theme_to_window(self, window_tag, theme):
        if dpg.does_item_exist(window_tag):
            dpg.bind_item_theme(window_tag, theme)

    def apply_theme_to_all(self):
        self.apply_theme_to_window("flag_browser_window", self.flag_browser_theme)
        self.apply_theme_to_window("presets_window", self.presets_theme)
        self.apply_theme_to_window("customize_window", self.customize_theme)
        self.apply_theme_to_window("proxy_window", self.flag_browser_theme)
        
        popup_windows = [
            "create_preset_window", "preset_edit_window", "preset_save_confirm_popup",
            "preset_overwrite_popup", "preset_export_unsaved_popup", "rename_preset_popup",
            "preset_rename_overwrite_popup", "import_preset_popup", "preset_name_popup",
            "add_flag_to_preset_popup", "preset_add_value_window", "clear_confirm_popup",
            "json_import_popup", "rename_popup", "preset_delete_confirm_popup"
        ]
        for tag in popup_windows:
            if dpg.does_item_exist(tag):
                dpg.bind_item_theme(tag, self.popup_theme)
        
        # Handle ApplicationSettings window
        share_enabled = getattr(self, 'share_theme_with_appsettings', False)
        if share_enabled and dpg.does_item_exist("application_settings_window"):
            # When sharing, use the flag browser theme BUT use OG Flag Browser 2 if OG Flag Browser is selected
            if self.current_theme == "og_flagbrowser":
                dpg.bind_item_theme("application_settings_window", self.og_flagbrowser2_theme)
            else:
                dpg.bind_item_theme("application_settings_window", self.flag_browser_theme)
        elif not share_enabled and dpg.does_item_exist("application_settings_window"):
            # When not sharing, always use OG Flag Browser 2
            dpg.bind_item_theme("application_settings_window", self.og_flagbrowser2_theme)

        self.update_footer_color()
        # Use a timer to avoid freezing the UI when updating asterisks and proxy colors
        threading.Timer(0.0001, self.update_asterisk_colors_in_appsettings).start()
        threading.Timer(0.0001, self.update_proxy_theme_colors).start()

    def update_asterisk_colors_in_appsettings(self):
        """Update all existing ApplicationSettings asterisks to match current theme"""
        asterisk_color = self.get_asterisk_color()
        # Loop through all cached flags and update their asterisks if they exist
        for flag in self.appsettings_flag_groups:
            tag = f"appsettings_asterisk_{flag}"
            if dpg.does_item_exist(tag):
                dpg.configure_item(tag, color=asterisk_color)

    def update_proxy_theme_colors(self):
        """Update proxy window colors to match current theme"""
        try:
            success_color = self.get_feedback_color([0, 255, 0])
            fail_color = self.get_feedback_color([255, 0, 0])
            
            # Intercepted label
            if dpg.does_item_exist("intercepted_count_text"):
                dpg.configure_item("intercepted_count_text", color=success_color)
            
            # Proxy status text
            if dpg.does_item_exist("proxy_status_text"):
                status = dpg.get_value("proxy_status_text")
                if status == "Active":
                    dpg.configure_item("proxy_status_text", color=success_color)
                else:
                    dpg.configure_item("proxy_status_text", color=fail_color)
        except:
            pass

    def update_footer_color(self):
        if dpg.does_item_exist("footer_text"):
            if self.current_theme == "custom_user":
                color = self.custom_footer_color
            else:
                color = self.footer_colors.get(self.current_theme, [140, 140, 140])
            dpg.configure_item("footer_text", color=color)

    def set_theme(self, theme_name):
        self.current_theme = theme_name
        if theme_name == "default":
            self.flag_browser_theme = self.default_theme
            self.presets_theme = self.default_theme
            self.customize_theme = self.default_theme
            self.popup_theme = self.default_theme
        elif theme_name == "iM sO gReEn":
            self.flag_browser_theme = self.green_theme
            self.presets_theme = self.green_theme
            self.customize_theme = self.green_theme
            self.popup_theme = self.green_theme
        elif theme_name == "og_flagbrowser":
            self.flag_browser_theme = self.og_flagbrowser_theme
            self.presets_theme = self.og_flagbrowser_theme
            self.customize_theme = self.og_flagbrowser_theme
            self.popup_theme = self.og_flagbrowser_theme
        elif theme_name == "custom_user":
            self.load_custom_theme_from_file()
            self.flag_browser_theme = self.custom_user_theme
            self.presets_theme = self.custom_user_theme
            self.customize_theme = self.custom_user_theme
            self.popup_theme = self.custom_user_theme
        else:  # pink
            self.flag_browser_theme = self.pink_theme
            self.presets_theme = self.pink_theme
            self.customize_theme = self.pink_theme
            self.popup_theme = self.pink_theme
        
        self.apply_theme_to_all()
        
        if dpg.does_item_exist("available_flags_list"):
            self.update_flag_list()
        if dpg.does_item_exist("enabled_flags_list"):
            self.update_enabled_flags_list()
        if dpg.does_item_exist("presets_list_child"):
            self.refresh_presets_list()

        if dpg.does_item_exist("custom_user_color_section"):
            dpg.configure_item("custom_user_color_section", show=(theme_name == "custom_user"))
        if dpg.does_item_exist("custom_apply_group"):
            dpg.configure_item("custom_apply_group", show=(theme_name == "custom_user"))

    def update_custom_user_color(self, sender, app_data, user_data):
        """This method is no longer used for real-time updates (kept only to preserve original code structure)."""
        pass

    def apply_custom_theme_changes(self, sender, app_data):
        """Apply all colors from the color pickers when the user clicks the Apply button."""
        color_list = [
            dpg.mvThemeCol_WindowBg,
            dpg.mvThemeCol_ChildBg,
            dpg.mvThemeCol_PopupBg,
            dpg.mvThemeCol_Border,
            dpg.mvThemeCol_Text,
            dpg.mvThemeCol_TextDisabled,
            dpg.mvThemeCol_Tab,
            dpg.mvThemeCol_TabHovered,
            dpg.mvThemeCol_TabActive,
            dpg.mvThemeCol_Button,
            dpg.mvThemeCol_ButtonHovered,
            dpg.mvThemeCol_ButtonActive,
            dpg.mvThemeCol_FrameBg,
            dpg.mvThemeCol_FrameBgHovered,
            dpg.mvThemeCol_FrameBgActive,
            dpg.mvThemeCol_TitleBg,
            dpg.mvThemeCol_TitleBgActive,
            dpg.mvThemeCol_TitleBgCollapsed,
            dpg.mvThemeCol_ScrollbarBg,
            dpg.mvThemeCol_ScrollbarGrab,
            dpg.mvThemeCol_ScrollbarGrabHovered,
            dpg.mvThemeCol_ScrollbarGrabActive,
            dpg.mvThemeCol_CheckMark,
            dpg.mvThemeCol_SliderGrab,
            dpg.mvThemeCol_SliderGrabActive,
            dpg.mvThemeCol_ResizeGrip,
            dpg.mvThemeCol_ResizeGripHovered,
            dpg.mvThemeCol_ResizeGripActive,
            dpg.mvThemeCol_Separator,
        ]

        for col_const in color_list:
            tag = f"custom_color_{col_const}"
            if dpg.does_item_exist(tag):
                color = dpg.get_value(tag)
                if isinstance(color, (list, tuple)):
                    color = [int(c) for c in color[:3]]
                dpg.set_value(self.custom_user_theme_color_items[col_const], color)
                if col_const in self.custom_user_theme_colors:
                    self.custom_user_theme_colors[col_const] = color

        # === Apply Feedback & Footer colors from pickers ===
        if dpg.does_item_exist("custom_feedback_success"):
            success_color = dpg.get_value("custom_feedback_success")
            if isinstance(success_color, (list, tuple)):
                self.custom_feedback_success = [int(c) for c in success_color[:3]]

        if dpg.does_item_exist("custom_feedback_fail"):
            fail_color = dpg.get_value("custom_feedback_fail")
            if isinstance(fail_color, (list, tuple)):
                self.custom_feedback_fail = [int(c) for c in fail_color[:3]]

        if dpg.does_item_exist("custom_footer_color"):
            footer_color = dpg.get_value("custom_footer_color")
            if isinstance(footer_color, (list, tuple)):
                self.custom_footer_color = [int(c) for c in footer_color[:3]]

        self.save_custom_theme_to_file()   # Save to Custom theme/custom theme.json
        self.apply_theme_to_all()
        # Update asterisk and proxy colors after applying custom theme
        threading.Timer(0.0001, self.update_asterisk_colors_in_appsettings).start()
        threading.Timer(0.0001, self.update_proxy_theme_colors).start()
        self.show_feedback("Custom theme colors applied successfully!", [0, 255, 0])
        self.show_feedback("Custom theme colors applied successfully!", [0, 255, 0])

    def theme_radio_callback(self, sender, app_data):
        if app_data == "Pink Theme (default)":
            self.set_theme("pink")
        elif app_data == "iM sO gReEn":
            self.set_theme("iM sO gReEn")
        elif app_data == "OG Flag Browser":
            self.set_theme("og_flagbrowser")
        elif app_data == "Custom theme":
            self.set_theme("custom_user")
        else:
            self.set_theme("default")

    def toggle_share_theme(self, sender, app_data):
        """Toggle sharing the current theme with ApplicationSettings window"""
        self.share_theme_with_appsettings = app_data
        self._save_developer_options_config()
        
        if app_data:
            # Apply current theme to ApplicationSettings window
            if dpg.does_item_exist("application_settings_window"):
                # When sharing, use the flag browser theme BUT use OG Flag Browser 2 if OG Flag Browser is selected
                if self.current_theme == "og_flagbrowser":
                    dpg.bind_item_theme("application_settings_window", self.og_flagbrowser2_theme)
                else:
                    dpg.bind_item_theme("application_settings_window", self.flag_browser_theme)
        else:
            # Revert ApplicationSettings to its original theme (OG Flag Browser 2)
            if dpg.does_item_exist("application_settings_window"):
                dpg.bind_item_theme("application_settings_window", self.og_flagbrowser2_theme)
        # Update asterisk and proxy colors with a small delay to prevent freezing the UI
        threading.Timer(0.05, self.update_asterisk_colors_in_appsettings).start()
        threading.Timer(0.05, self.update_proxy_theme_colors).start()

    def toggle_remove_size_limit(self, sender, app_data):
        """Toggle the minimum size limit for the flag browser window"""
        self.remove_size_limit = app_data
        self._save_developer_options_config()
        
        # Update the window's minimum size
        if dpg.does_item_exist("flag_browser_window"):
            if app_data:
                dpg.configure_item("flag_browser_window", min_size=[1, 1])
            else:
                dpg.configure_item("flag_browser_window", min_size=[310, 426])

    def toggle_convert_suffix(self, sender, app_data):
        """Toggle converting suffix flags (_PlaceFilter etc.) to base flags"""
        self.convert_suffix_to_base = app_data
        self._save_developer_options_config()
        
        # Refresh ApplicationSettings window to apply the change
        self.appsettings_flag_groups.clear()
        if dpg.does_item_exist("appsettings_list"):
            self.refresh_application_settings_list()

    def toggle_show_suffix_in_appsettings(self, sender, app_data):
        """Toggle showing suffix flags (_PlaceFilter, _UniverseFilter) in ApplicationSettings"""
        self.show_suffix_in_appsettings = app_data
        self._save_developer_options_config()
        
        # Refresh ApplicationSettings window to apply the change
        self.appsettings_flag_groups.clear()
        if dpg.does_item_exist("appsettings_list"):
            self.refresh_application_settings_list()
