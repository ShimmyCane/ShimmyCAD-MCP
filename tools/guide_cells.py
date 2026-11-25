"""Cell words and cell layout for the MCP Guide (the text table).

Edit the words here, not in the builder. make_guide_dwg_v3.py and make_guide_dwg_v4.py read CELLS and POS5 from this file.
Each cell: title, caption, sample (a sample kind drawn by draw_sample, or None), bullets, nots, status.
Cells 040-043 are reserved for others. Sheet 6 (046-054) is the new-tools sheet.
"""

# ---------------------------------------------------------------- cell content (the V2 change list is archived in archive/guide_v1_v2)
# keys: title, caption, sample, bullets, nots, status, layer (status layer), body (raw, for 001/006)
CELLS = {
 1: dict(title="[001] - [TEMPLATE]", caption="[CORRESPONDING MCP FUNCTIONS]", sample="v5", bullets=[], nots=[],
         status="[LIVE] [DEAD] - [DATE CHECKED]", status_raw="STATUS: [LIVE] [DEAD] - [DATE CHECKED]",
         layer="G-TEXT-GUIDE-GREEN", raw=True),
 2: dict(title="002 - MAJOR MODULE STATUS", caption="ACAD_PING, ACAD_STATUS, ACAD_DIAGNOSTICS, ACAD_LIST_LAYERS, ACAD_LIST_LAYOUTS, ACAD_COUNT_ENTITIES, ACAD_GET_EXTENTS, ACAD_LIST_BLOCKS, ACAD_LIST_LIBRARY, ACAD_PLOT_PDF",
         sample="table2", bullets=[], nots=[], status="INFO"),
 3: dict(title="003 - HOW THIS GUIDE WORKS", caption="ACAD_BUILD_CAPABILITY_DEMO, ACAD_PLOT_PDF, TOOLS/MAKE_GUIDE_DWG_V4.PY",
         sample="gs:b15", bullets=[], nots=[], status="LIVE", raw=True),
 4: dict(title="004 - THIS MCP, VERSION HISTORY", caption="ACAD_DIAGNOSTICS (PLUGIN BUILD, BRIDGE STATUS)", sample=None,
         bullets=[], nots=[], status="BUILT", special="versions"),
 5: dict(title="005 - TO DOS AND WISH LIST", caption="TODO.MD: HIGH PRIORITY SHOWN HERE, FULL LIST IN THE PROJECT", sample=None,
         bullets=[], nots=[], status="INFO", special="todo"),
 6: dict(title="006 - RESPONSIBILITIES, WARRANTIES, DISCLAIMER", caption="NONE (RESPONSIBILITIES AND DISCLAIMER)", sample=None,
         bullets=[], nots=[], status="INFO", raw=True),
 7: dict(title="007 - FOLDER STRUCTURE", caption="ACAD_OPEN, ACAD_SAVE, ACAD_SAVE_AS, ACAD_PLOT_PDF", sample=None,
         bullets=["WORKING DRAWINGS: WORKING FILES\\ IN THE PROJECT FOLDER.",
                  "GUIDE AND TEST OUTPUTS: TEST\\YYMMDD\\ (EXAMPLE TEST\\261124\\).",
                  "NAME EACH OUTPUT WITH ITS RUN LABEL. SAVE A NEW VERSION, NEVER OVERWRITE.",
                  "SCRIPTS AND BUILD TOOLS: TOOLS\\. PLUGIN SOURCE: PLUGIN\\SHIMMYBRIDGE\\.",
                  "ONLY THE PROJECT FOLDER IS ALLOWED BY DEFAULT. ANY OTHER FOLDER NEEDS CONFIRM_OUTSIDE_ROOT."],
         nots=[], status="LIVE"),
 8: dict(title="008 - SETUP MCP WITH YOUR AUTOCAD", caption="ACAD_PING, ACAD_STATUS, ACAD_DIAGNOSTICS", sample=None,
         bullets=["FIRST TIME: RUN QUICK_START.BAT. LATER: NETLOAD SHIMMYBRIDGE.DLL, THEN TYPE SHIMMYSTART.",
                  "OPEN A DRAWING, OR TYPE QNEW FOR A BLANK ONE. SAVE FIRST IF YOU HAVE CHANGES.",
                  "CHECK THE CONNECTION: ACAD_PING. IN CLAUDE CODE, /MCP SHOULD SHOW SHIMMY-ACAD2027 CONNECTED.",
                  "TROUBLE: TYPE SHIMMYSTATUS. LOGS ARE IN %LOCALAPPDATA%\\SHIMMYACAD2027\\LOGS.",
                  "AFTER A PLUGIN CHANGE: SAVE, THEN RUN TOOLS\\RELOAD_CAD_2026.BAT OR RELOAD_CAD_2027.BAT.",
                  "UNITS ARE INCHES. LAYERS, LINETYPES AND TEXT STYLES MUST EXIST FIRST."],
         nots=[], status="LIVE"),
 9: dict(title="009 - MCP WORKFLOW", caption="ACAD_COUNT_ENTITIES, ACAD_LIST_ENTITIES, ACAD_GET_EXTENTS, ACAD_GET_GEOMETRY, ACAD_SAVE_AS, ACAD_PLOT_PDF",
         sample=None,
         bullets=["ASK CLAUDE IN PLAIN WORDS, FOR EXAMPLE \"DRAW A 10 FT LINE\".",
                  "CLAUDE ASKS FIRST FOR ANYTHING DESTRUCTIVE: ERASE, DELETE, CLOSE WITHOUT SAVING.",
                  "AFTER EVERY CHANGE, CHECK THE DRAWING: ACAD_COUNT_ENTITIES, ACAD_LIST_ENTITIES,",
                  "ACAD_GET_EXTENTS, ACAD_GET_GEOMETRY (BEST CHECK).",
                  "OUTPUT: ACAD_SAVE_AS (DWG), ACAD_PLOT_PDF (LAYOUT TO PDF), ACAD_EXPORT_SHEET_PDF (REVIEW SHEET)."],
         nots=[], status="LIVE"),
 10: dict(title="010 - BASIC LINES AND SHAPES", caption="ACAD_ADD_LINE, ACAD_ADD_POLYLINE", sample="v5",
          bullets=["LINES, POLYLINES AND BULGE ARCS (BULGE = TAN(ANGLE / 4))", "WIDTH IS CONSTANT ALONG A POLYLINE, 0 TO 100 IN",
                   "EVERY SAMPLE IS A REAL ENTITY: ACAD_LIST_ENTITIES SHOWS IT"],
          nots=["POLYLINE JOIN, EXPLODE AND VERTEX EDITING", "LINEWEIGHT ON ONE OBJECT (USE LAYERS)"], status="LIVE"),
 11: dict(title="011 - LAYERS AND COLORS", caption="ACAD_CREATE_LAYER, ACAD_SET_LAYER, ACAD_LIST_LAYERS, ACAD_LOAD_LINETYPE", sample="gs:b03",
          bullets=["CREATE AND SET COLOUR, LINETYPE, LINEWEIGHT, ON, FROZEN, LOCKED",
                   "A LINETYPE MUST BE LOADED FIRST (ACAD_LOAD_LINETYPE)", "EACH LINE TAKES ITS LINETYPE AND WEIGHT FROM ITS LAYER"],
          nots=["NO-PLOT SETTING, LAYER FILTERS, LAYER STATE SAVE AND RESTORE", "LINETYPE SCALE PER OBJECT"], status="LIVE"),
 12: dict(title="012 - LINEWEIGHTS", caption="ACAD_CREATE_LAYER (LINEWEIGHT_HUNDREDTHS_MM), ACAD_SET_LAYER, ACAD_ADD_POLYLINE (WIDTH_IN)",
          sample="lineweights",
          bullets=["LINEWEIGHT IS THE PRINTED WIDTH OF EVERY OBJECT ON THE LAYER",
                   "CHECK THE WEIGHTS ON THE PDF: THE PDF PLOTS THEM, THE SCREEN ONLY SHOWS THEM",
                   "A POLYLINE WIDTH IS SET ON THE OBJECT (WIDTH_IN) AND PRINTS AT THAT WIDTH"],
          nots=["LINEWEIGHT ON ONE OBJECT (USE LAYERS)"], status="LIVE"),
 13: dict(title="013 - CIRCLES AND ARCS", caption="ACAD_ADD_CIRCLE, ACAD_ADD_POLYARC, ACAD_OFFSET", sample="gs:b04",
          bullets=["ACAD_ADD_CIRCLE(CENTER, RADIUS): A FULL CIRCLE",
                   "ACAD_ADD_POLYARC: AN ARC AS A POLYLINE, COUNTER-CLOCKWISE FROM 0 DEG",
                   "ACAD_OFFSET(HANDLE, DISTANCE): POSITIVE AND NEGATIVE GO TO THE TWO SIDES"],
          nots=["TANGENT CIRCLES; ARC THROUGH THREE POINTS", "OFFSET OF SPLINES AND HATCHES"], status="LIVE"),
 14: dict(title="014 - SPLINES AND POLYLINES, AND THICKNESSES", caption="ACAD_ADD_SPLINE, ACAD_ADD_POLYLINE (WIDTH_IN)", sample="gs:b07",
          bullets=["ACAD_ADD_SPLINE(POINTS): A SMOOTH CURVE THROUGH 3 OR MORE FIT POINTS",
                   "WIDTH SAMPLES: ACAD_ADD_POLYLINE WITH WIDTH_IN, 0.02 TO 0.2 IN"],
          nots=["SPLINE EDITING (MOVE ONE FIT POINT), SPLINE TANGENTS", "SPLINE FROM A POINT TABLE"], status="LIVE"),
 15: dict(title="015 - COPY, ROTATE, SCALE, MIRROR", caption="ACAD_TRANSFORM (MOVE, COPY, ROTATE, SCALE, MIRROR, ERASE)", sample="gs:b05",
          bullets=["ACAD_TRANSFORM(HANDLE, OP): ONE ENTITY BY ITS HANDLE",
                   "ROTATE 0 TO 80 DEG AND SCALE 0.5 TO 2.5 ABOUT EACH LOWER-LEFT CORNER",
                   "MOVE AND COPY TAKE DX, DY; MIRROR TAKES TWO POINTS; ERASE NEEDS CONFIRM=TRUE"],
          nots=["STRETCH, ALIGN, ROTATE ABOUT THE OBJECT'S OWN CENTRE"], status="BUILT"),
 16: dict(title="016 - ARRAY", caption="ACAD_ADD_ARRAY (HANDLE, ROWS, COLS, DX, DY), BUILT FROM ACAD_TRANSFORM COPIES", sample="array",
          bullets=["RECTANGULAR ARRAY: ROWS AND COLUMNS, WITH DX AND DY BETWEEN COPIES",
                   "EACH COPY IS ONE TRANSFORM COPY; AT MOST 500 COPIES"],
          nots=["POLAR ARRAY (NOT IN THE MCP YET)"], status="LIVE"),
 17: dict(title="017 - TRIM AND FILLET", caption="ACAD_FILLET_POLYLINE_CORNER, ACAD_FILLET_LINES, ACAD_TRIM_LINE", sample="gs:b13",
          bullets=["FILLET ROUNDS A CORNER OF A POLYLINE, OR OF TWO LINES, WITH AN ARC OF A GIVEN RADIUS",
                   "TRIM_LINE CUTS A LINE AT ITS CROSSING WITH ANOTHER LINE; THE SIDE YOU POINT AT IS KEPT"],
          nots=["TRIM, FILLET OF ARCS AND CIRCLES, EXTEND, BREAK AND CHAMFER (NOT IN THE MCP YET)"], status="LIVE"),
 18: dict(title="018 - BLOCKS", caption="ACAD_CREATE_BLOCK (NAME, HANDLES, BASE_POINT), ACAD_INSERT_BLOCK", sample="block",
          bullets=["CREATE_BLOCK TURNS DRAWN OBJECTS INTO ONE BLOCK; ERASE_ORIGINALS NEEDS CONFIRM",
                   "INSERT_BLOCK PLACES A COPY AT ANY POINT, WITH SCALE AND ROTATION"],
          nots=["DYNAMIC BLOCKS (PARAMETERS AND ACTIONS)"], status="LIVE"),
 19: dict(title="019 - TEXT STYLES", caption="ACAD_ADD_TEXT (STYLE, HEIGHT)", sample="textstyles",
          bullets=["TEXT STYLE SETS THE FONT AND HEIGHT RULES FOR A TEXT OBJECT",
                   "ACAD_ADD_TEXT(..., STYLE) USES A STYLE BY NAME: STANDARD OR ANNOTATIVE",
                   "ANNOTATIVE TEXT SCALES WITH ITS VIEWPORT, SO IT READS THE SAME AT ANY SCALE"],
          nots=["CREATE OR EDIT A TEXT STYLE (NOT IN THE MCP)"], status="BUILT"),
 20: dict(title="020 - TEXT LABELS AND LEADERS", caption="ACAD_ADD_TEXT, ACAD_ADD_MARKUP (KIND = LABEL, LEADER)", sample="gs:b11",
          bullets=["ACAD_ADD_TEXT: SINGLE-LINE TEXT, HEIGHTS IN INCHES (0.10 SMALL, 0.25 READS AT A GLANCE)",
                   "ACAD_ADD_MARKUP(KIND='LABEL'): RED TEXT AT A POINT", "KIND='LEADER': AN ARROW FROM THE OBJECT TO THE TEXT"],
          nots=["PLAIN ASCII ONLY IN STANDARD: NO CHECK MARKS, ARROWS OR DEGREE SIGNS"], status="BUILT"),
 21: dict(title="021 - DIMENSION STYLES", caption="ACAD_ADD_MARKUP (KIND = DIMENSION), ACAD_ADD_LINE", sample="gs:b10",
          bullets=["DIMENSION MEASURES A LINE NAMED BY ITS HANDLE", "ACAD_ADD_MARKUP(KIND='DIMENSION', TARGET_HANDLE=...)",
                   "AUTOCAD DOES THE MEASURING; MARKUPS ARE RED"],
          nots=["DIMENSION STYLES (SCALE, ARROWS, TEXT PLACEMENT)", "ANGLED, RADIUS AND DIAMETER DIMENSIONS"], status="LIVE"),
 22: dict(title="022 - PDF UNDERLAY", caption="ACAD_ATTACH_PDF (PATH, POINT, WIDTH_IN)", sample="gs:b16",
          bullets=["PLACES A PDF UNDER THE DRAWING, WIDTH SET, SHOWING ITS FIRST PAGE",
                   "A FILE OUTSIDE THE PROJECT FOLDER NEEDS CONFIRM; THE PDF IS NOT REDRAWN"],
          nots=["PAGE CHOICE, CLIP AND SCALE (NOT IN THE MCP YET)"], status="LIVE"),
 23: dict(title="023 - IMAGE UNDERLAY", caption="ACAD_ATTACH_IMAGE (PATH, POINT, WIDTH_IN)", sample="gs:b18",
          bullets=["PLACES A PNG OR JPG UNDER THE DRAWING; WIDTH IS SET, HEIGHT FOLLOWS THE PICTURE",
                   "TRACE OVER IT AT A KNOWN SCALE, THEN USE THE MCP ON WHAT YOU DRAW"],
          nots=["IMAGE CLIP AND EDITING (NOT IN THE MCP YET)"], status="LIVE"),
 24: dict(title="024 - XREFS", caption="ACAD_ATTACH_XREF (PATH, POINT, NAME)", sample="xref",
          bullets=["AN XREF LINKS ANOTHER .DWG; IT SHOWS THAT FILE AS IT IS NOW",
                   "THE PATH MUST BE A .DWG; A FILE OUTSIDE THE PROJECT NEEDS CONFIRM"],
          nots=["RELOAD, BIND, DETACH AND OVERLAY (NOT IN THE MCP YET)"], status="LIVE"),
 25: dict(title="025 - LAYER STATE MANAGER", caption="ACAD_SET_LAYER (FROZEN, ON, LOCKED, MAKE_CURRENT)", sample="gs:b14",
          bullets=["ACAD_SET_LAYER(NAME, FROZEN=TRUE) HIDES EVERY OBJECT ON THE LAYER, IN MODEL AND ALL VIEWPORTS",
                   "FROZEN OBJECTS DO NOT PLOT; FROZEN=FALSE BRINGS THEM BACK",
                   "THE CURRENT LAYER CANNOT BE FROZEN: MAKE ANOTHER LAYER CURRENT FIRST"],
          nots=["SAVE AND RESTORE A LAYER STATE", "LAYER FILTERS"], status="BUILT"),
 26: dict(title="026 - HATCHES", caption="ACAD_ADD_HATCH, ACAD_ADD_ASSOCIATIVE_HATCH (BOUNDARY_HANDLE, PATTERN, SCALE, ANGLE_DEG)", sample="gs:b06",
          bullets=["ACAD_ADD_HATCH FILLS A CLOSED POLYLINE; PATTERN IS SOLID OR AN AUTOCAD NAME SUCH AS ANSI31",
                   "THE ASSOCIATIVE HATCH IS LINKED TO ITS BOUNDARY; ITS EXTENTS ARE READ BACK",
                   "A PATTERN THE DRAWING CANNOT LOAD IS REPORTED AS FAILED; THE REST STILL DRAW"],
          nots=["FOLLOWING A MOVED BOUNDARY: NOT YET CHECKED LIVE", "HATCH ISLANDS, GRADIENT AND HATCH EDITING"], status="BUILT"),
 27: dict(title="027 - TABLES", caption="ACAD_ADD_TABLE (POINT, ROWS, COLS, VALUES)", sample="table",
          bullets=["A REAL AUTOCAD TABLE: ROWS, COLUMNS AND TEXT IN EACH CELL",
                   "READ IT BACK WITH ACAD_LIST_ENTITIES AND ACAD_GET_GEOMETRY"],
          nots=["TABLE STYLES AND MERGED CELLS (NOT IN THE MCP YET)"], status="LIVE"),
 28: dict(title="028 - LAYOUTS", caption="ACAD_LIST_LAYOUTS, ACAD_CREATE_LAYOUT (NAME, PAPER, WIDTH_IN, HEIGHT_IN)", sample="gs:b20",
          bullets=["ACAD_CREATE_LAYOUT(NAME, PAPER, WIDTH_IN, HEIGHT_IN, LANDSCAPE, MAKE_CURRENT)",
                   "PAPER: 24X36, 30X42, LETTER, TABLOID OR CUSTOM; LANDSCAPE=TRUE LAYS THE LONG SIDE ACROSS",
                   "THE NEW LAYOUT BECOMES CURRENT"],
          nots=["PAPER MUST EXIST IN THE DWG TO PDF PLOTTER; THE ERROR LISTS WHAT DOES"], status="LIVE"),
 29: dict(title="029 - VIEWPORTS AND SCALES", caption="ACAD_ADD_VIEWPORT (LAYOUT, CENTER_IN, WIDTH_IN, HEIGHT_IN, SCALE_FACTOR)", sample="gs:b22",
          bullets=["SCALE_FACTOR IS DRAWING UNITS PER PAPER INCH: 1 IS 1:1 (FULL SIZE)", "48 IS 1/4 IN = 1 FT; 96 IS 1/8 IN = 1 FT",
                   "THE VIEWPORT SHOWS MODEL_CENTER IN ITS MIDDLE"],
          nots=[], status="LIVE"),
 30: dict(title="030 - SHEET SET MANAGER", caption="ACAD_BUILD_SHEET (FRAME AND TITLE BLOCK); SHEET SET: NONE YET", sample="gs:b23",
          bullets=["ACAD_BUILD_SHEET DRAWS THE FRAME, TITLE BLOCK, NOTES COLUMN AND MAIN VIEWPORT", "TITLE TEXT IS KEPT SHORT SO IT FITS ITS BOX"],
          nots=["SHEET SET MANAGER (A LIST OF SHEETS AND THEIR PROPERTIES)"], status="NOT IN MCP YET"),
 31: dict(title="031 - XREF - TITLE BLOCK", caption="ACAD_ATTACH_XREF (A TITLE BLOCK FILE), SAME METHOD AS 024", sample="xref2",
          bullets=["THE XREF STAYS LINKED TO ITS FILE; A COPY OF ONE BLOCK DOES NOT (SEE 018)",
                   "A SECOND XREF OF THE SAME FILE USES ITS OWN NAME; BIND IT WITH ACAD_BIND_XREF (SEE 048)"],
          nots=["RELOAD, BIND, DETACH AND OVERLAY (NOT IN THE MCP YET)"], status="LIVE"),
 32: dict(title="032 - KEYNOTES AND LEGENDS", caption="ACAD_ADD_SHEET_TEXT (NOTES AND VERSION LOG)", sample="gs:b24",
          bullets=["ACAD_ADD_SHEET_TEXT WRITES NOTES AND THE VERSION LOG ON PAPER", "UP TO 20 VERSION LINES, NEWEST FIRST"],
          nots=["KEYNOTE AND LEGEND SYMBOLS"], status="BUILT"),
 33: dict(title="033 - PAGE SETUP MANAGER", caption="ACAD_LAYOUT_INFO (NAME)", sample="gs:b21",
          bullets=["ACAD_LAYOUT_INFO(NAME) REPORTS PAPER SIZE, UNITS, ROTATION, PLOT SCALE, PLOTTER AND MEDIA",
                   "CHECK IT BEFORE PLOTTING, SO A SHEET DOES NOT PRINT AT THE WRONG SIZE"],
          nots=["PAGE SETUP EDITING (CHANGING THE SETTINGS)"], status="LIVE"),
 34: dict(title="034 - SHEET OUTLINES IN MODEL SPACE", caption="ACAD_ADD_SHEET_OUTLINE (NAME, X_IN, Y_IN, WIDTH_IN, HEIGHT_IN)", sample="gs:b25",
          bullets=["ACAD_ADD_SHEET_OUTLINE DRAWS A RECTANGLE THE SIZE OF A SHEET'S MODEL AREA", "IT SITS ON A LAYER THAT DOES NOT PLOT"],
          nots=[], status="BUILT"),
 35: dict(title="035 - HEADLESS PRINTING", caption="ACAD_EXPORT_SHEET_PDF (PATH, SPACE, LAYOUT, TITLE, RUN_LABEL)", sample="gs:b27",
          bullets=["ACAD_EXPORT_SHEET_PDF DRAWS THE DRAWING ONTO AN 8.5 X 11 REVIEW SHEET",
                   "IT IS A REVIEW SKETCH; THE REAL SHEET IS THE LAYOUT PLOT (CELL 036)"],
          nots=[], status="BUILT"),
 36: dict(title="036 - PLOT - DWG TO PDF", caption="ACAD_PLOT_PDF (LAYOUT, PATH)", sample="gs:b26",
          bullets=["ACAD_PLOT_PDF PLOTS A LAYOUT THROUGH AUTOCAD'S OWN PLOT ENGINE AT ITS PAPER SIZE",
                   "LANDSCAPE, 100%; CHECK THE PDF PAGE SIZE AFTER EACH PLOT",
                   "DO NOT START A SECOND PLOT UNTIL THE FIRST IS DONE"],
          nots=[], status="FIXED", fixed_text="FIXED IN V1.14 - VERIFY THE PDF SIZE"),
 37: dict(title="037 - STATUS OF OTHER COMMANDS", caption="ACAD_PING, ACAD_STATUS, ACAD_DIAGNOSTICS, ACAD_LIST_LAYERS, ACAD_LIST_LAYOUTS,\\PACAD_COUNT_ENTITIES, ACAD_GET_EXTENTS, ACAD_LIST_BLOCKS, ACAD_LIST_LIBRARY, ACAD_PLOT_PDF", sample="table037", bullets=[], nots=[],
          status="LIVE", special="commands"),
 38: dict(title="038 - WISHLIST PLANNING", caption="NO TOOL YET (SEE 005 AND TODO.MD)", sample=None, bullets=[], nots=[],
          status="TO BE ADDRESSED", status_date="11/25/26", special="research"),
 39: dict(title="039 - QC CHECK - THIS FILE", caption="ACAD_GET_EXTENTS, ACAD_LIST_ENTITIES, ACAD_COUNT_ENTITIES, ACAD_GET_GEOMETRY", sample="gs:b09",
          bullets=["MAJOR: FARAWAY OBJECTS (CHECK THE EXTENTS)",
                   "MAJOR: ODD SKEWED LINES",
                   "MAJOR: DUPLICATE OBJECTS - YES, BORDER OUTLINES TO BE FIXED",
                   "MINOR: ALL MULTI-LINE TEXT (NO EXPLODED TEXT)",
                   "MINOR: ALL OBJECTS BY LAYER (NO OVERRIDES)",
                   "MINOR: LAYERS - DO THEY FOLLOW TYPICAL CAD CONVENTION? IF NOT RENAME"],
          nots=[], status="BUILT"),
 44: dict(title="044 - STATUS CHECK", caption="ACAD_STATUS, ACAD_COUNT_ENTITIES, MODEL VIEW SNAPSHOT", sample="snapshot", bullets=[], nots=[],
          status="LIVE"),
 45: dict(title="045 - SANITY CHECK", caption="ACAD_STATUS, ACAD_DIAGNOSTICS; READ AT BUILD TIME FOR THE RUNNING AUTOCAD", sample=None,
          bullets=[], nots=[], status="BUILT", status_date="11/25/26", special="sanity"),
}
for _n in (40, 41, 42, 43):
    CELLS[_n] = None  # unused (reserved for others, see the change list)

