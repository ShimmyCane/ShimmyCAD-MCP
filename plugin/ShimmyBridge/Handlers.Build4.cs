using System;
using System.IO;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.ApplicationServices;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace ShimmyBridge
{
    /// <summary>
    /// Round 7: attach a PDF page under the drawing (a PDF underlay). The types PdfDefinition and PdfReference are in
    /// AutoCAD 2026's acdbmgd.dll; their property names are checked by the compiler. UNVERIFIED until a live run.
    /// </summary>
    internal static partial class Handlers
    {
        /// <summary>
        /// Run one or more AutoCAD commands from the Application.Idle event, which is a point where the editor is
        /// not busy. Editor.Command called straight from the bridge was refused (eInvalidInput); this is the retry.
        /// </summary>
        private static JsonNode? RunCommandOnIdle(string tag, string[] commandArgs, int repeats)
        {
            Document doc = Application.DocumentManager.MdiActiveDocument;
            if (doc == null) throw new BridgeException("no_document", "No drawing is open.");
            var done = new System.Threading.ManualResetEventSlim(false);
            Exception? failure = null;
            EventHandler? handler = null;
            handler = (sender, args) =>
            {
                Application.Idle -= handler;
                try
                {
                    for (int i = 0; i < repeats; i++) doc.Editor.Command(commandArgs);
                }
                catch (Exception ex)
                {
                    failure = ex;
                }
                finally
                {
                    done.Set();
                }
            };
            Ctx.At("queue " + tag + " on idle");
            Application.Idle += handler;
            if (!done.Wait(TimeSpan.FromSeconds(10)))
            {
                Application.Idle -= handler;
                throw new BridgeException("timeout", tag + ": AutoCAD did not go idle within 10 seconds.");
            }
            if (failure != null) throw new BridgeException("command_failed", tag + ": " + failure.Message);
            Log.Info("Edit", tag + " ran on idle");
            return new JsonObject { ["ran"] = tag, ["repeats"] = repeats };
        }

        private static JsonNode? UndoOnIdle(JsonObject p)
        {
            int steps = (int)(OptDouble(p, "steps") ?? 1);
            if (steps < 1 || steps > 20) throw Bad("steps must be 1 to 20.");
            return RunCommandOnIdle("undo_idle", new[] { "._U" }, steps);
        }

        private static JsonNode? ZoomOnIdle() => RunCommandOnIdle("zoom_idle", new[] { "._ZOOM", "_E" }, 1);

        private static JsonNode? AttachPdf(JsonObject p)
        {
            Ctx.At("validate pdf underlay");
            string path = ReqStr(p, "path");
            Point3d at = ReqPoint(p, "point");
            double width = ReqPositive(p, "width_in", 1000.0);
            string? layer = OptStr(p, "layer");
            if (!File.Exists(path)) throw new BridgeException("not_found", $"PDF file not found: {path}");

            return WithDb((doc, db, tr) =>
            {
                // Round 8: no PDF dictionary helper exists in this API, so the ACAD_PDFDEFINITION dictionary is made
                // the way the image one was: SetAt returns the new dictionary's id, which is then opened for write.
                Ctx.At("pdf definition dictionary");
                var nod = (DBDictionary)tr.GetObject(db.NamedObjectsDictionaryId, OpenMode.ForWrite);
                ObjectId dictId;
                if (nod.Contains("ACAD_PDFDEFINITION"))
                {
                    dictId = nod.GetAt("ACAD_PDFDEFINITION");
                }
                else
                {
                    dictId = nod.SetAt("ACAD_PDFDEFINITION", new DBDictionary());
                }
                var dict = (DBDictionary)tr.GetObject(dictId, OpenMode.ForWrite);
                Ctx.At("pdf definition");
                // The API exposes no page selector here (the reference shows the first page).
                var def = new PdfDefinition();
                ObjectId defId = dict.SetAt("SHIMMY_" + Guid.NewGuid().ToString("N"), def);
                tr.AddNewlyCreatedDBObject(def, true);
                def.SourceFileName = path;
                // UnderlayDefinition.Load(password): the file is read here. An unopened definition gives eFilerError.
                Ctx.At("load pdf file");
                def.Load(string.Empty);
                Ctx.At("pdf reference");
                var pdf = new PdfReference { DefinitionId = defId };
                pdf.Position = at;
                pdf.Width = width;
                AddToModelSpace(db, tr, pdf, layer, null);
                Log.Info("Underlays", $"attached pdf {path} at {at.X},{at.Y} width {width}");
                var json = EntityJson(pdf);
                json["pdf"] = Path.GetFileName(path);
                return json;
            });
        }
    }
}
