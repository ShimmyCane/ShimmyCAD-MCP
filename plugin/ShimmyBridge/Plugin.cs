using Autodesk.AutoCAD.EditorInput;
using Autodesk.AutoCAD.Runtime;
using AcApp = Autodesk.AutoCAD.ApplicationServices.Core.Application;

[assembly: ExtensionApplication(typeof(ShimmyBridge.Plugin))]
[assembly: CommandClass(typeof(ShimmyBridge.Commands))]

namespace ShimmyBridge
{
    /// <summary>Holds the single bridge instance for this AutoCAD session.</summary>
    internal static class BridgeHost
    {
        public static readonly BridgeServer Server = new BridgeServer();
    }

    /// <summary>AutoCAD entry point. Loaded with NETLOAD or APPLOAD.</summary>
    public class Plugin : IExtensionApplication
    {
        public void Initialize()
        {
            // The bridge does not start on its own. The user runs SHIMMYSTART.
            AcApp.DocumentManager.MdiActiveDocument?.Editor?.WriteMessage(
                "\nShimmyBridge loaded. Type SHIMMYSTART to start the MCP bridge.\n");
        }

        public void Terminate()
        {
            BridgeHost.Server.Stop();
        }
    }

    /// <summary>Commands the user types at the AutoCAD command line.</summary>
    public class Commands
    {
        [CommandMethod("SHIMMYSTART")]
        public void Start()
        {
            Editor? ed = Ed();
            if (ed == null) return;
            BridgeHost.Server.Start();
            ed.WriteMessage(
                $"\nShimmyBridge running on 127.0.0.1:{BridgeHost.Server.Port}. Connection info: {BridgeHost.Server.InfoPath}\n");
        }

        [CommandMethod("SHIMMYSTOP")]
        public void Stop()
        {
            Editor? ed = Ed();
            BridgeHost.Server.Stop();
            ed?.WriteMessage("\nShimmyBridge stopped.\n");
        }

        [CommandMethod("SHIMMYSTATUS")]
        public void Status()
        {
            Editor? ed = Ed();
            if (ed == null) return;
            ed.WriteMessage(BridgeHost.Server.IsRunning
                ? $"\nShimmyBridge is running on port {BridgeHost.Server.Port}.\n"
                : "\nShimmyBridge is not running. Type SHIMMYSTART.\n");
        }

        private static Editor? Ed() => AcApp.DocumentManager.MdiActiveDocument?.Editor;
    }
}