# Sheet 5 grid: 037 left column, 038 top middle, 044 bottom middle, 039 top right, 045 bottom right
POS5 = {37: (0, 0), 38: (1, 0), 44: (1, 2), 39: (2, 0), 45: (2, 2)}

# Sheet 6 (round 5): the new tools. Cells 046 to 054 in reading order; cells 049 to 054 are reserved for later.
CELLS[46] = dict(title="046 - MATCH PROPERTIES", caption="ACAD_MATCH_PROPERTIES (SOURCE_HANDLE, TARGET_HANDLES)", sample="match",
                 bullets=["COPIES COLOUR, LAYER, LINETYPE, LINEWEIGHT AND LINETYPE SCALE FROM ONE OBJECT",
                          "USE IT TO MAKE SEVERAL OBJECTS MATCH ONE MODEL OBJECT"],
                 nots=["MATCH ON TEXT AND DIMENSIONS (NOT IN THE MCP YET)"], status="LIVE")
CELLS[47] = dict(title="047 - NO-PLOT LAYERS", caption="ACAD_SET_LAYER_PLOT (LAYER, PLOTTABLE)", sample="noplot",
                 bullets=["NO-PLOT: THE OBJECTS STAY ON SCREEN AND IN THE DWG, BUT DO NOT PRINT",
                          "THE PDF SHOWS ONLY THE PLOTTABLE LAYERS"],
                 nots=["PLOT STYLES AND LAYER FILTERS (NOT IN THE MCP YET)"], status="LIVE")
