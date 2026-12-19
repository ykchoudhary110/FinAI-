using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

namespace FinAILauncher
{
    internal static class Program
    {
        [DllImport("user32.dll")]
        private static extern bool SetProcessDPIAware();

        [STAThread]
        private static void Main(string[] args)
        {
            try { SetProcessDPIAware(); } catch { }
            try
            {
                ServicePointManager.SecurityProtocol = (SecurityProtocolType)3072 | SecurityProtocolType.Tls12;
            }
            catch
            {
                try { ServicePointManager.SecurityProtocol = (SecurityProtocolType)3072; } catch { }
            }

            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);

            string installDir = AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\');
            bool noBrowser = false;
            if (args != null && args.Length > 0)
            {
                foreach (string raw in args)
                {
                    string flag = (raw ?? "").Trim().ToLowerInvariant();
                    if (flag == "--uninstall" || flag == "/uninstall")
                    {
                        RunUninstall(installDir);
                        return;
                    }
                    if (flag == "--no-browser") noBrowser = true;
                }
            }

            using (var form = new SplashForm(installDir, noBrowser))
            {
                Application.Run(form);
            }
        }

        private static void RunUninstall(string installDir)
        {
            DialogResult ans = MessageBox.Show(
                "Remove FinAI Enterprise from:\n" + installDir + "\n\nYour local desktop shortcuts and cached index will be removed.",
                "Uninstall FinAI Enterprise",
                MessageBoxButtons.YesNo,
                MessageBoxIcon.Question
            );
            if (ans != DialogResult.Yes) return;

            try
            {
                int selfPid = Process.GetCurrentProcess().Id;
                string appPath = Path.Combine(installDir, "app").Replace("'", "''");
                string ps = "Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne " + selfPid + " -and $_.Name -match '^python' -and ($_.CommandLine -like '*" + appPath + "*' -or $_.ExecutablePath -like '*" + appPath + "*') } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }";
                var stopPsi = new ProcessStartInfo("powershell.exe", "-NoProfile -WindowStyle Hidden -Command \"" + ps + "\"")
                {
                    CreateNoWindow = true,
                    WindowStyle = ProcessWindowStyle.Hidden,
                    UseShellExecute = false
                };
                using (var p = Process.Start(stopPsi))
                {
                    if (p != null) p.WaitForExit(5000);
                }
            }
            catch { }

            TryDeleteFile(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), "FinAI Enterprise.lnk"));
            TryDeleteFile(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs), "FinAI Enterprise.lnk"));

            try
            {
                Registry.CurrentUser.DeleteSubKeyTree(@"Software\Microsoft\Windows\CurrentVersion\Uninstall\FinAI-Enterprise", false);
            }
            catch { }

            try
            {
                string cleanupCmd = "/c ping -n 3 127.0.0.1 >nul & rmdir /s /q \"" + installDir + "\"";
                Process.Start(new ProcessStartInfo("cmd.exe", cleanupCmd)
                {
                    CreateNoWindow = true,
                    WindowStyle = ProcessWindowStyle.Hidden,
                    UseShellExecute = false
                });
            }
            catch { }

            MessageBox.Show(
                "FinAI Enterprise has been uninstalled cleanly.",
                "Uninstall Complete",
                MessageBoxButtons.OK,
                MessageBoxIcon.Information
            );
        }

        private static void TryDeleteFile(string path)
        {
            try { if (File.Exists(path)) File.Delete(path); } catch { }
        }
    }

    internal sealed class SplashForm : Form
    {
        private readonly string _installDir;
        private readonly string _appDir;
        private readonly bool _noBrowser;
        private readonly Label _statusLabel;
        private readonly ProgressBar _progressBar;
        private readonly Button _cancelButton;
        private volatile bool _cancelled;

        public SplashForm(string installDir, bool noBrowser)
        {
            _installDir = installDir;
            _appDir = Path.Combine(installDir, "app");
            _noBrowser = noBrowser;

            Text = "FinAI Enterprise";
            FormBorderStyle = FormBorderStyle.None;
            StartPosition = FormStartPosition.CenterScreen;
            ClientSize = new Size(470, 210);
            BackColor = Color.White;
            ShowInTaskbar = true;

            try
            {
                Icon embeddedIcon = Icon.ExtractAssociatedIcon(Assembly.GetExecutingAssembly().Location);
                if (embeddedIcon != null) Icon = embeddedIcon;
            }
            catch { }

            var borderPanel = new Panel
            {
                Dock = DockStyle.Fill,
                BackColor = Color.White,
                Padding = new Padding(1)
            };
            borderPanel.Paint += delegate(object s, PaintEventArgs e)
            {
                using (var pen = new Pen(Color.FromArgb(203, 213, 225), 1))
                {
                    e.Graphics.DrawRectangle(pen, 0, 0, borderPanel.Width - 1, borderPanel.Height - 1);
                }
            };
            Controls.Add(borderPanel);

            var header = new Panel
            {
                Dock = DockStyle.Top,
                Height = 76,
                BackColor = Color.FromArgb(15, 23, 42)
            };
            borderPanel.Controls.Add(header);

            var eyebrow = new Label
            {
                Text = "OFFLINE COMPLIANCE & TAX ENGINE",
                Font = new Font("Segoe UI", 8f, FontStyle.Bold),
                ForeColor = Color.FromArgb(147, 197, 253),
                Location = new Point(22, 14),
                AutoSize = true
            };
            header.Controls.Add(eyebrow);

            var title = new Label
            {
                Text = "FinAI Enterprise",
                Font = new Font("Segoe UI", 16f, FontStyle.Bold),
                ForeColor = Color.White,
                Location = new Point(20, 32),
                AutoSize = true
            };
            header.Controls.Add(title);

            _statusLabel = new Label
            {
                Text = "Preparing local runtime & audit engine...",
                Font = new Font("Segoe UI", 9.5f, FontStyle.Regular),
                ForeColor = Color.FromArgb(51, 65, 85),
                Location = new Point(22, 98),
                Size = new Size(424, 24)
            };
            borderPanel.Controls.Add(_statusLabel);

            _progressBar = new ProgressBar
            {
                Style = ProgressBarStyle.Marquee,
                MarqueeAnimationSpeed = 28,
                Location = new Point(22, 130),
                Size = new Size(424, 16)
            };
            borderPanel.Controls.Add(_progressBar);

            _cancelButton = new Button
            {
                Text = "Cancel",
                Font = new Font("Segoe UI", 8.5f),
                Location = new Point(366, 164),
                Size = new Size(80, 28),
                FlatStyle = FlatStyle.System
            };
            _cancelButton.Click += delegate
            {
                _cancelled = true;
                Close();
            };
            borderPanel.Controls.Add(_cancelButton);

            var verLabel = new Label
            {
                Text = "Local Mode · Hybrid RAG + Deterministic Decimals",
                Font = new Font("Segoe UI", 8f),
                ForeColor = Color.FromArgb(100, 116, 139),
                Location = new Point(22, 170),
                AutoSize = true
            };
            borderPanel.Controls.Add(verLabel);

            Shown += delegate
            {
                var t = new Thread(BootSequence) { IsBackground = true };
                t.Start();
            };
        }

        private void SetStatus(string text)
        {
            if (IsDisposed || !IsHandleCreated) return;
            try
            {
                BeginInvoke((MethodInvoker)delegate
                {
                    if (!_statusLabel.IsDisposed) _statusLabel.Text = text;
                });
            }
            catch { }
        }

        private void ShowErrorAndClose(string message)
        {
            if (IsDisposed || !IsHandleCreated) return;
            try
            {
                BeginInvoke((MethodInvoker)delegate
                {
                    MessageBox.Show(this, message, "FinAI Enterprise", MessageBoxButtons.OK, MessageBoxIcon.Error);
                    Close();
                });
            }
            catch { }
        }

        private void CompleteAndOpen(int port)
        {
            if (IsDisposed || !IsHandleCreated) return;
            try
            {
                BeginInvoke((MethodInvoker)delegate
                {
                    if (!_noBrowser) OpenAppWindow("http://127.0.0.1:" + port);
                    Close();
                });
            }
            catch { }
        }

        private void BootSequence()
        {
            try
            {
                string pythonExe = Path.Combine(_appDir, ".venv", "Scripts", "python.exe");
                string appPy = Path.Combine(_appDir, "app.py");
                if (!File.Exists(appPy) || !File.Exists(pythonExe))
                {
                    ShowErrorAndClose("FinAI installation is incomplete in:\n" + _appDir + "\n\nPlease re-run FinAI-Enterprise-Setup.exe.");
                    return;
                }

                string runDir = Path.Combine(_installDir, "run");
                string logsDir = Path.Combine(_installDir, "logs");
                Directory.CreateDirectory(runDir);
                Directory.CreateDirectory(logsDir);

                string portFile = Path.Combine(runDir, "port.txt");
                int existingPort = ReadExistingPort(portFile);
                if (existingPort > 0 && IsHealthOk(existingPort))
                {
                    SetStatus("Connecting to active FinAI session...");
                    StartOllamaIfInstalled();
                    CompleteAndOpen(existingPort);
                    return;
                }

                if (_cancelled) return;
                SetStatus("Starting local AI service & compliance engine...");
                bool hasOllama = StartOllamaIfInstalled();

                if (_cancelled) return;
                int port = FindFreePort(8511, 8530);
                if (port <= 0)
                {
                    ShowErrorAndClose("No free local TCP port found between 8511 and 8530.");
                    return;
                }
                File.WriteAllText(portFile, port.ToString(), Encoding.ASCII);

                SetStatus("Booting compliance dashboard on 127.0.0.1:" + port + "...");
                string logFile = Path.Combine(logsDir, "server.log");
                string cmdScript = Path.Combine(runDir, "start_server.cmd");
                string cmdBody =
                    "@echo off\r\n" +
                    "chcp 65001 >nul\r\n" +
                    "set FINAI_DEPLOY_MODE=local\r\n" +
                    "set PYTHONUTF8=1\r\n" +
                    "cd /d \"" + _appDir + "\"\r\n" +
                    "\"" + pythonExe + "\" -m streamlit run \"" + appPy + "\" --server.port " + port + " --server.address 127.0.0.1 --server.headless true --browser.gatherUsageStats false <nul > \"" + logFile + "\" 2>&1\r\n";
                File.WriteAllText(cmdScript, cmdBody, new UTF8Encoding(false));

                var psi = new ProcessStartInfo("cmd.exe", "/c call \"" + cmdScript + "\"")
                {
                    WorkingDirectory = _appDir,
                    WindowStyle = ProcessWindowStyle.Hidden,
                    UseShellExecute = true
                };
                Process serverProc = Process.Start(psi);

                DateTime deadline = DateTime.UtcNow.AddSeconds(45);
                while (DateTime.UtcNow < deadline)
                {
                    if (_cancelled) return;
                    if (IsHealthOk(port))
                    {
                        if (hasOllama && !IsOllamaResponding())
                        {
                            SetStatus("Waiting for local Ollama AI service...");
                            DateTime ollamaWait = DateTime.UtcNow.AddSeconds(5);
                            while (DateTime.UtcNow < ollamaWait && !IsOllamaResponding())
                            {
                                if (_cancelled) return;
                                Thread.Sleep(350);
                            }
                        }
                        SetStatus("Opening FinAI Enterprise...");
                        CompleteAndOpen(port);
                        return;
                    }
                    if (serverProc != null && serverProc.HasExited)
                    {
                        string tail = ReadLogTail(logFile);
                        ShowErrorAndClose("FinAI server exited unexpectedly.\n\nLog (" + logFile + "):\n" + tail);
                        return;
                    }
                    Thread.Sleep(400);
                }

                ShowErrorAndClose("FinAI server timed out starting on port " + port + ".\nCheck logs at:\n" + logFile);
            }
            catch (Exception ex)
            {
                ShowErrorAndClose("Failed to launch FinAI Enterprise:\n" + ex.Message);
            }
        }

        private static int ReadExistingPort(string portFile)
        {
            try
            {
                if (!File.Exists(portFile)) return 0;
                int p;
                if (int.TryParse(File.ReadAllText(portFile).Trim(), out p) && p >= 8501 && p <= 65535)
                {
                    return p;
                }
            }
            catch { }
            return 0;
        }

        private static int FindFreePort(int startPort, int endPort)
        {
            for (int p = startPort; p <= endPort; p++)
            {
                TcpListener listener = null;
                try
                {
                    listener = new TcpListener(IPAddress.Loopback, p);
                    listener.Start();
                    return p;
                }
                catch { }
                finally
                {
                    if (listener != null)
                    {
                        try { listener.Stop(); } catch { }
                    }
                }
            }
            return 0;
        }

        private static bool IsHealthOk(int port)
        {
            try
            {
                var req = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:" + port + "/_stcore/health");
                req.Timeout = 700;
                req.ReadWriteTimeout = 700;
                using (var resp = (HttpWebResponse)req.GetResponse())
                {
                    return resp.StatusCode == HttpStatusCode.OK;
                }
            }
            catch
            {
                return false;
            }
        }

        private static bool IsOllamaResponding()
        {
            try
            {
                var req = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:11434/api/tags");
                req.Timeout = 450;
                req.ReadWriteTimeout = 450;
                using (var resp = (HttpWebResponse)req.GetResponse())
                {
                    return resp.StatusCode == HttpStatusCode.OK;
                }
            }
            catch
            {
                return false;
            }
        }

        private static bool StartOllamaIfInstalled()
        {
            if (IsOllamaResponding()) return true;
            string localOllama = Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "Programs", "Ollama", "ollama.exe"
            );
            string exe = File.Exists(localOllama) ? localOllama : FindOnPath("ollama.exe");
            if (string.IsNullOrEmpty(exe)) return false;

            try
            {
                Process.Start(new ProcessStartInfo(exe, "serve")
                {
                    WindowStyle = ProcessWindowStyle.Hidden,
                    UseShellExecute = true
                });
                return true;
            }
            catch
            {
                return false;
            }
        }

        private static string FindOnPath(string exeName)
        {
            try
            {
                string pathEnv = Environment.GetEnvironmentVariable("PATH") ?? "";
                foreach (string dir in pathEnv.Split(';'))
                {
                    if (string.IsNullOrWhiteSpace(dir)) continue;
                    string candidate = Path.Combine(dir.Trim(), exeName);
                    if (File.Exists(candidate)) return candidate;
                }
            }
            catch { }
            return null;
        }

        private static void OpenAppWindow(string url)
        {
            string[] candidates = new string[]
            {
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86), "Microsoft", "Edge", "Application", "msedge.exe"),
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), "Microsoft", "Edge", "Application", "msedge.exe"),
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), "Google", "Chrome", "Application", "chrome.exe"),
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86), "Google", "Chrome", "Application", "chrome.exe"),
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Google", "Chrome", "Application", "chrome.exe")
            };

            foreach (string browser in candidates)
            {
                if (File.Exists(browser))
                {
                    try
                    {
                        Process.Start(new ProcessStartInfo(browser, "--app=" + url) { UseShellExecute = true });
                        return;
                    }
                    catch { }
                }
            }

            Process.Start(new ProcessStartInfo(url) { UseShellExecute = true });
        }

        private static string ReadLogTail(string logFile)
        {
            try
            {
                if (!File.Exists(logFile)) return "(no log output yet)";
                string[] lines = File.ReadAllLines(logFile);
                int start = Math.Max(0, lines.Length - 12);
                var sb = new StringBuilder();
                for (int i = start; i < lines.Length; i++) sb.AppendLine(lines[i]);
                return sb.ToString();
            }
            catch
            {
                return "(unable to read server log)";
            }
        }
    }
}
