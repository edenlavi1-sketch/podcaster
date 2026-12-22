// Stand-in for `uv` inside the Podcaster app (design-ui.md section 2, option 1: the tools are not touched).
//
// The tools start their helpers with `uv run tools/x.py ARGS`. The app has no uv: every package is already installed in the
// bundled Python, so `uv run SCRIPT ARGS` here simply runs `python.exe SCRIPT ARGS` and returns its exit code.
// Lives next to python.exe in the app's python\ folder: Windows looks for a program in the starting program's own folder
// first, so the tools find this file before any real uv on PATH.
//
// Python used: %PODCASTER_PYTHON% if set (tests, trials on a machine with its own Python), else python.exe beside this file.
// The script is started paused, put in a job object that ends with this process, then let run: ending uv.exe (the app's
// Cancel) ends the script and anything it started, with no moment where it runs outside the job.
// Build (no download; the C# compiler ships with Windows' .NET Framework 4.x):
//   %WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /optimize /out:uv.exe uv.cs
using System;
using System.ComponentModel;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;

[assembly: AssemblyTitle("uv stand-in for Podcaster")]
[assembly: AssemblyDescription("Runs `uv run SCRIPT ARGS` with Podcaster's own Python")]
[assembly: AssemblyProduct("Podcaster")]
[assembly: AssemblyCopyright("Podcaster contributors, open source")]
[assembly: AssemblyVersion("0.1.0.0")]
[assembly: AssemblyFileVersion("0.1.0.0")]

static class UvStandIn
{
    const string Name = "uv (Podcaster stand-in)";

    static int Main(string[] args)
    {
        if (args.Length == 0 || args[0] == "help" || args[0] == "--help" || args[0] == "-h")
        {
            Console.Error.WriteLine(Name + ": runs `uv run SCRIPT [ARGS]` with the app's own Python. Nothing else is supported.");
            return 2;
        }
        if (args[0] == "--version" || args[0] == "-V" || args[0] == "version")
        {
            Console.WriteLine("uv 0.0.0 (Podcaster stand-in: runs scripts with the bundled Python)");
            return 0;
        }
        if (args[0] != "run")
            return Fail("only `uv run SCRIPT [ARGS]` works inside the Podcaster app (asked for: uv " + args[0] + ").");

        int i = 1;
        for (; i < args.Length && args[i].StartsWith("-"); i++)
        {
            string a = args[i];
            if (a == "--") { i++; break; }
            if (a == "-q" || a == "--quiet" || a == "--no-project" || a == "--script" || a == "--offline" || a == "--frozen"
                || a == "--no-sync" || a == "--no-config")
                continue;   // options that change nothing when every package is already installed
            return Fail("option " + a + " is not supported (the app's packages are installed already).");
        }
        if (i >= args.Length)
            return Fail("no script given: use `uv run SCRIPT [ARGS]`.");

        string python = FindPython();
        if (python == null)
            return Fail("no Python found: set PODCASTER_PYTHON, or put this file next to the app's python.exe.");

        var cmd = new StringBuilder(Quote(python));
        for (int k = i; k < args.Length; k++)
            cmd.Append(' ').Append(Quote(args[k]));
        // Ctrl+C reaches the script directly (same console); this process only waits for it.
        Console.CancelKeyPress += (s, e) => { e.Cancel = true; };
        try
        {
            return Run(python, cmd.ToString());
        }
        catch (Win32Exception e)
        {
            return Fail("could not start " + python + ": " + e.Message);
        }
    }

    static int Fail(string message)
    {
        Console.Error.WriteLine(Name + ": " + message);
        return 2;
    }

    static string FindPython()
    {
        string env = Environment.GetEnvironmentVariable("PODCASTER_PYTHON");
        if (!string.IsNullOrEmpty(env) && File.Exists(env))
            return env;
        string here = Path.GetDirectoryName(System.Diagnostics.Process.GetCurrentProcess().MainModule.FileName);
        string beside = Path.Combine(here, "python.exe");
        return File.Exists(beside) ? beside : null;
    }

    // One argument as the C runtime (and Python's sys.argv) will read it back: the standard Windows quoting rules.
    public static string Quote(string s)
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

