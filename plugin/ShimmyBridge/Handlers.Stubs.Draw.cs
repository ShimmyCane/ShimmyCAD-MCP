#if !NOSTUBS
using System;
using System.Collections.Generic;
using System.Text.Json.Nodes;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;

namespace ShimmyBridge
{
    /// <summary>UNTESTED STUBS: drawing. See Handlers.Stubs.cs and docs/STUBS.md.</summary>
    internal static partial class Handlers
    {
        /// <summary>Build an object through reflection, so a constructor that differs from memory fails at run time.</summary>
        private static T Make<T>(params object[] args) where T : class =>
            (T)Activator.CreateInstance(typeof(T), args)!;

        private static Vector3d ReqVector(JsonObject p, string key)
        {
            Point3d v = ReqPoint(p, key);
            return new Vector3d(v.X, v.Y, v.Z);
        }

        private static JsonNode? StubDraw(string method, JsonObject p)
        {
            string? layer = OptStr(p, "layer");
            int? colour = ValidColorIndex(OptInt(p, "color_index"), allowZero: true);
            switch (method)
            {
                case "add_ellipse":
                {
                    Point3d center = ReqPoint(p, "center");
                    Vector3d major = ReqVector(p, "major_axis");      // from the centre to the end of the major axis
                    double ratio = ReqDouble(p, "radius_ratio");       // minor / major, 0 < ratio <= 1
                    if (major.Length < 1e-9) throw Bad("major_axis must not be zero.");
                    if (ratio <= 0 || ratio > 1) throw Bad("radius_ratio must be above 0 and at most 1.");
                    return WithDb((doc, db, tr) =>
                    {
                        var e = new Ellipse(center, Vector3d.ZAxis, major, ratio, 0.0, 2 * Math.PI);
                        AddToModelSpace(db, tr, e, layer, colour);
                        return EntityJson(e);
                    });
                }
                case "add_point":
                {
                    Point3d at = ReqPoint(p, "point");
                    return WithDb((doc, db, tr) =>
                    {
                        var e = new DBPoint(at);
                        AddToModelSpace(db, tr, e, layer, colour);
                        return EntityJson(e);
                    });
                }
                case "add_xline":
                case "add_ray":
                {
                    Point3d at = ReqPoint(p, "point");
                    Vector3d dir = ReqVector(p, "direction");
                    if (dir.Length < 1e-9) throw Bad("direction must not be zero.");
                    return WithDb((doc, db, tr) =>
                    {
                        Entity e;
                        if (method == "add_xline") { var x = new Xline(); x.BasePoint = at; x.UnitDir = dir.GetNormal(); e = x; }
                        else { var r = new Ray(); r.BasePoint = at; r.UnitDir = dir.GetNormal(); e = r; }
                        AddToModelSpace(db, tr, e, layer, colour);
                        return EntityJson(e);
                    });
                }
                case "add_polygon":
                {
                    Point3d center = ReqPoint(p, "center");
                    int sides = (int)ReqDouble(p, "sides");
                    double radius = ReqPositive(p, "radius", 1e6);
                    bool inscribed = OptBool(p, "inscribed") ?? true;      // true: radius to the corners
                    double rotate = (OptDouble(p, "rotation_deg") ?? 0.0) * Math.PI / 180.0;
                    if (sides < 3 || sides > 1024) throw Bad("sides must be 3 to 1024.");
                    // For a circumscribed polygon the radius is to the middle of each side.
                    double corner = inscribed ? radius : radius / Math.Cos(Math.PI / sides);
                    return WithDb((doc, db, tr) =>
                    {
                        var pl = new Polyline();
                        for (int i = 0; i < sides; i++)
                        {
                            double a = rotate + 2 * Math.PI * i / sides;
                            pl.AddVertexAt(i, new Point2d(center.X + corner * Math.Cos(a), center.Y + corner * Math.Sin(a)), 0, 0, 0);
                        }
                        pl.Closed = true;
                        AddToModelSpace(db, tr, pl, layer, colour);
                        return EntityJson(pl);
                    });
                }
                case "add_donut":
                {
                    Point3d center = ReqPoint(p, "center");
                    double inner = ReqDouble(p, "inner_diameter");
                    double outer = ReqPositive(p, "outer_diameter", 1e6);
                    if (inner < 0 || inner >= outer) throw Bad("inner_diameter must be 0 or more and less than outer_diameter.");
                    double width = (outer - inner) / 2.0, radius = (outer + inner) / 4.0;
                    return WithDb((doc, db, tr) =>
                    {
                        var pl = new Polyline();
                        pl.AddVertexAt(0, new Point2d(center.X - radius, center.Y), 1.0, width, width);
                        pl.AddVertexAt(1, new Point2d(center.X + radius, center.Y), 1.0, width, width);
                        pl.Closed = true;
                        AddToModelSpace(db, tr, pl, layer, colour);
                        return EntityJson(pl);
                    });
                }
                case "add_wipeout":
                {
                    var pts = p["vertices"] as JsonArray ?? throw Bad("vertices must be a list of [x, y] points.");
                    if (pts.Count < 3) throw Bad("A wipeout needs at least 3 vertices.");
                    var list = new List<Point2d>();
                    foreach (JsonNode? n in pts)
                    {
                        var a = n as JsonArray ?? throw Bad("each vertex must be [x, y].");
                        list.Add(new Point2d(Num(a[0], "x"), Num(a[1], "y")));
                    }
                    return WithDb((doc, db, tr) =>
                    {
                        var coll = new Point2dCollection();
                        foreach (Point2d v in list) coll.Add(v);
                        coll.Add(list[0]);                              // a wipeout boundary is closed: first = last
                        var w = new Wipeout();
                        dynamic dw = w;
                        dw.SetFrom(coll, Vector3d.ZAxis);               // member name from memory: checked at run time
                        AddToModelSpace(db, tr, w, layer, colour);
                        return EntityJson(w);
                    });
                }
                case "add_region":
                {
                    var handles = p["handles"] as JsonArray ?? throw Bad("handles must be a list of closed curve handles.");
                    return WithDb((doc, db, tr) =>
                    {
                        var curves = new DBObjectCollection();
                        foreach (JsonNode? h in handles)
                            curves.Add(tr.GetObject(ResolveHandle(db, h?.ToString() ?? ""), OpenMode.ForRead));
                        DBObjectCollection regions = Region.CreateFromCurves(curves);
                        var made = new JsonArray();
                        foreach (DBObject o in regions)
                        {
                            var r = (Region)o;
                            AddToModelSpace(db, tr, r, layer, colour);
                            made.Add(EntityJson(r));
                        }
                        return new JsonObject { ["regions"] = made, ["count"] = made.Count,
                            ["note"] = "The source curves were not erased." };
                    });
                }
                case "add_solid2d":
                {
                    Point3d a = ReqPoint(p, "p1"), b = ReqPoint(p, "p2"), c = ReqPoint(p, "p3");
                    Point3d d = p["p4"] != null ? ReqPoint(p, "p4") : c;
                    return WithDb((doc, db, tr) =>
                    {
                        var s = Make<Solid>(a, b, c, d);                // a 2D filled shape: note the p3/p4 order
                        AddToModelSpace(db, tr, s, layer, colour);
                        return EntityJson(s);
                    });
                }
                case "add_box":
                case "add_cylinder":
                case "add_sphere":
                {
                    Point3d origin = ReqPoint(p, "origin");             // centre of the base (cylinder), centre (box, sphere)
                    return WithDb((doc, db, tr) =>
                    {
                        var solid = new Solid3d();
                        if (method == "add_box")
                            solid.CreateBox(ReqPositive(p, "length", 1e6), ReqPositive(p, "width", 1e6), ReqPositive(p, "height", 1e6));
                        else if (method == "add_sphere")
                            solid.CreateSphere(ReqPositive(p, "radius", 1e6));
                        else
                        {
                            double r = ReqPositive(p, "radius", 1e6);
                            solid.CreateFrustum(ReqPositive(p, "height", 1e6), r, r, r);
                        }
                        solid.TransformBy(Matrix3d.Displacement(origin - Point3d.Origin));
                        AddToModelSpace(db, tr, solid, layer, colour);
                        return EntityJson(solid);
                    });
                }
                case "add_mleader":
                {
                    Point3d tip = ReqPoint(p, "tip");                   // the arrow end
                    Point3d landing = ReqPoint(p, "landing");           // where the text sits
                    string text = ReqStr(p, "text");
                    double height = OptDouble(p, "text_height") ?? 0.125;
                    return WithDb((doc, db, tr) =>
                    {
                        var ml = new MLeader();
                        dynamic d = ml;                                  // the MLeader API is large: names checked at run time
                        var mt = new MText();
                        mt.Contents = text;
                        mt.TextHeight = height;
                        mt.Location = landing;
                        d.MText = mt;
                        int idx = d.AddLeader();
                        int line = d.AddLeaderLine(idx);
                        d.AddFirstVertex(line, tip);
                        d.AddLastVertex(line, landing);
                        AddToModelSpace(db, tr, ml, layer, colour);
                        return EntityJson(ml);
                    });
                }
                case "add_aligned_dimension":
                {
                    Point3d x1 = ReqPoint(p, "p1"), x2 = ReqPoint(p, "p2"), at = ReqPoint(p, "dim_point");
                    if (x1.DistanceTo(x2) < 1e-9) throw Bad("p1 and p2 must be different points.");
                    return WithDb((doc, db, tr) =>
                    {
                        var dim = Make<AlignedDimension>(x1, x2, at, "<>", db.Dimstyle);
                        AddToModelSpace(db, tr, dim, layer, colour);
                        return EntityJson(dim);
                    });
                }
                case "add_angular_dimension":
                {
                    // Two lines, each given by two points, and a point on the dimension arc.
                    Point3d a1 = ReqPoint(p, "line1_start"), a2 = ReqPoint(p, "line1_end");
                    Point3d b1 = ReqPoint(p, "line2_start"), b2 = ReqPoint(p, "line2_end");
                    Point3d arc = ReqPoint(p, "arc_point");
                    return WithDb((doc, db, tr) =>
                    {
                        var dim = Make<LineAngularDimension2>(a1, a2, b1, b2, arc, "<>", db.Dimstyle);
                        AddToModelSpace(db, tr, dim, layer, colour);
                        return EntityJson(dim);
                    });
                }
                case "add_arc_dimension":
                {
                    Point3d center = ReqPoint(p, "center"), x1 = ReqPoint(p, "p1"), x2 = ReqPoint(p, "p2");
                    Point3d arc = ReqPoint(p, "arc_point");
                    return WithDb((doc, db, tr) =>
                    {
                        var dim = Make<ArcDimension>(center, x1, x2, arc, "<>", db.Dimstyle);
                        AddToModelSpace(db, tr, dim, layer, colour);
                        return EntityJson(dim);
                    });
                }
                case "add_ordinate_dimension":
                {
                    Point3d feature = ReqPoint(p, "point"), leader = ReqPoint(p, "leader_end");
                    bool useX = OptBool(p, "x_axis") ?? true;
                    return WithDb((doc, db, tr) =>
                    {
                        var dim = Make<OrdinateDimension>(useX, feature, leader, "<>", db.Dimstyle);
                        AddToModelSpace(db, tr, dim, layer, colour);
                        return EntityJson(dim);
                    });
                }
                default:
                    return null;
            }
        }
    }
}
#endif
