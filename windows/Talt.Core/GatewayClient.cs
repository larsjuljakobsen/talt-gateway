using System;
using System.Collections.Generic;
using System.Net;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Threading;
using System.Threading.Tasks;

namespace Talt.Core;

public sealed class GatewayException : Exception
{
    public string Code { get; }
    public int Status { get; }
    public GatewayException(string message, string code, int status) : base(message) { Code = code; Status = status; }
}

public sealed record AuthConfig(string Mode, string Authority, string ClientId, string Scope);

public sealed class Branding
{
    [JsonPropertyName("product_name")] public string ProductName { get; set; } = "Talt";
    [JsonPropertyName("org_name")] public string OrgName { get; set; } = "";
    [JsonPropertyName("primary_color")] public string PrimaryColor { get; set; } = "#1F4E79";
    [JsonPropertyName("accent_color")] public string AccentColor { get; set; } = "#E8A33D";
    [JsonPropertyName("logo_data_url")] public string LogoDataUrl { get; set; } = "";
    [JsonPropertyName("support_text")] public string SupportText { get; set; } = "";
}

public sealed class StyleInfo
{
    [JsonPropertyName("id")] public string Id { get; set; } = "";
    [JsonPropertyName("name")] public string Name { get; set; } = "";
}

/// <summary>AI-forordningen: vejledningen til brugerne (artikel 4) og om brugeren har kvitteret for den.</summary>
public sealed class AiConfig
{
    [JsonPropertyName("guide_version")] public string GuideVersion { get; set; } = "";
    [JsonPropertyName("guide_url")] public string GuideUrl { get; set; } = "/vejledning";
    [JsonPropertyName("info_url")] public string InfoUrl { get; set; } = "/ai";
    [JsonPropertyName("acknowledged")] public bool Acknowledged { get; set; }
    [JsonPropertyName("require_ack")] public bool RequireAck { get; set; }
}

public sealed class ClientConfig
{
    [JsonPropertyName("version")] public string Version { get; set; } = "";
    [JsonPropertyName("notice")] public string Notice { get; set; } = "Bygget på Talt fra DigitalViden ApS";
    /// <summary>AI-forordningens artikel 50: brugeren skal vide, at det er AI.</summary>
    [JsonPropertyName("ai_notice")] public string AiNotice { get; set; } = DefaultAiNotice;
    public const string DefaultAiNotice = "Talt bruger kunstig intelligens (AI) til at lave tale om til tekst og rense den sprogligt. Omskrivninger og referater er skrevet af en sprogmodel og mærket som AI. Læs altid teksten igennem, før du bruger den. Du har ansvaret for teksten.";
    /// <summary>Mangler på ældre gateways. Så vises oplysningen kun under Om.</summary>
    [JsonPropertyName("ai")] public AiConfig? Ai { get; set; }
    [JsonPropertyName("branding")] public Branding Branding { get; set; } = new();
    [JsonPropertyName("styles")] public List<StyleInfo> Styles { get; set; } = new();
    [JsonPropertyName("default_language")] public string DefaultLanguage { get; set; } = "da";
    [JsonPropertyName("max_dictation_seconds")] public int MaxDictationSeconds { get; set; } = 900;
}

public sealed record SttResult(string Text, string Spoken);

/// <summary>Klient til Talt Gateway. Samme handlinger som Talts egen server.</summary>
public sealed class GatewayClient
{
    static readonly JsonSerializerOptions Json = new() { PropertyNameCaseInsensitive = true };
    readonly HttpClient _http;
    readonly Func<CancellationToken, Task<string?>> _token;
    public Uri BaseUrl { get; }

    public GatewayClient(string baseUrl, Func<CancellationToken, Task<string?>> tokenProvider, HttpMessageHandler? handler = null)
    {
        BaseUrl = new Uri(baseUrl.TrimEnd('/') + "/");
        _token = tokenProvider;
        _http = handler is null ? new HttpClient() : new HttpClient(handler);
        _http.Timeout = TimeSpan.FromMinutes(5);
        _http.DefaultRequestHeaders.UserAgent.ParseAdd("Talt-Windows/0.1");
    }

    public static async Task<AuthConfig> GetAuthConfigAsync(string baseUrl, CancellationToken ct = default)
    {
        using var http = new HttpClient { Timeout = TimeSpan.FromSeconds(15) };
        var d = await http.GetFromJsonAsync<JsonElement>(baseUrl.TrimEnd('/') + "/api/auth-config", ct);
        string S(string k) => d.TryGetProperty(k, out var v) ? v.GetString() ?? "" : "";
        return new AuthConfig(S("mode"), S("authority"), S("client_id"), S("scope"));
    }

    public async Task<ClientConfig> GetConfigAsync(CancellationToken ct = default)
    {
        using var req = new HttpRequestMessage(HttpMethod.Get, new Uri(BaseUrl, "api/config"));
        var d = await SendAsync(req, ct);
        return d.Deserialize<ClientConfig>(Json) ?? new ClientConfig();
    }

    /// <summary>Brugeren kvitterer for at have læst vejledningen.</summary>
    public async Task AckAsync(CancellationToken ct = default)
    {
        using var req = new HttpRequestMessage(HttpMethod.Post, new Uri(BaseUrl, "api?a=ack")) { Content = JsonContent.Create(new Dictionary<string, string?>()) };
        await SendAsync(req, ct);
    }

