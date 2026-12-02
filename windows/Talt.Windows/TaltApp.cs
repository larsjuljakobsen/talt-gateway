using System;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Interop;
using System.Windows.Threading;
using Talt.Core;
using Forms = System.Windows.Forms;
using MColor = System.Windows.Media.Color;

namespace Talt;

public static class Program
{
    [STAThread]
    public static void Main(string[] args)
    {
        using var single = new Mutex(true, @"Local\Talt.Windows", out bool first);
        if (!first) return;   // Talt kører allerede
        var app = new TaltApp(args.Contains("--background")) { Args = args };
        app.Run();
    }
}

/// <summary>Appen: ikon i proceslinjen, genvej, optagelse og indsættelse.</summary>
public sealed class TaltApp : System.Windows.Application
{
    readonly bool _background;
    public string[] Args { get; init; } = Array.Empty<string>();
    readonly Forms.NotifyIcon _tray = new();
    readonly Overlay _overlay = new();
    readonly Recorder _recorder = new();
    readonly AuthService _auth = new();
    readonly object _audioLock = new();
    readonly DispatcherTimer _maxTimer = new();
    Hotkey? _hotkey;
    DictationSession? _session;
    bool _accepting, _busy;
    string _lastText = "";
    SettingsWindow? _settingsWindow;

    public AppSettings Settings { get; private set; } = AppSettings.Load();
    public Policy Policy { get; private set; } = Policy.Read();
    public GatewayClient? Client { get; private set; }
    public ClientConfig? Config { get; private set; }
    public string StatusText { get; private set; } = "Ikke forbundet";
    public string GatewayUrl => (Policy.GatewayUrl ?? Settings.GatewayUrl).TrimEnd('/');

    public TaltApp(bool background)
    {
        _background = background;
        ShutdownMode = ShutdownMode.OnExplicitShutdown;
        var dir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Talt");
        Directory.CreateDirectory(dir);
        Log.FilePath = Path.Combine(dir, "talt.log");
        DispatcherUnhandledException += (_, e) => { Log.Write("fejl: " + e.Exception); e.Handled = true; };
        TaskScheduler.UnobservedTaskException += (_, e) => { Log.Write("fejl i baggrunden: " + e.Exception?.InnerException?.Message); e.SetObserved(); };
    }

    protected override void OnStartup(StartupEventArgs e)
    {
        base.OnStartup(e);
        int shot = Array.IndexOf(Args, "--screenshots");
        if (shot >= 0)
        {
            try { Screenshots.Render(this, shot + 1 < Args.Length ? Args[shot + 1] : "screenshots"); }
            catch (Exception ex) { Log.Write("skærmbilleder fejlede: " + ex); Console.Error.WriteLine(ex); }
            Shutdown();
            return;
        }
        Log.Write($"start {typeof(TaltApp).Assembly.GetName().Version} pakket={Native.IsPackaged()}");
        _auth.Owner = () => _settingsWindow is { IsVisible: true } w ? new WindowInteropHelper(w).Handle : Native.GetForegroundWindow();
        _tray.Icon = LoadIcon();
        _tray.Text = "Talt";
        _tray.Visible = true;
        _tray.MouseClick += (_, a) => { if (a.Button == Forms.MouseButtons.Left) ShowSettings(); };
        BuildMenu();

        _hotkey = new Hotkey(Policy.Hotkey ?? Settings.Hotkey);
        _hotkey.HoldStart += () => _ = StartAsync(handsFree: false);
        _hotkey.DoubleTap += () => _ = StartAsync(handsFree: true);
        _hotkey.HoldEnd += () => _ = StopAsync();
        _hotkey.Tap += () => _ = StopAsync();
        _hotkey.Cancel += CancelDictation;
        _hotkey.Install();

        _recorder.Data += OnAudio;
        _recorder.Failed += m => Dispatcher.BeginInvoke(() => { Log.Write("mikrofon: " + m); CancelDictation(); _overlay.Message("Mikrofonen stoppede"); });
        _maxTimer.Tick += (_, _) => { _maxTimer.Stop(); _ = StopAsync(); };
        ApplySettings();

        if (string.IsNullOrEmpty(GatewayUrl)) ShowSettings();
        else _ = ConnectAsync(interactive: !_background);
    }

    protected override void OnExit(ExitEventArgs e)
    {
        _hotkey?.Dispose();
        _recorder.Dispose();
        _tray.Visible = false;
        _tray.Dispose();
        base.OnExit(e);
    }

    /// <summary>Kun til skærmbilleder: opsætning uden gateway.</summary>
    public void UseDemoConfig(ClientConfig c)
    {
        Config = c;
        Settings.GatewayUrl = "https://talt.region.dk";
        Settings.Mode = "custom:journal";
        Settings.Vocab = "Aalborg Universitetshospital, Sundhedsplatformen, FMK, EPJ";
        StatusText = "Forbundet til talt.region.dk som medarbejder@region.dk";
    }

