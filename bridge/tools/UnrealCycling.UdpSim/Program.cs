using System;
using System.Collections.Generic;
using System.Globalization;
using System.Net;
using System.Net.Sockets;
using System.Threading;
using System.Threading.Tasks;
using UnrealCycling.Ftms;

namespace UnrealCycling.UdpSim;

internal static class Program
{
    private sealed record ScriptStep(
        string Label,
        TimeSpan Duration,
        SimCommandMode Mode,
        float GradePercent = 0f,
        float WindSpeedMps = 0f,
        float Crr = (float)SimulationParameters.DefaultCrr,
        float Cw = (float)SimulationParameters.DefaultCw,
        float TargetPowerWatts = 0f);

    private sealed record SimOptions(
        bool ShowHelp,
        string Profile,
        bool Loop,
        double SpeedScale,
        string Host,
        int TelemetryRxPort,
        int CommandTxPort);

    private static async Task<int> Main(string[] args)
    {
        SimOptions options = ParseArgs(args);
        if (options.ShowHelp)
        {
            PrintHelp();
            return 0;
        }

        IReadOnlyList<ScriptStep> steps = GetProfile(options.Profile);

        using var cts = new CancellationTokenSource();
        Console.CancelKeyPress += (_, e) =>
        {
            e.Cancel = true;
            cts.Cancel();
        };

        IPAddress ip = IPAddress.Parse(options.Host);
        var commandTarget = new IPEndPoint(ip, options.CommandTxPort);

        using var rxClient = new UdpClient(new IPEndPoint(ip, options.TelemetryRxPort));
        using var txClient = new UdpClient();

        Console.WriteLine("=== UnrealCycling UDP Simulator (Fake Unreal Engine Client) ===");
        Console.WriteLine($"[UDP] Receiving telemetry <- {options.Host}:{options.TelemetryRxPort} | Sending commands -> {options.Host}:{options.CommandTxPort}");
        Console.WriteLine($"[Script] Profile='{options.Profile}' ({steps.Count} steps, speed={options.SpeedScale.ToString("0.##", CultureInfo.InvariantCulture)}x, loop={options.Loop})\n");

        long rxCount = 0;
        Task rxTask = Task.Run(async () =>
        {
            while (!cts.Token.IsCancellationRequested)
            {
                try
                {
                    UdpReceiveResult result = await rxClient.ReceiveAsync(cts.Token).ConfigureAwait(false);
                    if (TelemetryPacket.TryRead(result.Buffer, out TelemetryPacket t))
                    {
                        long count = Interlocked.Increment(ref rxCount);
                        Console.WriteLine(
                            $"[{DateTime.Now:HH:mm:ss.fff}] [RX #{count,4} seq={t.Sequence}] " +
                            $"{t.PowerWatts.ToString("0", CultureInfo.InvariantCulture),4} W | " +
                            $"{t.CadenceRpm.ToString("0.0", CultureInfo.InvariantCulture),5} rpm | " +
                            $"{t.TrainerSpeedKmh.ToString("0.0", CultureInfo.InvariantCulture),5} km/h | " +
                            $"AppliedGrade={t.AppliedGradePercent.ToString("+0.0;-0.0;0.0", CultureInfo.InvariantCulture)}% | " +
                            $"Flags={t.Flags}");
                    }
                }
                catch (OperationCanceledException)
                {
                    break;
                }
                catch (SocketException)
                {
                    if (cts.Token.IsCancellationRequested) break;
                }
            }
        }, CancellationToken.None);

        uint sequence = 0;
        byte[] packetBuffer = new byte[SimCommandPacket.SizeBytes];

        try
        {
            do
            {
                foreach (ScriptStep step in steps)
                {
                    TimeSpan scaledDuration = TimeSpan.FromMilliseconds(
                        Math.Max(200.0, step.Duration.TotalMilliseconds / Math.Max(0.1, options.SpeedScale)));

                    Console.WriteLine(
                        $"\n>>> STEP: {step.Label} ({scaledDuration.TotalSeconds.ToString("0.0", CultureInfo.InvariantCulture)}s) " +
                        $"[Mode={step.Mode}, Grade={step.GradePercent.ToString("+0.0;-0.0;0.0", CultureInfo.InvariantCulture)}%, " +
                        $"Wind={step.WindSpeedMps.ToString("0.0", CultureInfo.InvariantCulture)}m/s, " +
                        $"ERG={step.TargetPowerWatts.ToString("0", CultureInfo.InvariantCulture)}W]");

                    DateTimeOffset stepEnd = DateTimeOffset.UtcNow + scaledDuration;
                    while (DateTimeOffset.UtcNow < stepEnd && !cts.Token.IsCancellationRequested)
                    {
                        sequence++;
                        var cmd = new SimCommandPacket(
                            step.Mode,
                            sequence,
                            step.GradePercent,
                            step.WindSpeedMps,
                            step.Crr,
                            step.Cw,
                            step.TargetPowerWatts);

                        cmd.Write(packetBuffer);
                        await txClient.SendAsync(packetBuffer, commandTarget, cts.Token).ConfigureAwait(false);

                        // Stream at 10 Hz like a real Unreal Engine spline sampler to exercise bridge coalescing.
                        await Task.Delay(100, cts.Token).ConfigureAwait(false);
                    }

                    if (cts.Token.IsCancellationRequested)
                    {
                        break;
                    }
                }
            }
            while (options.Loop && !cts.Token.IsCancellationRequested);
        }
        catch (OperationCanceledException)
        {
            // Normal exit.
        }

        await cts.CancelAsync().ConfigureAwait(false);
        rxClient.Close();
        try { await rxTask.ConfigureAwait(false); }
        catch { }

        Console.WriteLine($"\nUDP Simulator finished. Sent {sequence} command packets, received {Interlocked.Read(ref rxCount)} telemetry packets.");
        return 0;
    }

    private static IReadOnlyList<ScriptStep> GetProfile(string profile) =>
        profile.ToLowerInvariant() switch
        {
            "erg" =>
            [
                new ScriptStep("Warmup ERG 120W", TimeSpan.FromSeconds(6), SimCommandMode.ErgPower, TargetPowerWatts: 120f),
                new ScriptStep("Tempo ERG 180W", TimeSpan.FromSeconds(8), SimCommandMode.ErgPower, TargetPowerWatts: 180f),
                new ScriptStep("Threshold ERG 240W", TimeSpan.FromSeconds(6), SimCommandMode.ErgPower, TargetPowerWatts: 240f),
                new ScriptStep("Cooldown Sim 0%", TimeSpan.FromSeconds(5), SimCommandMode.Simulation, GradePercent: 0f)
            ],
            "quick" =>
            [
                new ScriptStep("Flat Start 0%", TimeSpan.FromSeconds(1.5), SimCommandMode.Simulation, GradePercent: 0f),
                new ScriptStep("Climb 6%", TimeSpan.FromSeconds(1.5), SimCommandMode.Simulation, GradePercent: 6f),
                new ScriptStep("Descent -2%", TimeSpan.FromSeconds(1.5), SimCommandMode.Simulation, GradePercent: -2f),
                new ScriptStep("Flat Finish 0%", TimeSpan.FromSeconds(1.0), SimCommandMode.Simulation, GradePercent: 0f)
            ],
            _ =>
            [
                new ScriptStep("Forest Trailhead (Flat 0%)", TimeSpan.FromSeconds(6), SimCommandMode.Simulation, GradePercent: 0.0f, Crr: 0.0050f),
                new ScriptStep("False Flat (+2.0%)", TimeSpan.FromSeconds(6), SimCommandMode.Simulation, GradePercent: 2.0f, Crr: 0.0050f),
                new ScriptStep("Pine Ridge Climb (+5.5%)", TimeSpan.FromSeconds(8), SimCommandMode.Simulation, GradePercent: 5.5f, Crr: 0.0055f),
                new ScriptStep("Steep Switchback (+9.0%, Headwind 3 m/s)", TimeSpan.FromSeconds(8), SimCommandMode.Simulation, GradePercent: 9.0f, WindSpeedMps: 3.0f, Crr: 0.0060f),
                new ScriptStep("Summit Crest (+2.0%)", TimeSpan.FromSeconds(5), SimCommandMode.Simulation, GradePercent: 2.0f, Crr: 0.0050f),
                new ScriptStep("Fast Forest Descent (-3.5%)", TimeSpan.FromSeconds(6), SimCommandMode.Simulation, GradePercent: -3.5f, Crr: 0.0045f),
                new ScriptStep("Valley Cooldown (Flat 0%)", TimeSpan.FromSeconds(5), SimCommandMode.Simulation, GradePercent: 0.0f, Crr: 0.0040f)
            ]
        };

    private static SimOptions ParseArgs(string[] args)
    {
        bool help = false;
        string profile = "forest";
        bool loop = false;
        double speedScale = 1.0;
        string host = "127.0.0.1";
        int rxPort = 9000;
        int txPort = 9001;

        for (int i = 0; i < args.Length; i++)
        {
            switch (args[i].ToLowerInvariant())
            {
                case "-h":
                case "--help":
                    help = true;
                    break;
                case "--profile" when i + 1 < args.Length:
                    profile = args[++i];
                    break;
                case "--loop":
                    loop = true;
                    break;
                case "--speed" when i + 1 < args.Length && double.TryParse(args[++i], CultureInfo.InvariantCulture, out double s):
                    speedScale = s;
                    break;
                case "--host" when i + 1 < args.Length:
                    host = args[++i];
                    break;
                case "--rx-port" when i + 1 < args.Length && int.TryParse(args[++i], CultureInfo.InvariantCulture, out int rx):
                    rxPort = rx;
                    break;
                case "--tx-port" when i + 1 < args.Length && int.TryParse(args[++i], CultureInfo.InvariantCulture, out int tx):
                    txPort = tx;
                    break;
            }
        }

        return new SimOptions(help, profile, loop, speedScale, host, rxPort, txPort);
    }

    private static void PrintHelp()
    {
        Console.WriteLine("""
            UnrealCycling UDP Simulator (Fake Unreal Engine Client)

            Usage: UnrealCycling.UdpSim [options]

            Options:
              --profile <name>    Scripted packet chain: forest (default), erg, quick
              --speed <factor>    Time multiplier (e.g. 2.0 = twice as fast, default: 1.0)
              --loop              Repeat the profile indefinitely until Ctrl+C
              --host <IP>         UDP host (default: 127.0.0.1)
              --rx-port <port>    UDP port to receive telemetry from bridge (default: 9000)
              --tx-port <port>    UDP port to send commands to bridge (default: 9001)
              -h, --help          Show this help
            """);
    }
}
