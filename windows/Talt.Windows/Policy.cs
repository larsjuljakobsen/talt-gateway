using System;
using Microsoft.Win32;
using Talt.Core;

namespace Talt;

/// <summary>
/// Opsætning fra IT via Intune eller gruppepolitik (ADMX-skabelonen i mappen admx).
/// Nøgle: HKLM eller HKCU\SOFTWARE\Policies\DigitalViden\Talt. HKLM vinder.
/// </summary>
public sealed class Policy
{
    const string KeyPath = @"SOFTWARE\Policies\DigitalViden\Talt";
    public string? GatewayUrl { get; private set; }
    public bool LockGateway { get; private set; }
    public HotkeyChoice? Hotkey { get; private set; }
    public bool? DisableRewrite { get; private set; }
    public bool? StartWithWindows { get; private set; }

    public static Policy Read()
    {
        var p = new Policy();
        foreach (var hive in new[] { Registry.CurrentUser, Registry.LocalMachine })   // HKLM læses sidst og vinder
        {
            try
            {
                using var k = hive.OpenSubKey(KeyPath);
                if (k is null) continue;
                if (k.GetValue("GatewayUrl") is string g && g.Trim().Length > 0) p.GatewayUrl = g.Trim();
                if (k.GetValue("LockGateway") is int l) p.LockGateway = l != 0;
                if (k.GetValue("Hotkey") is string h && Enum.TryParse<HotkeyChoice>(h, true, out var hc)) p.Hotkey = hc;
                if (k.GetValue("DisableRewrite") is int r) p.DisableRewrite = r != 0;
                if (k.GetValue("StartWithWindows") is int s) p.StartWithWindows = s != 0;
            }
            catch (Exception e) { Log.Write("politik kunne ikke læses: " + e.Message); }
        }
        return p;
    }
}
