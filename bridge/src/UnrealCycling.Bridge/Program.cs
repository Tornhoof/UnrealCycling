using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using UnrealCycling.Bridge.Ble;
using UnrealCycling.Bridge.Simulation;
using UnrealCycling.Bridge.Udp;
using UnrealCycling.Ftms;

namespace UnrealCycling.Bridge;

internal static class Program
{
    private sealed record BridgeOptions(
        bool ShowHelp,
        bool ScanOnly,
        bool ScanAll,
        bool MockMode,
        bool ProbeOnly,
        ulong? ExplicitAddress,
        string? NameFilter,
        string UdpHost,
        int TxPort,
        int RxPort);

    private static async Task<int> Main(string[] args)
    {
        BridgeOptions options = ParseArgs(args);
        if (options.ShowHelp)
        {
            PrintHelp();
            return 0;
        }

        using var cts = new CancellationTokenSource();
        Console.CancelKeyPress += (_, e) =>
        {
            e.Cancel = true;
            cts.Cancel();
        };

        Console.WriteLine("=== UnrealCycling BLE-to-UDP Bridge (.NET 11 / CsWinRT 3.0) ===");

        if (options.ScanOnly || options.ScanAll)
        {
            await RunScanAsync(options.ScanAll, cts.Token).ConfigureAwait(false);
            return 0;
        }

        await using var udpBridge = new UnrealUdpBridge(options.UdpHost, options.TxPort, options.RxPort);
        udpBridge.CommandReceived += cmd =>
        {
            Console.WriteLine(
                $"[UDP <-] Seq={cmd.Sequence} Mode={cmd.Mode} Grade={cmd.GradePercent.ToString("+0.00;-0.00;0.00", CultureInfo.InvariantCulture)}% Wind={cmd.WindSpeedMps.ToString("0.0", CultureInfo.InvariantCulture)}m/s ERG={cmd.TargetPowerWatts.ToString("0", CultureInfo.InvariantCulture)}W");
        };
        udpBridge.Start();
        Console.WriteLine($"[UDP] Streaming telemetry -> {options.UdpHost}:{options.TxPort} | Listening commands <- {options.UdpHost}:{options.RxPort}");

        int reconnectAttempt = 0;
        while (!cts.Token.IsCancellationRequested)
        {
            IFtmsTransport? transport = null;
            FtmsClient? client = null;
            using var sessionLostCts = CancellationTokenSource.CreateLinkedTokenSource(cts.Token);

            try
            {
                transport = await AcquireTransportAsync(options, sessionLostCts.Token).ConfigureAwait(false);
                if (transport is null)
                {
                    if (options.ProbeOnly)
                    {
                        return 1;
                    }

                    await Task.Delay(TimeSpan.FromSeconds(3), cts.Token).ConfigureAwait(false);
                    continue;
                }

                reconnectAttempt = 0;
                client = new FtmsClient(transport);

                client.ControlResponseReceived += resp =>
                {
                    Console.WriteLine($"[FTMS <-] Op={resp.RequestOpCode} (0x{(byte)resp.RequestOpCode:X2}) => {resp.ResultCode} (0x{(byte)resp.ResultCode:X2})");
                };

                client.StatusChanged += status =>
                {
                    Console.WriteLine($"[FTMS Status] {status.Code} (raw: {Convert.ToHexString(status.RawPayload)})");
                };

                client.TelemetryReceived += (data, _) =>
                {
                    string mode = client.IsErgMode
                        ? $"ERG {client.ErgTargetWatts}W"
                        : $"Grade {client.CurrentSimulationParameters.GradePercent.ToString("+0.0;-0.0;0.0", CultureInfo.InvariantCulture)}%";
                    string pwr = data.InstantaneousPowerWatts.HasValue ? $"{data.InstantaneousPowerWatts.Value,4} W" : "   - W";
                    string cad = data.InstantaneousCadenceRpm.HasValue
                        ? $"{data.InstantaneousCadenceRpm.Value.ToString("0.0", CultureInfo.InvariantCulture),5} rpm"
                        : "    - rpm";
                    string spd = data.InstantaneousSpeedKmh.HasValue
                        ? $"{data.InstantaneousSpeedKmh.Value.ToString("0.0", CultureInfo.InvariantCulture),5} km/h"
                        : "    - km/h";

                    Console.WriteLine(
                        $"[{DateTime.Now:HH:mm:ss.fff}] {pwr} | {cad} | {spd} | {mode,-12} | UDP tx={udpBridge.PacketsSent} rx={udpBridge.PacketsReceived}");
                };

                client.ConnectionLost += () =>
                {
                    Console.WriteLine("\n[BLE] Connection lost.");
                    try { sessionLostCts.Cancel(); }
                    catch (ObjectDisposedException) { }
                };

                Console.WriteLine($"[FTMS] Initializing session on '{transport.DeviceName}'...");
                await client.InitializeAsync(sessionLostCts.Token).ConfigureAwait(false);

                if (client.Features is { } f)
                {
                    Console.WriteLine($"[FTMS] Features: Cadence={f.SupportsCadence}, Power={f.SupportsPower}, ERG={f.SupportsErgPower}, Sim={f.SupportsSimulation}");
                }

                if (client.PowerRange is { } r)
                {
                    Console.WriteLine($"[FTMS] Power Range: {r.MinimumWatts}W..{r.MaximumWatts}W (step {r.MinimumIncrementWatts}W)");
                }

                udpBridge.AttachClient(client);

                if (options.ProbeOnly)
                {
                    Console.WriteLine("[Probe] Running for 5 seconds...");
                    await Task.Delay(TimeSpan.FromSeconds(5), sessionLostCts.Token).ConfigureAwait(false);
                    await CleanStopAsync(client).ConfigureAwait(false);
                    return 0;
                }

                Console.WriteLine("\nControls: [Up/Down] Grade ±2% | [Right/Left] ±0.5% | [0] Flat | [E] ERG 150W/200W/Sim | [Q/Ctrl+C] Quit\n");
                bool userQuit = await RunInteractiveLoopAsync(client, sessionLostCts.Token).ConfigureAwait(false);
                if (userQuit || cts.Token.IsCancellationRequested)
                {
                    await CleanStopAsync(client).ConfigureAwait(false);
                    break;
                }
            }
            catch (OperationCanceledException) when (cts.Token.IsCancellationRequested)
            {
                if (client is not null)
                {
                    await CleanStopAsync(client).ConfigureAwait(false);
                }

                break;
            }
            catch (Exception ex)
            {
                Console.WriteLine($"[ERROR] {ex.Message}");
                if (options.ProbeOnly)
                {
                    return 1;
                }
            }
            finally
            {
                udpBridge.AttachClient(null);
                if (client is not null)
                {
                    await client.DisposeAsync().ConfigureAwait(false);
                }

                if (transport is not null)
                {
                    await transport.DisposeAsync().ConfigureAwait(false);
                }
            }

            if (!cts.Token.IsCancellationRequested)
            {
                reconnectAttempt++;
                TimeSpan delay = TimeSpan.FromSeconds(Math.Min(10, 2 * reconnectAttempt));
                Console.WriteLine($"[BLE] Reconnecting in {delay.TotalSeconds:0}s (attempt {reconnectAttempt})...");
                try
                {
                    await Task.Delay(delay, cts.Token).ConfigureAwait(false);
                }
                catch (OperationCanceledException)
                {
                    break;
                }
            }
        }

        Console.WriteLine("Bridge stopped cleanly.");
        return 0;
    }