    // ---------- opsætning ----------
    public void ApplySettings()
    {
        Policy = Policy.Read();
        Sounds.Enabled = Settings.Sounds;
        if (_hotkey != null) _hotkey.Choice = Policy.Hotkey ?? Settings.Hotkey;
        _ = AutoStart.SetAsync(Policy.StartWithWindows ?? Settings.StartWithWindows);
        BuildMenu();
    }

    public async Task ConnectAsync(bool interactive)
    {
        var url = GatewayUrl;
        if (string.IsNullOrEmpty(url)) { StatusText = "Skriv serverens adresse"; return; }
        try
        {
            StatusText = "Forbinder…";
            await _auth.ConfigureAsync(url);
            var client = new GatewayClient(url, ct => _auth.TokenAsync(ct, interactive));
            Config = await client.GetConfigAsync();
            Client = new GatewayClient(url, ct => _auth.TokenAsync(ct, true));
            var b = Config.Branding;
            _overlay.SetAccent(ParseColor(b.AccentColor, MColor.FromRgb(232, 163, 61)));
            StatusText = $"Forbundet til {new Uri(url).Host}" + (_auth.NoLogin ? " (uden login)" : _auth.UserName.Length > 0 ? $" som {_auth.UserName}" : "");
            Log.Write("forbundet");
            if (!Settings.Onboarded && !_background)
            {
                Settings.Onboarded = true; Settings.Save();
                _tray.ShowBalloonTip(6000, b.ProductName, $"Hold {HotkeyName()} nede og tal. Slip for at indsætte teksten.", Forms.ToolTipIcon.Info);
            }
        }
        catch (GatewayException ex) { StatusText = ex.Message; Log.Write("forbind: " + ex.Code); }
        catch (Exception ex) { StatusText = "Kan ikke forbinde: " + ex.Message; Log.Write("forbind: " + ex.GetType().Name); }
        BuildMenu();
        _settingsWindow?.Dispatcher.Invoke(() => { if (_settingsWindow.IsVisible) _settingsWindow.Load(); });
    }

    string HotkeyName() => (Policy.Hotkey ?? Settings.Hotkey) switch
    {
        HotkeyChoice.CtrlWin => "Ctrl + Windows",
        HotkeyChoice.RightAlt => "højre Alt",
        _ => "højre Ctrl",
    };

    public static MColor ParseColor(string hex, MColor fallback)
    {
        try { return (MColor)System.Windows.Media.ColorConverter.ConvertFromString(hex); } catch { return fallback; }
    }

    static Icon LoadIcon()
    {
        try
        {
            var s = GetResourceStream(new Uri("pack://application:,,,/Assets/talt.ico"))?.Stream;
            if (s != null) return new Icon(s, Forms.SystemInformation.SmallIconSize);
        }
        catch { }
        return SystemIcons.Application;
    }

    void BuildMenu()
    {
        var name = Config?.Branding.ProductName ?? "Talt";
        _tray.Text = (name + " · " + StatusText).Length > 63 ? name : name + " · " + StatusText;
        var m = new Forms.ContextMenuStrip();
        m.Items.Add(new Forms.ToolStripMenuItem($"{name}: hold {HotkeyName()} og tal") { Enabled = false });
        m.Items.Add(new Forms.ToolStripMenuItem(StatusText) { Enabled = false });
        m.Items.Add(new Forms.ToolStripSeparator());
        var styles = new Forms.ToolStripMenuItem("Stil");
        foreach (var st in (Config?.Styles ?? new()).Select(x => (Id: x.Id, Name: x.Name)).Append((Id: "custom", Name: "Min egen stil")))
        {
            var item = new Forms.ToolStripMenuItem(st.Name) { Checked = Settings.Mode == st.Id };
            var id = st.Id;
            item.Click += (_, _) => { Settings.Mode = id; Settings.Save(); BuildMenu(); };
            styles.DropDownItems.Add(item);
        }
        m.Items.Add(styles);
        var lang = new Forms.ToolStripMenuItem("Sprog");
        foreach (var (k, t) in new[] { ("", "Organisationens standard"), ("da", "Dansk"), ("en", "Engelsk"), ("auto", "Automatisk") })
        {
            var item = new Forms.ToolStripMenuItem(t) { Checked = Settings.Language == k };
            item.Click += (_, _) => { Settings.Language = k; Settings.Save(); BuildMenu(); };
            lang.DropDownItems.Add(item);
        }
        m.Items.Add(lang);
        var again = new Forms.ToolStripMenuItem("Indsæt seneste tekst igen") { Enabled = _lastText.Length > 0 };
        again.Click += async (_, _) => { await Task.Delay(300); await Paster.PasteAsync(_lastText); };
        m.Items.Add(again);
        m.Items.Add(new Forms.ToolStripSeparator());
        m.Items.Add("Indstillinger…", null, (_, _) => ShowSettings());
        if (Client is null && GatewayUrl.Length > 0) m.Items.Add("Forbind igen", null, (_, _) => _ = ConnectAsync(true));
        if (!_auth.NoLogin && Client != null) m.Items.Add("Log ud", null, async (_, _) => { await _auth.SignOutAsync(); Client = null; StatusText = "Logget ud"; BuildMenu(); });
        m.Items.Add("Afslut", null, (_, _) => Shutdown());
        var old = _tray.ContextMenuStrip;
        _tray.ContextMenuStrip = m;
        old?.Dispose();
    }

