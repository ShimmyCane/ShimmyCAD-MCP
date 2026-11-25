using System;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.DatabaseServices;

namespace ShimmyBridge
{
    /// <summary>
    /// Round 11: re-evaluate a hatch after its boundary moved, and report what it holds (associative flag, loops,
    /// extents). Used by the hatch follow test. UNVERIFIED until a live run.
    /// </summary>
    internal static partial class Handlers
    {
        private static JsonNode? EvaluateHatch(JsonObject p)
        {
            Ctx.At("validate evaluate hatch");
            string h = ReqStr(p, "handle");
            return WithDb((doc, db, tr) =>
            {
                Ctx.At("open hatch " + h);
                var hatch = tr.GetObject(ResolveHandle(db, h), OpenMode.ForWrite) as Hatch
                            ?? throw Bad($"Handle {h} is not a hatch.");
                Ctx.At("evaluate hatch");
                hatch.EvaluateHatch(true);
                Extents3d ext = hatch.GeometricExtents;
                // Diagnostic (round 11): how many objects the hatch reports as its associated boundaries.
                Ctx.At("read associated objects");
                int linked = hatch.GetAssociatedObjectIds().Count;
                Log.Info("Hatch", $"evaluated hatch {h}: loops {hatch.NumberOfLoops}, associative {hatch.Associative}, linked {linked}");
                return new JsonObject
                {
                    ["handle"] = h,
                    ["associative"] = hatch.Associative,
                    ["loops"] = hatch.NumberOfLoops,
                    ["linked_objects"] = linked,
                    ["min"] = new JsonArray(ext.MinPoint.X, ext.MinPoint.Y, ext.MinPoint.Z),
                    ["max"] = new JsonArray(ext.MaxPoint.X, ext.MaxPoint.Y, ext.MaxPoint.Z),
                };
            });
        }
    }
}
