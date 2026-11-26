using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.ApplicationServices;
using Autodesk.AutoCAD.DatabaseServices;
using AcApp = Autodesk.AutoCAD.ApplicationServices.Core.Application;

namespace ShimmyBridge
{
    /// <summary>
    /// Block attributes and block import (todo v0.4): read and set attribute values on a block reference, fill
    /// attributes when a block is inserted, list the blocks in another DWG, and copy one block from a DWG into this
    /// drawing. The source DWG is only read, never written. UNVERIFIED in AutoCAD 2027 until a live run.
    /// </summary>
    internal static partial class Handlers
    {
        private static JsonNode? GetAttributes(JsonObject p)
        {
            string handle = ReqStr(p, "handle");
            return WithDb((doc, db, tr) =>
            {
                ObjectId id = ResolveHandle(db, handle);
                Ctx.At("open block reference " + handle);
                var br = tr.GetObject(id, OpenMode.ForRead) as BlockReference
                         ?? throw Bad($"Handle {handle} is not a block reference.");
                var arr = new JsonArray();
                var constants = ConstantTags(tr, br);
                foreach (ObjectId aid in br.AttributeCollection)
                {
                    Ctx.At("read attribute");
                    var ar = (AttributeReference)tr.GetObject(aid, OpenMode.ForRead);
                    arr.Add(new JsonObject
                    {
                        ["tag"] = ar.Tag,
                        ["value"] = ar.TextString,
                        ["constant"] = constants.Contains(ar.Tag),
                        ["handle"] = ar.Handle.ToString(),
                    });
                }
                return new JsonObject
                {
                    ["handle"] = handle,
                    ["block"] = br.Name,
                    ["attributes"] = arr,
                    ["count"] = arr.Count,
                };
            });
        }

        private static JsonNode? SetAttributes(JsonObject p)
        {
            string handle = ReqStr(p, "handle");
            Dictionary<string, string> values = AttributeValues(p, "values", required: true);
            if (values.Count == 0) throw Bad("No attribute values given.");

            return WithDb((doc, db, tr) =>
            {
                ObjectId id = ResolveHandle(db, handle);
                Ctx.At("open block reference " + handle);
                var br = tr.GetObject(id, OpenMode.ForRead) as BlockReference
                         ?? throw Bad($"Handle {handle} is not a block reference.");
                var changed = new JsonArray();
                var found = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
                var constants = ConstantTags(tr, br);
                foreach (ObjectId aid in br.AttributeCollection)
                {
                    Ctx.At("open attribute for write");
                    var ar = (AttributeReference)tr.GetObject(aid, OpenMode.ForWrite);
                    if (!values.TryGetValue(ar.Tag, out string? text)) continue;
                    if (constants.Contains(ar.Tag)) throw Bad($"Attribute '{ar.Tag}' is constant and cannot be changed.");
                    Ctx.At("set attribute " + ar.Tag);
                    ar.TextString = text;
                    found.Add(ar.Tag);
                    changed.Add(ar.Tag);
                }
                // Refused before commit: the transaction rolls back, so no attribute is half set.
                var missing = values.Keys.Where(k => !found.Contains(k)).ToList();
                if (missing.Count > 0)
                {
                    throw new BridgeException("not_found",
                        $"Block '{br.Name}' has no attribute tag(s): {string.Join(", ", missing)}. Use get_attributes to see the tags.");
                }
                Log.Info("Blocks", $"set {changed.Count} attribute(s) on '{br.Name}' ({handle})");
                return new JsonObject
                {
                    ["handle"] = handle,
                    ["block"] = br.Name,
                    ["changed"] = changed,
                    ["count"] = changed.Count,
                };
            });
        }

