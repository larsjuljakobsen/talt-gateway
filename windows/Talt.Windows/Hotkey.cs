using System;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Windows.Threading;
using Talt.Core;

namespace Talt;

/// <summary>
/// Systemdækkende genvej: hold tasten nede og tal, slip for at sætte teksten ind.
/// To hurtige tryk starter håndfri diktering, som stoppes med ét tryk. Esc fortryder.
/// Alle taster sendes videre til Windows, undtagen Esc mens Talt lytter.
/// </summary>
public sealed class Hotkey : IDisposable
{
    const int HoldDelayMs = 180, TapMaxMs = 300, DoubleGapMs = 400;

    readonly Native.LowLevelKeyboardProc _proc;
    readonly DispatcherTimer _holdTimer;
    IntPtr _hook;
    bool _lctrl, _rctrl, _lwin, _rwin, _ralt;
    bool _spoiled, _holding;
    long _downAt, _lastTapAt;
    readonly Stopwatch _clock = Stopwatch.StartNew();

    public HotkeyChoice Choice { get; set; }
    /// <summary>Sættes af appen, mens der optages.</summary>
    public bool Active { get; set; }
    public bool HandsFree { get; set; }

    public event Action? HoldStart, HoldEnd, DoubleTap, Tap, Cancel;

    static void Post(Action? a)
    {
        if (a != null) Dispatcher.CurrentDispatcher.BeginInvoke(a);
    }

    public Hotkey(HotkeyChoice choice)
    {
        Choice = choice;
        _proc = Callback;
        _holdTimer = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(HoldDelayMs) };
        _holdTimer.Tick += (_, _) =>
        {
            _holdTimer.Stop();
            if (Held && !_spoiled && !HandsFree) { _holding = true; HoldStart?.Invoke(); }
        };
    }

    public void Install()
    {
        if (_hook != IntPtr.Zero) return;
        using var p = Process.GetCurrentProcess();
        _hook = Native.SetWindowsHookEx(Native.WH_KEYBOARD_LL, _proc, Native.GetModuleHandle(p.MainModule?.ModuleName), 0);
        if (_hook == IntPtr.Zero) Log.Write("tastaturkrog kunne ikke installeres: " + Marshal.GetLastWin32Error());
    }

    public void Dispose()
    {
        if (_hook != IntPtr.Zero) Native.UnhookWindowsHookEx(_hook);
        _hook = IntPtr.Zero;
    }

    bool Held => Choice switch
    {
        HotkeyChoice.RightCtrl => _rctrl,
        HotkeyChoice.RightAlt => _ralt,
        _ => (_lctrl || _rctrl) && (_lwin || _rwin),
    };

    bool IsTriggerKey(uint vk) => Choice switch
    {
        HotkeyChoice.RightCtrl => vk == Native.VK_RCONTROL,
        HotkeyChoice.RightAlt => vk == Native.VK_RMENU || vk == Native.VK_LCONTROL,   // AltGr sender også venstre Ctrl
        _ => vk is Native.VK_LCONTROL or Native.VK_RCONTROL or Native.VK_LWIN or Native.VK_RWIN,
    };

    IntPtr Callback(int nCode, IntPtr wParam, IntPtr lParam)
    {
        if (nCode >= 0)
        {
            var k = Marshal.PtrToStructure<Native.KBDLLHOOKSTRUCT>(lParam);
            bool injected = (k.flags & Native.LLKHF_INJECTED) != 0;
            if (!injected)
            {
                int msg = (int)wParam;
                bool down = msg is Native.WM_KEYDOWN or Native.WM_SYSKEYDOWN;
                bool up = msg is Native.WM_KEYUP or Native.WM_SYSKEYUP;
                if (down && k.vkCode == Native.VK_ESCAPE && Active)
                {
                    Post(Cancel);
                    return (IntPtr)1;   // Esc går ikke videre til appen bagved
                }
                if (down || up) OnKey(k.vkCode, down);
            }
        }
        return Native.CallNextHookEx(_hook, nCode, wParam, lParam);
    }

    void OnKey(uint vk, bool down)
    {
        bool before = Held;
        switch (vk)
        {
            case Native.VK_LCONTROL: _lctrl = down; break;
            case Native.VK_RCONTROL: _rctrl = down; break;
            case Native.VK_LWIN: _lwin = down; break;
            case Native.VK_RWIN: _rwin = down; break;
            case Native.VK_RMENU: _ralt = down; break;
        }
        bool now = Held;

        if (!before && now)
        {
            _downAt = _clock.ElapsedMilliseconds;
            _spoiled = false;
            if (Choice == HotkeyChoice.CtrlWin)
            {
                // Et usynligt tastetryk, så Start-menuen ikke åbner, når Windows-tasten slippes
                Dispatcher.CurrentDispatcher.BeginInvoke(() => Native.Send(Native.Key(Native.VK_DUMMY, false), Native.Key(Native.VK_DUMMY, true)));
            }
            _holdTimer.Stop();
            _holdTimer.Start();
            return;
        }
        if (before && !now)
        {
            _holdTimer.Stop();
            long held = _clock.ElapsedMilliseconds - _downAt;
            if (_holding)
            {
                _holding = false;
                Post(HoldEnd);
                return;
            }
            if (_spoiled || held > TapMaxMs) return;
            if (HandsFree) { Post(Tap); _lastTapAt = 0; return; }
            long now2 = _clock.ElapsedMilliseconds;
            if (_lastTapAt > 0 && now2 - _lastTapAt < DoubleGapMs + TapMaxMs)
            {
                _lastTapAt = 0;
                Post(DoubleTap);
            }
            else _lastTapAt = now2;
            return;
        }
        // En anden tast mens genvejen holdes, fx Ctrl+C: så er det ikke diktering
        if (now && down && !IsTriggerKey(vk) && !_holding) { _spoiled = true; _holdTimer.Stop(); _lastTapAt = 0; }
        if (!now && down && !IsTriggerKey(vk)) _lastTapAt = 0;
    }
}
