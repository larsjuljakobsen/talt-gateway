using System;
using System.Collections.Generic;
using System.IO;

namespace Talt.Core;

/// <summary>
/// Deler en lang optagelse i bidder ved pauser, så teksten kan hentes mens man taler.
/// Samme regler som på iPhone og Mac: først efter 12 sekunder, mindst 8 og højst 25 sekunder pr. bid.
/// Hele optagelsen gemmes også, så den kan sendes samlet, hvis en bid fejler.
/// </summary>
public sealed class Chunker
{
    public const double StartAfter = 12, MinPiece = 8, MaxPiece = 25;
    const int BlockMs = 50, PauseBlocks = 8;   // 400 ms stilhed

    readonly MemoryStream _full = new();
    readonly MemoryStream _block = new();
    readonly List<double> _recent = new();
    int _pieceStart;          // byte-offset i hele optagelsen, hvor den aktuelle bid starter
    int _seq;
    readonly List<double> _history = new();   // de sidste 10 sekunder, til støjgulvet
    public bool Enabled { get; set; } = true;

    /// <summary>Kaldes med (seq, wav, sekunder) for hver bid, der er klar.</summary>
    public event Action<int, byte[], double>? Piece;
    /// <summary>Lydniveau 0..1 til visning.</summary>
    public event Action<double>? Level;

    public int PiecesSent => _seq;
    public double TotalSeconds => Wav.Seconds((int)_full.Length);
    public byte[] FullWav() => Wav.FromPcm(_full.GetBuffer().AsSpan(0, (int)_full.Length));

    public void Add(ReadOnlySpan<byte> pcm)
    {
        _full.Write(pcm);
        _block.Write(pcm);
        int blockBytes = Wav.BytesPerSecond * BlockMs / 1000;
        while (_block.Length >= blockBytes)
        {
            var buf = _block.GetBuffer();
            double rms = Wav.Rms(buf.AsSpan(0, blockBytes));
            int rest = (int)_block.Length - blockBytes;
            Buffer.BlockCopy(buf, blockBytes, buf, 0, rest);
            _block.SetLength(rest);
            OnBlock(rms);
        }
    }

    void OnBlock(double rms)
    {
        _history.Add(rms);
        if (_history.Count > 200) _history.RemoveAt(0);
        _recent.Add(rms);
        if (_recent.Count > PauseBlocks) _recent.RemoveAt(0);
        Level?.Invoke(Math.Clamp(Math.Log10(1 + rms) / 4.2, 0, 1));
        if (!Enabled) return;

        double total = TotalSeconds;
        double piece = Wav.Seconds((int)_full.Length - _pieceStart);
        if (total < StartAfter || piece < MinPiece) return;
        // Støjgulvet er de stilleste 10 % af de sidste 10 sekunder. Grænsen holdes under almindelig tale.
        var sorted = _history.ToArray(); Array.Sort(sorted);
        double noise = sorted[sorted.Length / 10];
        double threshold = Math.Clamp(noise * 2.5, 250, 1500);
        bool pause = _recent.Count == PauseBlocks && _recent.TrueForAll(r => r < threshold);
        if (pause)
            Cut(Wav.BytesPerSecond * 200 / 1000);   // skær midt i pausen
        else if (piece >= MaxPiece)
            Cut(0);
    }

    void Cut(int backBytes)
    {
        int end = (int)_full.Length - backBytes;
        end -= end % 2;
        if (end <= _pieceStart) return;
        Emit(_pieceStart, end);
        _pieceStart = end;
        _recent.Clear();
    }

    void Emit(int start, int end)
    {
        var pcm = _full.GetBuffer().AsSpan(start, end - start);
        Piece?.Invoke(_seq++, Wav.FromPcm(pcm), Wav.Seconds(end - start));
    }

    /// <summary>Sender den sidste bid, hvis der allerede er sendt bidder. Returnerer true, hvis optagelsen blev delt.</summary>
    public bool Finish()
    {
        if (_seq == 0) return false;
        int end = (int)_full.Length - (int)_full.Length % 2;
        if (Wav.Seconds(end - _pieceStart) >= 0.3) Emit(_pieceStart, end);
        _pieceStart = end;
        return true;
    }
}
