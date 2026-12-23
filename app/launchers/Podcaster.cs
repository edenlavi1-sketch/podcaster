// Podcaster.exe: the app's start program (design-ui.md section 2). It sits at the top of the app folder:
//
//   Podcaster.exe   python\ (embeddable Python + packages + uv.exe)   app\main.py   tools\   skills\   tesseract\
//
// It starts `python\pythonw.exe app\main.py ARGS` (no console window), or python.exe for --doctor / --console. It waits and
// returns the exit code, so installer hooks that call the exe with arguments get an answer. The tool environment (PATH,
// TESSERACT_CMD, keys, output folder) is set per run by app\appenv.py; here only what Python itself needs before it starts.
// Not for the MCP mode: this is a window program, whose stdin/stdout don't reliably reach a console child, so the Claude
// Desktop extension (phase 4) starts python\python.exe app\main.py --mcp directly.
// Build: %WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /optimize /target:winexe /out:Podcaster.exe Podcaster.cs
using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Text;
using System.Windows.Forms;

[assembly: AssemblyTitle("Podcaster")]
[assembly: AssemblyDescription("Turns lesson files into checked podcasts and summaries")]
[assembly: AssemblyProduct("Podcaster")]
[assembly: AssemblyCopyright("Podcaster contributors, open source")]
[assembly: AssemblyVersion("0.1.0.0")]
[assembly: AssemblyFileVersion("0.1.0.0")]

static class PodcasterLauncher
{
    [STAThread]
    static int Main(string[] args)
    {
        string root = Path.GetDirectoryName(Process.GetCurrentProcess().MainModule.FileName);
        string py = Path.Combine(root, "python");
        string main = Path.Combine(root, "app", "main.py");
        bool console = Array.Exists(args, a => a == "--doctor" || a == "--console");
        string exe = Path.Combine(py, console ? "python.exe" : "pythonw.exe");
        if (!File.Exists(exe) || !File.Exists(main))
        {
            MessageBox.Show("Podcaster is incomplete: " + (File.Exists(exe) ? main : exe) + " is missing.\n\nInstall it again.",
                "Podcaster", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 3;
        }

        var cmd = new StringBuilder(Quote(main));
        foreach (string a in args) cmd.Append(' ').Append(Quote(a));
        var psi = new ProcessStartInfo(exe, cmd.ToString()) { UseShellExecute = false, WorkingDirectory = root };
        psi.EnvironmentVariables["PODCASTER_APP_DIR"] = root;
        psi.EnvironmentVariables["PYTHONUTF8"] = "1";
        psi.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";
        psi.EnvironmentVariables["PYTHONNOUSERSITE"] = "1";   // never mix in packages from a Python the user installed
        psi.EnvironmentVariables.Remove("PYTHONHOME");
        psi.EnvironmentVariables.Remove("PYTHONPATH");
        using (Process p = Process.Start(psi))
        {
            p.WaitForExit();
            return p.ExitCode;
        }
    }

    // The standard Windows quoting rules (same as uv.cs).
    static string Quote(string s)
    {
        if (s.Length > 0 && s.IndexOfAny(new[] { ' ', '\t', '\n', '\v', '"' }) < 0)
            return s;
        var b = new StringBuilder("\"");
        for (int i = 0; i < s.Length; i++)
        {
            int slashes = 0;
            while (i < s.Length && s[i] == '\\') { slashes++; i++; }
            if (i == s.Length) { b.Append('\\', slashes * 2); break; }
            if (s[i] == '"') { b.Append('\\', slashes * 2 + 1); b.Append('"'); }
            else { b.Append('\\', slashes); b.Append(s[i]); }
        }
        return b.Append('"').ToString();
    }
}
