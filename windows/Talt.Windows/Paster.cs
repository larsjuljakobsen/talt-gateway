using System;
using System.Collections.Generic;
using System.IO;
using System.Threading.Tasks;
using System.Windows;
using Talt.Core;

namespace Talt;

/// <summary>
/// Sætter tekst ind, hvor markøren står: lægger den på udklipsholderen, sender Ctrl+V og lægger det gamle indhold tilbage.
/// Teksten markeres, så den ikke havner i Windows' udklipshistorik eller synkroniseres til skyen.
/// </summary>
public static class Paster
{
    static Dictionary<string, object>? Snapshot()
    {
        try
        {
            var data = Clipboard.GetDataObject();
            if (data is null) return null;
            var d = new Dictionary<string, object>();
            foreach (var f in data.GetFormats(false))
            {
                try
                {
                    var v = data.GetData(f, false);
                    if (v is string or MemoryStream or System.Windows.Media.Imaging.BitmapSource or string[]) d[f] = v;
                }
                catch { /* nogle formater kan ikke læses af andre programmer */ }
            }
            return d.Count > 0 ? d : null;
        }
        catch { return null; }
    }

    static void Restore(Dictionary<string, object>? snap)
    {
        try
        {
            if (snap is null) { Clipboard.Clear(); return; }
            var obj = new DataObject();
            foreach (var kv in snap) obj.SetData(kv.Key, kv.Value);
            Clipboard.SetDataObject(obj, true);
        }
        catch (Exception e) { Log.Write("udklipsholder kunne ikke gendannes: " + e.Message); }
    }

    static DataObject Private(string text)
    {
        var obj = new DataObject();
        obj.SetText(text, TextDataFormat.UnicodeText);
        obj.SetData("ExcludeClipboardContentFromMonitorProcessing", new MemoryStream(new byte[] { 0, 0, 0, 0 }));
        obj.SetData("CanIncludeInClipboardHistory", new MemoryStream(BitConverter.GetBytes(0)));
        obj.SetData("CanUploadToCloudClipboard", new MemoryStream(BitConverter.GetBytes(0)));
        return obj;
    }

    static bool TrySet(DataObject obj)
    {
        for (int i = 0; i < 5; i++)
        {
            try { Clipboard.SetDataObject(obj, true); return true; }
            catch { System.Threading.Thread.Sleep(40); }   // en anden app har udklipsholderen åben
        }
        return false;
    }

    /// <summary>Slipper Ctrl, Alt, Shift og Windows, hvis de stadig er nede, så Ctrl+V ikke bliver til noget andet.</summary>
    static void ReleaseModifiers()
    {
        var keys = new List<Native.INPUT>();
        foreach (var vk in new[] { Native.VK_LSHIFT, Native.VK_RSHIFT, Native.VK_LMENU, Native.VK_RMENU, Native.VK_LWIN, Native.VK_RWIN, Native.VK_RCONTROL })
            if (Native.IsDown(vk)) keys.Add(Native.Key(vk, true));
        if (keys.Count > 0) Native.Send(keys.ToArray());
    }

    public static async Task PasteAsync(string text)
    {
        if (string.IsNullOrEmpty(text)) return;
        var snap = Snapshot();
        if (!TrySet(Private(text))) { Log.Write("udklipsholder optaget, tekst ikke indsat"); return; }
        ReleaseModifiers();
        await Task.Delay(30);
        Native.Send(Native.Key(Native.VK_CONTROL, false), Native.Key(Native.VK_V, false), Native.Key(Native.VK_V, true), Native.Key(Native.VK_CONTROL, true));
        await Task.Delay(400);   // giv appen tid til at læse udklipsholderen
        Restore(snap);
    }

    /// <summary>Henter markeret tekst med Ctrl+C. Returnerer null, hvis intet er markeret.</summary>
    public static async Task<string?> CopySelectionAsync()
    {
        var snap = Snapshot();
        string sentinel = "talt-" + Guid.NewGuid();
        if (!TrySet(Private(sentinel))) return null;
        ReleaseModifiers();
        Native.Send(Native.Key(Native.VK_CONTROL, false), Native.Key(Native.VK_C, false), Native.Key(Native.VK_C, true), Native.Key(Native.VK_CONTROL, true));
        string? got = null;
        for (int i = 0; i < 6; i++)
        {
            await Task.Delay(40);
            try
            {
                var t = Clipboard.ContainsText() ? Clipboard.GetText() : null;
                if (t != null && t != sentinel) { got = t; break; }
            }
            catch { }
        }
        Restore(snap);
        return string.IsNullOrWhiteSpace(got) ? null : got;
    }
}
