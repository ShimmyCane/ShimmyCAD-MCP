using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text.Json.Nodes;
using Microsoft.Win32;

namespace ShimmyBridge
{
    /// <summary>
    /// Sheet Set Manager (.dst) through its COM objects (AcSmComponents), called by name with reflection so this file
    /// compiles without the SSM interop assembly. A wrong name shows up as a clear run-time error, not a build break.
    /// Method names come from Autodesk's Sheet Set Object reference (see docs/SHEET_SETS.md). Autodesk says a .dst
    /// must only be changed through these objects, so nothing here edits the file directly.
    /// UNVERIFIED: not compiled or run yet. The first live run is acad_sheetset_probe, then acad_sheetset_list.
    /// Every write makes a dated backup copy of the .dst first.
    /// </summary>
    internal static partial class Handlers
    {
        // ---------- COM plumbing ----------

        private static string? SmPrefix()
        {
            var ids = new List<string>();
            var root = Registry.ClassesRoot;
            foreach (string name in root.GetSubKeyNames())
                if (name.StartsWith("AcSmComponents", StringComparison.OrdinalIgnoreCase) &&
                    name.EndsWith(".AcSmSheetSetMgr", StringComparison.OrdinalIgnoreCase))
                    ids.Add(name);
            if (ids.Count == 0) return null;
            string best = ids.OrderBy(x => x, StringComparer.Ordinal).Last();
            return best.Substring(0, best.IndexOf('.'));
        }

        private static bool SmRegistered(string prefix, string cls) =>
            Type.GetTypeFromProgID(prefix + "." + cls) != null;

        private static object SmNew(string prefix, string cls)
        {
            Type? type = Type.GetTypeFromProgID(prefix + "." + cls);
            if (type == null)
                throw new BridgeException("not_available", $"COM class {prefix}.{cls} is not registered. Run acad_sheetset_probe.");
            return Activator.CreateInstance(type)!;
        }

        /// <summary>Call a COM method by name. COM errors are reported with the method name.</summary>
        private static object? SmCall(object obj, string method, params object?[] args)
        {
            try { return obj.GetType().InvokeMember(method, BindingFlags.InvokeMethod, null, obj, args); }
            catch (TargetInvocationException ex)
            {
                throw new BridgeException("com_error", $"{method} failed: {ex.InnerException?.Message ?? ex.Message}");
            }
            catch (MissingMethodException)
            {
                throw new BridgeException("com_error", $"{method} is not a method of this Sheet Set Manager object.");
            }
        }

        /// <summary>A method that returns its text through one by-reference argument (BSTR*).</summary>
        private static string? SmCallOut(object obj, string method)
        {
            object?[] args = { "" };
            var mods = new ParameterModifier(1);
            mods[0] = true;
            try
            {
                obj.GetType().InvokeMember(method, BindingFlags.InvokeMethod, null, obj, args, new[] { mods }, null, null);
                return args[0]?.ToString();
            }
            catch (Exception) { return null; }
        }

        /// <summary>Text from the first accessor that works: returned directly, or through a by-reference argument.
        /// `used` reports which one worked, so a live run shows the right method name.</summary>
        private static string? SmText(object? obj, List<string> notes, params string[] names)
        {
            if (obj == null) return null;
            foreach (string name in names)
            {
                try { return SmCall(obj, name)?.ToString(); } catch (BridgeException) { /* try by reference */ }
                string? viaOut = SmCallOut(obj, name);
                if (viaOut != null) return viaOut;
            }
            string note = "None of " + string.Join(", ", names) + " worked on a " + (obj.GetType().Name);
            if (!notes.Contains(note)) notes.Add(note);
            return null;
        }

        private sealed class SmSession : IDisposable
        {
            public readonly string Prefix;
            public readonly object Mgr;
            public readonly object Db;
            private readonly bool alreadyOpen;
            private bool locked;