    /// <summary>Brugeren melder en fejl i tekst, modellen har skrevet. Kun det, brugeren selv skriver, sendes.</summary>
    public async Task ReportAsync(string category, string text, CancellationToken ct = default)
    {
        var body = new Dictionary<string, string?> { ["category"] = category, ["text"] = text };
        using var req = new HttpRequestMessage(HttpMethod.Post, new Uri(BaseUrl, "api?a=report")) { Content = JsonContent.Create(body) };
        await SendAsync(req, ct);
    }

    static string B64(string s) => Convert.ToBase64String(Encoding.UTF8.GetBytes(s));

    /// <summary>Hel diktering i ét kald. Med markeret tekst bliver det sagte brugt som instruktion.</summary>
    public async Task<string> TranscribeAsync(byte[] wav, string mode, string lang, double seconds, string vocab, string personalStyle,
                                              string? selection, CancellationToken ct = default)
    {
        byte[] body = wav;
        string q = $"api?a=transcribe&mode={Uri.EscapeDataString(mode)}&lang={lang}&dur_ms={(int)(seconds * 1000)}";
        if (!string.IsNullOrWhiteSpace(selection))
        {
            var sel = Encoding.UTF8.GetBytes(selection);
            body = new byte[sel.Length + wav.Length];
            Buffer.BlockCopy(sel, 0, body, 0, sel.Length);
            Buffer.BlockCopy(wav, 0, body, sel.Length, wav.Length);
            q = $"api?a=transcribe&mode=rewrite&lang={lang}&sel_len={sel.Length}&dur_ms={(int)(seconds * 1000)}";
        }
        using var req = new HttpRequestMessage(HttpMethod.Post, new Uri(BaseUrl, q)) { Content = new ByteArrayContent(body) };
        req.Content.Headers.ContentType = new MediaTypeHeaderValue("audio/wav");
        if (vocab.Length > 0) req.Headers.Add("x-talt-vocab", B64(vocab));
        if (mode == "custom" && personalStyle.Length > 0) req.Headers.Add("x-talt-instruction", B64(personalStyle));
        var d = await SendAsync(req, ct);
        return d.TryGetProperty("text", out var t) ? t.GetString() ?? "" : "";
    }

    /// <summary>Én bid af en lang diktering. Returnerer rå tekst.</summary>
    public async Task<SttResult> SttAsync(string sid, int seq, byte[] wav, string lang, string spoken, double seconds, CancellationToken ct = default)
    {
        string q = $"api?a=stt&sid={sid}&seq={seq}&lang={lang}&spoken={spoken}&dur_ms={(int)(seconds * 1000)}";
        using var req = new HttpRequestMessage(HttpMethod.Post, new Uri(BaseUrl, q)) { Content = new ByteArrayContent(wav) };
        req.Content.Headers.ContentType = new MediaTypeHeaderValue("audio/wav");
        var d = await SendAsync(req, ct);
        string S(string k) => d.TryGetProperty(k, out var v) ? v.GetString() ?? "" : "";
        return new SttResult(S("text"), S("spoken"));
    }

    /// <summary>Renser hele teksten fra bidderne i ét kald.</summary>
    public async Task<string> FinishAsync(string sid, string text, string mode, string spoken, string vocab, string personalStyle,
                                          string? selection, CancellationToken ct = default)
    {
        var body = new Dictionary<string, string?>
        {
            ["sid"] = sid, ["text"] = text, ["mode"] = mode, ["spoken"] = spoken, ["vocab"] = vocab,
            ["instruction"] = mode == "custom" ? personalStyle : "", ["selection"] = selection ?? "",
        };
        using var req = new HttpRequestMessage(HttpMethod.Post, new Uri(BaseUrl, "api?a=finish")) { Content = JsonContent.Create(body) };
        var d = await SendAsync(req, ct);
        return d.TryGetProperty("text", out var t) ? t.GetString() ?? "" : "";
    }

    async Task<JsonElement> SendAsync(HttpRequestMessage req, CancellationToken ct)
    {
        var token = await _token(ct);
        if (!string.IsNullOrEmpty(token)) req.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);
        HttpResponseMessage res;
        try { res = await _http.SendAsync(req, ct); }
        catch (HttpRequestException e) { throw new GatewayException("Kan ikke få forbindelse til serveren", "network", 0) { Source = e.Message }; }
        catch (TaskCanceledException) when (!ct.IsCancellationRequested) { throw new GatewayException("Serveren svarede ikke i tide", "timeout", 0); }
        using (res)
        {
            var raw = await res.Content.ReadAsStringAsync(ct);
            JsonElement d;
            try { d = JsonDocument.Parse(string.IsNullOrWhiteSpace(raw) ? "{}" : raw).RootElement.Clone(); }
            catch (JsonException) { d = JsonDocument.Parse("{}").RootElement.Clone(); }
            if (res.IsSuccessStatusCode) return d;
            string msg = d.TryGetProperty("error", out var e) && e.ValueKind == JsonValueKind.String ? e.GetString()! : $"Fejl {(int)res.StatusCode}";
            string code = d.TryGetProperty("code", out var c) && c.ValueKind == JsonValueKind.String ? c.GetString()! :
                res.StatusCode == HttpStatusCode.Unauthorized ? "auth" : "http";
            throw new GatewayException(msg, code, (int)res.StatusCode);
        }
    }
}
