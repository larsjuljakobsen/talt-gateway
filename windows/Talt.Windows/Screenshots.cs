using System;
using System.Collections.Generic;
using System.IO;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Effects;
using System.Windows.Media.Imaging;
using System.Windows.Shapes;
using Talt.Core;

namespace Talt;

/// <summary>
/// Laver skærmbilleder til Microsoft Store i 1920x1080 ud fra appens egne vinduer: Talt.exe --screenshots mappe.
/// Køres af byggekæden på en Windows-maskine.
/// </summary>
public static class Screenshots
{
    const int W = 1920, H = 1080;
    static readonly Color Primary = Color.FromRgb(31, 78, 121), Accent = Color.FromRgb(232, 163, 61);

    public static void Render(TaltApp app, string dir)
    {
        Directory.CreateDirectory(dir);
        app.UseDemoConfig(new ClientConfig
        {
            Version = "0.1",
            Branding = new Branding { ProductName = "Talt", OrgName = "Region Eksempel", SupportText = "Brug for hjælp? Kontakt IT-support." },
            Styles = new List<StyleInfo>
            {
                new() { Id = "normal", Name = "Naturlig" }, new() { Id = "formal", Name = "Formel" }, new() { Id = "mail", Name = "Mail" },
                new() { Id = "notes", Name = "Noter" }, new() { Id = "custom:journal", Name = "Journalnotat" },
            },
        });

        Save(Scene("Hold højre Ctrl og tal", "Slip tasten, og den rensede tekst står der, hvor markøren er. I alle programmer.",
            Document("Referat fra driftsmøde", "Vi aftalte at flytte opgraderingen af"), Pill(listening: true, "0:07", "Slip for at indsætte · Esc fortryder")),
            System.IO.Path.Combine(dir, "1-diktering.png"));

        Save(Scene("Ren tekst med det samme", "Fyldord, gentagelser og tegnsætning ordnes af organisationens egne modeller.",
            Document("Referat fra driftsmøde",
                "Vi aftalte at flytte opgraderingen af journalsystemet til den 14. marts, så den ikke falder sammen med vagtskiftet.\n\n" +
                "Afdelingerne får besked senest en uge før, og IT-support står klar på dagen."), Pill(listening: false, "", "Teksten er sat ind")),
            System.IO.Path.Combine(dir, "2-renset-tekst.png"));

        var settings = new SettingsWindow(app);
        settings.Load();
        var content = (UIElement)settings.Content;
        settings.Content = null;
        var frame = new Border
        {
            Width = 600, Height = 900, Background = Brushes.White, CornerRadius = new CornerRadius(10), ClipToBounds = true,
            Child = content, Effect = new DropShadowEffect { BlurRadius = 40, Opacity = 0.35, ShadowDepth = 6 },
        };
        Save(Scene("Organisationens egen opsætning", "Stilarter, fælles ordliste, farver og logo styres centralt. Login med Windows-kontoen.", frame, null),
            System.IO.Path.Combine(dir, "3-indstillinger.png"));
        settings.Close();
    }

    static FrameworkElement Scene(string title, string sub, FrameworkElement main, FrameworkElement? overlay)
    {
        var root = new Grid
        {
            Width = W, Height = H,
            Background = new LinearGradientBrush(Primary, Color.FromRgb(15, 40, 66), 45),
        };
        bool side = overlay is null;   // indstillingerne står til højre for teksten
        var text = new StackPanel { Margin = new Thickness(120, side ? 0 : 90, 120, 0), VerticalAlignment = side ? VerticalAlignment.Center : VerticalAlignment.Top,
                                    HorizontalAlignment = HorizontalAlignment.Left, MaxWidth = side ? 860 : 1700 };
        text.Children.Add(new TextBlock { Text = title, TextWrapping = TextWrapping.Wrap, FontSize = 64, FontWeight = FontWeights.SemiBold, Foreground = Brushes.White, FontFamily = new FontFamily("Segoe UI") });
        text.Children.Add(new TextBlock { Text = sub, FontSize = 28, Foreground = new SolidColorBrush(Color.FromArgb(220, 255, 255, 255)), Margin = new Thickness(0, 14, 0, 0), FontFamily = new FontFamily("Segoe UI"), TextWrapping = TextWrapping.Wrap });
        root.Children.Add(text);
        main.HorizontalAlignment = side ? HorizontalAlignment.Right : HorizontalAlignment.Center;
        main.VerticalAlignment = side ? VerticalAlignment.Center : VerticalAlignment.Bottom;
        main.Margin = side ? new Thickness(0, 0, 140, 0) : new Thickness(0, 0, 0, 150);
        root.Children.Add(main);
        if (overlay != null)
        {
            overlay.HorizontalAlignment = HorizontalAlignment.Center;
            overlay.VerticalAlignment = VerticalAlignment.Bottom;
            overlay.Margin = new Thickness(0, 0, 0, 48);
            root.Children.Add(overlay);
        }
        var mark = new TextBlock { Text = "Bygget på Talt fra DigitalViden ApS", Foreground = new SolidColorBrush(Color.FromArgb(150, 255, 255, 255)), FontSize = 18,
            HorizontalAlignment = HorizontalAlignment.Right, VerticalAlignment = VerticalAlignment.Bottom, Margin = new Thickness(0, 0, 40, 20) };
        root.Children.Add(mark);
        return root;
    }