            public SmSession(string path)
            {
                Prefix = SmPrefix() ?? throw new BridgeException("not_available", "Sheet Set Manager COM is not registered on this PC.");
                Mgr = SmNew(Prefix, "AcSmSheetSetMgr");
                try { alreadyOpen = SmCall(Mgr, "FindOpenDatabase", path) != null; } catch (BridgeException) { alreadyOpen = false; }
                Db = SmCall(Mgr, "OpenDatabase", path, false) ?? throw new BridgeException("com_error", "OpenDatabase returned nothing.");
            }

            public object Set => SmCall(Db, "GetSheetSet")!;
            public void Lock() { SmCall(Db, "LockDb", Db); locked = true; }
            public void Unlock(bool commit) { if (locked) { locked = false; SmCall(Db, "UnlockDb", Db, commit); } }

            public void Dispose()
            {
                try { Unlock(false); } catch { /* best effort */ }
                try { if (!alreadyOpen) SmCall(Mgr, "Close", Db); } catch { /* best effort: do not close what the user had open */ }
            }
        }

        private static string SmDstPath(JsonObject p)
        {
            string path = ReqStr(p, "path");
            if (!path.EndsWith(".dst", StringComparison.OrdinalIgnoreCase) || !File.Exists(path))
                throw new BridgeException("not_found", $"Sheet set file not found, or not a .dst: {path}");
            return path;
        }

        // ---------- reading ----------

        private sealed class SmItem { public object Obj = null!; public bool IsSubset; public string SubsetPath = ""; }

        private static List<SmItem> SmWalk(object container, string subsetPath)
        {
            var found = new List<SmItem>();
            object? en = SmCall(container, "GetSheetEnumerator");
            object? item = en == null ? null : SmCall(en, "Next");
            while (item != null)
            {
                string type = SmCall(item, "GetTypeName")?.ToString() ?? "";
                bool isSubset = type.IndexOf("Subset", StringComparison.OrdinalIgnoreCase) >= 0;
                found.Add(new SmItem { Obj = item, IsSubset = isSubset, SubsetPath = subsetPath });
                if (isSubset)
                {
                    string name = SmCall(item, "GetName")?.ToString() ?? "";
                    found.AddRange(SmWalk(item, subsetPath + name + "/"));
                }
                item = SmCall(en!, "Next");
            }
            return found;
        }

        private static JsonObject SmRow(SmItem it, List<string> notes)
        {
            object o = it.Obj;
            var row = new JsonObject
            {
                ["type"] = it.IsSubset ? "subset" : "sheet",
                ["name"] = SmText(o, notes, "GetName"),
                ["description"] = SmText(o, notes, "GetDesc"),
                ["subset"] = it.SubsetPath,
            };
            if (it.IsSubset) return row;
            row["number"] = SmText(o, notes, "GetNumber");
            row["title"] = SmText(o, notes, "GetTitle");
            row["revision"] = SmText(o, notes, "GetRevisionNumber");
            row["revision_date"] = SmText(o, notes, "GetRevisionDate");
            object? layout = null;
            try { layout = SmCall(o, "GetLayout"); } catch (BridgeException) { /* no layout */ }
            string? file = SmText(layout, notes, "ResolveFileName", "GetFileName");
            row["file"] = file;
            row["file_exists"] = file == null ? null : File.Exists(file);
            row["layout"] = SmText(layout, notes, "GetName");
            return row;
        }

        private static JsonNode? SheetSetProbe()
        {
            Ctx.At("look for the Sheet Set Manager COM class");
            string? prefix = SmPrefix();
            var result = new JsonObject { ["available"] = prefix != null, ["prog_id_prefix"] = prefix };
            if (prefix == null)
            {
                result["note"] = "No AcSmComponents class is registered on this PC.";
                return result;
            }
            var classes = new JsonObject();
            foreach (string cls in new[] { "AcSmSheetSetMgr", "AcSmFileReference", "AcSmAcDbLayoutReference",
                                           "AcSmNamedAcDbObjectReference", "AcSmAcDbBlockRecordReference" })
                classes[cls] = SmRegistered(prefix, cls);
            result["classes_registered"] = classes;
            try { SmNew(prefix, "AcSmSheetSetMgr"); result["can_create_manager"] = true; }
            catch (Exception ex) { result["can_create_manager"] = false; result["error"] = ex.Message; }
            return result;
        }