    void ShowSettings()
    {
        if (_settingsWindow is { IsLoaded: true }) { _settingsWindow.Activate(); return; }
        _settingsWindow = new SettingsWindow(this);
        _settingsWindow.Closed += (_, _) => _settingsWindow = null;
        _settingsWindow.Show();
        _settingsWindow.Activate();
    }

    // ---------- diktering ----------
    void OnAudio(byte[] buf, int n)
    {
        lock (_audioLock)
        {
            if (_accepting) _session?.Add(buf.AsSpan(0, n));
        }
    }

    async Task StartAsync(bool handsFree)
    {
        if (_busy || _session != null) return;
        if (Client is null || Config is null)
        {
            _overlay.Message(string.IsNullOrEmpty(GatewayUrl) ? "Talt er ikke sat op. Åbn Indstillinger." : StatusText);
            Sounds.Error();
            if (GatewayUrl.Length > 0) _ = ConnectAsync(true);
            return;
        }
        string? selection = null;
        if (Settings.RewriteSelection && Policy.DisableRewrite != true)
            selection = await Paster.CopySelectionAsync();
        var lang = string.IsNullOrEmpty(Settings.Language) ? Config.DefaultLanguage : Settings.Language;
        var opts = new DictationOptions(Settings.Mode, lang, Settings.Vocab, Settings.PersonalStyle, selection, Config.MaxDictationSeconds);
        var session = new DictationSession(Client, opts) { Log = Log.Write };
        session.Chunker.Level += v => Dispatcher.BeginInvoke(() => _overlay.Level(v));
        lock (_audioLock) { _session = session; _accepting = true; }
        try
        {
            _recorder.Start(Settings.MicDevice);
        }
        catch (Exception ex)
        {
            lock (_audioLock) { _session = null; _accepting = false; }
            Log.Write("mikrofon kunne ikke starte: " + ex.Message);
            _overlay.Message("Mikrofonen kunne ikke starte. Tjek at Talt har adgang til mikrofonen i Windows' indstillinger.");
            Sounds.Error();
            return;
        }
        Sounds.Start();
        _hotkey!.Active = true;
        _hotkey.HandsFree = handsFree;
        _overlay.Listening(handsFree);
        _maxTimer.Interval = TimeSpan.FromSeconds(Math.Max(30, Config.MaxDictationSeconds));
        _maxTimer.Start();
        Log.Write(selection is null ? "optager" : "optager (omskrivning)");
    }

    async Task StopAsync()
    {
        DictationSession? session;
        lock (_audioLock) session = _session;
        if (session is null || _busy) return;
        _busy = true;
        _maxTimer.Stop();
        _hotkey!.Active = false;
        _hotkey.HandsFree = false;
        await Task.Delay(200);   // de sidste ord kommer med
        lock (_audioLock) { _accepting = false; }
        _recorder.Stop();
        Sounds.Stop();
        _overlay.Working();
        try
        {
            var text = await session.FinishAsync();
            if (text.Length > 0)
            {
                _lastText = text;
                _overlay.Done();
                await Paster.PasteAsync(text);
                Log.Write($"indsat ({session.Chunker.TotalSeconds:0}s lyd)");
            }
            else _overlay.Message("Hørte ingen tale", error: false);
        }
        catch (OperationCanceledException) { _overlay.Done(); }
        catch (GatewayException ex)
        {
            Log.Write("diktering fejlede: " + ex.Code);
            _overlay.Message(ex.Code == "auth" ? "Log ind igen via Talt i proceslinjen" : ex.Message);
            Sounds.Error();
            if (ex.Code == "auth") { Client = null; StatusText = "Log ind igen"; }
        }
        catch (Exception ex)
        {
            Log.Write("diktering fejlede: " + ex.GetType().Name);
            _overlay.Message("Noget gik galt. Prøv igen.");
            Sounds.Error();
        }
        finally
        {
            lock (_audioLock) _session = null;
            _busy = false;
            BuildMenu();
        }
    }

    void CancelDictation()
    {
        DictationSession? s;
        lock (_audioLock) { s = _session; _accepting = false; _session = null; }
        _maxTimer.Stop();
        if (_hotkey != null) { _hotkey.Active = false; _hotkey.HandsFree = false; }
        _recorder.Stop();
        s?.Cancel();
        if (!_busy) _overlay.Message("Fortrudt", error: false);
        Log.Write("fortrudt");
    }
}