CELLS[48] = dict(title="048 - BIND XREF", caption="ACAD_BIND_XREF (NAME, INSERT, CONFIRM)", sample="bind",
                 bullets=["BINDS AN ATTACHED XREF INTO THIS DRAWING, SO IT BECOMES PART OF IT",
                          "CONFIRM IS REQUIRED: A BIND CANNOT BE UNDONE FROM THE MCP"],
                 nots=["THE INSERT OPTION AND BINDING ALL XREFS AT ONCE (NOT IN THE MCP YET)"], status="LIVE")
for _n in range(49, 55):
    CELLS[_n] = None  # reserved for later sheet 6 cells




# ---------------------------------------------------------------- sheet 7 (round 14): the geometry, dimension,
# hatch, block and xref tools added since V1. Samples are live tool calls (guide_samples.py). Status is BUILT until
# the sample has been checked on the render; set LIVE in the override block below once it is.
CELLS[55] = dict(title="055 - TRIM ARC", caption="ACAD_ADD_ARC, ACAD_TRIM_ARC (ARC AND LINE)", sample="g:arc_trim",
                 bullets=["A TRUE ARC IS AN ARC ENTITY (NOT A POLYLINE); TRIM KEEPS THE SIDE YOU POINT AT",
                          "THE LINE MUST CROSS THE ARC ONCE"], nots=["ARC TO ARC TRIM (NOT IN THE MCP YET)"], status="BUILT")
