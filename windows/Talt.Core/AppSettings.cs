using System;
using System.IO;
using System.Text.Json;

namespace Talt.Core;

public enum HotkeyChoice { RightCtrl, CtrlWin, RightAlt }

/// <summary>Brugerens egne indstillinger. Gemmes i %APPDATA%\Talt\settings.json.</summary>
public sealed class AppSettings
{
    public string GatewayUrl { get; set; } = "";
    public HotkeyChoice Hotkey { get; set; } = HotkeyChoice.RightCtrl;
    public string Mode { get; set; } = "normal";
    public string Language { get; set; } = "";          // tom = gatewayens standardsprog
    public string Vocab { get; set; } = "";
    public string PersonalStyle { get; set; } = "";
    public int MicDevice { get; set; } = -1;            // -1 = Windows' standardmikrofon
    public bool RewriteSelection { get; set; }
    public bool Sounds { get; set; } = true;
    public bool StartWithWindows { get; set; } = true;
    public bool Onboarded { get; set; }

    static readonly JsonSerializerOptions Opts = new() { WriteIndented = true };
    public static string Folder => Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "Talt");
    static string FilePath => Path.Combine(Folder, "settings.json");

    public static AppSettings Load()
    {
        try
        {
            if (File.Exists(FilePath)) return JsonSerializer.Deserialize<AppSettings>(File.ReadAllText(FilePath)) ?? new AppSettings();
        }
        catch (Exception e) { Log.Write("indstillinger kunne ikke læses: " + e.Message); }
        return new AppSettings();
    }

    public void Save()
    {
        try
        {
            Directory.CreateDirectory(Folder);
            var tmp = FilePath + ".tmp";
            File.WriteAllText(tmp, JsonSerializer.Serialize(this, Opts));
            File.Move(tmp, FilePath, true);
        }
        catch (Exception e) { Log.Write("indstillinger kunne ikke gemmes: " + e.Message); }
    }
}

/// <summary>Logbog uden indhold: kun hændelser, tider og fejl.</summary>
public static class Log
{
    static readonly object Lock = new();
    public static string? FilePath { get; set; }

    public static void Write(string line)
    {
        try
        {
            if (FilePath is null) return;
            lock (Lock)
            {
                var fi = new FileInfo(FilePath);
                if (fi.Exists && fi.Length > 512_000) File.Move(FilePath, FilePath + ".1", true);
                File.AppendAllText(FilePath, $"{DateTime.Now:yyyy-MM-dd HH:mm:ss} {line}{Environment.NewLine}");
            }
        }
        catch { /* logning må aldrig vælte appen */ }
    }
}
