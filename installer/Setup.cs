using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Net;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

namespace FinAISetup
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

            bool silent = false;
            bool skipOllama = false;
            bool noLaunch = false;
            bool noShortcuts = false;
            string customDir = null;

            if (args != null)
            {
                foreach (string raw in args)
                {
                    string a = (raw ?? "").Trim();
                    string low = a.ToLowerInvariant();
                    if (low == "--silent" || low == "/s" || low == "/silent") silent = true;
                    else if (low == "--no-ollama") skipOllama = true;
                    else if (low == "--no-launch") noLaunch = true;
                    else if (low == "--no-shortcuts") noShortcuts = true;
                    else if (low.StartsWith("--dir=") && a.Length > 6) customDir = a.Substring(6).Trim('"');
                }
            }

            string defaultDir = string.IsNullOrEmpty(customDir)
                ? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "FinAI-Enterprise")
                : customDir;

            if (silent)
            {
                var engine = new InstallerEngine(defaultDir, !skipOllama, !noShortcuts, !noLaunch, null, null, null);
                int code = engine.Run() ? 0 : 1;
                Environment.ExitCode = code;
                return;
            }

            using (var form = new SetupForm(defaultDir, !skipOllama, !noLaunch))
            {
                Application.Run(form);
            }
        }
    }

    internal sealed class SetupForm : Form
    {
        private readonly TextBox _dirBox;
        private readonly Button _browseBtn;
        private readonly CheckBox _chkCore;
        private readonly CheckBox _chkOllama;
        private readonly CheckBox _chkLaunch;
        private readonly Label _stepLabel;
        private readonly ProgressBar _progressBar;
        private readonly TextBox _logBox;
        private readonly Button _installBtn;
        private readonly Button _closeBtn;
        private bool _installing;
        private bool _finished;
        private string _installedLauncherPath;

        public SetupForm(string defaultDir, bool installOllama, bool launchOnFinish)
        {
            Text = "FinAI Enterprise — Installer";
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            ClientSize = new Size(620, 470);
            BackColor = Color.FromArgb(248, 250, 252);

            try
            {
                Icon embeddedIcon = Icon.ExtractAssociatedIcon(Assembly.GetExecutingAssembly().Location);
                if (embeddedIcon != null) Icon = embeddedIcon;
            }
            catch { }

            var header = new Panel
            {
                Dock = DockStyle.Top,
                Height = 82,
                BackColor = Color.FromArgb(15, 23, 42)
            };
            Controls.Add(header);

            header.Controls.Add(new Label
            {
                Text = "STANDALONE DESKTOP INSTALLATION",
                Font = new Font("Segoe UI", 8f, FontStyle.Bold),
                ForeColor = Color.FromArgb(147, 197, 253),
                Location = new Point(22, 14),
                AutoSize = true
            });
            header.Controls.Add(new Label
            {
                Text = "FinAI Enterprise Setup (v2026.2)",
                Font = new Font("Segoe UI", 15.5f, FontStyle.Bold),
                ForeColor = Color.White,
                Location = new Point(20, 32),
                AutoSize = true
            });

            Controls.Add(new Label
            {
                Text = "Install Location (No Admin Privileges Required):",
                Font = new Font("Segoe UI", 9f, FontStyle.Bold),
                ForeColor = Color.FromArgb(51, 65, 85),
                Location = new Point(22, 98),
                AutoSize = true
            });

            _dirBox = new TextBox
            {
                Text = defaultDir,
                Font = new Font("Segoe UI", 9.5f),
                Location = new Point(22, 120),
                Size = new Size(482, 26)
            };
            Controls.Add(_dirBox);

            _browseBtn = new Button
            {
                Text = "Browse...",
                Font = new Font("Segoe UI", 9f),
                Location = new Point(512, 119),
                Size = new Size(86, 27)
            };
            _browseBtn.Click += delegate
            {
                using (var dlg = new FolderBrowserDialog())
                {
                    dlg.SelectedPath = _dirBox.Text;
                    if (dlg.ShowDialog(this) == DialogResult.OK)
                    {
                        _dirBox.Text = Path.Combine(dlg.SelectedPath, "FinAI-Enterprise");
                    }
                }
            };
            Controls.Add(_browseBtn);

            _chkCore = new CheckBox
            {
                Text = "Install FinAI Core App, Python 3.12 Environment, 68 Statutory RAG Docs & Vector Cache",
                Font = new Font("Segoe UI", 9f),
                ForeColor = Color.FromArgb(15, 23, 42),
                Location = new Point(22, 160),
                AutoSize = true,
                Checked = true,
                Enabled = false
            };
            Controls.Add(_chkCore);

            _chkOllama = new CheckBox
            {
                Text = "Install Local Ollama + qwen2.5:1.5b AI Model (~1 GB free disk required)",
                Font = new Font("Segoe UI", 9f),
                ForeColor = Color.FromArgb(15, 23, 42),
                Location = new Point(22, 186),
                AutoSize = true,
                Checked = installOllama
            };
            Controls.Add(_chkOllama);

            _chkLaunch = new CheckBox
            {
                Text = "Create Desktop Shortcut & Launch FinAI Enterprise immediately after setup",
                Font = new Font("Segoe UI", 9f),
                ForeColor = Color.FromArgb(15, 23, 42),
                Location = new Point(22, 212),
                AutoSize = true,
                Checked = launchOnFinish
            };
            Controls.Add(_chkLaunch);

            _stepLabel = new Label
            {
                Text = "Ready to install FinAI Enterprise on this Windows PC.",
                Font = new Font("Segoe UI", 9.5f, FontStyle.Bold),
                ForeColor = Color.FromArgb(29, 78, 216),
                Location = new Point(22, 248),
                Size = new Size(576, 22)
            };
            Controls.Add(_stepLabel);

            _progressBar = new ProgressBar
            {
                Location = new Point(22, 274),
                Size = new Size(576, 20),
                Minimum = 0,
                Maximum = 100,
                Value = 0
            };
            Controls.Add(_progressBar);

            _logBox = new TextBox
            {
                Multiline = true,
                ReadOnly = true,
                ScrollBars = ScrollBars.Vertical,
                BackColor = Color.White,
                ForeColor = Color.FromArgb(51, 65, 85),
                Font = new Font("Consolas", 8.5f),
                Location = new Point(22, 304),
                Size = new Size(576, 108)
            };
            Controls.Add(_logBox);

            _installBtn = new Button
            {
                Text = "Install FinAI Enterprise",
                Font = new Font("Segoe UI", 9.5f, FontStyle.Bold),
                BackColor = Color.FromArgb(29, 78, 216),
                ForeColor = Color.White,
                FlatStyle = FlatStyle.Flat,
                Location = new Point(324, 424),
                Size = new Size(184, 32)
            };
            _installBtn.FlatAppearance.BorderSize = 0;
            _installBtn.Click += OnInstallClick;
            Controls.Add(_installBtn);

            _closeBtn = new Button
            {
                Text = "Cancel",
                Font = new Font("Segoe UI", 9f),
                Location = new Point(516, 424),
                Size = new Size(82, 32)
            };
            _closeBtn.Click += delegate { Close(); };
            Controls.Add(_closeBtn);

            FormClosing += delegate(object sender, FormClosingEventArgs e)
            {
                if (_installing && !_finished)
                {
                    DialogResult res = MessageBox.Show(
                        this,
                        "Installation is in progress. Are you sure you want to exit?",
                        "FinAI Setup",
                        MessageBoxButtons.YesNo,
                        MessageBoxIcon.Warning
                    );
                    if (res != DialogResult.Yes) e.Cancel = true;
                }
            };
        }

        private void OnInstallClick(object sender, EventArgs e)
        {
            if (_finished)
            {
                if (!string.IsNullOrEmpty(_installedLauncherPath) && File.Exists(_installedLauncherPath))
                {
                    Process.Start(new ProcessStartInfo(_installedLauncherPath) { UseShellExecute = true });
                }
                Close();
                return;
            }

            string targetDir = (_dirBox.Text ?? "").Trim();
            if (string.IsNullOrEmpty(targetDir))
            {
                MessageBox.Show(this, "Please select a valid install folder.", "FinAI Setup", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }

            _installing = true;
            _dirBox.Enabled = false;
            _browseBtn.Enabled = false;
            _chkOllama.Enabled = false;
            _chkLaunch.Enabled = false;
            _installBtn.Enabled = false;
            _installBtn.Text = "Installing...";

            bool doOllama = _chkOllama.Checked;
            bool doLaunch = _chkLaunch.Checked;

            var worker = new Thread(delegate()
            {
                var engine = new InstallerEngine(
                    targetDir,
                    doOllama,
                    true,
                    false,
                    ReportStatus,
                    ReportProgress,
                    AppendLog
                );
                bool ok = engine.Run();
                OnInstallDone(ok, targetDir, doLaunch);
            });
            worker.IsBackground = true;
            worker.Start();
        }

        private void ReportStatus(string msg)
        {
            if (IsDisposed || !IsHandleCreated) return;
            try
            {
                BeginInvoke((MethodInvoker)delegate
                {
                    if (!_stepLabel.IsDisposed) _stepLabel.Text = msg;
                });
            }
            catch { }
        }

        private void ReportProgress(int pct)
        {
            if (IsDisposed || !IsHandleCreated) return;
            int clamped = Math.Max(0, Math.Min(100, pct));
            try
            {
                BeginInvoke((MethodInvoker)delegate
                {
                    if (!_progressBar.IsDisposed) _progressBar.Value = clamped;
                });
            }
            catch { }
        }

        private void AppendLog(string line)
        {
            if (IsDisposed || !IsHandleCreated) return;
            try
            {
                BeginInvoke((MethodInvoker)delegate
                {
                    if (!_logBox.IsDisposed)
                    {
                        _logBox.AppendText(line + "\r\n");
                    }
                });
            }
            catch { }
        }

        private void OnInstallDone(bool ok, string targetDir, bool autoLaunch)
        {
            if (IsDisposed || !IsHandleCreated) return;
            try
            {
                BeginInvoke((MethodInvoker)delegate
                {
                    _installing = false;
                    _finished = true;
                    _installedLauncherPath = Path.Combine(targetDir, "FinAI-Enterprise.exe");

                    if (ok)
                    {
                        _progressBar.Value = 100;
                        _stepLabel.ForeColor = Color.FromArgb(4, 120, 87);
                        _stepLabel.Text = "Installation complete! FinAI Enterprise is ready.";
                        _installBtn.Enabled = true;
                        _installBtn.BackColor = Color.FromArgb(4, 120, 87);
                        _installBtn.Text = "Launch FinAI Enterprise";
                        _closeBtn.Text = "Finish";

                        if (autoLaunch && File.Exists(_installedLauncherPath))
                        {
                            Process.Start(new ProcessStartInfo(_installedLauncherPath) { UseShellExecute = true });
                            Close();
                        }
                    }
                    else
                    {
                        _stepLabel.ForeColor = Color.FromArgb(185, 28, 28);
                        _stepLabel.Text = "Installation failed. See log details above.";
                        _installBtn.Enabled = true;
                        _installBtn.Text = "Retry Setup";
                        _finished = false;
                        _dirBox.Enabled = true;
                        _browseBtn.Enabled = true;
                        _chkOllama.Enabled = true;
                        _chkLaunch.Enabled = true;
                    }
                });
            }
            catch { }
        }
    }

    internal sealed class InstallerEngine
    {
        private readonly string _installDir;
        private readonly string _appDir;
        private readonly string _binDir;
        private readonly string _logsDir;
        private readonly bool _installOllama;
        private readonly bool _createShortcuts;
        private readonly bool _launchAfter;
        private readonly Action<string> _statusCb;
        private readonly Action<int> _progressCb;
        private readonly Action<string> _logCb;
        private string _logPath;

        public InstallerEngine(
            string installDir,
            bool installOllama,
            bool createShortcuts,
            bool launchAfter,
            Action<string> statusCb,
            Action<int> progressCb,
            Action<string> logCb)
        {
            _installDir = Path.GetFullPath(installDir);
            _appDir = Path.Combine(_installDir, "app");
            _binDir = Path.Combine(_installDir, "bin");
            _logsDir = Path.Combine(_installDir, "logs");
            _installOllama = installOllama;
            _createShortcuts = createShortcuts;
            _launchAfter = launchAfter;
            _statusCb = statusCb;
            _progressCb = progressCb;
            _logCb = logCb;
        }

        private void Status(string text, int pct)
        {
            if (_statusCb != null) _statusCb(text);
            if (_progressCb != null) _progressCb(pct);
            Log("==> " + text);
        }

        private void Log(string line)
        {
            if (_logCb != null) _logCb(line);
            if (!string.IsNullOrEmpty(_logPath))
            {
                try { File.AppendAllText(_logPath, DateTime.Now.ToString("HH:mm:ss ") + line + "\r\n"); } catch { }
            }
        }

        public bool Run()
        {
            try
            {
                Directory.CreateDirectory(_installDir);
                Directory.CreateDirectory(_appDir);
                Directory.CreateDirectory(_binDir);
                Directory.CreateDirectory(_logsDir);
                _logPath = Path.Combine(_logsDir, "install.log");
                File.WriteAllText(_logPath, "FinAI Enterprise Installer Log (" + DateTime.Now.ToString("u") + ")\r\n");

                Status("[1/6] Stopping any running instance & extracting FinAI files...", 6);
                StopRunningInstance();
                ExtractEmbeddedResource("FinAI-Enterprise.exe", Path.Combine(_installDir, "FinAI-Enterprise.exe"));
                ExtractEmbeddedResource("finai.ico", Path.Combine(_installDir, "finai.ico"));
                ExtractEmbeddedPayloadZip("FinAI_Payload.zip", _appDir);
                Log("Extracted app files & 68 statutory RAG docs cleanly.");

                Status("[2/6] Setting up Python 3.12 runtime (uv)...", 18);
                string uvExe = EnsureUvBinary();
                EnsureVenv(uvExe);

                Status("[3/6] Installing Python dependencies (Streamlit, FastEmbed, RapidOCR)...", 36);
                InstallRequirements(uvExe);

                Status("[4/6] Indexing 68 statutory docs & vector embeddings (~2-4 mins once)...", 60);
                PrewarmRagIndex();

                if (_installOllama)
                {
                    Status("[5/6] Installing local Ollama & pulling qwen2.5:1.5b AI model...", 72);
                    InstallOllamaAndModel();
                }
                else
                {
                    Status("[5/6] Skipping Ollama step (Deterministic + Hybrid RAG active)...", 88);
                }

                Status("[6/6] Registering shortcuts & Windows uninstaller...", 94);
                if (_createShortcuts)
                {
                    CreateShortcut(
                        Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), "FinAI Enterprise.lnk"),
                        Path.Combine(_installDir, "FinAI-Enterprise.exe"),
                        Path.Combine(_installDir, "finai.ico"),
                        "FinAI Enterprise — Indian Tax & GST Assistant"
                    );
                    CreateShortcut(
                        Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs), "FinAI Enterprise.lnk"),
                        Path.Combine(_installDir, "FinAI-Enterprise.exe"),
                        Path.Combine(_installDir, "finai.ico"),
                        "FinAI Enterprise — Indian Tax & GST Assistant"
                    );
                    RegisterUninstallEntry();
                }

                if (_launchAfter)
                {
                    string launcher = Path.Combine(_installDir, "FinAI-Enterprise.exe");
                    if (File.Exists(launcher))
                    {
                        Process.Start(new ProcessStartInfo(launcher) { UseShellExecute = true });
                    }
                }

                Status("FinAI Enterprise installed successfully!", 100);
                return true;
            }
            catch (Exception ex)
            {
                Log("ERROR: " + ex.ToString());
                return false;
            }
        }

        private void StopRunningInstance()
        {
            try
            {
                int selfPid = Process.GetCurrentProcess().Id;
                string escapedApp = _appDir.Replace("'", "''");
                string ps = "Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne " + selfPid + " -and $_.Name -match '^python' -and ($_.CommandLine -like '*" + escapedApp + "*' -or $_.ExecutablePath -like '*" + escapedApp + "*') } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }";
                RunCommand("powershell.exe", "-NoProfile -WindowStyle Hidden -Command \"" + ps + "\"", _installDir, 10000, false);
            }
            catch { }
        }

        private static void ExtractEmbeddedResource(string resourceName, string destPath)
        {
            Assembly asm = Assembly.GetExecutingAssembly();
            using (Stream stream = asm.GetManifestResourceStream(resourceName))
            {
                if (stream == null) throw new InvalidOperationException("Missing embedded resource: " + resourceName);
                using (var fs = new FileStream(destPath, FileMode.Create, FileAccess.Write, FileShare.None))
                {
                    stream.CopyTo(fs);
                }
            }
        }

        private void ExtractEmbeddedPayloadZip(string resourceName, string destDir)
        {
            string baseFull = Path.GetFullPath(destDir).TrimEnd(Path.DirectorySeparatorChar) + Path.DirectorySeparatorChar;
            Assembly asm = Assembly.GetExecutingAssembly();
            using (Stream stream = asm.GetManifestResourceStream(resourceName))
            {
                if (stream == null) throw new InvalidOperationException("Missing embedded payload: " + resourceName);
                using (var archive = new ZipArchive(stream, ZipArchiveMode.Read))
                {
                    foreach (ZipArchiveEntry entry in archive.Entries)
                    {
                        string rel = (entry.FullName ?? "").Replace('/', Path.DirectorySeparatorChar).TrimStart(Path.DirectorySeparatorChar);
                        if (string.IsNullOrEmpty(rel)) continue;
                        string destPath = Path.GetFullPath(Path.Combine(destDir, rel));
                        if (!destPath.StartsWith(baseFull, StringComparison.OrdinalIgnoreCase)) continue;

                        if (string.IsNullOrEmpty(entry.Name))
                        {
                            Directory.CreateDirectory(destPath);
                            continue;
                        }

                        string fileLow = Path.GetFileName(destPath).ToLowerInvariant();
                        if ((fileLow == "finai.db" || fileLow == "finai.db-wal" || fileLow == "finai.db-shm") && File.Exists(destPath))
                        {
                            continue;
                        }

                        Directory.CreateDirectory(Path.GetDirectoryName(destPath));
                        using (Stream inStream = entry.Open())
                        using (var outStream = new FileStream(destPath, FileMode.Create, FileAccess.Write, FileShare.None))
                        {
                            inStream.CopyTo(outStream);
                        }
                    }
                }
            }
        }

        private string EnsureUvBinary()
        {
            string localUv = Path.Combine(_binDir, "uv.exe");
            if (File.Exists(localUv))
            {
                Log("Using cached uv.exe: " + localUv);
                return localUv;
            }

            string userUv = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".local", "bin", "uv.exe");
            if (File.Exists(userUv))
            {
                File.Copy(userUv, localUv, true);
                return localUv;
            }

            string pathUv = FindOnPath("uv.exe");
            if (!string.IsNullOrEmpty(pathUv))
            {
                File.Copy(pathUv, localUv, true);
                return localUv;
            }

            string uvZip = Path.Combine(Path.GetTempPath(), "finai_uv_x64.zip");
            string uvExtract = Path.Combine(Path.GetTempPath(), "finai_uv_extract");
            DownloadFile("https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip", uvZip, "Downloading Python runtime manager (uv)", 18, 28);

            if (Directory.Exists(uvExtract)) Directory.Delete(uvExtract, true);
            ZipFile.ExtractToDirectory(uvZip, uvExtract);

            string[] found = Directory.GetFiles(uvExtract, "uv.exe", SearchOption.AllDirectories);
            if (found.Length == 0) throw new FileNotFoundException("uv.exe not found inside downloaded archive.");
            File.Copy(found[0], localUv, true);
            try { File.Delete(uvZip); Directory.Delete(uvExtract, true); } catch { }
            Log("Installed portable uv runtime manager.");
            return localUv;
        }

        private void EnsureVenv(string uvExe)
        {
            string venvPython = Path.Combine(_appDir, ".venv", "Scripts", "python.exe");
            if (File.Exists(venvPython))
            {
                Log("Python virtual environment already exists; verifying dependencies...");
                return;
            }
            Log("Downloading/creating isolated Python 3.12 virtual environment...");
            int exit = RunCommand(uvExe, "venv --python 3.12 --seed \"" + Path.Combine(_appDir, ".venv") + "\"", _appDir, 600000, true);
            if (exit != 0 || !File.Exists(venvPython))
            {
                throw new InvalidOperationException("Failed to provision Python 3.12 virtual environment (exit " + exit + ").");
            }
        }

        private void InstallRequirements(string uvExe)
        {
            string venvPython = Path.Combine(_appDir, ".venv", "Scripts", "python.exe");
            string reqTxt = Path.Combine(_appDir, "requirements.txt");
            int exit = RunCommand(
                uvExe,
                "pip install --python \"" + venvPython + "\" -r \"" + reqTxt + "\"",
                _appDir,
                900000,
                true
            );
            if (exit != 0)
            {
                throw new InvalidOperationException("Package installation failed (exit " + exit + "). See " + _logPath);
            }
        }

        private void PrewarmRagIndex()
        {
            string venvPython = Path.Combine(_appDir, ".venv", "Scripts", "python.exe");
            int exit = RunCommand(
                venvPython,
                "-c \"from finai.rag import ensure_indexed; print(ensure_indexed())\"",
                _appDir,
                1200000,
                true
            );
            if (exit != 0)
            {
                Log("Warning: RAG pre-indexing returned code " + exit + " (will index automatically on first launch).");
            }
        }

        private void InstallOllamaAndModel()
        {
            try
            {
                string localOllama = Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                    "Programs", "Ollama", "ollama.exe"
                );
                string ollamaExe = File.Exists(localOllama) ? localOllama : FindOnPath("ollama.exe");

                if (string.IsNullOrEmpty(ollamaExe))
                {
                    string setupExe = Path.Combine(Path.GetTempPath(), "OllamaSetup.exe");
                    DownloadFile("https://ollama.com/download/OllamaSetup.exe", setupExe, "Downloading Ollama for Windows", 72, 82);
                    Status("[5/6] Installing Ollama silently (no restart needed)...", 83);
                    int code = RunCommand(setupExe, "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART", _installDir, 600000, false);
                    try { File.Delete(setupExe); } catch { }
                    ollamaExe = File.Exists(localOllama) ? localOllama : FindOnPath("ollama.exe");
                    if (string.IsNullOrEmpty(ollamaExe))
                    {
                        Log("Notice: Ollama installer returned code " + code + " without ollama.exe; continuing without Ollama.");
                        return;
                    }
                }
                else
                {
                    Log("Detected existing Ollama installation: " + ollamaExe);
                }

                if (!IsOllamaAlive())
                {
                    Process.Start(new ProcessStartInfo(ollamaExe, "serve")
                    {
                        WindowStyle = ProcessWindowStyle.Hidden,
                        UseShellExecute = true
                    });
                    for (int i = 0; i < 30; i++)
                    {
                        Thread.Sleep(500);
                        if (IsOllamaAlive()) break;
                    }
                }

                if (!IsOllamaAlive())
                {
                    Log("Warning: Ollama service did not answer on 127.0.0.1:11434 yet; run `ollama pull qwen2.5:1.5b` manually if needed.");
                    return;
                }

                string tags = GetOllamaTags();
                if (tags != null && tags.IndexOf("qwen2.5:1.5b", StringComparison.OrdinalIgnoreCase) >= 0)
                {
                    Log("Local model qwen2.5:1.5b is already installed.");
                    if (_progressCb != null) _progressCb(92);
                    return;
                }

                PullOllamaModel("qwen2.5:1.5b", 84, 93);
            }
            catch (Exception ex)
            {
                Log("Notice: Ollama setup encountered an issue (" + ex.Message + "). FinAI still works 100% in Deterministic + Offline Vector RAG mode.");
            }
        }

        private static bool IsOllamaAlive()
        {
            return GetOllamaTags() != null;
        }

        private static string GetOllamaTags()
        {
            try
            {
                var req = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:11434/api/tags");
                req.Timeout = 1200;
                req.ReadWriteTimeout = 1200;
                using (var resp = (HttpWebResponse)req.GetResponse())
                using (var sr = new StreamReader(resp.GetResponseStream(), Encoding.UTF8))
                {
                    return sr.ReadToEnd();
                }
            }
            catch
            {
                return null;
            }
        }

        private void PullOllamaModel(string modelName, int startPct, int endPct)
        {
            Log("Downloading local AI model " + modelName + " (~986 MB)...");
            var req = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:11434/api/pull");
            req.Method = "POST";
            req.ContentType = "application/json";
            req.Timeout = 1800000;
            req.ReadWriteTimeout = 300000;

            byte[] payload = Encoding.UTF8.GetBytes("{\"name\":\"" + modelName + "\",\"stream\":true}");
            req.ContentLength = payload.Length;
            using (Stream reqStream = req.GetRequestStream())
            {
                reqStream.Write(payload, 0, payload.Length);
            }

            DateTime lastUi = DateTime.MinValue;
            using (var resp = (HttpWebResponse)req.GetResponse())
            using (var sr = new StreamReader(resp.GetResponseStream(), Encoding.UTF8))
            {
                string line;
                while ((line = sr.ReadLine()) != null)
                {
                    if (string.IsNullOrWhiteSpace(line)) continue;
                    string statusText = ExtractJsonString(line, "status") ?? "";
                    long completed = ExtractJsonLong(line, "completed");
                    long total = ExtractJsonLong(line, "total");

                    if (total > 0 && completed >= 0)
                    {
                        double frac = (double)completed / (double)total;
                        int pct = startPct + (int)Math.Round(frac * (endPct - startPct));
                        if ((DateTime.UtcNow - lastUi).TotalMilliseconds >= 400)
                        {
                            lastUi = DateTime.UtcNow;
                            string label = string.Format(
                                "[5/6] Pulling {0}: {1:0}% ({2:0.0} / {3:0.0} MB)",
                                modelName,
                                frac * 100.0,
                                completed / 1048576.0,
                                total / 1048576.0
                            );
                            if (_statusCb != null) _statusCb(label);
                            if (_progressCb != null) _progressCb(pct);
                        }
                    }
                    else if (!string.IsNullOrEmpty(statusText))
                    {
                        if (_statusCb != null) _statusCb("[5/6] Ollama (" + modelName + "): " + statusText);
                        if (statusText == "success") Log("Pulled Ollama model " + modelName + " successfully.");
                    }
                }
            }
        }

        private void DownloadFile(string url, string destPath, string label, int startPct, int endPct)
        {
            Log("GET " + url);
            var req = (HttpWebRequest)WebRequest.Create(url);
            req.UserAgent = "FinAI-Enterprise-Setup/2026.2";
            req.AllowAutoRedirect = true;
            req.Timeout = 60000;
            req.ReadWriteTimeout = 60000;

            using (var resp = (HttpWebResponse)req.GetResponse())
            using (Stream input = resp.GetResponseStream())
            using (var output = new FileStream(destPath, FileMode.Create, FileAccess.Write, FileShare.None))
            {
                long total = resp.ContentLength;
                byte[] buffer = new byte[65536];
                long readTotal = 0;
                DateTime lastUi = DateTime.MinValue;
                int n;
                while ((n = input.Read(buffer, 0, buffer.Length)) > 0)
                {
                    output.Write(buffer, 0, n);
                    readTotal += n;
                    if ((DateTime.UtcNow - lastUi).TotalMilliseconds >= 250)
                    {
                        lastUi = DateTime.UtcNow;
                        if (total > 0)
                        {
                            double frac = (double)readTotal / (double)total;
                            int pct = startPct + (int)Math.Round(frac * (endPct - startPct));
                            if (_statusCb != null) _statusCb(string.Format("{0}: {1:0}% ({2:0.0} MB)", label, frac * 100.0, readTotal / 1048576.0));
                            if (_progressCb != null) _progressCb(pct);
                        }
                        else
                        {
                            if (_statusCb != null) _statusCb(string.Format("{0}: {1:0.0} MB...", label, readTotal / 1048576.0));
                        }
                    }
                }
            }
        }

        private int RunCommand(string fileName, string arguments, string workDir, int timeoutMs, bool streamLogs)
        {
            var psi = new ProcessStartInfo(fileName, arguments)
            {
                WorkingDirectory = workDir,
                CreateNoWindow = true,
                WindowStyle = ProcessWindowStyle.Hidden,
                UseShellExecute = false,
                RedirectStandardOutput = streamLogs,
                RedirectStandardError = streamLogs
            };

            using (var proc = Process.Start(psi))
            {
                if (streamLogs)
                {
                    proc.OutputDataReceived += delegate(object s, DataReceivedEventArgs e)
                    {
                        if (!string.IsNullOrWhiteSpace(e.Data)) Log("  " + e.Data);
                    };
                    proc.ErrorDataReceived += delegate(object s, DataReceivedEventArgs e)
                    {
                        if (!string.IsNullOrWhiteSpace(e.Data)) Log("  " + e.Data);
                    };
                    proc.BeginOutputReadLine();
                    proc.BeginErrorReadLine();
                }

                if (!proc.WaitForExit(timeoutMs))
                {
                    try { proc.Kill(); } catch { }
                    return -1;
                }
                if (streamLogs)
                {
                    proc.WaitForExit(2000);
                }
                return proc.ExitCode;
            }
        }

        private static void CreateShortcut(string shortcutPath, string targetPath, string iconPath, string description)
        {
            Type shellType = Type.GetTypeFromProgID("WScript.Shell");
            if (shellType == null) return;
            object shell = Activator.CreateInstance(shellType);
            object sc = shellType.InvokeMember("CreateShortcut", BindingFlags.InvokeMethod, null, shell, new object[] { shortcutPath });
            Type scType = sc.GetType();
            scType.InvokeMember("TargetPath", BindingFlags.SetProperty, null, sc, new object[] { targetPath });
            scType.InvokeMember("WorkingDirectory", BindingFlags.SetProperty, null, sc, new object[] { Path.GetDirectoryName(targetPath) });
            scType.InvokeMember("IconLocation", BindingFlags.SetProperty, null, sc, new object[] { iconPath });
            scType.InvokeMember("Description", BindingFlags.SetProperty, null, sc, new object[] { description });
            scType.InvokeMember("Save", BindingFlags.InvokeMethod, null, sc, null);
        }

        private void RegisterUninstallEntry()
        {
            using (RegistryKey key = Registry.CurrentUser.CreateSubKey(@"Software\Microsoft\Windows\CurrentVersion\Uninstall\FinAI-Enterprise"))
            {
                if (key == null) return;
                key.SetValue("DisplayName", "FinAI Enterprise");
                key.SetValue("DisplayVersion", "2026.2");
                key.SetValue("Publisher", "FinAI Project");
                key.SetValue("InstallLocation", _installDir);
                key.SetValue("DisplayIcon", Path.Combine(_installDir, "finai.ico"));
                key.SetValue("UninstallString", "\"" + Path.Combine(_installDir, "FinAI-Enterprise.exe") + "\" --uninstall");
                key.SetValue("NoModify", 1, RegistryValueKind.DWord);
                key.SetValue("NoRepair", 1, RegistryValueKind.DWord);
            }
        }

        private static string FindOnPath(string exeName)
        {
            string pathEnv = Environment.GetEnvironmentVariable("PATH") ?? "";
            foreach (string dir in pathEnv.Split(';'))
            {
                if (string.IsNullOrWhiteSpace(dir)) continue;
                string full = Path.Combine(dir.Trim(), exeName);
                if (File.Exists(full)) return full;
            }
            return null;
        }

        private static string ExtractJsonString(string json, string key)
        {
            Match m = Regex.Match(json, "\"" + Regex.Escape(key) + "\"\\s*:\\s*\"([^\"]*)\"");
            return m.Success ? m.Groups[1].Value : null;
        }

        private static long ExtractJsonLong(string json, string key)
        {
            Match m = Regex.Match(json, "\"" + Regex.Escape(key) + "\"\\s*:\\s*(\\d+)");
            long val;
            return (m.Success && long.TryParse(m.Groups[1].Value, out val)) ? val : -1;
        }
    }
}