CELLS[56] = dict(title="056 - FILLET LINE AND ARC", caption="ACAD_FILLET_LINE_ARC (LINE, ARC, RADIUS, KEEP_POINT)", sample="g:fillet_la",
                 bullets=["ROUNDS THE CORNER OF A LINE AND AN ARC WITH AN ARC OF THE GIVEN RADIUS",
                          "KEEP_POINT CHOOSES WHICH OF THE POSSIBLE FILLETS; CIRCLES MUST BE ARCS FIRST"],
                 nots=["FILLET OF A CIRCLE WITHOUT TRIMMING IT FIRST"], status="BUILT")
CELLS[57] = dict(title="057 - FILLET TWO ARCS", caption="ACAD_FILLET_ARC_ARC (ARC, ARC, RADIUS, KEEP_POINT)", sample="g:fillet_aa",
                 bullets=["ROUNDS THE GAP BETWEEN TWO ARCS, ON THE SIDE OF KEEP_POINT",
                          "THE TANGENT POINTS ARE WORKED OUT FROM THE CIRCLES"], nots=["FILLET WITH A MOVING PATH (NOT IN THE MCP YET)"], status="BUILT")
CELLS[58] = dict(title="058 - TRIM CIRCLE", caption="ACAD_TRIM_CIRCLE (CIRCLE, LINE, KEEP_POINT)", sample="g:circle_trim",
                 bullets=["A CIRCLE CROSSED TWICE BY A LINE BECOMES AN ARC ON THE KEEP_POINT SIDE",
                          "THE CIRCLE IS REPLACED: IT IS ERASED AND AN ARC TAKES ITS PLACE"], nots=["TRIM OF A CIRCLE BY AN ARC (NOT IN THE MCP YET)"], status="BUILT")
