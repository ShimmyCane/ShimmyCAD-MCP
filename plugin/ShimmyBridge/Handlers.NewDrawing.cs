using System;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.ApplicationServices;

namespace ShimmyBridge
{
    /// <summary>
    /// Start a new blank drawing from the standard acad.dwt template (the same as QNEW).
    /// The new drawing becomes the active one. UNVERIFIED until a live run.
    /// </summary>
    internal static partial class Handlers
    {
        private static JsonNode? NewDrawing()
        {
            Ctx.At("new drawing from acad.dwt");
            DocumentCollection docs = Application.DocumentManager;
            Document? doc = null;
            try
            {
                doc = docs.Add("acad.dwt");
            }
            catch (System.Exception ex)
            {
                throw new BridgeException("new_drawing_failed", "Could not start a new drawing from acad.dwt: " + ex.Message);
            }
            if (doc == null) throw new BridgeException("new_drawing_failed", "AutoCAD did not return a new drawing.");
            Log.Info("Files", $"new drawing started: {doc.Name}");
            return new JsonObject { ["name"] = doc.Name, ["template"] = "acad.dwt" };
        }
    }
}
