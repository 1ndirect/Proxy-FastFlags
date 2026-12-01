"""Feedback messages, popups and small UI helpers."""

import dearpygui.dearpygui as dpg
import time
import threading
import pyperclip


class UIHelpersMixin:
    def get_shortened_path(self, path: str, max_chars: int) -> str:
        if not path:
            return ""
        if len(path) <= max_chars:
            return path
        return "..." + path[-(max_chars - 3):]

    def update_json_path_display(self):
        if not dpg.does_item_exist("json_path_input"):
            return
        try:
            win_width = dpg.get_item_width("flag_browser_window")
            available_pixels = max(210, win_width - 100)
            char_width = 7.75
            available_chars = max(25, int(available_pixels / char_width))
            shortened = self.get_shortened_path(self.JSON_PATH, available_chars)
            dpg.set_value("json_path_input", shortened)
        except:
            shortened = self.get_shortened_path(self.JSON_PATH, 65)
            dpg.set_value("json_path_input", shortened)

    def get_feedback_color(self, base_color):
        """Returns the correct color to use for feedback messages when in custom theme"""
        if self.current_theme != "custom_user":
            return base_color

        if base_color == [0, 255, 0]:      # success
            return self.custom_feedback_success
        elif base_color == [255, 0, 0]:    # fail
            return self.custom_feedback_fail
        return base_color

    def get_asterisk_color(self):
        """Returns the color for ApplicationSettings asterisk.
        Only follows the feedback success theme when sharing is enabled."""
        share_enabled = getattr(self, 'share_theme_with_appsettings', False)
        if share_enabled and self.current_theme == "custom_user":
            return self.custom_feedback_success
        return [0, 255, 0]  # Default green

    def show_feedback(self, message: str, color: list):
        if self.notification_timer is not None:
            try:
                self.notification_timer.cancel()
            except:
                pass

        final_color = self.get_feedback_color(color)

        dpg.set_value("json_feedback", message)
        dpg.configure_item("json_feedback", color=final_color)
        self.notification_timer = threading.Timer(5.0, self.hide_feedback)
        self.notification_timer.daemon = True
        self.notification_timer.start()

    def show_proxy_feedback(self, message: str, color: list, tag="proxy_feedback"):
        """Show feedback; run() performs the delayed hide on the GUI thread."""
        try:
            if not dpg.does_item_exist(tag):
                return
            dpg.set_value(tag, message)
            dpg.configure_item(tag, color=self.get_feedback_color(color))
            self._proxy_feedback_hide_at = time.monotonic() + 5.0
        except Exception:
            pass

    def hide_feedback(self):
        if dpg.does_item_exist("json_feedback"):
            dpg.set_value("json_feedback", "")

    def show_rename_feedback(self, message: str, color: list):
        if self.rename_notification_timer is not None:
            try:
                self.rename_notification_timer.cancel()
            except:
                pass
        if dpg.does_item_exist("rename_feedback"):
            final_color = self.get_feedback_color(color)
            dpg.set_value("rename_feedback", message)
            dpg.configure_item("rename_feedback", color=final_color)
        self.rename_notification_timer = threading.Timer(5.0, self.hide_rename_feedback)
        self.rename_notification_timer.daemon = True
        self.rename_notification_timer.start()

    def hide_rename_feedback(self):
        if dpg.does_item_exist("rename_feedback"):
            dpg.set_value("rename_feedback", "")

    def show_create_preset_feedback(self, message: str, color: list):
        if self.create_preset_feedback_timer is not None:
            try:
                self.create_preset_feedback_timer.cancel()
            except:
                pass

        final_color = self.get_feedback_color(color)

        if dpg.does_item_exist("create_preset_feedback"):
            dpg.set_value("create_preset_feedback", message)
            dpg.configure_item("create_preset_feedback", color=final_color)
        self.create_preset_feedback_timer = threading.Timer(5.0, self.hide_create_preset_feedback)
        self.create_preset_feedback_timer.daemon = True
        self.create_preset_feedback_timer.start()

    def hide_create_preset_feedback(self):
        if dpg.does_item_exist("create_preset_feedback"):
            dpg.set_value("create_preset_feedback", "")

    def show_import_preset_name_feedback(self, message: str, color: list):
        if self.import_preset_name_feedback_timer is not None:
            try:
                self.import_preset_name_feedback_timer.cancel()
            except:
                pass

        final_color = self.get_feedback_color(color)

        if dpg.does_item_exist("import_preset_name_feedback"):
            dpg.set_value("import_preset_name_feedback", message)
            dpg.configure_item("import_preset_name_feedback", color=final_color)
        self.import_preset_name_feedback_timer = threading.Timer(5.0, self.hide_import_preset_name_feedback)
        self.import_preset_name_feedback_timer.daemon = True
        self.import_preset_name_feedback_timer.start()

    def hide_import_preset_name_feedback(self):
        if dpg.does_item_exist("import_preset_name_feedback"):
            dpg.set_value("import_preset_name_feedback", "")

    def show_rename_preset_feedback(self, message: str, color: list):
        if self.rename_notification_timer is not None:
            try:
                self.rename_notification_timer.cancel()
            except:
                pass
        if dpg.does_item_exist("rename_preset_feedback"):
            final_color = self.get_feedback_color(color)
            dpg.set_value("rename_preset_feedback", message)
            dpg.configure_item("rename_preset_feedback", color=final_color)
        self.rename_notification_timer = threading.Timer(5.0, self.hide_rename_preset_feedback)
        self.rename_notification_timer.daemon = True
        self.rename_notification_timer.start()

    def hide_rename_preset_feedback(self):
        if dpg.does_item_exist("rename_preset_feedback"):
            dpg.set_value("rename_preset_feedback", "")

    def copy_full_path_to_clipboard(self, sender, app_data, user_data):
        try:
            pyperclip.copy(self.JSON_PATH)
            self.show_feedback("Full path copied to clipboard!", [0, 255, 0])
        except Exception as e:
            self.show_feedback(f"Copy failed: {str(e)}", [255, 0, 0])

    def center_popup(self, tag):
        try:
            vp_w = dpg.get_viewport_width()
            vp_h = dpg.get_viewport_height()
            win_w = dpg.get_item_width(tag)
            win_h = dpg.get_item_height(tag)
            title_offset = 38
            x = (vp_w - win_w) // 2 - 10
            y = (vp_h - win_h) // 2 - title_offset // 2
            dpg.set_item_pos(tag, [max(20, x), max(20, y)])
        except:
            pass

    def create_light_pink_theme(self):
        pass
