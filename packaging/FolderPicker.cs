using System;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;

[ComImport, Guid("DC1C5A9C-E88A-4dde-A5A1-60F82A20AEF7")]
internal class FileOpenDialogRCW { }

[ComImport, Guid("42f85136-db7e-439c-85f1-e4075d135fc8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
internal interface IFileDialog
{
    [PreserveSig] int Show(IntPtr parent);
    [PreserveSig] int SetFileTypes(uint count, IntPtr filters);
    [PreserveSig] int SetFileTypeIndex(uint index);
    [PreserveSig] int GetFileTypeIndex(out uint index);
    [PreserveSig] int Advise(IntPtr events, out uint cookie);
    [PreserveSig] int Unadvise(uint cookie);
    [PreserveSig] int SetOptions(uint options);
    [PreserveSig] int GetOptions(out uint options);
    [PreserveSig] int SetDefaultFolder(IShellItem item);
    [PreserveSig] int SetFolder(IShellItem item);
    [PreserveSig] int GetFolder(out IShellItem item);
    [PreserveSig] int GetCurrentSelection(out IShellItem item);
    [PreserveSig] int SetFileName([MarshalAs(UnmanagedType.LPWStr)] string name);
    [PreserveSig] int GetFileName([MarshalAs(UnmanagedType.LPWStr)] out string name);
    [PreserveSig] int SetTitle([MarshalAs(UnmanagedType.LPWStr)] string title);
    [PreserveSig] int SetOkButtonLabel([MarshalAs(UnmanagedType.LPWStr)] string label);
    [PreserveSig] int SetFileNameLabel([MarshalAs(UnmanagedType.LPWStr)] string label);
    [PreserveSig] int GetResult(out IShellItem item);
}

[ComImport, Guid("d57c7288-d4ad-4768-be02-9d969532d960"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
internal interface IFileOpenDialog : IFileDialog
{
    [PreserveSig] int GetResults(out IntPtr items);
    [PreserveSig] int GetSelectedItems(out IntPtr items);
}

[ComImport, Guid("43826d1e-e718-42ee-bc55-a1e261c37bfe"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
internal interface IShellItem
{
    [PreserveSig] int BindToHandler(IntPtr bindCtx, ref Guid handler, ref Guid riid, out IntPtr result);
    [PreserveSig] int GetParent(out IShellItem parent);
    [PreserveSig] int GetDisplayName(uint nameType, [MarshalAs(UnmanagedType.LPWStr)] out string name);
}

internal static class Program
{
    [DllImport("shell32.dll", CharSet = CharSet.Unicode)]
    private static extern int SHCreateItemFromParsingName(string path, IntPtr bindCtx, ref Guid riid, [MarshalAs(UnmanagedType.Interface)] out IShellItem item);

    [STAThread]
    private static int Main(string[] args)
    {
        try
        {
            IFileOpenDialog dialog = (IFileOpenDialog)new FileOpenDialogRCW();
            uint options;
            dialog.GetOptions(out options);
            dialog.SetOptions(options | 0x20u | 0x40u | 0x800u | 0x8u);
            dialog.SetTitle("选择保存文件夹 / Choose folder");
            dialog.SetOkButtonLabel("选择文件夹 / Select folder");
            if (args.Length > 0 && Directory.Exists(args[0]))
            {
                Guid shellItemId = new Guid("43826d1e-e718-42ee-bc55-a1e261c37bfe");
                IShellItem start;
                if (SHCreateItemFromParsingName(Path.GetFullPath(args[0]), IntPtr.Zero, ref shellItemId, out start) == 0)
                    dialog.SetFolder(start);
            }
            IntPtr owner = IntPtr.Zero;
            if (args.Length > 1)
            {
                long handle;
                if (long.TryParse(args[1], out handle)) owner = new IntPtr(handle);
            }
            int hr = dialog.Show(owner);
            if (hr != 0) return 1;
            IShellItem result;
            if (dialog.GetResult(out result) != 0) return 1;
            string selected;
            if (result.GetDisplayName(0x80058000u, out selected) != 0) return 1;
            Console.OutputEncoding = new UTF8Encoding(false);
            Console.Write(selected);
            return 0;
        }
        catch (Exception error)
        {
            Console.Error.WriteLine(error.Message);
            return 2;
        }
    }
}
