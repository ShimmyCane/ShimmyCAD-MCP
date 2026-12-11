"""A tiny in-memory drawing that answers the bridge methods review mode uses. Synthetic: no AutoCAD, no real data."""

from __future__ import annotations


class SimDrawing:
    def __init__(self, path: str = "C:/Projects/Demo/Plan.dwg") -> None:
        self.path = path
        self.layers = {"0": {"frozen": False}, "A-WALL": {"frozen": False}}
        self.current = "0"
        self.entities: dict[str, dict] = {}
        self._next = 0x100
        self.no_delete_layer = False
        self.calls: list[str] = []

    def add(self, layer: str, lo, hi) -> str:
        h = f"{self._next:X}"
        self._next += 1
        self.entities[h] = {"layer": layer, "min": list(lo), "max": list(hi)}
        return h

    def __call__(self, method: str, params=None):
        p = params or {}
        self.calls.append(method)
        if method == "get_status":
            return {"active_path": self.path}
        if method == "list_layers":
            return {"layers": [{"name": n, **v} for n, v in self.layers.items()]}
        if method == "create_layer":
            self.layers.setdefault(p["name"], {"frozen": False})
            return {"name": p["name"]}
        if method == "set_layer":
            if p.get("frozen") and p["name"] == self.current:
                raise RuntimeError("Cannot freeze the current layer")
            if p.get("make_current"):
                self.current = p["name"]
            if "frozen" in p:
                self.layers[p["name"]]["frozen"] = p["frozen"]
            return {}
        if method == "delete_layer":
            if self.no_delete_layer:
                raise RuntimeError("unknown method delete_layer")
            name = p["name"]
            if any(e["layer"] == name for e in self.entities.values()):
                raise RuntimeError(f"Layer {name} is in use")
            self.layers.pop(name, None)
            return {}
        if method == "query_properties":
            return {"layer": self._ent(p["handle"])["layer"]}
        if method == "entity_extents":
            e = self._ent(p["handle"])
            return {"min": e["min"], "max": e["max"]}
        if method == "change_layer":
            self._ent(p["handle"])["layer"] = p["layer"]
            return {}
        if method == "transform_entity" and p["op"] in ("move", "rotate", "scale", "mirror"):
            e = self._ent(p["handle"])
            e["ops"] = e.get("ops", []) + [p["op"]]
            if p["op"] == "move":
                for k in ("min", "max"):
                    e[k] = [e[k][0] + p.get("dx", 0), e[k][1] + p.get("dy", 0)]
            return {"handle": p["handle"]}
        if method == "change_text":
            hits = [h for h, e in self.entities.items() if p["find"] in e.get("text", "")]
            items = [{"handle": h, "before": self.entities[h]["text"]} for h in hits]
            for h in hits:
                self.entities[h]["text"] = self.entities[h]["text"].replace(p["find"], p["replace"])
            return {"changed": len(hits), "layouts": {"Model": len(hits)}, "items": items}
        if method == "restore_text":
            self._ent(p["handle"])["text"] = p["text"]
            return {}
        if method == "get_attributes":
            return {"attributes": [{"tag": t, "value": v, "constant": False}
                                   for t, v in self._ent(p["handle"]).get("attrs", {}).items()]}
        if method == "set_attributes":
            self._ent(p["handle"]).setdefault("attrs", {}).update(p["values"])
            return {}
        if method == "transform_entity" and p["op"] == "erase":
            self._ent(p["handle"])
            del self.entities[p["handle"]]
            return {}
        if method == "add_polyline":
            xs = [v[0] for v in p["vertices"]]
            ys = [v[1] for v in p["vertices"]]
            return {"handle": self.add(p.get("layer", self.current), (min(xs), min(ys)), (max(xs), max(ys)))}
        if method == "convert_revision_cloud":
            src = self._ent(p["handle"])
            h = self.add(src["layer"], src["min"], src["max"])
            if p.get("erase_source"):
                del self.entities[p["handle"]]
            return {"handle": h}
        raise RuntimeError(f"SimDrawing: no method {method}")

    def _ent(self, h: str) -> dict:
        if h not in self.entities:
            raise RuntimeError(f"No entity {h}")
        return self.entities[h]
