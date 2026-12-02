using System;
using System.Collections.Generic;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using Talt.Core;

namespace Talt;

/// <summary>Indstillinger. Bygget i kode, så appen ikke afhænger af XAML-filer.</summary>
public sealed class SettingsWindow : Window
{
    readonly TaltApp _app;
    readonly TextBox _gateway = new(), _vocab = new(), _personal = new();
    readonly ComboBox _hotkey = new(), _style = new(), _lang = new(), _mic = new();
    readonly CheckBox _rewrite = new(), _sounds = new(), _startup = new();
    readonly TextBlock _status = new() { TextWrapping = TextWrapping.Wrap, Margin = new Thickness(0, 4, 0, 0) };
    readonly Image _logo = new() { Height = 34, MaxWidth = 180, Margin = new Thickness(0, 0, 12, 0), Visibility = Visibility.Collapsed };
    readonly TextBlock _title = new() { FontSize = 20, FontWeight = FontWeights.SemiBold, Foreground = Brushes.White, VerticalAlignment = VerticalAlignment.Center };
    readonly Border _header = new() { Padding = new Thickness(20, 14, 20, 14) };

    public SettingsWindow(TaltApp app)
    {
        _app = app;
        Title = "Indstillinger";
        Width = 560; Height = 760; MinWidth = 460;
        WindowStartupLocation = WindowStartupLocation.CenterScreen;
        FontFamily = new FontFamily("Segoe UI"); FontSize = 13.5;
        Background = new SolidColorBrush(Color.FromRgb(246, 247, 249));

        var root = new DockPanel();
        var head = new StackPanel { Orientation = Orientation.Horizontal };
        head.Children.Add(_logo); head.Children.Add(_title);
        _header.Child = head;
        DockPanel.SetDock(_header, Dock.Top);
        root.Children.Add(_header);

        var save = new Button { Content = "Gem", Padding = new Thickness(22, 7, 22, 7), IsDefault = true, Margin = new Thickness(0, 0, 8, 0) };
        save.Click += async (_, _) => { await SaveAsync(); };
        var close = new Button { Content = "Luk", Padding = new Thickness(18, 7, 18, 7), IsCancel = true };
        close.Click += (_, _) => Close();
        var bar = new StackPanel { Orientation = Orientation.Horizontal, HorizontalAlignment = HorizontalAlignment.Right, Margin = new Thickness(20, 10, 20, 14) };
        bar.Children.Add(save); bar.Children.Add(close);
        DockPanel.SetDock(bar, Dock.Bottom);
        root.Children.Add(bar);

        var body = new StackPanel { Margin = new Thickness(20, 8, 20, 8) };
        root.Children.Add(new ScrollViewer { Content = body, VerticalScrollBarVisibility = ScrollBarVisibility.Auto });
        Content = root;

        body.Children.Add(Card("Forbindelse",
            Field("Serverens adresse", _gateway, "Fx https://talt.region.dk. Den får du af IT."),
            _status));
        body.Children.Add(Card("Diktering",
            Field("Genvej", _hotkey, "Hold tasten nede og tal, slip for at indsætte. Tryk to gange for håndfri. Esc fortryder."),
            Field("Stil", _style, null),
            Field("Min egen stil (bruges når Stil er \"Min egen stil\")", _personal, "Fx: Skriv som et kort journalnotat i punktform."),
            Field("Sprog", _lang, null),
            Field("Mikrofon", _mic, null)));
        body.Children.Add(Card("Min ordliste",
            Field("Navne og fagord, der skal staves præcis sådan. Adskil med komma.", _vocab, null)));
        _rewrite.Content = "Omskriv markeret tekst: er der markeret tekst, bruges det sagte som instruktion (bruger Ctrl+C)";
        _sounds.Content = "Lyd ved start og stop";
        _startup.Content = "Start Talt sammen med Windows";
        foreach (var c in new[] { _rewrite, _sounds, _startup }) c.Margin = new Thickness(0, 6, 0, 0);
        body.Children.Add(Card("Andet", _rewrite, _sounds, _startup));
        body.Children.Add(Card("Om", new TextBlock { Text = AboutText(), TextWrapping = TextWrapping.Wrap, Foreground = Brushes.DimGray }));

        _personal.AcceptsReturn = true; _personal.Height = 60; _personal.TextWrapping = TextWrapping.Wrap;
        _vocab.AcceptsReturn = true; _vocab.Height = 70; _vocab.TextWrapping = TextWrapping.Wrap;
        Load();
    }

    string AboutText()
    {
        var c = _app.Config;
        var v = typeof(SettingsWindow).Assembly.GetName().Version;
        return $"{c?.AiNotice ?? ClientConfig.DefaultAiNotice}\n\n{c?.Branding.ProductName ?? "Talt"} til Windows {v?.ToString(3)}" +
               (c is null ? "" : $" · server {c.Version}") + $"\n{c?.Notice ?? "Bygget på Talt fra DigitalViden ApS"} · Talt Offentlig Licens" +
               (string.IsNullOrEmpty(c?.Branding.SupportText) ? "" : "\n" + c!.Branding.SupportText) +
               $"\nLogbog (uden indhold): {Log.FilePath}";
    }

    static Border Card(string title, params UIElement[] items)
    {
        var sp = new StackPanel();
        sp.Children.Add(new TextBlock { Text = title, FontSize = 15, FontWeight = FontWeights.SemiBold, Margin = new Thickness(0, 0, 0, 4) });
        foreach (var i in items) sp.Children.Add(i);
        return new Border
        {
            Background = Brushes.White, BorderBrush = new SolidColorBrush(Color.FromRgb(227, 230, 234)), BorderThickness = new Thickness(1),
            CornerRadius = new CornerRadius(10), Padding = new Thickness(16), Margin = new Thickness(0, 8, 0, 4), Child = sp,
        };
    }

