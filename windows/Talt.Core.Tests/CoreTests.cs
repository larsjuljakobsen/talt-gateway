using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Talt.Core;
using Xunit;

namespace Talt.Core.Tests;

public class CoreTests
{
    // Tale = tone, pause = næsten stilhed
    static byte[] Pcm(double seconds, bool speech)
    {
        int n = (int)(seconds * Wav.SampleRate);
        var b = new byte[n * 2];
        var rnd = new Random(1);
        for (int i = 0; i < n; i++)
        {
            short s = speech ? (short)(Math.Sin(i * 2 * Math.PI * 220 / Wav.SampleRate) * 6000 + rnd.Next(-500, 500)) : (short)rnd.Next(-40, 40);
            b[2 * i] = (byte)s; b[2 * i + 1] = (byte)(s >> 8);
        }
        return b;
    }

    static void Feed(Chunker c, byte[] pcm)
    {
        for (int i = 0; i < pcm.Length; i += 1600) c.Add(pcm.AsSpan(i, Math.Min(1600, pcm.Length - i)));
    }

    [Fact]
    public void WavHeaderAndLength()
    {
        var wav = Wav.FromPcm(Pcm(2, true));
        Assert.Equal("RIFF", System.Text.Encoding.ASCII.GetString(wav, 0, 4));
        Assert.Equal(44 + 64000, wav.Length);
        Assert.Equal(16000, BitConverter.ToInt32(wav, 24));
    }

    [Fact]
    public void ShortDictationIsNotSplit()
    {
        var c = new Chunker();
        int pieces = 0; c.Piece += (_, _, _) => pieces++;
        Feed(c, Pcm(10, true));
        Assert.False(c.Finish());
        Assert.Equal(0, pieces);
        Assert.Equal(10, c.TotalSeconds, 1);
    }

    [Fact]
    public void SplitsAtPauseAfter12Seconds()
    {
        var c = new Chunker();
        var got = new List<double>(); c.Piece += (_, _, s) => got.Add(s);
        Feed(c, Pcm(13, true)); Feed(c, Pcm(1, false)); Feed(c, Pcm(9, true)); Feed(c, Pcm(1, false)); Feed(c, Pcm(3, true));
        Assert.True(c.Finish());
        Assert.True(got.Count >= 3, string.Join(",", got));
        Assert.InRange(got[0], 13, 14.5);
        Assert.Equal(c.TotalSeconds, got.Sum(), 1);
    }

    [Fact]
    public void HardCutAt25SecondsWithoutPause()
    {
        var c = new Chunker();
        var got = new List<double>(); c.Piece += (_, _, s) => got.Add(s);
        Feed(c, Pcm(60, true));
        c.Finish();
        Assert.Equal(25, got[0], 1);
        Assert.Equal(60, got.Sum(), 1);
    }

    // ---------- mod en rigtig gateway (sættes med TALT_TEST_GATEWAY, fx http://127.0.0.1:8930) ----------
    static string? Gw => Environment.GetEnvironmentVariable("TALT_TEST_GATEWAY");

    [Fact]
    public async Task GatewayShortAndLongDictation()
    {
        if (Gw is null) return;
        var gw = new GatewayClient(Gw, _ => Task.FromResult<string?>(null));
        var cfg = await gw.GetConfigAsync();
        Assert.Contains(cfg.Styles, s => s.Id == "normal");
        var auth = await GatewayClient.GetAuthConfigAsync(Gw);
        Assert.Equal("none", auth.Mode);

        var shortS = new DictationSession(gw, new DictationOptions("normal", "da", "", "", null));
        shortS.Add(Pcm(3, true));
        var t1 = await shortS.FinishAsync();
        Assert.StartsWith("Så skal vi", t1);

        var longS = new DictationSession(gw, new DictationOptions("normal", "da", "Aalborg", "", null));
        var log = new List<string>(); longS.Log = log.Add;
        foreach (var part in new[] { Pcm(13, true), Pcm(1, false), Pcm(10, true), Pcm(1, false), Pcm(4, true) })
            for (int i = 0; i < part.Length; i += 1600) longS.Add(part.AsSpan(i, Math.Min(1600, part.Length - i)));
        var t2 = await longS.FinishAsync();
        Assert.Contains(log, l => l.StartsWith("finish efter"));
        Assert.StartsWith("Så skal vi", t2);

        var rw = await gw.TranscribeAsync(Wav.FromPcm(Pcm(2, true)), "normal", "da", 2, "", "", "Vi ses i morgen.");
        Assert.NotNull(rw);
    }

    sealed class FakeGateway : System.Net.Http.HttpMessageHandler
    {
        public readonly List<string> Calls = new();
        public bool Acked;
        protected override Task<System.Net.Http.HttpResponseMessage> SendAsync(System.Net.Http.HttpRequestMessage req, System.Threading.CancellationToken ct)
        {
            var path = req.RequestUri!.PathAndQuery;
            Calls.Add(path);
            if (path.Contains("a=ack")) Acked = true;
            var json = path.StartsWith("/api/config")
                ? "{\"ok\":true,\"ai_notice\":\"Bruger AI\",\"ai\":{\"guide_version\":\"2026-12\",\"guide_url\":\"/vejledning\",\"info_url\":\"/ai\",\"acknowledged\":" + (Acked ? "true" : "false") + ",\"require_ack\":true}}"
                : "{\"ok\":true}";
            return Task.FromResult(new System.Net.Http.HttpResponseMessage(System.Net.HttpStatusCode.OK) { Content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json") });
        }
    }

    [Fact]
    public async Task GuideIsAcknowledgedAndErrorsCanBeReported()
    {
        var fake = new FakeGateway();
        var gw = new GatewayClient("http://gateway.test", _ => Task.FromResult<string?>(null), fake);
        var c = await gw.GetConfigAsync();
        Assert.NotNull(c.Ai);
        Assert.False(c.Ai!.Acknowledged);
        Assert.True(c.Ai.RequireAck);
        Assert.Equal("/vejledning", c.Ai.GuideUrl);
        await gw.AckAsync();
        await gw.ReportAsync("fejl i tekst", "Referatet nævnte en beslutning, der ikke blev truffet.");
        Assert.True((await gw.GetConfigAsync()).Ai!.Acknowledged);
        Assert.Contains(fake.Calls, p => p.Contains("a=ack"));
        Assert.Contains(fake.Calls, p => p.Contains("a=report"));
        // En ældre gateway uden feltet ai giver ingen fejl
        Assert.Null(System.Text.Json.JsonSerializer.Deserialize<ClientConfig>("{\"ok\":true}")!.Ai);
    }

    [Fact]
    public async Task GatewayErrorsAreTyped()
    {
        if (Gw is null) return;
        var gw = new GatewayClient(Gw, _ => Task.FromResult<string?>(null));
        var e = await Assert.ThrowsAsync<GatewayException>(() => gw.FinishAsync(Guid.NewGuid().ToString(), "hej", "normal", "da", "", "", null));
        Assert.Equal("bad_chunk", e.Code);
        var down = new GatewayClient("http://127.0.0.1:1", _ => Task.FromResult<string?>(null));
        var e2 = await Assert.ThrowsAsync<GatewayException>(() => down.GetConfigAsync());
        Assert.Equal("network", e2.Code);
    }
}
