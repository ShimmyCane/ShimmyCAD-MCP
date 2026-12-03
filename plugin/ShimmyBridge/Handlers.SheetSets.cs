using System;
using System.Collections.Generic;
using System.Text.Json.Nodes;
using Microsoft.Win32;

namespace ShimmyBridge
{
    /// <summary>
    /// Sheet Set Manager through its COM objects, late bound (dynamic), so this file compiles without the SSM interop
    /// assembly. Read-only for now: a probe that finds the COM class on this PC, and a list of the sheets in a .dst.
    /// Method names follow the AcSmComponents documentation and are UNVERIFIED until run against a real install.
    /// Writing (add sheet, change number or title) waits until the read side has been seen to work.
    /// </summary>
    internal static partial class Handlers
    {
        private static string[] SheetSetProgIds()
        {
            var found = new List<string>();
            var root = Registry.ClassesRoot;
            foreach (string name in root.GetSubKeyNames())
                if (name.StartsWith("AcSmComponents", StringComparison.OrdinalIgnoreCase) &&
                    name.EndsWith(".AcSmSheetSetMgr", StringComparison.OrdinalIgnoreCase))
                    found.Add(name);
            return found.ToArray();
        }

        private static JsonNode? SheetSetProbe()
        {
            Ctx.At("look for the Sheet Set Manager COM class");
            var ids = SheetSetProgIds();
            var arr = new JsonArray();
            foreach (string id in ids) arr.Add(id);
            return new JsonObject
            {
                ["prog_ids"] = arr,
                ["available"] = ids.Length > 0,
                ["note"] = ids.Length > 0 ? "Sheet Set Manager COM is registered." : "No AcSmComponents class is registered on this PC.",
            };
        }

        private static JsonNode? SheetSetList(JsonObject p)
        {
            Ctx.At("validate sheet set request");
            string path = ReqStr(p, "path");
            if (!path.EndsWith(".dst", StringComparison.OrdinalIgnoreCase) || !System.IO.File.Exists(path))
                throw new BridgeException("not_found", $"Sheet set file not found, or not a .dst: {path}");
            var ids = SheetSetProgIds();
            if (ids.Length == 0) throw new BridgeException("not_available", "Sheet Set Manager COM is not registered on this PC.");

            Ctx.At("create the sheet set manager");
            Type? type = Type.GetTypeFromProgID(ids[ids.Length - 1]);
            if (type == null) throw new BridgeException("not_available", "Could not load " + ids[ids.Length - 1]);
            dynamic mgr = Activator.CreateInstance(type)!;
            dynamic? db = null;
            try
            {
                Ctx.At("open the sheet set database (read only use)");
                db = mgr.OpenDatabase(path, false);
                dynamic set = db.GetSheetSet();
                var sheets = new JsonArray();
                Ctx.At("enumerate sheets");
                dynamic en = set.GetSheetEnumerator();
                dynamic item = en.Next();
                while (item != null)
                {
                    sheets.Add(new JsonObject
                    {
                        ["number"] = (string?)item.GetNumber(),
                        ["title"] = (string?)item.GetTitle(),
                        ["name"] = (string?)item.GetName(),
                    });
                    item = en.Next();
                }
                return new JsonObject { ["name"] = (string?)set.GetName(), ["sheets"] = sheets, ["count"] = sheets.Count, ["prog_id"] = ids[ids.Length - 1] };
            }
            finally
            {
                try { if (db != null) mgr.Close(db); } catch { /* closing is best effort */ }
            }
        }
    }
}
