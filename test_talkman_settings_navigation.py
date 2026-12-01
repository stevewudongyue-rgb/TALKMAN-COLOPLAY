"""设置侧栏导航与精简页标题的界面回归。"""
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace
import unittest

from talkman_settings_ui import SettingsPanelMixin
from talkman_settings_viewport import SettingsViewport


class SettingsNavigationTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        style = ttk.Style(self.root)
        style.theme_use("clam")
        self.viewport = SettingsViewport(
            self.root,
            self.root,
            {"bg": "#000000", "text": "#e8e8e8", "muted": "#999999",
             "button": "#111111", "hover": "#222222", "select": "#333333"},
        )
        self.viewport.pack(fill="both", expand=True)

    def tearDown(self):
        self.root.destroy()

    def test_sidebar_selects_page_without_top_tabs(self):
        voice = self.viewport.add_page("asr", "语音")
        target = self.viewport.add_page("target", "填入目标")
        self.root.update_idletasks()

        self.viewport.navigation_buttons["target"].invoke()

        self.assertEqual(self.viewport.notebook.select(), str(target))
        style = ttk.Style(self.root)
        layout = style.layout("Settings.TNotebook")
        tab_layout = style.layout("Settings.TNotebook.Tab")
        self.assertEqual([element for element, _options in layout], ["Notebook.client"])
        self.assertEqual([element for element, _options in tab_layout], ["null"])
        self.assertEqual(str(voice), self.viewport.notebook.tabs()[0])

    def test_page_heading_contains_no_explanatory_copy(self):
        parent = ttk.Frame(self.root)
        panel = SimpleNamespace(fonts=SimpleNamespace(ui="TkDefaultFont"))

        SettingsPanelMixin._settings_title(panel, parent, "语音识别")

        labels = [child.cget("text") for child in parent.winfo_children()
                  if isinstance(child, ttk.Label)]
        self.assertEqual(labels, ["语音识别"])


if __name__ == "__main__":
    unittest.main()