        /// <summary>Tags of the attributes that are constant in the block definition. The flag is on the definition, not the placed attribute.</summary>
        private static HashSet<string> ConstantTags(Transaction tr, BlockReference br)
        {
            var set = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            var btr = (BlockTableRecord)tr.GetObject(br.BlockTableRecord, OpenMode.ForRead);
            if (!btr.HasAttributeDefinitions) return set;
            foreach (ObjectId id in btr)
            {
                if (tr.GetObject(id, OpenMode.ForRead) is AttributeDefinition ad && ad.Constant)
                {
                    set.Add(ad.Tag);
                }
            }
            return set;
        }

        private static JsonNode? ListFileBlocks(JsonObject p)
        {
            string path = ValidFilePath(ReqStr(p, "path"), ".dwg", mustExist: true);
            using (Database src = OpenSourceDatabase(path))
            {
                Ctx.At("read block table of " + path);
                var arr = new JsonArray();
                using (Transaction tr = src.TransactionManager.StartTransaction())
                {
                    var bt = (BlockTable)tr.GetObject(src.BlockTableId, OpenMode.ForRead);
                    foreach (ObjectId id in bt)
                    {
                        Ctx.At("read block record in source");
                        var btr = (BlockTableRecord)tr.GetObject(id, OpenMode.ForRead);
                        // Skip anonymous and layout records, as list_blocks does.
                        if (btr.Name.StartsWith("*", StringComparison.Ordinal)) continue;
                        arr.Add(new JsonObject
                        {
                            ["name"] = btr.Name,
                            ["has_attributes"] = btr.HasAttributeDefinitions,
                        });
                    }
                    tr.Commit();
                }
                return new JsonObject { ["path"] = path, ["blocks"] = arr, ["count"] = arr.Count };
            }
        }

        private static JsonNode? ImportBlock(JsonObject p)
        {
            string path = ValidFilePath(ReqStr(p, "path"), ".dwg", mustExist: true);
            string name = ReqStr(p, "block_name");

            Document doc = ActiveDoc();
            Ctx.At("lock document");
            using (doc.LockDocument())
            {
                Database db = doc.Database;

                string target;
                using (Database src = OpenSourceDatabase(path))
                {
                    Ctx.At("check block name in " + path);
                    if (!BlockExists(src, name))
                    {
                        throw new BridgeException("not_found",
                            $"Block '{name}' is not in '{path}'. Use list_file_blocks to see the names.");
                    }

                    // A name clash in this drawing becomes NAME_copy01, NAME_copy02, ... The existing block is never touched.
                    Ctx.At("choose a free name in this drawing");
                    target = FreeBlockName(db, name);
                    if (target != name)
                    {
                        // Renames the copy in memory only. The source file is never saved, so it is not changed.
                        Ctx.At("rename the copy in memory to " + target);
                        RenameBlockInSource(src, name, target);
                    }

                    // Clone only the named block definition, with what it uses. (Database.Insert would instead turn the
                    // source drawing's whole model space into a block.) Definitions already here are kept.
                    Ctx.At("copy block " + target + " from source");
                    var ids = new ObjectIdCollection();
                    using (Transaction tr = src.TransactionManager.StartTransaction())
                    {
                        var table = (BlockTable)tr.GetObject(src.BlockTableId, OpenMode.ForRead);
                        ids.Add(table[target]);
                        tr.Commit();
                    }
                    src.WblockCloneObjects(ids, db.BlockTableId, new IdMapping(), DuplicateRecordCloning.Ignore, false);
                }

                Log.Info("Blocks", $"imported '{name}' from {path} as '{target}'");
                return new JsonObject
                {
                    ["block"] = target,
                    ["requested"] = name,
                    ["renamed"] = target != name,
                    ["source"] = path,
                };
            }
        }

        /// <summary>The name to use in this drawing: the name itself, or NAME_copy01 to NAME_copy99 when it is taken.</summary>
        private static string FreeBlockName(Database db, string name)
        {
            if (!BlockExists(db, name)) return name;
            for (int i = 1; i <= 99; i++)
            {
                string candidate = name + "_copy" + i.ToString("00");
                if (candidate.Length > 255) break;
                if (!BlockExists(db, candidate)) return candidate;
            }
            throw new BridgeException("already_exists",
                $"'{name}' and its _copy01 to _copy99 names are all taken in this drawing. Nothing was copied.");
        }