    private static async Task<IFtmsTransport?> AcquireTransportAsync(
        BridgeOptions options,
        CancellationToken cancellationToken)
    {
        if (options.MockMode)
        {
            Console.WriteLine("[Mock] Starting simulated FTMS trainer...");
            return new MockTrainerTransport();
        }

        ulong address;
        if (options.ExplicitAddress is { } explicitAddr)
        {
            address = explicitAddr;
            Console.WriteLine($"[BLE] Connecting directly to {BleTrainerScanner.FormatMac(address)}...");
        }
        else
        {
            Console.WriteLine("[BLE] Scanning for FTMS (0x1826) trainer...");
            DiscoveredTrainer? found = await BleTrainerScanner
                .FindFirstTrainerAsync(TimeSpan.FromSeconds(15), options.NameFilter, cancellationToken)
                .ConfigureAwait(false);

            if (found is null)
            {
                Console.WriteLine("[BLE] No trainer found during scan window.");
                return null;
            }

            address = found.Value.Address;
            Console.WriteLine(
                $"[BLE] Found '{found.Value.Name}' ({BleTrainerScanner.FormatMac(address)}) RSSI={found.Value.Rssi} dBm");
        }

        WinRtFtmsTransport transport = await WinRtFtmsTransport
            .ConnectAsync(address, cancellationToken)
            .ConfigureAwait(false);

        Console.WriteLine($"[BLE] Connected to '{transport.DeviceName}' ({transport.DiscoveredCharacteristics.Count} FTMS characteristics).");
        return transport;
    }

    private static async Task<bool> RunInteractiveLoopAsync(FtmsClient client, CancellationToken cancellationToken)
    {
        while (!cancellationToken.IsCancellationRequested)
        {
            if (Console.IsInputRedirected || !Console.KeyAvailable)
            {
                await Task.Delay(50, cancellationToken).ConfigureAwait(false);
                continue;
            }

            ConsoleKey key = Console.ReadKey(intercept: true).Key;
            if (key is ConsoleKey.Q or ConsoleKey.Escape)
            {
                return true;
            }

            SimulationParameters current = client.CurrentSimulationParameters;
            switch (key)
            {
                case ConsoleKey.UpArrow:
                    client.UpdateSimulationParameters(current with { GradePercent = Math.Clamp(current.GradePercent + 2.0, -10.0, 20.0) });
                    break;
                case ConsoleKey.DownArrow:
                    client.UpdateSimulationParameters(current with { GradePercent = Math.Clamp(current.GradePercent - 2.0, -10.0, 20.0) });
                    break;
                case ConsoleKey.RightArrow:
                    client.UpdateSimulationParameters(current with { GradePercent = Math.Clamp(current.GradePercent + 0.5, -10.0, 20.0) });
                    break;
                case ConsoleKey.LeftArrow:
                    client.UpdateSimulationParameters(current with { GradePercent = Math.Clamp(current.GradePercent - 0.5, -10.0, 20.0) });
                    break;
                case ConsoleKey.D0 or ConsoleKey.NumPad0:
                    client.UpdateSimulationParameters(current with { GradePercent = 0.0 });
                    break;
                case ConsoleKey.E:
                    if (!client.IsErgMode)
                    {
                        await client.SetTargetPowerAsync(150, cancellationToken).ConfigureAwait(false);
                    }
                    else if (client.ErgTargetWatts == 150)
                    {
                        await client.SetTargetPowerAsync(200, cancellationToken).ConfigureAwait(false);
                    }
                    else
                    {
                        client.UpdateSimulationParameters(current);
                    }
                    break;
            }
        }

        return false;
    }

