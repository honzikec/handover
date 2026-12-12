using System;
using System.IO;

namespace Handover
{
    internal static class Settings
    {
        internal const string ServerFile = "server.txt";
        internal const string ShortcutFile = "shortcut.txt";
        internal const string DefaultShortcut = "Ctrl+Shift+8";

        internal static string Read(string name)
        {
            string path = Path.Combine(Program.Profile, name);
            if (!File.Exists(path) && name == ServerFile)
                path = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, ServerFile);
            return File.Exists(path) ? File.ReadAllText(path).Trim() : "";
        }

        internal static void Save(string name, string value)
        {
            File.WriteAllText(Path.Combine(Program.Profile, name), value);
        }

        // Separate origins keep separate IndexedDB stores. Never accept passwords
        // or query strings (including sync keys) in a server configuration file.
        internal static Uri ParseServer(string address)
        {
            if (string.IsNullOrWhiteSpace(address)) return null;
            var raw = address.Trim();
            if (!Uri.TryCreate(raw, UriKind.Absolute, out var uri)
                || string.IsNullOrEmpty(uri.Host) || uri.UserInfo.Length != 0
                || raw.Contains("\\") || raw.Contains("@") || raw.Contains("?") || raw.Contains("#")
                || uri.AbsolutePath != "/") return null;
            bool loopback = uri.Host == "127.0.0.1" || uri.Host == "localhost" || uri.Host == "[::1]";
            if (uri.Scheme != "https" && !(uri.Scheme == "http" && loopback)) return null;
            return uri;
        }

        internal static bool SameOrigin(Uri server, string target)
        {
            return server != null && Uri.TryCreate(target, UriKind.Absolute, out var uri)
                && uri.UserInfo.Length == 0 && uri.Scheme == server.Scheme
                && uri.IdnHost == server.IdnHost && uri.Port == server.Port;
        }
    }
}