        private static JsonNode? SheetSetList(JsonObject p)
        {
            Ctx.At("validate sheet set request");
            string path = SmDstPath(p);
            var notes = new List<string>();
            using var s = new SmSession(path);
            Ctx.At("read the sheet set");
            object set = s.Set;
            var rows = new JsonArray();
            foreach (SmItem it in SmWalk(set, "")) rows.Add(SmRow(it, notes));
            string? newLoc = null, tplFile = null, tplLayout = null;
            try { newLoc = SmText(SmCall(set, "GetNewSheetLocation"), notes, "ResolveFileName", "GetFileName"); } catch (BridgeException) { }
            try
            {
                object? tpl = SmCall(set, "GetDefDwtLayout");
                tplFile = SmText(tpl, notes, "ResolveFileName", "GetFileName");
                tplLayout = SmText(tpl, notes, "GetName");
            }
            catch (BridgeException) { }
            return new JsonObject
            {
                ["name"] = SmText(set, notes, "GetName"),
                ["description"] = SmText(set, notes, "GetDesc"),
                ["rows"] = rows,
                ["new_sheet_location"] = newLoc,
                ["template_file"] = tplFile,
                ["template_layout"] = tplLayout,
                ["com_prefix"] = s.Prefix,
                ["notes"] = new JsonArray(notes.Select(n => (JsonNode?)n).ToArray()),
            };
        }

        // ---------- writing (each write: dated backup, lock, change, unlock with commit; roll back on any error) ----------

        private static string SmBackup(string path)
        {
            string backup = $"{path}.bak-{DateTime.Now:yyyyMMdd-HHmmss}";
            File.Copy(path, backup, false);
            return backup;
        }

        private static JsonNode? SheetSetAddSheet(JsonObject p)
        {
            Ctx.At("validate new sheet request");
            string path = SmDstPath(p);
            string number = ReqStr(p, "number");
            string title = OptStr(p, "title") ?? "";
            string name = ReqStr(p, "name");
            string desc = OptStr(p, "description") ?? "";
            string? subsetName = OptStr(p, "subset");
            string? newDir = OptStr(p, "new_sheet_dir");
            string? tplFile = OptStr(p, "template_file");
            string? tplLayout = OptStr(p, "template_layout");
            if ((tplFile == null) != (tplLayout == null))
                throw Bad("template_file and template_layout go together.");
            if (tplFile != null && !File.Exists(tplFile)) throw new BridgeException("not_found", $"Template not found: {tplFile}");

            string backup = SmBackup(path);
            var notes = new List<string>();
            string? file = null;
            using var s = new SmSession(path);
            s.Lock();
            try
            {
                object set = s.Set;
                if (newDir != null)
                {
                    Ctx.At("set where new sheets are created");
                    object loc = SmNew(s.Prefix, "AcSmFileReference");
                    SmCall(loc, "SetFileName", newDir);
                    SmCall(set, "SetNewSheetLocation", loc);
                }
                if (tplFile != null)
                {
                    Ctx.At("set the template layout for new sheets");
                    object lref = SmNew(s.Prefix, "AcSmAcDbLayoutReference");
                    SmCall(lref, "SetFileName", tplFile);
                    SmCall(lref, "SetName", tplLayout);
                    SmCall(set, "SetDefDwtLayout", lref);
                }
                var items = SmWalk(set, "");
                object container = set;
                if (!string.IsNullOrEmpty(subsetName))
                {
                    var hit = items.FirstOrDefault(i => i.IsSubset && string.Equals(SmCall(i.Obj, "GetName")?.ToString(), subsetName, StringComparison.OrdinalIgnoreCase));
                    if (hit == null) throw new BridgeException("not_found", $"No subset named '{subsetName}' in the sheet set.");
                    container = hit.Obj;
                }
                Ctx.At("add the sheet");
                object sheet = SmCall(container, "AddNewSheet", name, desc) ?? throw new BridgeException("com_error", "AddNewSheet returned nothing.");
                SmCall(sheet, "SetNumber", number);
                SmCall(sheet, "SetTitle", title);
                try { SmCall(container, "InsertComponent", sheet, null); }
                catch (BridgeException)
                {
                    // Some builds want a neighbour instead of null for "at the end".
                    var last = SmWalk(container, "").LastOrDefault(i => !i.IsSubset);
                    if (last == null) throw;
                    SmCall(container, "InsertComponentAfter", sheet, last.Obj);
                    notes.Add("InsertComponent with null failed; used InsertComponentAfter.");
                }
                try { file = SmText(SmCall(sheet, "GetLayout"), notes, "ResolveFileName", "GetFileName"); } catch (BridgeException) { }
                s.Unlock(true);
            }
            catch
            {
                try { s.Unlock(false); } catch { /* rolled back as far as possible */ }
                throw;
            }
            return new JsonObject
            {
                ["added"] = number, ["name"] = name, ["file"] = file,
                ["file_exists"] = file == null ? null : File.Exists(file),
                ["backup"] = backup,
                ["notes"] = new JsonArray(notes.Select(n => (JsonNode?)n).ToArray()),
            };
        }

