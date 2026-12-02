using System;
using System.IO;
using System.Text;

namespace Talt.Core;

/// <summary>16-bit mono PCM og WAV-filer.</summary>
public static class Wav
{
    public const int SampleRate = 16000;
    public const int BytesPerSecond = SampleRate * 2;

    public static byte[] FromPcm(ReadOnlySpan<byte> pcm, int sampleRate = SampleRate)
    {
        var ms = new MemoryStream(44 + pcm.Length);
        var w = new BinaryWriter(ms, Encoding.ASCII);
        w.Write(Encoding.ASCII.GetBytes("RIFF"));
        w.Write(36 + pcm.Length);
        w.Write(Encoding.ASCII.GetBytes("WAVEfmt "));
        w.Write(16);
        w.Write((short)1);            // PCM
        w.Write((short)1);            // mono
        w.Write(sampleRate);
        w.Write(sampleRate * 2);      // bytes pr. sekund
        w.Write((short)2);            // block align
        w.Write((short)16);           // bits
        w.Write(Encoding.ASCII.GetBytes("data"));
        w.Write(pcm.Length);
        w.Write(pcm);
        w.Flush();
        return ms.ToArray();
    }

    public static double Seconds(int pcmBytes, int sampleRate = SampleRate) => pcmBytes / (double)(sampleRate * 2);

    /// <summary>RMS af 16-bit samples.</summary>
    public static double Rms(ReadOnlySpan<byte> pcm)
    {
        int n = pcm.Length / 2;
        if (n == 0) return 0;
        double sum = 0;
        for (int i = 0; i < n; i++)
        {
            short s = (short)(pcm[2 * i] | (pcm[2 * i + 1] << 8));
            sum += (double)s * s;
        }
        return Math.Sqrt(sum / n);
    }
}