CELLS[59] = dict(title="059 - DIMENSIONS", caption="ACAD_ADD_MARKUP (DIMENSION), ACAD_ADD_RADIAL_DIMENSION, ACAD_ADD_DIAMETER_DIMENSION", sample="g:dims",
                 bullets=["ALIGNED, RADIAL (R), DIAMETER (DIA) AND ANGLED DIMENSIONS ARE MEASURED BY AUTOCAD",
                          "ACAD_SET_DIMENSION_TEXT SETS THE TEXT; '<>' KEEPS THE MEASURED VALUE"],
                 nots=["DIMENSION STYLES, TOLERANCES (NOT IN THE MCP YET)"], status="BUILT")
CELLS[60] = dict(title="060 - EXTEND, BREAK, CHAMFER", caption="ACAD_EXTEND_LINE, ACAD_BREAK_LINE, ACAD_CHAMFER_LINES", sample="g:ext_brk_ch",
                 bullets=["EXTEND MOVES A LINE'S NEAR END TO A BOUNDARY LINE; BREAK REMOVES A PART BETWEEN TWO POINTS",
                          "CHAMFER CUTS A CORNER BACK BY TWO DISTANCES AND JOINS THE CUTS"],
                 nots=["EXTEND AND BREAK OF ARCS AND CIRCLES (NOT IN THE MCP YET)"], status="BUILT")
