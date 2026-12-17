"""
Role-aware health for CA members of a Pacemaker active/passive pair.

Pacemaker runs puppetserver only on the promoted node, so the standby has
nothing listening on :8140 and its HTTP probe always fails. A failed probe on
its own therefore says nothing about a CA member; this module reads the
member's cluster (``pcs status``) to decide whether it is the active node, a
healthy standby, or really down.

States:

* ``active``  — serving: puppetserver answers on :8140.
* ``standby`` — online in Pacemaker, not running puppetserver, and another
  node of the same cluster is. Counted as OK everywhere.
* ``failed``  — anything an operator must look at.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional

ACTIVE = "active"
STANDBY = "standby"
FAILED = "failed"

_UP_STATES = {"online", "standby", "maintenance"}
_DOWN_STATES = {"offline", "unclean"}
_SERVING_STATES = {"Started", "Promoted"}


def _short(name: str) -> str:
    return name.split(".", 1)[0].lower()


def same_host(fqdn: str, pcs_node: str) -> bool:
    """Match a configured FQDN to a Pacemaker node name (which may be short)."""
    a, b = (fqdn or "").lower(), (pcs_node or "").lower()
    if not a or not b:
        return False
    if a == b:
        return True
    if "." not in b:
        return _short(a) == b
    if "." not in a:
        return _short(b) == a
    return False


def pcs_node_for(fqdn: str, pcs: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    for n in (pcs or {}).get("nodes") or []:
        if same_host(fqdn, n.get("name") or ""):
            return n
    return None


def members_in_cluster(candidates: Iterable[str], pcs: Optional[Dict[str, Any]]) -> List[str]:
    return [c for c in candidates if pcs_node_for(c, pcs) is not None]


def active_nodes(pcs: Optional[Dict[str, Any]]) -> List[str]:
    """Nodes where Pacemaker runs puppetserver.

    Falls back to the VIP / promoted node when the cluster has no resource
    named for puppetserver (e.g. a CA service managed outside the group).
    """
    pcs = pcs or {}
    has_resource = False
    nodes: List[str] = []
    for r in pcs.get("resources") or []:
        blob = f"{r.get('name') or ''} {r.get('agent') or ''}".lower()
        if "puppetserver" not in blob:
            continue
        has_resource = True
        if r.get("state") in _SERVING_STATES and r.get("node") and r["node"] not in nodes:
            nodes.append(r["node"])
    if has_resource:
        return nodes
    fallback = pcs.get("vip_node") or pcs.get("primary_node")
    return [fallback] if fallback else []


def _cluster_label(cluster: Dict[str, Any]) -> str:
    pcs = cluster.get("pcs") or {}
    return pcs.get("cluster_name") or cluster.get("site") or "this cluster"


def cluster_for(fqdn: str, clusters: Iterable[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    for c in clusters or []:
        if any((m or "").lower() == (fqdn or "").lower() for m in c.get("members") or []):
            return c
    return None


def classify_ca_member(row: Dict[str, Any], cluster: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Fields to merge into a ``probe_ca`` row: ``state``, ``state_detail`` and HA context."""
    fqdn = row.get("fqdn") or ""
    probe_ok = bool(row.get("probe_healthy", row.get("healthy")))
    probe_err = row.get("error") or "Puppet Server did not answer on :8140"
    out: Dict[str, Any] = {
        "ha_known": False,
        "ha_role": None,
        "ha_cluster": None,
        "pacemaker_state": None,
        "active_nodes": [],
    }

    pcs = (cluster or {}).get("pcs") or {}
    node = pcs_node_for(fqdn, pcs) if pcs.get("parsed") else None
    if node is None:
        if probe_ok:
            out.update(state=ACTIVE, state_detail="Puppet Server running")
        elif cluster is not None and pcs.get("parsed"):
            out.update(
                state=FAILED,
                state_detail=f"{probe_err}. Not listed as a node in Pacemaker cluster "
                f"{_cluster_label(cluster)}.",
            )
        else:
            out.update(
                state=FAILED,
                state_detail=f"{probe_err}. No Pacemaker status for this node's cluster, "
                "so it is not known whether this is an HA standby.",
            )
        return out

    label = _cluster_label(cluster or {})
    actives = active_nodes(pcs)
    is_active = any(same_host(fqdn, a) for a in actives)
    nstate = (node.get("state") or "unknown").lower()
    out.update(
        ha_known=True,
        ha_cluster=label,
        pacemaker_state=nstate,
        active_nodes=actives,
        ha_role=ACTIVE if is_active else STANDBY,
    )

    if nstate in _DOWN_STATES:
        detail = f"{nstate.upper()} in Pacemaker (cluster {label})"
        if not probe_ok:
            detail += f"; {probe_err}"
        out.update(state=FAILED, state_detail=detail)
    elif is_active:
        if probe_ok:
            out.update(state=ACTIVE, state_detail="Active (Pacemaker) — puppetserver running")
        else:
            out.update(
                state=FAILED,
                state_detail=f"Active node (Pacemaker), but Puppet Server is not answering: {probe_err}",
            )
    elif probe_ok:
        out.update(state=ACTIVE, state_detail="Puppet Server running (not the Pacemaker active node)")
    elif not actives:
        out.update(
            state=FAILED,
            state_detail=f"Standby, but no node in cluster {label} is running puppetserver",
        )
    elif nstate in _UP_STATES:
        detail = f"Standby (Pacemaker) — puppetserver active on {', '.join(actives)}"
        if nstate != "online":
            detail += f" (node is in Pacemaker {nstate} mode)"
        out.update(state=STANDBY, state_detail=detail)
    else:
        out.update(
            state=FAILED,
            state_detail=f"Pacemaker reports this node as {nstate}; {probe_err}",
        )
    return out


def apply_ca_states(rows: List[Dict[str, Any]], clusters: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Annotate ``probe_ca`` rows in place.

    ``probe_healthy`` keeps the raw HTTP result; ``healthy`` becomes "not failed"
    so every consumer that reads ``healthy`` treats a standby as OK.
    """
    for row in rows:
        row.setdefault("probe_healthy", bool(row.get("healthy")))
        row.update(classify_ca_member(row, cluster_for(row.get("fqdn") or "", clusters)))
        row["healthy"] = row["state"] != FAILED
    return rows


def ca_state_counts(rows: Iterable[Dict[str, Any]]) -> Dict[str, int]:
    counts = {ACTIVE: 0, STANDBY: 0, FAILED: 0}
    for r in rows:
        counts[r.get("state") or (ACTIVE if r.get("healthy") else FAILED)] += 1
    return counts