    static StackPanel Field(string label, Control input, string? hint)
    {
        var sp = new StackPanel { Margin = new Thickness(0, 8, 0, 0) };
        sp.Children.Add(new TextBlock { Text = label, FontWeight = FontWeights.SemiBold, Margin = new Thickness(0, 0, 0, 4), TextWrapping = TextWrapping.Wrap });
        input.Padding = new Thickness(6, 4, 6, 4);
        sp.Children.Add(input);
        if (hint != null) sp.Children.Add(new TextBlock { Text = hint, Foreground = Brushes.Gray, FontSize = 12, Margin = new Thickness(0, 3, 0, 0), TextWrapping = TextWrapping.Wrap });
        return sp;
    }

    record Item(string Key, string Text) { public override string ToString() => Text; }

    static void Fill(ComboBox box, IEnumerable<Item> items, string selected)
    {
        box.Items.Clear();
        foreach (var i in items) box.Items.Add(i);
        box.SelectedItem = box.Items.Cast<Item>().FirstOrDefault(i => i.Key == selected) ?? (box.Items.Count > 0 ? box.Items[0] : null);
    }

    public void Load()
    {
        var s = _app.Settings;
        var p = _app.Policy;
        _gateway.Text = _app.GatewayUrl;
        _gateway.IsEnabled = !p.LockGateway;
        Fill(_hotkey, new[] { new Item("RightCtrl", "Højre Ctrl"), new Item("CtrlWin", "Ctrl + Windows-tasten"), new Item("RightAlt", "Højre Alt (AltGr)") },
             (p.Hotkey ?? s.Hotkey).ToString());
        _hotkey.IsEnabled = p.Hotkey is null;
        var styles = (_app.Config?.Styles ?? new List<StyleInfo> { new() { Id = "normal", Name = "Naturlig" } })
            .Select(x => new Item(x.Id, x.Name)).Append(new Item("custom", "Min egen stil"));
        Fill(_style, styles, s.Mode);
        Fill(_lang, new[] { new Item("", "Organisationens standard"), new Item("da", "Dansk"), new Item("en", "Engelsk"), new Item("auto", "Automatisk") }, s.Language);
        Fill(_mic, new[] { new Item("-1", "Windows' standardmikrofon") }.Concat(Recorder.Devices().Select(d => new Item(d.Index.ToString(), d.Name))), s.MicDevice.ToString());
        _vocab.Text = s.Vocab;
        _personal.Text = s.PersonalStyle;
        _rewrite.IsChecked = s.RewriteSelection;
        _rewrite.IsEnabled = p.DisableRewrite != true;
        if (p.DisableRewrite == true) _rewrite.IsChecked = false;
        _sounds.IsChecked = s.Sounds;
        _startup.IsChecked = p.StartWithWindows ?? s.StartWithWindows;
        _startup.IsEnabled = p.StartWithWindows is null;
        Brand();
        _status.Text = _app.StatusText;
    }

    void Brand()
    {
        var b = _app.Config?.Branding ?? new Branding();
        _title.Text = $"{b.ProductName} · Indstillinger";
        Title = $"{b.ProductName} · Indstillinger";
        _header.Background = new SolidColorBrush(TaltApp.ParseColor(b.PrimaryColor, Color.FromRgb(31, 78, 121)));
        var img = LogoImage(b.LogoDataUrl);
        _logo.Source = img;
        _logo.Visibility = img is null ? Visibility.Collapsed : Visibility.Visible;
    }

    public static BitmapImage? LogoImage(string dataUrl)
    {
        try
        {
            if (string.IsNullOrEmpty(dataUrl) || !dataUrl.StartsWith("data:image/") || dataUrl.Contains("svg")) return null;
            var bytes = Convert.FromBase64String(dataUrl[(dataUrl.IndexOf(',') + 1)..]);
            var bi = new BitmapImage();
            bi.BeginInit(); bi.StreamSource = new System.IO.MemoryStream(bytes); bi.CacheOption = BitmapCacheOption.OnLoad; bi.EndInit(); bi.Freeze();
            return bi;
        }
        catch { return null; }
    }

    async System.Threading.Tasks.Task SaveAsync()
    {
        var s = _app.Settings;
        string Key(ComboBox b) => (b.SelectedItem as Item)?.Key ?? "";
        s.Hotkey = Enum.TryParse<HotkeyChoice>(Key(_hotkey), out var h) ? h : HotkeyChoice.RightCtrl;
        s.Mode = Key(_style) is { Length: > 0 } m ? m : "normal";
        s.Language = Key(_lang);
        s.MicDevice = int.TryParse(Key(_mic), out var mic) ? mic : -1;
        s.Vocab = _vocab.Text.Trim();
        s.PersonalStyle = _personal.Text.Trim();
        s.RewriteSelection = _rewrite.IsChecked == true;
        s.Sounds = _sounds.IsChecked == true;
        s.StartWithWindows = _startup.IsChecked == true;
        bool newGateway = !_app.Policy.LockGateway && _gateway.Text.Trim().TrimEnd('/') != _app.GatewayUrl;
        if (!_app.Policy.LockGateway) s.GatewayUrl = _gateway.Text.Trim().TrimEnd('/');
        s.Onboarded = true;
        s.Save();
        _app.ApplySettings();
        if (newGateway || _app.Client is null)
        {
            _status.Text = "Forbinder…";
            await _app.ConnectAsync(interactive: true);
            Load();
        }
        else _status.Text = "Gemt. " + _app.StatusText;
    }
}