    private static async Task CleanStopAsync(FtmsClient client)
    {
        try
        {
            using var stopCts = new CancellationTokenSource(TimeSpan.FromSeconds(2));
            await client.StopAsync(stopCts.Token).ConfigureAwait(false);
        }
        catch
        {
            // Best-effort stop on exit.
        }
    }

    private static async Task RunScanAsync(bool includeAll, CancellationToken cancellationToken)
    {
        Console.WriteLine(includeAll
            ? "Scanning ALL nearby BLE devices for 10s..."
            : "Scanning for FTMS (0x1826) / Wahoo trainers for 10s...");

        IReadOnlyList<DiscoveredTrainer> results = await BleTrainerScanner.ScanAsync(
            TimeSpan.FromSeconds(10),
            includeAll,
            dev =>
            {
                string uuids = dev.ServiceUuids.Count > 0
                    ? string.Join(", ", dev.ServiceUuids.Select(u => u.ToString()[4..8].ToUpperInvariant()))
                    : "-";
                string name = string.IsNullOrWhiteSpace(dev.Name) ? "(unnamed)" : dev.Name;
                string ftms = dev.AdvertisesFtms ? " [FTMS]" : "";
                Console.WriteLine($"  {BleTrainerScanner.FormatMac(dev.Address)}  RSSI={dev.Rssi,4} dBm  Name='{name}'  Services=[{uuids}]{ftms}");
            },
            cancellationToken).ConfigureAwait(false);

        Console.WriteLine($"\nScan complete ({results.Count} matching device(s)).");
    }

    private static BridgeOptions ParseArgs(string[] args)
    {
        bool help = false;
        bool scanOnly = false;
        bool scanAll = false;
        bool mock = false;
        bool probe = false;
        ulong? address = null;
        string? nameFilter = null;
        string host = "127.0.0.1";
        int txPort = 9000;
        int rxPort = 9001;

        for (int i = 0; i < args.Length; i++)
        {
            string arg = args[i];
            switch (arg.ToLowerInvariant())
            {
                case "-h":
                case "--help":
                    help = true;
                    break;
                case "--scan":
                    scanOnly = true;
                    break;
                case "--scan-all":
                    scanAll = true;
                    break;
                case "--mock":
                    mock = true;
                    break;
                case "--probe":
                    probe = true;
                    break;
                case "--address" when i + 1 < args.Length:
                    if (BleTrainerScanner.TryParseMac(args[++i], out ulong parsedAddr))
                    {
                        address = parsedAddr;
                    }
                    break;
                case "--name" when i + 1 < args.Length:
                    nameFilter = args[++i];
                    break;
                case "--host" when i + 1 < args.Length:
                    host = args[++i];
                    break;
                case "--tx-port" when i + 1 < args.Length && int.TryParse(args[++i], CultureInfo.InvariantCulture, out int tx):
                    txPort = tx;
                    break;
                case "--rx-port" when i + 1 < args.Length && int.TryParse(args[++i], CultureInfo.InvariantCulture, out int rx):
                    rxPort = rx;
                    break;
            }
        }

        return new BridgeOptions(help, scanOnly, scanAll, mock, probe, address, nameFilter, host, txPort, rxPort);
    }

    private static void PrintHelp()
    {
        Console.WriteLine("""
            UnrealCycling BLE-to-UDP Bridge (.NET 11 / CsWinRT 3.0)

            Usage: UnrealCycling.Bridge [options]

            Options:
              --scan              Scan for FTMS trainers for 10s and exit
              --scan-all          Scan all nearby BLE devices for 10s and exit
              --address <MAC>     Connect directly to a specific BLE MAC address
              --name <text>       Match trainer by name substring
              --mock              Run with synthetic trainer (no BLE hardware required)
              --probe             Connect, handshake, stream for 5s, and exit cleanly
              --host <IP>         UDP host (default: 127.0.0.1)
              --tx-port <port>    UDP port for telemetry -> Unreal (default: 9000)
              --rx-port <port>    UDP port for commands  <- Unreal (default: 9001)
              -h, --help          Show this help
            """);
    }
}
