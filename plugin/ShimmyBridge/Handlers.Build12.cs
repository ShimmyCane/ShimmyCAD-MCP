using System;
using System.IO;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.ApplicationServices;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace ShimmyBridge
{
    /// <summary>
    /// Round 17: list the raster images (pictures) in the active drawing with their handle, file and position,
    /// and switch the active drawing to an open one by name. UNVERIFIED until a live run.
    /// </summary>
    internal static partial class Handlers
    {
        private static JsonNode? ListImages()
        {
            Ctx.At("list images");
            return WithDb((doc, db, tr) =>
            {
                var bt = (BlockTable)tr.GetObject(db.BlockTableId, OpenMode.ForRead);
                var ms = (BlockTableRecord)tr.GetObject(bt[BlockTableRecord.ModelSpace], OpenMode.ForRead);
                var arr = new JsonArray();
                foreach (ObjectId id in ms)
                {
                    if (!(tr.GetObject(id, OpenMode.ForRead) is RasterImage img)) continue;
                    string file = "";
                    try
                    {
                        var def = tr.GetObject(img.ImageDefId, OpenMode.ForRead) as RasterImageDef;
                        file = def?.SourceFileName ?? "";
                    }
                    catch (Autodesk.AutoCAD.Runtime.Exception) { }
                    Point3d o = img.Orientation.Origin;
                    arr.Add(new JsonObject
                    {
                        ["handle"] = img.Handle.ToString(),
                        ["file"] = Path.GetFileName(file),
                        ["origin"] = new JsonArray(o.X, o.Y, o.Z),
                        ["width"] = img.ImageWidth,
                        ["height"] = img.ImageHeight,
                        ["layer"] = img.Layer,
                    });
                }
                return new JsonObject { ["images"] = arr, ["count"] = arr.Count };
            });
        }

        private static JsonNode? ActivateDrawing(JsonObject p)
        {
            Ctx.At("validate activate");
            string name = ReqStr(p, "name");
            DocumentCollection docs = Application.DocumentManager;
            Document? target = null;
            foreach (Document d in docs)
            {
                string dn = d.Name ?? "";
                string file = Path.GetFileName(d.Database.Filename ?? "");
                if (string.Equals(dn, name, StringComparison.OrdinalIgnoreCase) ||
                    string.Equals(file, name, StringComparison.OrdinalIgnoreCase) ||
                    dn.EndsWith(name, StringComparison.OrdinalIgnoreCase))
                {
                    target = d;
                    break;
                }
            }
            if (target == null) throw new BridgeException("not_found", $"No open drawing matches '{name}'.");
            Ctx.At("activate " + target.Name);
            docs.MdiActiveDocument = target;
            Log.Info("Files", $"activated drawing {target.Name}");
            return new JsonObject { ["active"] = target.Name };
        }
    }
}
