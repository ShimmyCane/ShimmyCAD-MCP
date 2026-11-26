"""Live tool samples for sheet 7 (cells 055 to 063): the geometry, dimension, hatch, block and xref tools added since V1.

Each sample draws only with MCP tools (so the guide shows what the tools really do). Each sample sits in its cell box:
the top-left of the sample area is (x0, y0) = (cell left + 0.6, cell bottom + 4.6); the body text starts at +4.05.
A failed sample is an optional-cell warning in the stage builder; the rest of the guide still builds.

Used by make_guide_dwg_v3.draw_sample for kinds that start with "g:".
"""


def draw(server, kind, ox, bx, by, xref_path):
    x0, y0 = ox + bx + 0.6, by + 4.6

    def label(dx, dy, text, height=0.12, layer="G-GUIDE-TEXT"):
        server.acad_add_text(point=[round(x0 + dx, 2), round(y0 + dy, 2)], text=text, height=height,
                             layer=layer, style="Annotative")

    if kind == "g:arc_trim":
        cx, cy = x0 + 1.5, y0 + 1.2
        arc = server.acad_add_arc(center=[cx, cy], radius=1.1, start_deg=0, end_deg=180, layer="G-GUIDE-DRAW-GREEN")
        cut = server.acad_add_line(start=[cx + 0.7, y0 + 0.2], end=[cx + 0.7, y0 + 2.6], layer="G-GUIDE-DRAW-GREEN")
        server.acad_trim_arc(handle=arc["handle"], cutting_handle=cut["handle"], keep_point=[cx - 0.9, cy + 0.3])
        label(3.4, 1.5, "ACAD_TRIM_ARC")
        label(3.4, 1.2, "KEEP THE SIDE OF KEEP_POINT")

    elif kind == "g:fillet_la":
        ln = server.acad_add_line(start=[x0, y0], end=[x0 + 3.5, y0], layer="G-GUIDE-DRAW-GREEN")
        ar = server.acad_add_arc(center=[x0 + 2.5, y0 + 2.0], radius=1.0, start_deg=180, end_deg=360, layer="G-GUIDE-DRAW-GREEN")
        server.acad_fillet_line_arc(line_handle=ln["handle"], arc_handle=ar["handle"], radius=0.5,
                                    keep_point=[x0 + 2.5, y0 + 0.6])
        label(3.8, 0.8, "ACAD_FILLET_LINE_ARC")
        label(3.8, 0.5, "RADIUS 0.5, LINE AND ARC")

    elif kind == "g:fillet_aa":
        a1 = server.acad_add_arc(center=[x0 + 0.8, y0 + 1.5], radius=1.0, start_deg=-90, end_deg=90, layer="G-GUIDE-DRAW-GREEN")
        a2 = server.acad_add_arc(center=[x0 + 2.8, y0 + 1.5], radius=1.0, start_deg=90, end_deg=270, layer="G-GUIDE-DRAW-GREEN")
        server.acad_fillet_arc_arc(arc1_handle=a1["handle"], arc2_handle=a2["handle"], radius=0.4,
                                   keep_point=[x0 + 1.8, y0 + 2.6])
        label(4.0, 1.5, "ACAD_FILLET_ARC_ARC")
        label(4.0, 1.2, "RADIUS 0.4, TWO ARCS")

    elif kind == "g:circle_trim":
        cx, cy = x0 + 6.5, y0 + 1.5
        circ = server.acad_add_circle(center=[cx, cy], radius=1.5, layer="G-GUIDE-DRAW-GREEN")
        cut = server.acad_add_line(start=[cx + 0.8, y0 - 0.2], end=[cx + 0.8, y0 + 3.2], layer="G-GUIDE-DRAW-GREEN")
        server.acad_trim_circle(handle=circ["handle"], cutting_handle=cut["handle"], keep_point=[cx - 1.6, cy])
        label(0.0, 2.2, "CIRCLE BECOMES AN ARC ON THE KEEP SIDE", height=0.11)

    elif kind == "g:dims":
        ln = server.acad_add_line(start=[x0, y0 + 0.3], end=[x0 + 3.0, y0 + 0.3], layer="G-GUIDE-DRAW-GREEN")
        server.acad_add_markup(kind="dimension", target_handle=ln["handle"], offset_in=0.6)
        c1 = server.acad_add_circle(center=[x0 + 4.4, y0 + 1.8], radius=0.8, layer="G-GUIDE-DRAW-GREEN")
        server.acad_add_radial_dimension(handle=c1["handle"], leader_in=0.8)
        c2 = server.acad_add_circle(center=[x0 + 8.6, y0 + 1.8], radius=0.6, layer="G-GUIDE-DRAW-GREEN")
        server.acad_add_diameter_dimension(handle=c2["handle"], leader_in=0.6)
        label(0.0, 2.2, "ALIGNED, RADIAL (R) AND DIAMETER (DIA)", height=0.11)

    elif kind == "g:ext_brk_ch":
        a = server.acad_add_line(start=[x0, y0 + 0.3], end=[x0 + 2.0, y0 + 0.3], layer="G-GUIDE-DRAW-GREEN")
        b = server.acad_add_line(start=[x0 + 3.0, y0 - 0.2], end=[x0 + 3.0, y0 + 1.2], layer="G-GUIDE-DRAW-GREEN")
        server.acad_extend_line(handle=a["handle"], boundary_handle=b["handle"])
        c = server.acad_add_line(start=[x0 + 3.6, y0 + 0.3], end=[x0 + 6.8, y0 + 0.3], layer="G-GUIDE-DRAW-GREEN")
        server.acad_break_line(handle=c["handle"], point1=[x0 + 4.6, y0 + 0.3], point2=[x0 + 5.6, y0 + 0.3])
        e = server.acad_add_line(start=[x0 + 7.4, y0 + 0.3], end=[x0 + 7.4, y0 + 2.6], layer="G-GUIDE-DRAW-GREEN")
        f = server.acad_add_line(start=[x0 + 7.4, y0 + 0.3], end=[x0 + 8.8, y0 + 0.3], layer="G-GUIDE-DRAW-GREEN")
        server.acad_chamfer_lines(handle1=e["handle"], handle2=f["handle"], distance1=0.4, distance2=0.4)
        label(0.0, 2.2, "EXTEND, BREAK AND CHAMFER", height=0.11)

    elif kind == "g:hatch_islands":
        sq = server.acad_add_polyline(vertices=[[x0, y0], [x0 + 3.2, y0], [x0 + 3.2, y0 + 2.6], [x0, y0 + 2.6]],
                                      closed=True, layer="G-GUIDE-DRAW-GREEN")
        isl = server.acad_add_polyline(vertices=[[x0 + 1.0, y0 + 0.8], [x0 + 2.0, y0 + 0.8], [x0 + 2.0, y0 + 1.6],
                                                 [x0 + 1.0, y0 + 1.6]], closed=True, layer="G-GUIDE-DRAW-GREEN")
        server.acad_add_associative_hatch(boundary_handle=sq["handle"], pattern="ANSI31", scale=0.5,
                                          layer="G-GUIDE-HATCH-BLUE", island_handles=[isl["handle"]])
        label(3.6, 2.2, "ACAD_ADD_ASSOCIATIVE_HATCH")
        label(3.6, 1.9, "ISLAND (THE INNER SQUARE) IS NOT HATCHED")
        label(3.6, 1.6, "THE HATCH FOLLOWS ITS BOUNDARY (ACAD_REFRESH_HATCH)")

    elif kind == "g:block_redef":
        name = f"GUIDE_TRI_{int(ox)}_{int(bx)}"
        tri = [server.acad_add_line(start=s, end=e, layer="G-GUIDE-DRAW-GREEN")["handle"] for s, e in (
            ([x0, y0], [x0 + 1.4, y0]), ([x0 + 1.4, y0], [x0 + 0.7, y0 + 1.2]), ([x0 + 0.7, y0 + 1.2], [x0, y0]))]
        server.acad_create_block(name=name, handles=tri, base_point=[x0, y0], erase_originals=True, insert=True, confirm=True)
        server.acad_insert_block(name=name, point=[x0 + 3.0, y0])
        sq = [server.acad_add_line(start=s, end=e, layer="G-GUIDE-DRAW-GREEN")["handle"] for s, e in (
            ([x0 + 6.0, y0], [x0 + 7.4, y0]), ([x0 + 7.4, y0], [x0 + 7.4, y0 + 1.2]),
            ([x0 + 7.4, y0 + 1.2], [x0 + 6.0, y0 + 1.2]), ([x0 + 6.0, y0 + 1.2], [x0 + 6.0, y0]))]
        server.acad_redefine_block(name=name, handles=sq, base_point=[x0 + 6.0, y0], confirm=True)
        for h in sq:
            server.acad_transform(handle=h, op="erase", confirm=True)
        label(4.6, 1.6, "ACAD_CREATE_BLOCK, ACAD_REDEFINE_BLOCK")
        label(4.6, 1.3, "BOTH INSERTS UPDATE")

    elif kind == "g:xref_reload":
        server.acad_attach_xref(path=str(xref_path), point=[x0, y0], name=f"GUIDE_XREF_S7_{int(ox)}_{int(bx)}",
                                 confirm_outside_root=True)
        server.acad_reload_xref(name=f"GUIDE_XREF_S7_{int(ox)}_{int(bx)}")
        label(4.2, 1.6, "ACAD_RELOAD_XREF")
        label(4.2, 1.3, "RELOADED FROM THE FILE")
        label(4.2, 1.0, "DETACH NEEDS CONFIRM (NOT SHOWN)")

    else:
        raise ValueError(f"unknown geometry sample {kind}")


