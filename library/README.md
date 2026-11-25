# Block library

Drawings here are blocks Claude can import into a drawing (`acad_import_block`).

- `.dwg` files are gitignored. Keep real or client blocks out of git.
- Make the synthetic test set (script archived in `archive/trees_and_block_experiments/`, not part of the active tools): `python archive/trees_and_block_experiments/make_sample_blocks.py`, then open `synthetic_blocks.dxf` in AutoCAD 2027 and Save As `synthetic_blocks.dwg` in this folder.
- Blocks in the synthetic set:
  - `SYN_TITLE`: attributes `SHEET`, `PROJECT`, `REV` (editable) and `DRAWN_BY` (constant, fixed at SYNTHETIC)
  - `SYN_DOOR_TAG`: attribute `TAG`
  - `SYN_NORTH`: no attributes
- Tree blocks (generated, gitignored): `TREE_<ID>_ELEV.dxf`, built by `archive/trees_and_block_experiments/build_tree_library.py` from `archive/trees_and_block_experiments/research_trees/trees.json`. Each has two layers: `TREE-PERIM` (0.50 mm, the outside) and `TREE-INTERIOR` (0.18 mm, branches and foliage). Save each as DWG in AutoCAD to import.
- The photo tree `TREE_EUCALYPTUS_PHOTO_ELEV` has a known notch on the lower right branch, where the building's dark stripe crosses it.