        /// <summary>Renames a block definition in the source copy that is held in memory. Never saved to disk.</summary>
        private static void RenameBlockInSource(Database src, string from, string to)
        {
            using (Transaction tr = src.TransactionManager.StartTransaction())
            {
                var bt = (BlockTable)tr.GetObject(src.BlockTableId, OpenMode.ForRead);
                var btr = (BlockTableRecord)tr.GetObject(bt[from], OpenMode.ForWrite);
                btr.Name = to;
                tr.Commit();
            }
        }

        /// <summary>Opens a DWG read-only, without showing it in AutoCAD. The caller disposes it.</summary>
        private static Database OpenSourceDatabase(string path)
        {
            Ctx.At("open source drawing " + path);
            var src = new Database(false, true);
            try
            {
                src.ReadDwgFile(path, FileOpenMode.OpenForReadAndAllShare, true, null);
                return src;
            }
            catch (Exception ex)
            {
                src.Dispose();
                throw new BridgeException("open_failed", $"Could not read '{path}': {ex.Message}");
            }
        }

        private static bool BlockExists(Database db, string name)
        {
            using (Transaction tr = db.TransactionManager.StartTransaction())
            {
                var bt = (BlockTable)tr.GetObject(db.BlockTableId, OpenMode.ForRead);
                bool exists = bt.Has(name);
                tr.Commit();
                return exists;
            }
        }

        /// <summary>
        /// Adds one attribute per attribute definition of the block, filled from values (tags match without case).
        /// Called after the block reference is in the drawing. Refuses tags the block does not define.
        /// </summary>
        private static void AppendAttributes(Transaction tr, BlockTableRecord btr, BlockReference br,
                                             IDictionary<string, string> values)
        {
            var defined = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            if (btr.HasAttributeDefinitions)
            {
                foreach (ObjectId id in btr)
                {
                    Ctx.At("read attribute definition");
                    if (!(tr.GetObject(id, OpenMode.ForRead) is AttributeDefinition ad)) continue;
                    defined.Add(ad.Tag);
                    Ctx.At("add attribute " + ad.Tag);
                    var ar = new AttributeReference();
                    ar.SetAttributeFromBlock(ad, br.BlockTransform);
                    if (values.TryGetValue(ad.Tag, out string? text))
                    {
                        if (ad.Constant) throw Bad($"Attribute '{ad.Tag}' is constant and cannot be changed.");
                        ar.TextString = text;
                    }
                    br.AttributeCollection.AppendAttribute(ar);
                    tr.AddNewlyCreatedDBObject(ar, true);
                }
            }
            var unknown = values.Keys.Where(k => !defined.Contains(k)).ToList();
            if (unknown.Count > 0)
            {
                throw Bad($"Block '{btr.Name}' has no attribute tag(s): {string.Join(", ", unknown)}. Nothing was inserted.");
            }
        }

        /// <summary>Reads an object of tag: text pairs. Missing and optional gives an empty dictionary.</summary>
        private static Dictionary<string, string> AttributeValues(JsonObject p, string key, bool required)
        {
            var values = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
            if (!p.TryGetPropertyValue(key, out JsonNode? node) || node == null)
            {
                if (required) throw Bad($"Missing object '{key}' of attribute tag: text.");
                return values;
            }
            if (!(node is JsonObject obj)) throw Bad($"'{key}' must be an object of tag: text.");
            foreach (KeyValuePair<string, JsonNode?> kv in obj)
            {
                if (!(kv.Value is JsonValue jv) || !jv.TryGetValue(out string? text) || text == null)
                {
                    throw Bad($"Attribute '{kv.Key}' must be text.");
                }
                values[kv.Key] = text;
            }
            return values;
        }
    }
}
