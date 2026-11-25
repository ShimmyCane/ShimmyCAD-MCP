using System;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.DatabaseServices;

namespace ShimmyBridge
{
    /// <summary>
    /// More build tools: match the properties of one object onto others, set a layer to plot or not plot, and bind
    /// an xref into the drawing. UNVERIFIED in AutoCAD 2027 until a live run. Binding needs confirm on the server side.
    /// </summary>
    internal static partial class Handlers
    {
        private static JsonNode? MatchProperties(JsonObject p)
        {
            Ctx.At("validate match properties");
            string source = ReqStr(p, "source_handle");
            if (!(p["targets"] is JsonArray targets) || targets.Count == 0)
                throw Bad("'targets' must list at least one entity handle.");

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("read source " + source);
                var src = tr.GetObject(ResolveHandle(db, source), OpenMode.ForRead) as Entity
                          ?? throw Bad($"Handle {source} is not an entity.");
                int color = src.ColorIndex;
                ObjectId layer = src.LayerId;
                ObjectId linetype = src.LinetypeId;
                LineWeight weight = src.LineWeight;
                double linetypeScale = src.LinetypeScale;

                int matched = 0;
                foreach (JsonNode? node in targets)
                {
                    string handle = node?.GetValue<string>() ?? throw Bad("Each target must be a handle string.");
                    Ctx.At("match " + handle);
                    var ent = tr.GetObject(ResolveHandle(db, handle), OpenMode.ForWrite) as Entity
                              ?? throw Bad($"Handle {handle} is not an entity.");
                    ent.ColorIndex = color;
                    ent.LayerId = layer;
                    ent.LinetypeId = linetype;
                    ent.LineWeight = weight;
                    ent.LinetypeScale = linetypeScale;
                    matched++;
                }
                Log.Info("Edit", $"match properties of {source} onto {matched} object(s)");
                return new JsonObject { ["source"] = source, ["matched"] = matched };
            });
        }

        private static JsonNode? SetLayerPlot(JsonObject p)
        {
            Ctx.At("validate layer plot");
            string layer = ValidLayerName(ReqStr(p, "layer"));
            bool plottable = p["plottable"]?.GetValue<bool>() ?? true;

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("find layer " + layer);
                var layers = (LayerTable)tr.GetObject(db.LayerTableId, OpenMode.ForRead);
                if (!layers.Has(layer)) throw new BridgeException("not_found", $"No layer named '{layer}'.");
                Ctx.At("set plot flag on " + layer);
                var rec = (LayerTableRecord)tr.GetObject(layers[layer], OpenMode.ForWrite);
                rec.IsPlottable = plottable;
                Log.Info("Layers", $"layer {layer} plottable = {plottable}");
                return new JsonObject { ["layer"] = layer, ["plottable"] = plottable };
            });
        }

        private static JsonNode? BindXref(JsonObject p)
        {
            Ctx.At("validate bind xref");
            string name = ReqStr(p, "name");
            bool insert = p["insert"]?.GetValue<bool>() ?? false;

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("find xref " + name);
                var bt = (BlockTable)tr.GetObject(db.BlockTableId, OpenMode.ForRead);
                if (!bt.Has(name)) throw new BridgeException("not_found", $"No xref named '{name}' in this drawing.");
                var btr = (BlockTableRecord)tr.GetObject(bt[name], OpenMode.ForRead);
                if (!btr.IsFromExternalReference && !btr.IsFromOverlayReference)
                    throw Bad($"'{name}' is not an xref.");
                Ctx.At("bind " + name + (insert ? " (insert)" : " (bind)"));
                var ids = new ObjectIdCollection { bt[name] };
                db.BindXrefs(ids, insert);
                Log.Info("Blocks", $"bound xref '{name}' (insert {insert})");
                return new JsonObject { ["name"] = name, ["bound"] = true, ["insert"] = insert };
            });
        }
    }
}
