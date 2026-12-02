"""R1 (V3): ONE shared semantic context, not only a shared kernel.

V2 shared `resolve_observations` but each caller passed its own `target_of`: the store mapped a
related id to the current revision of its lineage, the desk looked the id up in its frame. When a
REPEAT/RESTATEMENT pointed at a superseded extraction revision the two paths disagreed (H11).

`LineageIndex` is the identity map of the store AS OF a cut (version id -> lineage, for versions
known at the cut). Every reader resolves through the same pair:
  * observations  = the head (latest revision known at the cut) of each lineage present in the
                    frame being read, and
  * target_of(id) = the head of the lineage of `id` IN THAT SAME FRAME.
The frame may be a transformed view (a confuser alternative): targets are then read from the
transformed frame itself, never from the untransformed store value nor from a later revision.
The kernel additionally refuses a target whose economic key differs from the observation's.
"""
from .facts_v2 import ts


class LineageIndex:
    def __init__(self, store, at, *, require_recorded=True):
        cut = ts(at)
        self.store, self.at, self.require_recorded = store, at, require_recorded
        self.lineage, self.rank = {}, {}
        for lin in store.heads:
            for n, v in enumerate(store.lineage_history(lin)):
                if ts(v.times.available_at) <= cut and (not require_recorded or ts(v.times.recorded_at) <= cut):
                    self.lineage[v.version_id] = lin
                    self.rank[v.version_id] = n          # position in the revision chain

    def heads_in(self, frame):
        """lineage -> observation of `frame` that is the latest known revision of that lineage."""
        heads = {}
        for oid, o in frame.items():
            lin = self.lineage.get(oid)
            if lin is None:
                continue                                  # unknown at the cut, or not a stored version
            cur = heads.get(lin)
            if cur is None or self.rank[oid] > self.rank[cur[0]]:
                heads[lin] = (oid, o)
        return {lin: o for lin, (oid, o) in heads.items()}

    def context(self, frame):
        return SemanticContext(self, frame)


class SemanticContext:
    """Observations and targets of one frame under one index (the pair every path must use)."""

    def __init__(self, index, frame):
        self.index = index
        self.heads = index.heads_in(frame)

    def observations(self, select=lambda o: True):
        return [o for o in self.heads.values() if select(o)]

    def target_of(self, oid):
        lin = self.index.lineage.get(oid)
        return None if lin is None else self.heads.get(lin)