CELLS[61] = dict(title="061 - HATCH ISLANDS AND FOLLOW", caption="ACAD_ADD_ASSOCIATIVE_HATCH (ISLAND_HANDLES), ACAD_REFRESH_HATCH", sample="g:hatch_islands",
                 bullets=["AN ASSOCIATIVE HATCH IS LINKED TO ITS BOUNDARY; ISLANDS ARE INNER BOUNDARIES NOT HATCHED",
                          "AFTER A BOUNDARY MOVES, REFRESH THE HATCH AND CHECK ITS EXTENTS"],
                 nots=["GRADIENT AND HATCH EDITING (NOT IN THE MCP YET)"], status="BUILT")
CELLS[62] = dict(title="062 - BLOCK REDEFINE", caption="ACAD_CREATE_BLOCK, ACAD_REDEFINE_BLOCK (NAME, HANDLES, BASE_POINT, CONFIRM)", sample="g:block_redef",
                 bullets=["REDEFINE REPLACES WHAT EVERY INSERT OF A BLOCK SHOWS; THE INSERTS UPDATE",
                          "NEEDS CONFIRM: IT IS NOT UNDONE FROM THE MCP"], nots=["ATTRIBUTE DEFINITIONS ARE KEPT, NOT REDRAWN (NOT SHOWN)"], status="BUILT")