    static FrameworkElement Document(string heading, string body)
    {
        var sp = new StackPanel { Margin = new Thickness(56, 44, 56, 44) };
        sp.Children.Add(new TextBlock { Text = heading, FontSize = 30, FontWeight = FontWeights.SemiBold, Foreground = new SolidColorBrush(Color.FromRgb(28, 35, 48)), FontFamily = new FontFamily("Segoe UI") });
        var t = new TextBlock { FontSize = 24, Foreground = new SolidColorBrush(Color.FromRgb(40, 46, 58)), TextWrapping = TextWrapping.Wrap, Margin = new Thickness(0, 22, 0, 0), FontFamily = new FontFamily("Segoe UI"), LineHeight = 36 };
        t.Inlines.Add(new System.Windows.Documents.Run(body));
        t.Inlines.Add(new System.Windows.Documents.Run("|") { Foreground = new SolidColorBrush(Primary) });
        sp.Children.Add(t);
        return new Border
        {
            Width = 1100, Height = 560, Background = Brushes.White, CornerRadius = new CornerRadius(12), Child = sp,
            Effect = new DropShadowEffect { BlurRadius = 40, Opacity = 0.35, ShadowDepth = 6 },
        };
    }

    static FrameworkElement Pill(bool listening, string time, string hint)
    {
        var row = new StackPanel { Orientation = Orientation.Horizontal };
        row.Children.Add(new Ellipse { Width = 14, Height = 14, Fill = listening ? new SolidColorBrush(Accent) : Brushes.MediumSeaGreen, Margin = new Thickness(0, 0, 14, 0), VerticalAlignment = VerticalAlignment.Center });
        if (listening)
        {
            var bars = new StackPanel { Orientation = Orientation.Horizontal, Margin = new Thickness(0, 0, 14, 0), VerticalAlignment = VerticalAlignment.Center };
            foreach (var h in new[] { 8, 18, 28, 20, 30, 14, 9 })
                bars.Children.Add(new Rectangle { Width = 4, Height = h, RadiusX = 2, RadiusY = 2, Fill = Brushes.White, Margin = new Thickness(2, 0, 2, 0), VerticalAlignment = VerticalAlignment.Center });
            row.Children.Add(bars);
        }
        row.Children.Add(new TextBlock { Text = (time.Length > 0 ? time + "   " : "") + hint, Foreground = Brushes.White, FontSize = 19, FontFamily = new FontFamily("Segoe UI"), VerticalAlignment = VerticalAlignment.Center });
        return new Border
        {
            Background = new SolidColorBrush(Color.FromArgb(240, 28, 32, 40)), CornerRadius = new CornerRadius(26), Padding = new Thickness(24, 14, 28, 14),
            Child = row, Effect = new DropShadowEffect { BlurRadius = 24, Opacity = 0.4, ShadowDepth = 3 },
        };
    }

    static void Save(FrameworkElement el, string path)
    {
        el.Measure(new Size(W, H));
        el.Arrange(new Rect(0, 0, W, H));
        el.UpdateLayout();
        var rtb = new RenderTargetBitmap(W, H, 96, 96, PixelFormats.Pbgra32);
        rtb.Render(el);
        var enc = new PngBitmapEncoder();
        enc.Frames.Add(BitmapFrame.Create(rtb));
        using var f = File.Create(path);
        enc.Save(f);
        Log.Write("skærmbillede " + path);
    }
}
