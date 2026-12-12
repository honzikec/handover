using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace Handover
{
    internal sealed class Widget : Form
    {
        private readonly NotifyIcon tray;
        private readonly ContextMenuStrip menu;
        private readonly Shortcuts shortcuts;
        private readonly Welcome welcome;
        private WebView2 browser;
        private Uri server;
        private bool started, quitting, trayReady;

        internal Widget()
        {
            Text = "Handover";
            Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
            BackColor = Color.FromArgb(250, 249, 245);
            Font = new Font("Segoe UI", 10);
            StartPosition = FormStartPosition.CenterScreen;
            AutoScaleDimensions = new SizeF(96, 96);
            AutoScaleMode = AutoScaleMode.Dpi;
            ClientSize = new Size(560, 665);
            MinimumSize = new Size(350, 370);
            MaximizeBox = false;

            server = Settings.ParseServer(Settings.Read(Settings.ServerFile));
            welcome = new Welcome(Icon);
            Controls.Add(welcome);
            menu = new ContextMenuStrip();
            menu.Items.Add("Show Handover", null, (_, __) => Summon());
            var shortcutMenu = new ToolStripMenuItem("Keyboard shortcut");
            menu.Items.Add(shortcutMenu);
            menu.Items.Add("Server address…", null, (_, __) => ChangeServer());
            menu.Items.Add("Reload widget", null, (_, __) => { ShowWindow(); LoadWidget(); });
            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add("Quit Handover", null, (_, __) => Quit());
            tray = new NotifyIcon { Text = Text, Icon = Icon, ContextMenuStrip = menu };
            tray.MouseClick += (_, e) => { if (e.Button == MouseButtons.Left) Summon(); };
            shortcuts = new Shortcuts(shortcutMenu, tray);
        }

        internal void StartTray()
        {
            tray.Visible = true;
            shortcuts.Attach(Handle);
            trayReady = true;
        }

        protected override void OnHandleCreated(EventArgs e)
        {
            base.OnHandleCreated(e);
            if (trayReady) shortcuts.Attach(Handle);
        }

        protected override void OnHandleDestroyed(EventArgs e)
        {
            if (trayReady) shortcuts.Dispose();
            base.OnHandleDestroyed(e);
        }

        protected override void WndProc(ref Message m)
        {
            if (m.Msg == Shortcuts.Message && m.WParam.ToInt32() == Shortcuts.Id)
            {
                Summon();
                return;
            }
            base.WndProc(ref m);
        }

        private void ShowWindow()
        {
            started = true;
            if (WindowState == FormWindowState.Minimized) WindowState = FormWindowState.Normal;
            if (!Visible) Show();
            // The desktop size and visible monitors can change on an RDP reconnect.
            var area = Screen.FromRectangle(Bounds).WorkingArea;
            if (!area.Contains(Bounds))
            {
                int width = Math.Min(Width, area.Width);
                int height = Math.Min(Height, area.Height);
                Bounds = new Rectangle(area.Left + (area.Width - width) / 2,
                    area.Top + (area.Height - height) / 2, width, height);
            }
            Activate();
        }

        internal void Summon()
        {
            if (quitting) return;
            bool first = !started;
            ShowWindow();
            if (first) LoadWidget();
            else if (!welcome.Visible) browser?.Focus();
        }

        private void ChangeServer()
        {
            ShowWindow();
            ReleaseBrowser();
            welcome.Configure(server, uri =>
            {
                Settings.Save(Settings.ServerFile, uri.AbsoluteUri);
                server = uri;
                LoadWidget();
            }, LoadWidget);
        }

        private void ShowFailure(string message)
        {
            welcome.Message("Couldn’t open Handover", message, "Try again", LoadWidget,
                "Change server", ChangeServer);
        }

        private void ReleaseBrowser()
        {
            var previous = browser;
            browser = null;
            previous?.Dispose();
        }

        private async void LoadWidget()
        {
            if (server == null)
            {
                ChangeServer();
                return;
            }
            // Keep the profile outside the installation directory. Updates and
            // uninstall must not remove pending notes, drafts or saved pairing.
            ReleaseBrowser();
            welcome.Message("Opening Handover…", server.Authority);
            var view = new WebView2
            {
                Dock = DockStyle.Fill,
                DefaultBackgroundColor = BackColor,
                CreationProperties = new CoreWebView2CreationProperties
                {
                    UserDataFolder = Path.Combine(Program.Profile, "WebView2")
                }
            };
            browser = view;
            Controls.Add(view);
            welcome.BringToFront();
            try
            {
                await view.EnsureCoreWebView2Async();
                if (browser != view || quitting) return;
                view.AllowExternalDrop = false;
                var core = view.CoreWebView2;
                core.Settings.IsBuiltInErrorPageEnabled = false;
                core.Settings.AreHostObjectsAllowed = false;
                core.Settings.IsWebMessageEnabled = true;
                core.Settings.AreDevToolsEnabled = false;
                core.Settings.AreBrowserAcceleratorKeysEnabled = false;
                core.Settings.IsPasswordAutosaveEnabled = false;
                core.Settings.IsGeneralAutofillEnabled = false;
                core.NewWindowRequested += (_, e) => e.Handled = true;
                bool initialNavigation = true;
                core.NavigationStarting += (_, e) =>
                {
                    if (Settings.SameOrigin(server, e.Uri)) return;
                    e.Cancel = true;
                    if (browser == view && initialNavigation)
                        ShowFailure("The address redirects to another site. Enter the final Handover address.");
                };
                core.NavigationCompleted += (_, e) =>
                {
                    if (quitting || browser != view) return;
                    if (!e.IsSuccess || e.HttpStatusCode >= 400)
                    {
                        if (e.WebErrorStatus != CoreWebView2WebErrorStatus.OperationCanceled)
                            ShowFailure("Check your connection to " + server.Authority +
                                ". The first launch needs access to the server.");
                        return;
                    }
                    initialNavigation = false;
                    welcome.Hide();
                    if (Visible) view.Focus();
                };
                // The only desktop command accepted from the configured site is
                // to dismiss this window. No filesystem or native objects are exposed.
                core.WebMessageReceived += (_, e) =>
                {
                    if (browser == view && !quitting && Settings.SameOrigin(server, e.Source)
                        && e.WebMessageAsJson == "\"hide\"") Hide();
                };
                core.WindowCloseRequested += (_, __) =>
                {
                    if (!quitting && browser == view) Hide();
                };
                core.ProcessFailed += (_, e) =>
                {
                    if (!quitting && browser == view &&
                        (e.ProcessFailedKind == CoreWebView2ProcessFailedKind.BrowserProcessExited ||
                         e.ProcessFailedKind == CoreWebView2ProcessFailedKind.RenderProcessExited))
                        ShowFailure("The browser component stopped. Reopen the widget to resume.");
                };
                // Navigate directly so the site's service worker can start offline.
                core.Navigate(new Uri(server, "/?widget=1&desktop=windows").AbsoluteUri);
            }
            catch (WebView2RuntimeNotFoundException)
            {
                if (quitting || browser != view) return;
                welcome.Message("Install Microsoft WebView2",
                    "Handover needs the WebView2 Evergreen Runtime. Install it from Microsoft, then try again.",
                    "Get WebView2", () => Process.Start(new ProcessStartInfo(
                        "https://developer.microsoft.com/microsoft-edge/webview2/#download") { UseShellExecute = true }),
                    "Try again", LoadWidget);
            }
            catch (Exception ex)
            {
                if (!quitting && browser == view) ShowFailure(ex.Message);
            }
        }

        protected override bool ProcessCmdKey(ref Message msg, Keys keyData)
        {
            if (keyData == Keys.Escape && welcome.Visible)
            {
                Hide();
                return true;
            }
            return base.ProcessCmdKey(ref msg, keyData);
        }

        protected override void OnFormClosing(FormClosingEventArgs e)
        {
            // Esc and automatic save-close are handled by the web app. Treat
            // Alt+F4 and the caption close button the same way, keeping sync alive.
            if (!quitting && e.CloseReason == CloseReason.UserClosing)
            {
                e.Cancel = true;
                Hide();
            }
            base.OnFormClosing(e);
        }

        internal void Quit()
        {
            if (quitting) return;
            quitting = true;
            Close();
        }

        protected override void OnFormClosed(FormClosedEventArgs e)
        {
            quitting = true;
            base.OnFormClosed(e);
            Application.ExitThread();
        }

        protected override void Dispose(bool disposing)
        {
            if (disposing)
            {
                trayReady = false;
                shortcuts?.Dispose();
                tray?.Dispose();
                menu?.Dispose();
            }
            base.Dispose(disposing);
        }
    }
}
