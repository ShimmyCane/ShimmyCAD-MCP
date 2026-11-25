using System;
using System.IO;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.ApplicationServices;

namespace ShimmyBridge
{
    /// <summary>
    /// Round 17: list every open drawing (name, file, active flag). Switching is done by activate_drawing (Build12).
    /// UNVERIFIED until a live run.
    /// </summary>
    internal static partial class Handlers
    {
        private static JsonNode? ListOpenDrawings()
        {
            Ctx.At("list open drawings");
            DocumentCollection docs = Application.DocumentManager;
            Document? active = docs.MdiActiveDocument;
            var arr = new JsonArray();
            foreach (Document d in docs)
            {
                arr.Add(new JsonObject
                {
                    ["name"] = d.Name ?? "",
                    ["file"] = d.Database.Filename ?? "",
                    ["active"] = active != null && ReferenceEquals(d, active),
                    ["read_only"] = d.IsReadOnly,
                });
            }
            return new JsonObject { ["documents"] = arr, ["count"] = arr.Count };
        }
    }
}
