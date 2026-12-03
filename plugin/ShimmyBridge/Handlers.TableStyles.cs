using System;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.DatabaseServices;

namespace ShimmyBridge
{
    /// <summary>
    /// Table styles: list the styles in the drawing, and find one by name for add_table.
    /// UNVERIFIED in AutoCAD until it has run live.
    /// </summary>
    internal static partial class Handlers
    {
        private static JsonNode? ListTableStyles() => WithDb((doc, db, tr) =>
        {
            Ctx.At("open table style dictionary");
            var dict = (DBDictionary)tr.GetObject(db.TableStyleDictionaryId, OpenMode.ForRead);
            var arr = new JsonArray();
            foreach (DBDictionaryEntry entry in dict) arr.Add(entry.Key);
            var current = (TableStyle?)tr.GetObject(db.Tablestyle, OpenMode.ForRead);
            return new JsonObject { ["styles"] = arr, ["count"] = arr.Count, ["current"] = current?.Name };
        });

        /// <summary>The id of the named table style. Null or empty name means the drawing's current style.</summary>
        private static ObjectId TableStyleId(Database db, Transaction tr, string? name)
        {
            if (string.IsNullOrWhiteSpace(name)) return db.Tablestyle;
            Ctx.At("find table style " + name);
            var dict = (DBDictionary)tr.GetObject(db.TableStyleDictionaryId, OpenMode.ForRead);
            if (!dict.Contains(name))
                throw new BridgeException("not_found", $"No table style named '{name}'. Use acad_list_table_styles.");
            return dict.GetAt(name);
        }
    }
}
