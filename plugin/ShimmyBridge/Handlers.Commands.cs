using System;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.ApplicationServices;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.EditorInput;
using Autodesk.AutoCAD.Geometry;

namespace ShimmyBridge
{
    /// <summary>
    /// Three small commands from the to-do list: regen the display, move an existing object to another layer,
    /// and set a layout viewport's view centre and scale. UNVERIFIED until a live run.
    /// </summary>
    internal static partial class Handlers
    {
        private static JsonNode? Regen()
        {
            Ctx.At("regen");
            Document doc = Application.DocumentManager.MdiActiveDocument;
            if (doc == null) throw new BridgeException("no_document", "No drawing is open.");
            doc.Editor.Regen();
            return new JsonObject { ["regenerated"] = true };
        }

        private static JsonNode? ChangeLayer(JsonObject p)
        {
            Ctx.At("validate change layer");
            string handle = ReqStr(p, "handle");
            string layer = ValidLayerName(ReqStr(p, "layer"));
            return WithDb((doc, db, tr) =>
            {
                Ctx.At("find layer " + layer);
                var layers = (LayerTable)tr.GetObject(db.LayerTableId, OpenMode.ForRead);
                if (!layers.Has(layer)) throw new BridgeException("not_found", $"No layer named '{layer}'.");
                Ctx.At("find entity " + handle);
                ObjectId id = ResolveHandle(db, handle);
                var ent = tr.GetObject(id, OpenMode.ForWrite) as Entity;
                if (ent == null) throw new BridgeException("not_found", $"Entity {handle} is not a drawing object.");
                Ctx.At("set layer");
                ent.LayerId = layers[layer];
                Log.Info("Edit", $"change_layer: {handle} -> {layer}");
                return new JsonObject { ["handle"] = handle, ["layer"] = layer };
            });
        }

        private static JsonNode? SetViewportView(JsonObject p)
        {
            Ctx.At("validate viewport view");
            string handle = ReqStr(p, "handle");
            var centre = ReqPoint(p, "view_center");
            double scale = ReqDouble(p, "scale");
            if (scale <= 0 || scale > 1000) throw Bad("'scale' must be above 0 and at most 1000 (drawing units per paper inch).");
            return WithDb((doc, db, tr) =>
            {
                Ctx.At("find viewport " + handle);
                ObjectId id = ResolveHandle(db, handle);
                var vp = tr.GetObject(id, OpenMode.ForWrite) as Viewport;
                if (vp == null) throw new BridgeException("not_found", $"Entity {handle} is not a viewport.");
                Ctx.At("set view centre and scale");
                vp.ViewCenter = new Point2d(centre.X, centre.Y);
                vp.CustomScale = scale;
                Log.Info("Layouts", $"viewport {handle}: view centre {centre.X:0.###},{centre.Y:0.###} scale {scale}");
                return new JsonObject { ["handle"] = handle, ["view_center"] = new JsonArray(centre.X, centre.Y), ["scale"] = scale };
            });
        }
    }
}
