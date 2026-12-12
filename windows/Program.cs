using System;
using System.IO;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;

namespace Handover
{
    internal static class Program
    {
        private const string Instance = @"Local\Handover.66D342CA-7AEC-4673-A745-968CBE8CEC6A";
        internal static readonly string Profile = Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Handover");

        [STAThread]
        private static int Main(string[] args)
        {
            bool exit = Array.IndexOf(args, "--exit") >= 0;
            bool background = Array.IndexOf(args, "--background") >= 0;
            // Events are session-local so launching the widget via Remote Desktop
            // cannot activate the app in a different Windows session.
            using var showRequest = new EventWaitHandle(false, EventResetMode.AutoReset, Instance + ".Show");
            using var exitRequest = new EventWaitHandle(false, EventResetMode.AutoReset, Instance + ".Exit");
            using var mutex = new Mutex(true, Instance, out bool first);
            if (!first)
            {
                if (!exit)
                {
                    if (!background) showRequest.Set();
                    return 0;
                }
                exitRequest.Set();
                try { return mutex.WaitOne(TimeSpan.FromSeconds(10)) ? 0 : 1; }
                catch (AbandonedMutexException) { return 0; }
            }
            if (exit) return 0;

            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            try
            {
                Directory.CreateDirectory(Profile);
                CoreWebView2Environment.SetLoaderDllFolderPath(AppDomain.CurrentDomain.BaseDirectory);
                using var widget = new Widget();
                // Create the handle before accepting notifications, including when
                // starting directly in the tray with no visible form.
                widget.StartTray();
                var open = Watch(showRequest, widget, widget.Summon);
                var close = Watch(exitRequest, widget, widget.Quit);
                try
                {
                    if (!background) widget.BeginInvoke((Action)widget.Summon);
                    Application.Run();
                }
                finally
                {
                    open.Unregister(null);
                    close.Unregister(null);
                }
                return 0;
            }
            catch (Exception e)
            {
                MessageBox.Show("Handover couldn’t start.\n\n" + e.Message, "Handover",
                    MessageBoxButtons.OK, MessageBoxIcon.Error);
                return 1;
            }
            finally
            {
                mutex.ReleaseMutex();
            }
        }

        private static RegisteredWaitHandle Watch(WaitHandle signal, Control owner, Action action)
        {
            return ThreadPool.RegisterWaitForSingleObject(signal, (_, __) =>
            {
                try { owner.BeginInvoke(action); }
                catch (InvalidOperationException) { /* Shutting down. */ }
            }, null, Timeout.Infinite, false);
        }
    }
}