        private static JsonNode? SheetSetRenumber(JsonObject p)
        {
            Ctx.At("validate change request");
            string path = SmDstPath(p);
            if (p["changes"] is not JsonArray changes || changes.Count == 0) throw Bad("changes must be a non-empty list.");
            string backup = SmBackup(path);
            var applied = new JsonArray();
            using var s = new SmSession(path);
            s.Lock();
            try
            {
                var sheets = SmWalk(s.Set, "").Where(i => !i.IsSubset).ToList();
                // Find every sheet first: a swap of two numbers must not confuse later matches.
                var resolved = new List<(object sheet, JsonObject set, string label)>();
                var scratch = new List<string>();
                foreach (JsonNode? node in changes)
                {
                    var change = node as JsonObject ?? throw Bad("each change must be an object.");
                    var match = change["match"] as JsonObject ?? throw Bad("each change needs match.");
                    var set = change["set"] as JsonObject ?? throw Bad("each change needs set.");
                    string field = match["number"] != null ? "number" : "name";
                    string wanted = match[field]?.ToString() ?? "";
                    var hits = sheets.Where(i => string.Equals(
                        (SmText(i.Obj, scratch, field == "number" ? "GetNumber" : "GetName") ?? "").Replace(" ", ""),
                        wanted.Replace(" ", ""), StringComparison.OrdinalIgnoreCase)).ToList();
                    if (hits.Count != 1) throw new BridgeException("not_found", $"{hits.Count} sheets match {field} '{wanted}'.");
                    resolved.Add((hits[0].Obj, set, wanted));
                }
                foreach (var (sheet, set, label) in resolved)
                {
                    Ctx.At("change sheet " + label);
                    foreach (var kv in set)
                    {
                        string value = kv.Value?.ToString() ?? "";
                        string method = kv.Key switch
                        {
                            "number" => "SetNumber", "title" => "SetTitle", "name" => "SetName", "description" => "SetDesc",
                            "revision" => "SetRevisionNumber", "revision_date" => "SetRevisionDate",
                            _ => throw Bad($"Cannot set '{kv.Key}'."),
                        };
                        SmCall(sheet, method, value);
                    }
                    applied.Add(label);
                }
                s.Unlock(true);
            }
            catch
            {
                try { s.Unlock(false); } catch { /* rolled back as far as possible */ }
                throw;
            }
            return new JsonObject { ["changed"] = applied, ["backup"] = backup,
                ["note"] = "A sheet's name and number change in the sheet set. The drawing file is not renamed." };
        }
    }
}
