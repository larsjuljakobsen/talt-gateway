using System;
using System.Collections.Generic;
using NAudio.Wave;
using Talt.Core;

namespace Talt;

/// <summary>Optager fra mikrofonen i 16 kHz, 16-bit mono, som er det, talemodellerne bruger.</summary>
public sealed class Recorder : IDisposable
{
    WaveInEvent? _wave;
    public event Action<byte[], int>? Data;
    public event Action<string>? Failed;
    public bool Running { get; private set; }

    public static List<(int Index, string Name)> Devices()
    {
        var list = new List<(int, string)>();
        for (int i = 0; i < WaveInEvent.DeviceCount; i++)
        {
            try { list.Add((i, WaveInEvent.GetCapabilities(i).ProductName)); } catch { /* enheden er forsvundet */ }
        }
        return list;
    }

    public void Start(int device)
    {
        Stop();
        if (WaveInEvent.DeviceCount == 0) throw new InvalidOperationException("Der er ingen mikrofon");
        _wave = new WaveInEvent
        {
            DeviceNumber = device >= 0 && device < WaveInEvent.DeviceCount ? device : 0,
            WaveFormat = new WaveFormat(Wav.SampleRate, 16, 1),
            BufferMilliseconds = 50,
            NumberOfBuffers = 4,
        };
        _wave.DataAvailable += (_, e) => Data?.Invoke(e.Buffer, e.BytesRecorded);
        _wave.RecordingStopped += (_, e) =>
        {
            Running = false;
            if (e.Exception != null) Failed?.Invoke(e.Exception.Message);
        };
        _wave.StartRecording();
        Running = true;
    }

    public void Stop()
    {
        if (_wave is null) return;
        try { _wave.StopRecording(); } catch { /* allerede stoppet */ }
        _wave.Dispose();
        _wave = null;
        Running = false;
    }

    public void Dispose() => Stop();
}