    // ---- start paused, join the job, let run, wait
    static int Run(string exe, string commandLine)
    {
        IntPtr job = KillOnCloseJob();   // never closed by hand: Windows closes it when this process exits
        var si = new STARTUPINFO();
        si.cb = Marshal.SizeOf(typeof(STARTUPINFO));
        PROCESS_INFORMATION pi;
        // inherit handles (the console and any pipes the caller gave us), the environment and the current folder
        if (!CreateProcess(exe, new StringBuilder(commandLine), IntPtr.Zero, IntPtr.Zero, true, CREATE_SUSPENDED,
                           IntPtr.Zero, null, ref si, out pi))
            throw new Win32Exception(Marshal.GetLastWin32Error());
        try
        {
            if (job != IntPtr.Zero)
                AssignProcessToJobObject(job, pi.hProcess);   // may fail inside a job that forbids it: then just run
            ResumeThread(pi.hThread);
            WaitForSingleObject(pi.hProcess, INFINITE);
            uint code;
            GetExitCodeProcess(pi.hProcess, out code);
            return unchecked((int)code);
        }
        finally
        {
            CloseHandle(pi.hThread);
            CloseHandle(pi.hProcess);
        }
    }

    static IntPtr KillOnCloseJob()
    {
        IntPtr job = CreateJobObject(IntPtr.Zero, null);
        if (job == IntPtr.Zero) return IntPtr.Zero;
        var info = new JOBOBJECT_EXTENDED_LIMIT_INFORMATION();
        info.BasicLimitInformation.LimitFlags = 0x2000;   // JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        int size = Marshal.SizeOf(typeof(JOBOBJECT_EXTENDED_LIMIT_INFORMATION));
        IntPtr ptr = Marshal.AllocHGlobal(size);
        try
        {
            Marshal.StructureToPtr(info, ptr, false);
            if (!SetInformationJobObject(job, 9, ptr, (uint)size)) return IntPtr.Zero;   // 9 = JobObjectExtendedLimitInformation
        }
        finally { Marshal.FreeHGlobal(ptr); }
        return job;
    }

    const uint CREATE_SUSPENDED = 0x4;
    const uint INFINITE = 0xFFFFFFFF;

    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct STARTUPINFO
    {
        public int cb;
        public string lpReserved, lpDesktop, lpTitle;
        public int dwX, dwY, dwXSize, dwYSize, dwXCountChars, dwYCountChars, dwFillAttribute, dwFlags;
        public short wShowWindow, cbReserved2;
        public IntPtr lpReserved2, hStdInput, hStdOutput, hStdError;
    }

    [StructLayout(LayoutKind.Sequential)]
    struct PROCESS_INFORMATION
    {
        public IntPtr hProcess, hThread;
        public int dwProcessId, dwThreadId;
    }

    [StructLayout(LayoutKind.Sequential)]
    struct JOBOBJECT_BASIC_LIMIT_INFORMATION
    {
        public long PerProcessUserTimeLimit, PerJobUserTimeLimit;
        public uint LimitFlags;
        public UIntPtr MinimumWorkingSetSize, MaximumWorkingSetSize;
        public uint ActiveProcessLimit;
        public UIntPtr Affinity;
        public uint PriorityClass, SchedulingClass;
    }

    [StructLayout(LayoutKind.Sequential)]
    struct IO_COUNTERS
    {
        public ulong ReadOperationCount, WriteOperationCount, OtherOperationCount, ReadTransferCount, WriteTransferCount,
            OtherTransferCount;
    }

    [StructLayout(LayoutKind.Sequential)]
    struct JOBOBJECT_EXTENDED_LIMIT_INFORMATION
    {
        public JOBOBJECT_BASIC_LIMIT_INFORMATION BasicLimitInformation;
        public IO_COUNTERS IoInfo;
        public UIntPtr ProcessMemoryLimit, JobMemoryLimit, PeakProcessMemoryUsed, PeakJobMemoryUsed;
    }

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern bool CreateProcess(string app, StringBuilder cmdLine, IntPtr procAttr, IntPtr threadAttr, bool inherit,
                                     uint flags, IntPtr env, string dir, ref STARTUPINFO si, out PROCESS_INFORMATION pi);

    [DllImport("kernel32.dll")] static extern uint ResumeThread(IntPtr thread);
    [DllImport("kernel32.dll")] static extern uint WaitForSingleObject(IntPtr handle, uint ms);
    [DllImport("kernel32.dll")] static extern bool GetExitCodeProcess(IntPtr process, out uint code);
    [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr handle);

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)]
    static extern IntPtr CreateJobObject(IntPtr attributes, string name);

    [DllImport("kernel32.dll")]
    static extern bool SetInformationJobObject(IntPtr job, int infoClass, IntPtr info, uint length);

    [DllImport("kernel32.dll")]
    static extern bool AssignProcessToJobObject(IntPtr job, IntPtr process);
}
