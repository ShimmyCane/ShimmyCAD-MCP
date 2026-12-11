using System;
using System.Collections.Generic;
using System.Text.Json.Nodes;

namespace ShimmyBridge
{
    /// <summary>
    /// UNTESTED STUBS. Every method listed here was written without AutoCAD to test against and has never run.
    /// They exist so that the DLL already has the handlers when a feature is wanted; the server side loads them only
    /// when the "stubs" tool group is switched on. Where an AutoCAD member name was not certain, the call is made
    /// through reflection or `dynamic`, so a wrong name fails at run time with a clear message instead of breaking
    /// the build. To build without any stub: dotnet build -p:NoStubs=true.
    /// docs/STUBS.md lists each stub and how to test it.
    /// </summary>
    internal static partial class Handlers
    {
#if NOSTUBS
        private static bool IsStub(string method) => false;
        private static JsonNode? StubDispatch(string method, JsonObject p) =>
            throw new BridgeException("unknown_method", $"Unknown method '{method}'.");
#else
        private static readonly HashSet<string> StubMethods = new HashSet<string>
        {
            // draw
            "add_ellipse", "add_point", "add_xline", "add_ray", "add_polygon", "add_donut", "add_wipeout",
            "add_region", "add_solid2d", "add_box", "add_cylinder", "add_sphere", "add_mleader",
            "add_aligned_dimension", "add_angular_dimension", "add_arc_dimension", "add_ordinate_dimension",
            // edit
            "explode_entity", "join_entities", "lengthen_line", "divide_curve", "measure_curve", "polyline_edit",
            "set_properties", "draw_order", "group_entities", "ungroup", "list_groups", "purge_unused",
            "find_replace_text", "scale_to_length",
            // layers, styles, settings
            "delete_layer", "rename_layer", "layer_usage", "list_text_styles", "create_text_style",
            "set_current_text_style", "list_dim_styles", "create_dim_style", "set_current_dim_style",
            "list_linetypes", "get_units", "set_units", "set_limits", "get_variable", "set_variable",
            // layouts and viewports
            "delete_layout", "rename_layout", "copy_layout", "set_viewport_scale", "lock_viewport",
            // blocks, xrefs, export, queries
            "block_counts", "rename_block", "dynamic_block_properties",
            "set_dynamic_block_property", "list_xrefs", "set_xref_path", "export_dwg_copy", "export_dxf",
            "entity_measure", "measure_distance", "save_view", "restore_view", "list_views",
            // tables
            "table_read", "table_set_cells", "table_insert_rows", "table_delete_rows", "table_insert_columns",
            "table_delete_columns", "table_merge_cells", "table_set_size",
        };

        private static bool IsStub(string method) => StubMethods.Contains(method);

        /// <summary>Runs one stub. Anything unexpected is reported as an untested-stub failure with the method name.</summary>
        private static JsonNode? StubDispatch(string method, JsonObject p)
        {
            try
            {
                JsonNode? r = StubDraw(method, p);
                if (r != null || StubHandled) { StubHandled = false; return r; }
                r = StubEdit(method, p);
                if (r != null || StubHandled) { StubHandled = false; return r; }
                r = StubStyle(method, p);
                if (r != null || StubHandled) { StubHandled = false; return r; }
                r = StubQuery(method, p);
                if (r != null || StubHandled) { StubHandled = false; return r; }
                r = StubTable(method, p);
                if (r != null || StubHandled) { StubHandled = false; return r; }
                throw new BridgeException("unknown_method", $"Stub '{method}' is listed but has no handler.");
            }
            catch (BridgeException) { throw; }
            catch (Exception ex)
            {
                string inner = ex.InnerException != null ? " (" + ex.InnerException.Message + ")" : "";
                throw new BridgeException("stub_failed", $"Untested stub '{method}' failed: {ex.Message}{inner}");
            }
        }

        // A handler that legitimately returns null sets this so the chain stops.
        [ThreadStatic] private static bool StubHandled;
#endif
    }
}