CELLS[63] = dict(title="063 - XREF RELOAD AND DETACH", caption="ACAD_ATTACH_XREF, ACAD_RELOAD_XREF, ACAD_DETACH_XREF (CONFIRM)", sample="g:xref_reload",
                 bullets=["RELOAD READS THE LINKED FILE AGAIN; DETACH REMOVES THE XREF FROM THIS DRAWING",
                          "DETACH AND BIND NEED CONFIRM; THE FILE ITSELF IS NOT TOUCHED"], nots=["ATTACH OVERLAY AND PATH FIXES (NOT IN THE MCP YET)"], status="BUILT")

# Status comes from the review (round 15): BUILT until a review sets LIVE, REVIEW or PROBLEMATIC in guide_review.json.
# The review is done after a build and a render check; the next build shows it.
import json as _json
from pathlib import Path as _Path
_REVIEW_FILE = _Path(__file__).resolve().parent / "guide_review.json"
if _REVIEW_FILE.exists():
    for _k, _s in _json.loads(_REVIEW_FILE.read_text(encoding="utf-8-sig")).get("cells", {}).items():
        if CELLS.get(int(_k)):
            CELLS[int(_k)]["status"] = _s
# Per-sheet version log (round 14): only the versions that changed that sheet, shown on that sheet.
VERSION_LOG = {
    1: ["V2.10  003 labels drawn once; bullets escape backslashes", "V2.10  005 list shortened",
        "V2.13  Defpoints per cell (lower right, as in v5)", "V2.19  six sheets"],
    2: ["V2.12  016 array sample; 018 block sample", "V2.14  016 polar ring added",
        "V2.22  013 and 014 checked LIVE", "V2.22  017 fillet and trim text"],
    3: ["V2.12  024 xref sample; 027 table sample", "V2.17  027 table header fixed",
        "V2.18  022 and 023 LIVE; 026 BUILT", "V2.23  cell 005 list readable"],
    4: ["V2.11  OF 5 clear of the divider", "V2.14  sheet 6 added to the set",
        "V2.23  cell 035 picture (headless print)", "V2.24  034 labels above the sheet; 036 paper text"],
    5: ["V2.10  037 table rows fitted", "V2.20  invalid (cells went to another drawing)",
        "V2.21  cell 005 list from todo.md", "V3.01  038 status; 039 QC list; sheet outlines on G-CELL-BORDER-NPLT",
        "V3.02  guide named SHIMMYCAD MCP GUIDE; files SHIMMYCAD_MCP_GUIDE_V3.nn"],
    6: ["V2.14  sheet 6 added (cells 046-048)", "V2.15  samples moved up clear of the text",
        "V2.22  match properties and no-plot checked"],
    7: ["V2.25  sheet 7 added (cells 055-063)"],
}

