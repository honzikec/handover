using System;
using System.Drawing;
using System.Windows.Forms;

namespace Handover
{
    // Native setup and connection recovery stay available even when the site
    // has never loaded or Windows is missing the WebView2 Runtime.
    internal sealed class Welcome : Panel
    {
        private readonly TableLayoutPanel body;
        private readonly Label heading, detail;
        private readonly TextBox address;
        private readonly Button primary, secondary;
        private Action accept, cancel;

        internal Welcome(Icon icon)
        {
            Dock = DockStyle.Fill;
            AutoScroll = true;
            BackColor = Color.FromArgb(250, 249, 245);
            ForeColor = Color.FromArgb(41, 40, 35);
            body = new TableLayoutPanel
            {
                ColumnCount = 1, AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink,
                Padding = new Padding(6), Anchor = AnchorStyles.Top | AnchorStyles.Left
            };
            body.Controls.Add(new PictureBox
            {
                Image = icon.ToBitmap(), SizeMode = PictureBoxSizeMode.Zoom, Size = new Size(40, 40),
                Margin = new Padding(2, 0, 0, 12)
            });
            heading = new Label { AutoSize = true, Font = new Font("Segoe UI", 16, FontStyle.Bold) };
            detail = new Label { AutoSize = true, ForeColor = Color.FromArgb(97, 95, 87),
                Margin = new Padding(5, 6, 5, 14), UseMnemonic = false };
            address = new TextBox { Font = new Font("Segoe UI", 11), Margin = new Padding(5, 2, 5, 12) };
            primary = new Button
            {
                AutoSize = true, FlatStyle = FlatStyle.Flat, Padding = new Padding(10, 4, 10, 4),
                BackColor = Color.FromArgb(210, 70, 17), ForeColor = Color.White
            };
            secondary = new Button { AutoSize = true, FlatStyle = FlatStyle.Flat, Padding = primary.Padding };
            primary.FlatAppearance.BorderSize = secondary.FlatAppearance.BorderSize = 0;
            primary.Click += (_, __) => accept?.Invoke();
            secondary.Click += (_, __) => cancel?.Invoke();
            var actions = new FlowLayoutPanel { AutoSize = true, Margin = Padding.Empty };
            actions.Controls.AddRange(new Control[] { primary, secondary });
            body.Controls.Add(heading);
            body.Controls.Add(detail);
            body.Controls.Add(address);
            body.Controls.Add(actions);
            Controls.Add(body);
            Resize += (_, __) => Arrange();
            body.SizeChanged += (_, __) => Arrange();
            VisibleChanged += (_, __) => { if (Visible) Arrange(); };
        }

        private void Arrange()
        {
            int scale(int value) => (int)(value * DeviceDpi / 96.0);
            int width = Math.Min(scale(390), Math.Max(scale(220), ClientSize.Width - scale(68)));
            heading.MaximumSize = detail.MaximumSize = new Size(width, 0);
            address.Width = width;
            body.Controls[4].MaximumSize = new Size(width, 0);
            body.Location = new Point(Math.Max(0, (ClientSize.Width - body.Width) / 2),
                Math.Max(0, (ClientSize.Height - body.Height) / 2));
        }

        internal void Message(string title, string description, string yes = null,
            Action onYes = null, string no = null, Action onNo = null)
        {
            heading.Text = title;
            detail.Text = description;
            address.Visible = false;
            primary.Text = yes;
            primary.Visible = yes != null;
            secondary.Text = no;
            secondary.Visible = no != null;
            accept = onYes;
            cancel = onNo;
            FindForm().AcceptButton = null;
            Show();
            BringToFront();
            Arrange();
            if (primary.Visible) primary.Focus();
        }

        internal void Configure(Uri current, Action<Uri> save, Action dismiss)
        {
            Message("Connect to Handover",
                "Enter your Handover server address. Notes and pairing are kept separately for each address.",
                "Open Handover", () =>
                {
                    var uri = Settings.ParseServer(address.Text);
                    if (uri == null)
                    {
                        detail.Text = "Use an HTTPS site or localhost, without a path, password or sync key.";
                        address.Focus();
                        return;
                    }
                    FindForm().AcceptButton = null;
                    save(uri);
                }, current == null ? null : "Cancel", dismiss);
            address.Text = current?.AbsoluteUri ?? "";
            address.Visible = true;
            address.Focus();
            address.SelectAll();
            FindForm().AcceptButton = primary;
            Arrange();
        }
    }
}
