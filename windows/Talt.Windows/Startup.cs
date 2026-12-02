using System;
using System.IO;
using System.Media;
using System.Threading.Tasks;
using Microsoft.Win32;
using Talt.Core;

namespace Talt;

/// <summary>Start med Windows. Som MSIX-pakke bruges pakkens StartupTask, ellers Run-nøglen.</summary>
public static class AutoStart
{
    const string RunKey = @"Software\Microsoft\Windows\CurrentVersion\Run";

    public static async Task SetAsync(bool on)
    {
        try
        {
            if (Native.IsPackaged())
            {
                var task = await Windows.ApplicationModel.StartupTask.GetAsync("TaltStartup");
                if (on && task.State == Windows.ApplicationModel.StartupTaskState.Disabled) await task.RequestEnableAsync();
                if (!on && task.State == Windows.ApplicationModel.StartupTaskState.Enabled) task.Disable();
                return;
            }
            using var k = Registry.CurrentUser.CreateSubKey(RunKey);
            if (on) k.SetValue("Talt", $"\"{Environment.ProcessPath}\" --background");
            else k.DeleteValue("Talt", false);
        }
        catch (Exception e) { Log.Write("start med Windows: " + e.Message); }
    }
}

/// <summary>Korte, diskrete lyde ved start og stop. Laves i hukommelsen, så der ikke skal medfølge lydfiler.</summary>
public static class Sounds
{
    static readonly byte[] StartWav = Tone(new[] { 660.0, 880.0 }), StopWav = Tone(new[] { 880.0, 660.0 }), ErrorWav = Tone(new[] { 330.0, 330.0 });
    public static bool Enabled { get; set; } = true;

    static byte[] Tone(double[] freqs)
    {
        const int rate = 16000, msEach = 55;
        int n = rate * msEach / 1000;
        var pcm = new byte[freqs.Length * n * 2];
        int o = 0;
        foreach (var f in freqs)
            for (int i = 0; i < n; i++)
            {
                double env = Math.Sin(Math.PI * i / n);
                short s = (short)(Math.Sin(2 * Math.PI * f * i / rate) * 5000 * env);
                pcm[o++] = (byte)s; pcm[o++] = (byte)(s >> 8);
            }
        return Wav.FromPcm(pcm, rate);
    }

    static void Play(byte[] wav)
    {
        if (!Enabled) return;
        try { new SoundPlayer(new MemoryStream(wav)).Play(); } catch { }
    }

    public static void Start() => Play(StartWav);
    public static void Stop() => Play(StopWav);
    public static void Error() => Play(ErrorWav);
}
