Option Explicit

Dim shell, fso, scriptDir, pythonPath, ollamaPath, cleanCmd, command
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
pythonPath = scriptDir & "\.venv\Scripts\python.exe"

If Not fso.FileExists(pythonPath) Then
    pythonPath = "python"
End If

' Stop any stale previous FinAI Streamlit instance so fresh modules always load cleanly on port 8501
cleanCmd = "powershell -NoProfile -WindowStyle Hidden -Command ""Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'streamlit.*app\.py' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"""
shell.Run cleanCmd, 0, True

' Auto-start local Ollama server silently if installed
ollamaPath = shell.ExpandEnvironmentStrings("%LOCALAPPDATA%") & "\Programs\Ollama\ollama.exe"
If fso.FileExists(ollamaPath) Then
    shell.Run """" & ollamaPath & """ serve", 0, False
    WScript.Sleep 1500
End If

shell.CurrentDirectory = scriptDir

' Run the local Streamlit server without displaying a command window
command = """" & pythonPath & """ -m streamlit run """ & scriptDir & "\app.py"" --server.port 8501"
shell.Run command, 0, False

' Wait briefly for the server to spin up, then launch default browser
WScript.Sleep 4000
shell.Run "http://localhost:8501", 1, False
