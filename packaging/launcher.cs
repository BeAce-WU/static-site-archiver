using System;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;

internal static class Program
{
    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    private static extern int MessageBox(IntPtr hWnd, string text, string caption, uint type);

    [STAThread]
    private static int Main(string[] args)
    {
        string root = AppDomain.CurrentDomain.BaseDirectory;
        string python = Path.Combine(root, @"runtime\python\pythonw.exe");
        string script = Path.Combine(root, @"app\StaticSiteArchiver.pyw");
        if (!File.Exists(python) || !File.Exists(script))
        {
            MessageBox(IntPtr.Zero, "Required runtime files are missing. Extract the complete archive folder first.", "StaticSiteArchiver", 0x10);
            return 2;
        }
        StringBuilder command = new StringBuilder();
        command.Append("-B \"").Append(script).Append('"');
        bool waitForSmoke = false;
        foreach (string argument in args)
        {
            if (argument == "--smoke-test") waitForSmoke = true;
            command.Append(" \"").Append(argument.Replace("\"", "\\\"")).Append('"');
        }
        try
        {
            ProcessStartInfo info = new ProcessStartInfo(python, command.ToString());
            info.WorkingDirectory = root;
            info.UseShellExecute = false;
            info.CreateNoWindow = true;
            Process process = Process.Start(info);
            if (waitForSmoke && process != null)
            {
                process.WaitForExit();
                return process.ExitCode;
            }
            return 0;
        }
        catch (Exception exception)
        {
            MessageBox(IntPtr.Zero, "Could not start StaticSiteArchiver: " + exception.Message, "StaticSiteArchiver", 0x10);
            return 1;
        }
    }
}
