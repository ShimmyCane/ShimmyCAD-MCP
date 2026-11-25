using System;
using System.Text;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.DatabaseServices;

namespace ShimmyBridge
{
    /// <summary>
    /// Find and replace inside existing single-line (TEXT) and multi-line (MTEXT) text.
    /// The text is changed in place, so its position, layer, height and colour stay the same.
    /// Searches every layout (Model included) unless one layout is named. UNVERIFIED in AutoCAD 2027 until a live run.
    /// </summary>
    internal static partial class Handlers
    {
        private const int MaxChangeTextLength = 255;

        private static JsonNode? ChangeText(JsonObject p)
        {
            Ctx.At("validate change text");
            string find = ReqStr(p, "find");
            if (find.Length == 0 || find.Length > MaxChangeTextLength) throw Bad($"'find' must be 1 to {MaxChangeTextLength} characters.");
            string replace = OptStr(p, "replace") ?? "";
            if (replace.Length > MaxChangeTextLength) throw Bad($"'replace' must be at most {MaxChangeTextLength} characters.");
            string? layoutName = OptStr(p, "layout") is string l ? ValidLayoutName(l) : null;
            bool matchCase = !(p["match_case"] is JsonValue mc && mc.TryGetValue(out bool b) && !b);
            StringComparison comparison = matchCase ? StringComparison.Ordinal : StringComparison.OrdinalIgnoreCase;

            return WithDb((doc, db, tr) =>
            {
                Ctx.At("open layout dictionary");
                var layouts = (DBDictionary)tr.GetObject(db.LayoutDictionaryId, OpenMode.ForRead);
                var perLayout = new JsonObject();
                int total = 0;
                bool found = false;

                foreach (DBDictionaryEntry entry in layouts)
                {
                    var layout = (Layout)tr.GetObject(entry.Value, OpenMode.ForRead);
                    if (layoutName != null && !string.Equals(layout.LayoutName, layoutName, StringComparison.OrdinalIgnoreCase)) continue;
                    found = true;

                    Ctx.At("scan layout " + layout.LayoutName);
                    var btr = (BlockTableRecord)tr.GetObject(layout.BlockTableRecordId, OpenMode.ForRead);
                    int changed = 0;
                    foreach (ObjectId id in btr)
                    {
                        DBObject obj = tr.GetObject(id, OpenMode.ForRead);
                        if (obj is DBText text && text.TextString.IndexOf(find, comparison) >= 0)
                        {
                            Ctx.At("replace in TEXT " + text.Handle);
                            var w = (DBText)tr.GetObject(id, OpenMode.ForWrite);
                            w.TextString = ReplaceAll(w.TextString, find, replace, comparison);
                            changed++;
                        }
                        else if (obj is MText mtext && mtext.Contents.IndexOf(find, comparison) >= 0)
                        {
                            Ctx.At("replace in MTEXT " + mtext.Handle);
                            var w = (MText)tr.GetObject(id, OpenMode.ForWrite);
                            w.Contents = ReplaceAll(w.Contents, find, replace, comparison);
                            changed++;
                        }
                    }
                    perLayout[layout.LayoutName] = changed;
                    total += changed;
                }

                if (!found) throw new BridgeException("not_found", $"No layout named '{layoutName}'.");
                Log.Info("Edit", $"change_text: {total} text item(s) changed");
                return new JsonObject { ["changed"] = total, ["layouts"] = perLayout };
            });
        }

        /// <summary>Replaces every match of find in text. Empty replace deletes the matches.</summary>
        private static string ReplaceAll(string text, string find, string replace, StringComparison comparison)
        {
            var sb = new StringBuilder(text.Length);
            int start = 0;
            int idx;
            while ((idx = text.IndexOf(find, start, comparison)) >= 0)
            {
                sb.Append(text, start, idx - start);
                sb.Append(replace);
                start = idx + find.Length;
            }
            sb.Append(text, start, text.Length - start);
            return sb.ToString();
        }
    }
}
