using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;

namespace Talt.Core;

public sealed record DictationOptions(string Mode, string Language, string Vocab, string PersonalStyle, string? Selection, int MaxSeconds = 900);

/// <summary>
/// Én diktering fra start til færdig tekst. Lange dikteringer sendes i bidder, mens man taler, og renses samlet til sidst.
/// Fejler en bid, sendes hele optagelsen den almindelige vej, så teksten aldrig går tabt.
/// </summary>
public sealed class DictationSession
{
    readonly GatewayClient _gw;
    readonly DictationOptions _o;
    readonly string _sid = Guid.NewGuid().ToString();
    readonly List<string> _texts = new();
    readonly CancellationTokenSource _cts = new();
    Task _chain = Task.CompletedTask;
    string _spoken;
    bool _pieceFailed;
    public Chunker Chunker { get; } = new();
    public Action<string>? Log { get; set; }

    public DictationSession(GatewayClient gw, DictationOptions o)
    {
        _gw = gw;
        _o = o;
        _spoken = o.Language;
        Chunker.Piece += OnPiece;
    }

    /// <summary>Lyd fra mikrofonen (16 kHz, 16-bit, mono).</summary>
    public void Add(ReadOnlySpan<byte> pcm) => Chunker.Add(pcm);

    public void Cancel() => _cts.Cancel();

    void OnPiece(int seq, byte[] wav, double secs)
    {
        Log?.Invoke($"bid {seq} {secs:0.0}s");
        // Bidderne sendes én ad gangen, så sproget fra første bid kan låses for resten
        _chain = _chain.ContinueWith(async _ =>
        {
            if (_pieceFailed || _cts.IsCancellationRequested) return;
            for (int attempt = 0; attempt < 2; attempt++)
            {
                try
                {
                    var r = await _gw.SttAsync(_sid, seq, wav, _o.Language, _spoken, secs, _cts.Token);
                    lock (_texts)
                    {
                        while (_texts.Count <= seq) _texts.Add("");
                        _texts[seq] = r.Text;
                    }
                    if (!string.IsNullOrEmpty(r.Spoken)) _spoken = r.Spoken;
                    return;
                }
                catch (OperationCanceledException) { return; }
                catch (GatewayException e) when (attempt == 0 && e.Code is "network" or "timeout" or "backend")
                {
                    await Task.Delay(800);
                }
                catch (Exception e)
                {
                    Log?.Invoke($"bid {seq} fejlede: {e.Message}");
                    _pieceFailed = true;
                    return;
                }
            }
            _pieceFailed = true;
        }, TaskScheduler.Default).Unwrap();
    }

    /// <summary>Stopper og returnerer den færdige tekst.</summary>
    public async Task<string> FinishAsync()
    {
        double total = Chunker.TotalSeconds;
        if (total < 0.3) return "";
        bool split = Chunker.Finish();
        var ct = _cts.Token;
        if (split)
        {
            await _chain;
            ct.ThrowIfCancellationRequested();
            if (!_pieceFailed)
            {
                string raw;
                lock (_texts) raw = string.Join(" ", _texts.Where(t => !string.IsNullOrWhiteSpace(t)).Select(t => t.Trim()));
                Log?.Invoke($"finish efter {Chunker.PiecesSent} bidder");
                if (raw.Length == 0) return "";
                return await _gw.FinishAsync(_sid, raw, _o.Mode, _spoken, _o.Vocab, _o.PersonalStyle, _o.Selection, ct);
            }
            Log?.Invoke("en bid fejlede, sender hele optagelsen");
        }
        return await _gw.TranscribeAsync(Chunker.FullWav(), _o.Mode, _o.Language, total, _o.Vocab, _o.PersonalStyle, _o.Selection, ct);
    }
}
