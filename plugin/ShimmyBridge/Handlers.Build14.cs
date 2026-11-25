using System;
using System.Collections.Generic;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.ApplicationServices;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.EditorInput;
using Autodesk.AutoCAD.Geometry;

namespace ShimmyBridge
{
    /// <summary>
    /// Round 17: quick select. Picks objects by a window (fully inside), a crossing box (touching), all objects,
    /// or a list of handles, optionally filtered by type and layer. Returns their handles. UNVERIFIED until a live run.
    /// </summary>
    internal static partial class Handlers
    {
        private static JsonNode? QuickSelect(JsonObject p)
        {
            Ctx.At("validate select");
            string mode = (OptStr(p, "mode") ?? "window").Trim().ToLowerInvariant();
            string? dxf = ResolveType(OptStr(p, "type"));
            string? layer = OptStr(p, "layer");
            Document doc = Application.DocumentManager.MdiActiveDocument;
            if (doc == null) throw new BridgeException("no_document", "No drawing is open.");

            var found = new List<ObjectId>();
            if (mode == "window" || mode == "crossing")
            {
                Point3d c1 = ReqPoint(p, "corner1");
                Point3d c2 = ReqPoint(p, "corner2");
                Ctx.At("select " + mode);
                PromptSelectionResult res = mode == "window"
                    ? doc.Editor.SelectWindow(c1, c2)
                    : doc.Editor.SelectCrossingWindow(c1, c2);
                if (res.Status == PromptStatus.OK) found.AddRange(res.Value.GetObjectIds());
            }
            else if (mode == "all")
            {
                Ctx.At("select all");
                PromptSelectionResult res = doc.Editor.SelectAll();
                if (res.Status == PromptStatus.OK) found.AddRange(res.Value.GetObjectIds());
            }
            else if (mode == "handles")
            {
                if (!(p["handles"] is JsonArray hs)) throw Bad("'handles' must be a list of handles.");
                Db(doc, (db, tr) =>
                {
                    foreach (JsonNode? n in hs) found.Add(ResolveHandle(db, n?.GetValue<string>() ?? throw Bad("Each handle must be a string.")));
                });
            }
            else throw Bad("'mode' must be window, crossing, all or handles.");

            Ctx.At("filter the selection");
            var handles = new JsonArray();
            int kept = 0;
            Db(doc, (db, tr) =>
            {
                foreach (ObjectId id in found)
                {
                    var ent = tr.GetObject(id, OpenMode.ForRead) as Entity;
                    if (ent == null) continue;
                    if (dxf != null && !string.Equals(ent.GetRXClass().DxfName, dxf, StringComparison.OrdinalIgnoreCase)) continue;
                    if (layer != null && !string.Equals(ent.Layer, layer, StringComparison.OrdinalIgnoreCase)) continue;
                    handles.Add(ent.Handle.ToString());
                    kept++;
                }
            });
            Log.Info("Edit", $"quick select ({mode}): {kept} object(s)");
            return new JsonObject { ["mode"] = mode, ["count"] = kept, ["handles"] = handles };
        }

        /// <summary>Runs a body inside a transaction on the given document (used by the select code above).</summary>
        private static void Db(Document doc, Action<Database, Transaction> body)
        {
            using (doc.LockDocument())
            using (Transaction tr = doc.Database.TransactionManager.StartTransaction())
            {
                body(doc.Database, tr);
                tr.Commit();
            }
        }
    }
}
