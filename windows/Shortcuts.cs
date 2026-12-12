using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Windows.Forms;

namespace Handover
{
    internal sealed class Shortcuts : IDisposable
    {
        private const uint Ctrl = 2, Alt = 1, Shift = 4, NoRepeat = 0x4000;
        internal const int Id = 0x4711;
        internal const int Message = 0x0312;
        private const string Off = "Off";

        [DllImport("user32.dll", SetLastError = true)]
        private static extern bool RegisterHotKey(IntPtr hwnd, int id, uint modifiers, uint key);

        [DllImport("user32.dll")]
        private static extern bool UnregisterHotKey(IntPtr hwnd, int id);

        private readonly Dictionary<string, (uint flags, Keys key)> choices = new()
        {
            [Settings.DefaultShortcut] = (Ctrl | Shift, Keys.D8),
            ["Ctrl+Shift+9"] = (Ctrl | Shift, Keys.D9),
            ["Ctrl+Alt+H"] = (Ctrl | Alt, Keys.H),
            [Off] = (0, Keys.None)
        };

        private readonly ToolStripMenuItem menu;
        private readonly NotifyIcon tray;
        private IntPtr handle;
        private string current = Off;

        internal Shortcuts(ToolStripMenuItem menu, NotifyIcon tray)
        {
            this.menu = menu;
            this.tray = tray;
            foreach (string name in choices.Keys)
                menu.DropDownItems.Add(name, null, (_, __) => Select(name));
        }

        internal void Attach(IntPtr window)
        {
            handle = window;
            var saved = Settings.Read(Settings.ShortcutFile);
            var preferred = choices.ContainsKey(saved) ? saved : Settings.DefaultShortcut;
            if (!Register(preferred))
                tray.ShowBalloonTip(5000, "Shortcut unavailable",
                    preferred + " is in use. Choose another shortcut from the Handover tray menu.",
                    ToolTipIcon.Warning);
            UpdateMenu();
        }

        private bool Register(string name)
        {
            var key = choices[name];
            if (name != Off && !RegisterHotKey(handle, Id, key.flags | NoRepeat, (uint)key.key)) return false;
            current = name;
            return true;
        }

        private void Select(string name)
        {
            if (current == name) return;
            var previous = current;
            Clear();
            if (!Register(name))
            {
                Register(previous);
                MessageBox.Show(name + " is already in use. Choose another shortcut or turn off the browser launcher.",
                    "Handover", MessageBoxButtons.OK, MessageBoxIcon.Information);
            }
            else Settings.Save(Settings.ShortcutFile, name);
            UpdateMenu();
        }

        private void UpdateMenu()
        {
            foreach (ToolStripMenuItem item in menu.DropDownItems) item.Checked = item.Text == current;
            tray.Text = current == Off ? "Handover" : "Handover  ·  " + current;
        }

        private void Clear()
        {
            if (current != Off) UnregisterHotKey(handle, Id);
            current = Off;
        }

        public void Dispose()
        {
            Clear();
            handle = IntPtr.Zero;
        }
    }
}
