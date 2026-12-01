"""Keybinds and global hotkey registration."""

import dearpygui.dearpygui as dpg
import keyboard
import json
import os
import threading
from collections import defaultdict


class HotkeysMixin:
    def clear_keybind(self, s, a, flag):
        if flag in self.keybinds:
            del self.keybinds[flag]
        self.save_json()
        self.register_all_hotkeys()
        dpg.configure_item(f"keybind_button_{flag}", label="Keybind: none")
        dpg.configure_item(f"clear_keybind_button_{flag}", show=False)

    def set_keybind(self, s, a, flag):
        if self.is_setting_keybind or self.is_setting_preset_keybind:
            return
        self.is_setting_keybind = True
        self.register_all_hotkeys()
        dpg.configure_item(f"keybind_button_{flag}", label="Keybind: waiting for input...")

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
                
                # Check if this keybind conflicts with toggle overlay keybind
                if keybind_str.upper() == self.hotkey.upper():
                    self.show_feedback("Cannot set same keybind as Toggle Overlay.", [255, 0, 0])
                    dpg.configure_item(f"keybind_button_{flag}", label=f"Keybind: {self.keybinds.get(flag, 'None')}")
                    return
                
                self.keybinds[flag] = keybind_str
                self.save_json()
                dpg.configure_item(f"keybind_button_{flag}", label=f"Keybind: {keybind_str}")
                dpg.configure_item(f"clear_keybind_button_{flag}", show=True)
            finally:
                self.is_setting_keybind = False
                self.register_all_hotkeys()

        threading.Thread(target=capture_key, daemon=True).start()

    def set_toggle_overlay_keybind(self, s, a):
        if self.is_setting_keybind or self.is_setting_preset_keybind or self.is_setting_toggle_keybind:
            return
        self.is_setting_toggle_keybind = True
        # Unregister current hotkey before capturing new one
        for key in list(self.hotkey_handlers.keys()):
            if self.hotkey in key:
                try:
                    handler = self.hotkey_handlers.pop(key)
                    keyboard.remove_hotkey(handler)
                except:
                    pass
        dpg.configure_item("toggle_overlay_keybind_button", label="waiting for input...")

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
                
                # Fix Insert casing to match default
                if main_key == "INSERT":
                    main_key = "Insert"
                
                keybind_str = " + ".join(sorted(modifiers) + [main_key]) if modifiers else main_key
                
                # Check if this keybind conflicts with any modified flag keybind
                conflicting = False
                for flag, kb in self.keybinds.items():
                    if kb.upper() == keybind_str.upper():
                        conflicting = True
                        break
                
                if conflicting:
                    # Reject - show feedback and restore old keybind
                    self.show_feedback("Cannot set same keybind as modified flag.", [255, 0, 0])
                    dpg.configure_item("toggle_overlay_keybind_button", label=f"{self.hotkey}")
                    self.register_all_hotkeys()
                    return
                
                self.hotkey = keybind_str
                
                # Update UI
                dpg.configure_item("toggle_overlay_keybind_button", label=f"{keybind_str}")
                # Only show X button if keybind is NOT the default (Insert)
                dpg.configure_item("clear_toggle_keybind_button", show=(keybind_str.lower() != self.default_hotkey.lower()))
                
                # Update menu item
                if dpg.does_item_exist("toggle_overlay_menu_item"):
                    dpg.configure_item("toggle_overlay_menu_item", label=f"Toggle Overlay ({keybind_str})")
                
                # Re-register all hotkeys (including the new toggle keybind)
                self.register_all_hotkeys()
                
                # Save config
                self.save_toggle_overlay_keybind_config()
            finally:
                self.is_setting_toggle_keybind = False

        threading.Thread(target=capture_key, daemon=True).start()

    def clear_toggle_overlay_keybind(self, s, a):
        # Unregister current hotkey
        for key in list(self.hotkey_handlers.keys()):
            if self.hotkey in key:
                try:
                    handler = self.hotkey_handlers.pop(key)
                    keyboard.remove_hotkey(handler)
                except:
                    pass
        
        self.hotkey = self.default_hotkey
        
        # Update UI
        dpg.configure_item("toggle_overlay_keybind_button", label=f"{self.default_hotkey}")
        dpg.configure_item("clear_toggle_keybind_button", show=False)
        
        # Update menu item
        if dpg.does_item_exist("toggle_overlay_menu_item"):
            dpg.configure_item("toggle_overlay_menu_item", label=f"Toggle Overlay ({self.default_hotkey})")
        
        # Re-register all hotkeys
        self.register_all_hotkeys()
        
        # Save config
        self.save_toggle_overlay_keybind_config()

    def _save_developer_options_config(self):
        """Save developer options state to config.json"""
        try:
            # Read existing config
            config = {}
            if os.path.exists("config.json"):
                with open("config.json", "r", encoding="utf-8") as f:
                    config = json.load(f)
            
            # Build binary string: share_theme, use_zflag, remove_size_limit, show_suffix, convert_suffix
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
            
            with open("config.json", "w", encoding="utf-8") as f:
                json.dump(config, f, indent=4)
        except:
            pass

    def save_toggle_overlay_keybind_config(self):
        try:
            with open("config.json", "r", encoding="utf-8") as f:
                config = json.load(f)
            config["toggle_overlay_keybind"] = self.hotkey
            with open("config.json", "w", encoding="utf-8") as f:
                json.dump(config, f, indent=4)
        except:
            pass

    def _parse_keybind(self, keybind_str):
        """Parse a keybind string into (modifiers_list, main_key).
        e.g. 'ctrl + shift + f1' -> (['ctrl', 'shift'], 'f1')
             'Insert' -> ([], 'insert')
        """
        parts = [p.strip().lower() for p in keybind_str.split("+")]
        if len(parts) == 1:
            return [], parts[0]
        return parts[:-1], parts[-1]

    def _make_press_handler(self, keybind_str, modifiers, callback):
        """Create an on_press_key handler that checks modifiers manually.
        This fires even when other non-modifier keys (like WASD) are held."""
        def on_press(event):
            # Check all required modifiers are held
            for mod in modifiers:
                if not keyboard.is_pressed(mod):
                    return
            callback()
        return on_press

    def register_all_hotkeys(self):
        # Remove all previously registered handlers
        for key, handler in list(self.hotkey_handlers.items()):
            try:
                keyboard.unhook(handler)
            except:
                try:
                    keyboard.remove_hotkey(handler)
                except:
                    pass
        self.hotkey_handlers.clear()

        if self.is_setting_keybind or self.is_setting_preset_keybind:
            return

        keybind_to_flags = defaultdict(list)
        for flag, keybind in self.keybinds.items():
            keybind_to_flags[keybind].append(flag)

        for keybind_str, flags_list in keybind_to_flags.items():
            # Skip flag keybinds that conflict with toggle overlay keybind
            if keybind_str.upper() == self.hotkey.upper():
                continue
            
            modifiers, main_key = self._parse_keybind(keybind_str)

            def make_batch_callback(flist=flags_list, kb_str=keybind_str):
                def callback():
                    if kb_str not in self.keybind_pressed or not self.keybind_pressed[kb_str]:
                        self.keybind_pressed[kb_str] = True
                        self.batch_toggle_flags(flist)
                return callback

            def make_release_callback(kb_str=keybind_str):
                def on_release(e=None):
                    if kb_str in self.keybind_pressed:
                        self.keybind_pressed[kb_str] = False
                return on_release

            try:
                press_handler = self._make_press_handler(keybind_str, modifiers, make_batch_callback())
                handler_press = keyboard.on_press_key(main_key, press_handler, suppress=False)
                self.hotkey_handlers[keybind_str + "_press"] = handler_press

                handler_release = keyboard.on_release_key(main_key, make_release_callback())
                self.hotkey_handlers[keybind_str + "_release"] = handler_release

            except:
                pass

        # Register toggle overlay keybind
        try:
            toggle_kb = self.hotkey
            modifiers, main_key = self._parse_keybind(self.hotkey)
            parts = self.hotkey.split(" + ")
            
            def toggle_callback():
                # Only trigger if not already pressed (prevent repeats while held)
                if toggle_kb not in self.keybind_pressed or not self.keybind_pressed[toggle_kb]:
                    self.keybind_pressed[toggle_kb] = True
                    self.toggle_overlay()
            
            def toggle_release_callback():
                if toggle_kb in self.keybind_pressed:
                    self.keybind_pressed[toggle_kb] = False
            
            # Register press handler using on_press_key + modifier check
            press_handler = self._make_press_handler(self.hotkey, modifiers, toggle_callback)
            handler_press = keyboard.on_press_key(main_key, press_handler, suppress=False)
            self.hotkey_handlers[toggle_kb + "_press"] = handler_press
            
            # Register release handler - listen for all keys in the combination
            for part in parts:
                def make_release_handler(key=part.lower()):
                    def on_release(e=None):
                        # Check if all modifier keys are released
                        toggle_release_callback()
                    return on_release
                keyboard.on_release_key(part.lower(), make_release_handler())
            
            # Also register a general release handler using the full hotkey
            if " + " in self.hotkey:
                main_key_release = self.hotkey.split(" + ")[-1].lower()
            else:
                main_key_release = self.hotkey.lower()
            
            keyboard.on_release_key(main_key_release, lambda e=None: toggle_release_callback())

        except Exception as e:
            print(f"Error registering toggle keybind: {e}")
