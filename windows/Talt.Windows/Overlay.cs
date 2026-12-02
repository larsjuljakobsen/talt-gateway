using System;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Interop;
using System.Windows.Media;
using System.Windows.Shapes;
using System.Windows.Threading;

namespace Talt;

/// <summary>Lille kapsel nederst på skærmen, der viser at Talt lytter. Tager aldrig fokus fra den app, man skriver i.</summary>
public sealed class Overlay : Window
{
    readonly Border _pill;
    readonly Ellipse _dot;
    readonly TextBlock _text;
    readonly Rectangle[] _bars = new Rectangle[7];
    readonly DispatcherTimer _hide = new() { Interval = TimeSpan.FromSeconds(3) };
    readonly DispatcherTimer _tick = new() { Interval = TimeSpan.FromMilliseconds(500) };
    DateTime _started;
    double _level;
    Brush _accent = Brushes.OrangeRed;

    public Overlay()
    {
        WindowStyle = WindowStyle.None;
        AllowsTransparency = true;
        Background = Brushes.Transparent;
        Topmost = true;
        ShowInTaskbar = false;
        ShowActivated = false;
        Focusable = false;
        SizeToContent = SizeToContent.WidthAndHeight;
        ResizeMode = ResizeMode.NoResize;

        _dot = new Ellipse { Width = 10, Height = 10, Fill = _accent, Margin = new Thickness(0, 0, 10, 0), VerticalAlignment = VerticalAlignment.Center };
        var bars = new StackPanel { Orientation = Orientation.Horizontal, VerticalAlignment = VerticalAlignment.Center, Margin = new Thickness(0, 0, 10, 0) };
        for (int i = 0; i < _bars.Length; i++)
        {
            _bars[i] = new Rectangle { Width = 3, Height = 4, RadiusX = 1.5, RadiusY = 1.5, Fill = Brushes.White, Margin = new Thickness(1.5, 0, 1.5, 0), VerticalAlignment = VerticalAlignment.Center };
            bars.Children.Add(_bars[i]);
        }
        _text = new TextBlock { Foreground = Brushes.White, FontSize = 13, FontFamily = new FontFamily("Segoe UI"), VerticalAlignment = VerticalAlignment.Center };
        var row = new StackPanel { Orientation = Orientation.Horizontal };
        row.Children.Add(_dot); row.Children.Add(bars); row.Children.Add(_text);
        _pill = new Border
        {
            Background = new SolidColorBrush(Color.FromArgb(235, 28, 32, 40)),
            CornerRadius = new CornerRadius(18),
            Padding = new Thickness(16, 9, 18, 9),
            Child = row,
            Effect = new System.Windows.Media.Effects.DropShadowEffect { BlurRadius = 18, Opacity = 0.35, ShadowDepth = 2 },
            Margin = new Thickness(12),
        };
        Content = _pill;
        _hide.Tick += (_, _) => { _hide.Stop(); Hide(); };
        _tick.Tick += (_, _) => UpdateTime();
        SourceInitialized += (_, _) =>
        {
            var h = new WindowInteropHelper(this).Handle;
            Native.SetWindowLong(h, Native.GWL_EXSTYLE, Native.GetWindowLong(h, Native.GWL_EXSTYLE)
                | Native.WS_EX_NOACTIVATE | Native.WS_EX_TOOLWINDOW | Native.WS_EX_TRANSPARENT);
        };
        SizeChanged += (_, _) => Place();
    }

    public void SetAccent(Color c) => _accent = new SolidColorBrush(c);

    void Place()
    {
        var wa = SystemParameters.WorkArea;
        Left = wa.Left + (wa.Width - ActualWidth) / 2;
        Top = wa.Bottom - ActualHeight - 24;
    }

    void ShowNow()
    {
        _hide.Stop();
        if (!IsVisible) Show();
        Place();
    }

    public void Listening(bool handsFree)
    {
        _started = DateTime.Now;
        _dot.Fill = _accent;
        foreach (var b in _bars) b.Visibility = Visibility.Visible;
        _hint = handsFree ? "Tryk igen for at stoppe · Esc fortryder" : "Slip for at indsætte · Esc fortryder";
        UpdateTime();
        _tick.Start();
        Animating(true);
        ShowNow();
    }

    string _hint = "";
    void UpdateTime()
    {
        var t = DateTime.Now - _started;
        _text.Text = $"{(int)t.TotalMinutes}:{t.Seconds:00}   {_hint}";
    }

    public void Level(double v) => _level = Math.Max(v, _level * 0.85);

    bool _animating;
    void Animating(bool on)
    {
        if (on == _animating) return;
        _animating = on;
        if (on) CompositionTarget.Rendering += OnRender; else CompositionTarget.Rendering -= OnRender;
    }

    void OnRender(object? sender, EventArgs e) => Animate();

    void Animate()
    {
        if (!IsVisible || _bars[0].Visibility != Visibility.Visible) return;
        double t = Environment.TickCount64 / 120.0;
        for (int i = 0; i < _bars.Length; i++)
        {
            double wave = 0.55 + 0.45 * Math.Sin(t + i * 0.9);
            _bars[i].Height = 4 + 18 * _level * wave;
        }
        _level *= 0.97;
    }

    public void Working(string text = "Skriver teksten…")
    {
        Animating(false);
        _tick.Stop();
        _dot.Fill = Brushes.LightGray;
        foreach (var b in _bars) b.Visibility = Visibility.Collapsed;
        _text.Text = text;
        ShowNow();
    }

    public void Message(string text, bool error = true)
    {
        Animating(false);
        _tick.Stop();
        _dot.Fill = error ? Brushes.IndianRed : Brushes.MediumSeaGreen;
        foreach (var b in _bars) b.Visibility = Visibility.Collapsed;
        _text.Text = text;
        ShowNow();
        _hide.Interval = TimeSpan.FromSeconds(error ? 5 : 2);
        _hide.Start();
    }

    public void Done()
    {
        Animating(false);
        _tick.Stop();
        Hide();
    }
}
