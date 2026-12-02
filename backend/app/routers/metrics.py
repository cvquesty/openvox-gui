"""
Metrics API — Fleet visualization and analytics endpoints.

Provides aggregated data for the Metrics section:
  1. Fleet compliance & drift
  2. Resource change timeline (fleet-wide events)
  3. Fact distribution
  4. Catalog graph (resource dependencies)
  5. PuppetDB health
  6. Node status heatmap
  7. Environment comparison
  8. Class coverage
"""
import asyncio
import json
import logging
import time as _time
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from ..dependencies import require_role, READ_ROLES
from ..services.fleet_insights import distinct_node_rows, fact_tally_by_certname
from ..services.puppetdb import puppetdb_service
from ..services.puppetserver import puppetserver_service
from ..database import get_db
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


def jmx_scalar(val: Any) -> Optional[float]:
    """Jolokia gauges arrive as a number *or* ``{Value: n}`` / ``{Count: n}``."""
    if val is None:
        return None
    if isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, dict):
        for key in ("Value", "value", "Count", "Mean"):
            inner = val.get(key)
            if isinstance(inner, (int, float)) and not isinstance(inner, bool):
                return float(inner)
    return None

router = APIRouter(prefix="/api/insights", tags=["insights"])

_AUTH = require_role(*READ_ROLES)

# ─── Response cache (TTL-based) ──────────────────────────
_cache: Dict[str, Any] = {}
_cache_ts: Dict[str, float] = {}
# 15s is at or below the common UI refresh options (5–30s, default ~30s)
# so polls usually see a new snapshot instead of a frozen chart.
_CACHE_TTL = 15  # seconds

def _get_cached(key: str) -> Any:
    if key in _cache and (_time.time() - _cache_ts.get(key, 0)) < _CACHE_TTL:
        return _cache[key]
    return None

def _set_cached(key: str, value: Any):
    _cache[key] = value
    _cache_ts[key] = _time.time()


# ─── 1. Fleet Compliance & Drift ──────────────────────────

@router.get("/scopes")
async def get_metric_scopes(_user: str = Depends(_AUTH)):
    """List metric scopes: all live fleet, REGEX packs, and location facts."""
    from ..services.fleet_scope import list_scopes

    return await list_scopes()


@router.get("/compliance")
async def get_compliance(
    hours: float = Query(24, ge=0.25, le=168, description="Lookback window in hours (fractional OK, e.g. 6.5)"),
    scope: Optional[str] = Query(
        "all",
        description="Scope id: all | location:ATLC | pack:compilers | custom",
    ),
    location: Optional[str] = Query(None, description="Filter by location fact"),
    certname_re: Optional[str] = Query(None, description="Certname REGEX filter"),
    certnames: Optional[str] = Query(
        None, description="Comma-separated certnames (for scope=custom)"
    ),
    _user: str = Depends(_AUTH),
):
    """Fleet compliance for a host scope (live fleet + location / REGEX)."""
    from ..services.fleet_insights import compute_trends
    from ..services.fleet_scope import (
        filter_nodes_by_scope,
        filter_reports_by_scope,
        resolve_scope,
    )

    hours_key = round(float(hours), 4)
    cn_list = [c.strip() for c in (certnames or "").split(",") if c.strip()]
    cache_key = (
        f"compliance_v4parity_{hours_key}_{scope or 'all'}_"
        f"{location or ''}_{certname_re or ''}_{','.join(sorted(cn_list))}"
    )
    cached = _get_cached(cache_key)
    if cached is not None:
        return cached

    try:
        scope_result = await resolve_scope(
            scope=scope,
            location=location,
            certname_re=certname_re,
            certnames=cn_list or None,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    # Prefer live fleet membership, then restrict to scope.
    # Monitoring "Failed" is the newest OpenVoxDB report status (same
    # as Overview / Node Detail), not "any fail in the lookback window."
    from ..services.fleet_insights import partition_display_nodes

    try:
        all_nodes = await puppetdb_service.get_live_nodes()
    except Exception:
        all_nodes = await puppetdb_service.get_nodes()
    nodes = distinct_node_rows(filter_nodes_by_scope(all_nodes, scope_result))
    parts = partition_display_nodes(nodes)
    compliant = parts["compliant"]
    drifted = parts["drifted"]
    failed = parts["failed"]
    noop = parts["noop"]
    unreported = parts["unreported"]

    # Rolling census trend for this scope (sum of series ≈ scoped fleet size)
    since = (datetime.now(timezone.utc) - timedelta(hours=float(hours))).isoformat()
    try:
        reports = await puppetdb_service.get_reports_lean(
            query=f'[">", "receive_time", "{since}"]',
            limit=10000,
        )
        reports = filter_reports_by_scope(reports, scope_result)
        # compute_trends expects ascending apply order via bucket sort
        trend_raw = compute_trends(nodes, reports)
        # Map node-status keys to compliance chart keys for the area chart.
        # drifted/compliant come from the same partition rule as the census
        # (corrective and not failed → drifted; unchanged/changed otherwise
        # → compliant), not a last-bucket-only overlay.
        trend = []
        for row in trend_raw:
            unchanged = row.get("unchanged") or 0
            changed = row.get("changed") or 0
            # Hourly chart count. The census list `compliant` stays a list
            # so the response can call len() on it after this loop.
            if row.get("compliant") is not None:
                bucket_compliant = row.get("compliant") or 0
            else:
                bucket_compliant = unchanged + changed
            trend.append({
                "timestamp": row.get("timestamp") or row.get("hour"),
                "compliant": bucket_compliant,
                "drifted": row.get("drifted") or 0,
                "failed": row.get("failed") or 0,
                "noop": row.get("noop") or 0,
                "unreported": row.get("unreported") or 0,
            })
        # Last bucket is *now*: do not leave replayed yesterday-failed
        # as the wallboard's current Failed count.
        if trend:
            trend[-1]["failed"] = len(failed)
            trend[-1]["compliant"] = len(compliant)
            trend[-1]["unreported"] = len(unreported)
            trend[-1]["noop"] = len(noop)
            trend[-1]["drifted"] = len(drifted)
    except Exception as e:
        logger.warning("compliance trend failed: %s", e)
        trend = []

    result = {
        "total": len(nodes),
        "compliant": len(compliant),
        "drifted": len(drifted),
        "failed": len(failed),
        "noop": len(noop),
        "unreported": len(unreported),
        "nodes": {
            "compliant": compliant,
            "drifted": drifted,
            "failed": failed,
            "noop": noop,
            "unreported": unreported,
        },
        "trend": trend,
        "scope": scope_result.as_dict(),
    }
    # Drop full certnames list from cache payload size for large fleets
    if result["scope"].get("total", 0) > 200:
        result["scope"]["certnames"] = []
    _set_cached(cache_key, result)
    return result


# ─── 3. Resource Change Timeline ──────────────────────────

@router.get("/events")
async def get_fleet_events(
    limit: int = Query(200, ge=1, le=2000),
    status: Optional[str] = Query(None, description="Filter: success, failure, noop, skipped"),
    _user: str = Depends(_AUTH),
):
    """Recent resource change events across the entire fleet."""
    query = None
    if status:
        query = f'["=" , "status" , "{status}"]'

    events = await puppetdb_service.get_events(query=query, limit=limit)

    return {
        "count": len(events),
        "events": [
            {
                "certname": e.get("certname"),
                "resource_type": e.get("resource_type"),
                "resource_title": e.get("resource_title"),
                "status": e.get("status"),
                "timestamp": e.get("timestamp"),
                "message": e.get("message"),
                "corrective_change": e.get("corrective_change", False),
                "old_value": e.get("old_value"),
                "new_value": e.get("new_value"),
            }
            for e in events
        ],
    }


# ─── 4. Fact Distribution ─────────────────────────────────

@router.get("/fact-distribution/{fact_path:path}")
async def get_fact_distribution(
    fact_path: str,
    _user: str = Depends(_AUTH),
):
    """Get value distribution for a fact across all nodes."""
    from .facts import get_nested_value

    parts = fact_path.split(".")
    base_fact = parts[0]
    nested_path = ".".join(parts[1:]) if len(parts) > 1 else None

    facts = await puppetdb_service.get_facts(fact_name=base_fact)

    normalized: List[Dict[str, Any]] = []
    for f in facts:
        value = f.get("value")
        if nested_path:
            value = get_nested_value(value, nested_path)
            if value is None:
                continue
        normalized.append({"certname": f.get("certname"), "value": value})
    # One value per certname. Summing fact documents double-counts a node
    # that PuppetDB returned twice.
    node_values = fact_tally_by_certname(normalized)
    counts: Counter = Counter(node_values.values())

    full_distribution = sorted(
        [{"value": k, "count": v} for k, v in counts.items()],
        key=lambda x: x["count"],
        reverse=True,
    )

    # Top 7 for pie chart + "Other" bucket
    top_n = 7
    if len(full_distribution) > top_n:
        top = full_distribution[:top_n]
        other_count = sum(d["count"] for d in full_distribution[top_n:])
        top.append({"value": "Other", "count": other_count})
        chart_distribution = top
    else:
        chart_distribution = full_distribution

    return {
        "fact": fact_path,
        "total_nodes": len(node_values),
        "unique_values": len(full_distribution),
        "distribution": full_distribution,
        "chart_distribution": chart_distribution,
    }


# ─── 4b. Fleet Fact Overview ───────────────────────────────

@router.get("/fact-overview")
async def get_fact_overview(_user: str = Depends(_AUTH)):
    """Auto-detect interesting facts and return distributions with outliers."""
    cached = _get_cached("fact_overview")
    if cached is not None:
        return cached

    from .facts import get_nested_value

    # Facts to analyze — common fleet-differentiating facts
    fact_paths = [
        "os.family", "os.name", "os.release.full", "kernelrelease",
        "processors.count", "memory.system.total", "networking.domain",
        "system_uptime.days", "virtual", "is_virtual",
        "os.architecture", "ruby.version", "aio_agent_build",
    ]

    results = []
    for fact_path in fact_paths:
        try:
            parts = fact_path.split(".")
            base_fact = parts[0]
            nested_path = ".".join(parts[1:]) if len(parts) > 1 else None

            facts = await puppetdb_service.get_facts(fact_name=base_fact)
            normalized: List[Dict[str, Any]] = []
            for f in facts:
                value = f.get("value")
                if nested_path:
                    value = get_nested_value(value, nested_path)
                    if value is None:
                        continue
                normalized.append({"certname": f.get("certname"), "value": value})
            node_values = fact_tally_by_certname(normalized)
            counts: Counter = Counter(node_values.values())

            if not counts:
                continue

            total = len(node_values)
            unique = len(counts)

            # Skip uniform facts (only 1 value = boring)
            if unique < 2:
                continue

            # Detect if values are numeric
            numeric_values = []
            for val_str, cnt in counts.items():
                try:
                    numeric_values.append(float(val_str))
                except (ValueError, TypeError):
                    numeric_values = []
                    break
            is_numeric = len(numeric_values) > 0

            # Sort by count descending
            sorted_dist = sorted(
                [{"value": k, "count": v} for k, v in counts.items()],
                key=lambda x: x["count"],
                reverse=True,
            )

            # Top 7 + Other for chart
            if len(sorted_dist) > 7:
                top = sorted_dist[:7]
                other_count = sum(d["count"] for d in sorted_dist[7:])
                top.append({"value": "Other", "count": other_count})
                chart_dist = top
            else:
                chart_dist = sorted_dist

            # Find outliers: values with <= 2 nodes
            outlier_list = [
                {"value": d["value"], "count": d["count"],
                 "nodes": [cn for cn, v in node_values.items() if v == d["value"]]}
                for d in sorted_dist if d["count"] <= 2 and d["value"] != "Other"
            ]
            # Sort outliers by value high-to-low (numeric-aware)
            try:
                outlier_list.sort(key=lambda x: float(x["value"]), reverse=True)
            except (ValueError, TypeError):
                outlier_list.sort(key=lambda x: x["value"], reverse=True)
            outliers = outlier_list[:10]

            # Interestingness score: more unique values + outliers = more interesting
            score = unique + len(outliers) * 2

            # Dominant value
            dominant = sorted_dist[0] if sorted_dist else None
            dominant_pct = round(dominant["count"] / total * 100, 1) if dominant else 0

            # For numeric facts, include per-node values for scatter plot
            scatter_data = []
            if is_numeric:
                scatter_data = sorted(
                    [{"certname": cn, "value": float(v)} for cn, v in node_values.items()],
                    key=lambda x: x["value"],
                    reverse=True,
                )

            results.append({
                "fact": fact_path,
                "total_nodes": total,
                "unique_values": unique,
                "score": score,
                "is_numeric": is_numeric,
                "dominant": dominant,
                "dominant_pct": dominant_pct,
                "chart_distribution": chart_dist,
                "distribution": sorted_dist[:20],
                "outliers": outliers,
                "scatter": scatter_data[:200] if is_numeric else [],
            })
        except Exception as e:
            logger.warning(f"Fact overview failed for {fact_path}: {e}")
            continue

    # Sort by interestingness
    results.sort(key=lambda x: x["score"], reverse=True)

    response = {"facts": results, "total_facts_analyzed": len(fact_paths)}
    _set_cached("fact_overview", response)
    return response


# ─── 6. Catalog Graph ─────────────────────────────────────

@router.get("/catalog/{certname}")
async def get_catalog_graph(
    certname: str,
    _user: str = Depends(_AUTH),
):
    """Get resource dependency graph for a node's catalog."""
    try:
        edges = await puppetdb_service.get_catalog_edges(certname)
        resources = await puppetdb_service.get_catalog_resources(certname)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Failed to fetch catalog: {e}")

    # Build unique resource set (filter Puppet-internal classes)
    _INTERNAL = {"main", "settings"}
    resource_map: Dict[str, Dict] = {}
    for r in resources:
        rtype = r.get("type")
        rtitle = r.get("title")
        if not rtype or not rtitle:
            continue
        if rtype == "Class" and rtitle.lower() in _INTERNAL:
            continue
        if rtype == "Stage":
            continue
        key = f"{rtype}[{rtitle}]"
        resource_map[key] = {
            "id": key,
            "type": rtype,
            "title": rtitle,
        }

    # Build dependency edges from PuppetDB edges
    graph_edges = []
    for edge in edges:
        src = edge.get("source", {})
        tgt = edge.get("target", {})
        src_type = src.get("type")
        src_title = src.get("title")
        tgt_type = tgt.get("type")
        tgt_title = tgt.get("title")
        if not src_type or not src_title or not tgt_type or not tgt_title:
            continue
        # Skip edges involving internal Puppet classes/stages
        if src_type == "Stage" or tgt_type == "Stage":
            continue
        if src_type == "Class" and src_title.lower() in _INTERNAL:
            continue
        if tgt_type == "Class" and tgt_title.lower() in _INTERNAL:
            continue
        src_id = f"{src_type}[{src_title}]"
        tgt_id = f"{tgt_type}[{tgt_title}]"
        graph_edges.append({
            "source": src_id,
            "target": tgt_id,
            "relationship": edge.get("relationship"),
        })
        if src_id not in resource_map:
            resource_map[src_id] = {"id": src_id, "type": src_type, "title": src_title}
        if tgt_id not in resource_map:
            resource_map[tgt_id] = {"id": tgt_id, "type": tgt_type, "title": tgt_title}

    # Build class hierarchy from tags.
    # Puppet tags each Class resource with the full containment chain of
    # classes that declared it. We use two strategies to find the parent:
    #
    # 1. Namespace parent: Apache::Mod::Ssl → Apache (shares :: prefix)
    # 2. Tag-based parent: Apache → Profiles::Openvox::Puppetboard
    #    (the most specific class-name tag that isn't a namespace ancestor)
    #
    # This produces the full role → profile → module → subclass tree.
    # Filter out Puppet-internal classes that exist in every catalog
    _INTERNAL_CLASSES = {"main", "settings"}
    class_resources = [r for r in resources if r.get("type") == "Class" and r.get("title") and r["title"].lower() not in _INTERNAL_CLASSES]
    class_titles_lower = {r["title"].lower(): r["title"] for r in class_resources}

    class_hierarchy_edges = []
    assigned_children: set = set()

    for r in class_resources:
        title = r["title"]
        title_lower = title.lower()
        tags = r.get("tags", [])

        # Strategy 1: namespace parent (e.g., Chrony::Config → Chrony)
        if "::" in title:
            ns_parent = "::".join(title.split("::")[:-1])
            if ns_parent.lower() in class_titles_lower:
                parent = class_titles_lower[ns_parent.lower()]
                class_hierarchy_edges.append({
                    "source": f"Class[{parent}]",
                    "target": f"Class[{title}]",
                    "relationship": "contains",
                })
                assigned_children.add(title_lower)
                continue

        # Strategy 2: tag-based parent (cross-module include)
        ancestor_tags = []
        for tag in tags:
            tag_lower = tag.lower()
            if (tag_lower in class_titles_lower
                    and tag_lower != title_lower
                    and tag_lower != "class"
                    and not title_lower.startswith(tag_lower + "::")):
                ancestor_tags.append(class_titles_lower[tag_lower])

        if ancestor_tags:
            # Pick the most specific (longest name = closest in the chain)
            ancestor_tags.sort(key=lambda x: -len(x))
            parent = ancestor_tags[0]
            class_hierarchy_edges.append({
                "source": f"Class[{parent}]",
                "target": f"Class[{title}]",
                "relationship": "includes",
            })
            assigned_children.add(title_lower)

    return {
        "certname": certname,
        "resources": list(resource_map.values()),
        "edges": graph_edges,
        "class_hierarchy": class_hierarchy_edges,
        "resource_count": len(resource_map),
        "edge_count": len(graph_edges),
        "class_hierarchy_count": len(class_hierarchy_edges),
    }


# ─── 7. PuppetDB Health ───────────────────────────────────

@router.get("/puppetdb-metrics-list")
async def list_puppetdb_metrics(_user: str = Depends(_AUTH)):
    """List all available JMX metric beans from PuppetDB."""
    try:
        client = await puppetdb_service._get_client()
        resp = await client.get("/metrics/v2/list")
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        return {"error": str(e)}


@router.get("/puppetdb-metric")
async def get_puppetdb_metric(
    name: str = Query(..., description="JMX metric bean name, e.g. java.lang:type=Memory"),
    _user: str = Depends(_AUTH),
):
    """Read a specific JMX metric from PuppetDB."""
    result = await puppetdb_service.get_pdb_metrics(name)
    return result


@router.get("/puppetdb-performance")
async def get_puppetdb_performance(_user: str = Depends(_AUTH)):
    """Server-side performance metrics from PuppetDB's Jolokia/JMX interface. Cached 15s."""
    cached = _get_cached("pdb_performance")
    if cached is not None:
        return cached

    metric_names = {
        # Command processing pipeline
        "cmd_processing": "puppetlabs.puppetdb.mq:name=global.processing-time",
        "cmd_queue_time": "puppetlabs.puppetdb.mq:name=global.queue-time",
        "cmd_depth": "puppetlabs.puppetdb.mq:name=global.depth",
        "cmd_processed": "puppetlabs.puppetdb.mq:name=global.processed",
        # Per-command processing
        "catalog_processing": "puppetlabs.puppetdb.mq:name=replace catalog.9.processing-time",
        "facts_processing": "puppetlabs.puppetdb.mq:name=replace facts.5.processing-time",
        "report_processing": "puppetlabs.puppetdb.mq:name=store report.8.processing-time",
        # Storage timing
        "store_catalog": "puppetlabs.puppetdb.storage:name=replace-catalog-time",
        "store_facts": "puppetlabs.puppetdb.storage:name=replace-facts-time",
        "store_report": "puppetlabs.puppetdb.storage:name=store-report-time",
        # Catalog dedup
        "dedup_pct": "puppetlabs.puppetdb.storage:name=duplicate-pct",
        "catalog_hash_match": "puppetlabs.puppetdb.storage:name=catalog-hash-match-time",
        "catalog_hash_miss": "puppetlabs.puppetdb.storage:name=catalog-hash-miss-time",
        # DB connection pools
        "write_pool_active": "puppetlabs.puppetdb.database:name=PDBWritePool.pool.ActiveConnections",
        "write_pool_idle": "puppetlabs.puppetdb.database:name=PDBWritePool.pool.IdleConnections",
        "write_pool_pending": "puppetlabs.puppetdb.database:name=PDBWritePool.pool.PendingConnections",
        "write_pool_total": "puppetlabs.puppetdb.database:name=PDBWritePool.pool.TotalConnections",
        "write_pool_max": "puppetlabs.puppetdb.database:name=PDBWritePool.pool.MaxConnections",
        "write_pool_usage": "puppetlabs.puppetdb.database:name=PDBWritePool.pool.Usage",
        "read_pool_active": "puppetlabs.puppetdb.database:name=PDBReadPool.pool.ActiveConnections",
        "read_pool_idle": "puppetlabs.puppetdb.database:name=PDBReadPool.pool.IdleConnections",
        "read_pool_pending": "puppetlabs.puppetdb.database:name=PDBReadPool.pool.PendingConnections",
        "read_pool_total": "puppetlabs.puppetdb.database:name=PDBReadPool.pool.TotalConnections",
        "read_pool_max": "puppetlabs.puppetdb.database:name=PDBReadPool.pool.MaxConnections",
        "read_pool_usage": "puppetlabs.puppetdb.database:name=PDBReadPool.pool.Usage",
        # HTTP latency — POST uses real slashes; GET fallback escapes them.
        # OpenVoxDB/PuppetDB register per-URL beans; v4/v1 are the live ones.
        "http_query_time": "puppetlabs.puppetdb.http:name=/pdb/query.service-time",
        "http_query_v4": "puppetlabs.puppetdb.http:name=/pdb/query/v4.service-time",
        "http_cmd_time": "puppetlabs.puppetdb.http:name=/pdb/cmd.service-time",
        "http_cmd_v1": "puppetlabs.puppetdb.http:name=/pdb/cmd/v1.service-time",
        "http_cmd_commands": "puppetlabs.puppetdb.http:name=commands.service-time",
        # GC
        "gc_young": "java.lang:name=G1 Young Generation,type=GarbageCollector",
        "gc_old": "java.lang:name=G1 Old Generation,type=GarbageCollector",
        # Population
        "population_nodes": "puppetlabs.puppetdb.population:name=num-nodes",
        "population_resources": "puppetlabs.puppetdb.population:name=num-resources",
        "population_avg_resources": "puppetlabs.puppetdb.population:name=avg-resources-per-node",
    }

    results = await puppetdb_service.get_pdb_metrics_bulk(metric_names)
    if results.get("http_query_time") is None:
        results["http_query_time"] = results.get("http_query_v4")
    if results.get("http_cmd_time") is None:
        results["http_cmd_time"] = results.get("http_cmd_v1") or results.get(
            "http_cmd_commands"
        )
    results = await puppetdb_service.fill_pdb_http_latency(results)
    results = await puppetdb_service.fill_pdb_storage_metrics(results)

    jmx_nodes = jmx_scalar(results.get("population_nodes")) or 0
    jmx_res = jmx_scalar(results.get("population_resources")) or 0
    jmx_avg = jmx_scalar(results.get("population_avg_resources")) or 0
    live_n = 0
    if not jmx_nodes:
        try:
            live_n = len(await puppetdb_service.get_live_nodes())
        except Exception:
            logger.warning("fleet_nodes from live nodes failed", exc_info=True)
    fleet_nodes = int(live_n or jmx_nodes)
    if not jmx_avg and fleet_nodes and jmx_res:
        jmx_avg = jmx_res / fleet_nodes
    results["fleet_nodes"] = fleet_nodes
    results["fleet_resources"] = int(jmx_res)
    results["fleet_avg_resources"] = round(float(jmx_avg), 1)

    _set_cached("pdb_performance", results)
    return results


@router.get("/puppetdb-health")
async def get_puppetdb_health(_user: str = Depends(_AUTH)):
    """PuppetDB service health: queue depth, command stats, JVM heap."""
    result: Dict[str, Any] = {
        "status": None,
        "queue_depth": None,
        "processed": None,
        "retried": None,
        "jvm_heap": None,
    }

    # Status endpoint — PuppetDB returns nested structure:
    # {"puppetdb-status": {"state": "running", "status": {...}}}
    raw_status = await puppetdb_service.get_pdb_status()
    if raw_status:
        pdb = raw_status.get("puppetdb-status", raw_status)
        result["status"] = pdb.get("state", "unknown")
        svc = pdb.get("status", {})
        result["queue_depth"] = svc.get("queue_depth")
        result["processed"] = svc.get("processed")
        result["retried"] = svc.get("retried")
        result["discarded"] = svc.get("discarded")
        result["version"] = pdb.get("active_version") or svc.get("version")
        result["raw_status"] = svc

    # JVM heap
    heap = await puppetdb_service.get_pdb_metrics("java.lang:type=Memory")
    if heap and "value" in heap:
        mem = heap["value"].get("HeapMemoryUsage", {})
        if mem:
            result["jvm_heap"] = {
                "used_mb": round(mem.get("used", 0) / 1048576, 1),
                "max_mb": round(mem.get("max", 0) / 1048576, 1),
                "committed_mb": round(mem.get("committed", 0) / 1048576, 1),
                "pct": round(mem.get("used", 0) / max(mem.get("max", 1), 1) * 100, 1),
            }

    # Active nodes count
    try:
        nodes = await puppetdb_service.get_live_nodes()
        result["active_nodes"] = len(nodes)
    except Exception:
        result["active_nodes"] = None

    # Server time
    result["server_time"] = await puppetdb_service.get_server_time()

    # Pull DB-related metrics from Puppet Server's experimental status (puppetdb-metrics, http-client-metrics)
    # These represent the Puppet Server's view of talking to PuppetDB and belong on OpenVoxDB Health.
    try:
        ps_snap = await puppetserver_service.get_ps_health_snapshot()
        if ps_snap.get("puppetdb_metrics"):
            result["ps_puppetdb_metrics"] = ps_snap["puppetdb_metrics"]
        if ps_snap.get("http_client_metrics"):
            result["http_client_metrics"] = ps_snap["http_client_metrics"]
        # Also surface a small catalog_munge/save summary if present for correlation
        if ps_snap.get("catalog_metrics"):
            result["ps_catalog_related"] = ps_snap["catalog_metrics"][:5]
    except Exception:
        pass

    # Enrich PDB JVM with NonHeap + GC for PDB process
    try:
        pdb_nonheap = await puppetdb_service.get_pdb_metrics("java.lang:type=Memory")
        if pdb_nonheap and "value" in pdb_nonheap:
            nh = pdb_nonheap["value"].get("NonHeapMemoryUsage", {})
            if nh and nh.get("committed"):
                result["jvm_nonheap"] = {
                    "used_mb": round(nh.get("used", 0) / 1048576, 1),
                    "committed_mb": round(nh.get("committed", 0) / 1048576, 1),
                }
    except Exception:
        pass

    try:
        for gk, gn in [("pdb_gc_young", "java.lang:name=G1 Young Generation,type=GarbageCollector"),
                       ("pdb_gc_old", "java.lang:name=G1 Old Generation,type=GarbageCollector")]:
            g = await puppetdb_service.get_pdb_metrics(gn)
            if g and "value" in g:
                gv = g["value"]
                result[gk] = {"count": gv.get("CollectionCount"), "time_ms": gv.get("CollectionTime")}
    except Exception:
        pass

    result["history"] = list(_pdb_health_history[-_PDB_HISTORY_MAX:])
    return result


def _pdb_history_point(result: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """One OpenVoxDB chart sample. None when the snapshot has no numbers."""
    jvm = result.get("jvm_heap") or {}
    nh = result.get("jvm_nonheap") or {}
    pdbm = result.get("ps_puppetdb_metrics") or []
    hcm = result.get("http_client_metrics") or []

    def find_mean(rows: Any, key: str) -> Any:
        if not isinstance(rows, list):
            return None
        for row in rows:
            if key in str((row or {}).get("metric") or ""):
                return (row or {}).get("mean")
        return None

    if (
        jvm.get("used_mb") is None
        and not pdbm
        and not hcm
    ):
        return None
    return {
        "ts": _time.time(),
        "time": datetime.now().strftime("%H:%M:%S"),
        "used_mb": jvm.get("used_mb"),
        "committed_mb": jvm.get("committed_mb"),
        "max_mb": jvm.get("max_mb"),
        "pct": jvm.get("pct"),
        "queue_depth": result.get("queue_depth"),
        "nonheap_used_mb": nh.get("used_mb"),
        "catalog_save_mean": find_mean(pdbm, "catalog_save"),
        "report_process_mean": find_mean(pdbm, "report_process"),
        "replace_catalog_mean": find_mean(hcm, "replace_catalog"),
        "store_report_mean": find_mean(hcm, "store_report"),
        "replace_facts_mean": find_mean(hcm, "replace_facts"),
    }


_pdb_health_history: List[Dict[str, Any]] = []
_PDB_HISTORY_MAX = 360
_pdb_health_collector_task: Optional[asyncio.Task] = None
_pdb_health_stop = False


async def _append_pdb_health_point() -> None:
    """Sample OpenVoxDB health into the shared ring. Failures stay in the log."""
    global _pdb_health_history
    try:
        snapshot = await get_puppetdb_health()
    except Exception as e:
        logger.debug("OpenVoxDB health collector point failed: %s", e)
        return
    point = _pdb_history_point(snapshot if isinstance(snapshot, dict) else {})
    if point is None:
        return
    _pdb_health_history.append(point)
    if len(_pdb_health_history) > _PDB_HISTORY_MAX:
        del _pdb_health_history[0]


async def _pdb_health_collector_loop() -> None:
    """Collect every ~30s whether or not Monitoring is open."""
    global _pdb_health_stop
    logger.info("OpenVoxDB health collector starting")
    await _append_pdb_health_point()
    while not _pdb_health_stop:
        await asyncio.sleep(30)
        await _append_pdb_health_point()
    logger.info("OpenVoxDB health collector stopped")


async def start_pdb_health_collector() -> None:
    global _pdb_health_collector_task, _pdb_health_stop
    _pdb_health_stop = False
    if _pdb_health_collector_task and not _pdb_health_collector_task.done():
        return
    _pdb_health_collector_task = asyncio.create_task(_pdb_health_collector_loop())


async def stop_pdb_health_collector() -> None:
    global _pdb_health_stop, _pdb_health_collector_task
    _pdb_health_stop = True
    if _pdb_health_collector_task:
        _pdb_health_collector_task.cancel()
        try:
            await _pdb_health_collector_task
        except Exception:
            pass
        _pdb_health_collector_task = None


# ─── PuppetServer Health & Performance (Metrics | PuppetServer Health) ───

# In-memory ring buffer for shared server-side history (Phase 3).
# Populated both by page-driven calls AND a background collector task so that
# history is already present (persistent collection) when a user first opens
# the OpenVox Server Health page. Matches the "no waiting" UX of Run Performance.
_ps_health_history: List[Dict[str, Any]] = []
_PS_HISTORY_MAX = 360  # ~1h at 10s polls

# Background collector control
_ps_health_collector_task: Optional[asyncio.Task] = None
_ps_health_stop = False


async def _append_ps_health_point():
    """Build one point from snapshot and append to the shared ring (with dedup safety)."""
    global _ps_health_history
    try:
        snapshot = await puppetserver_service.get_ps_health_snapshot()
        now = _time.time()
        jvmh = snapshot.get("jvm_heap") or {}
        jvmnh = snapshot.get("jvm_nonheap") or {}
        gcy = snapshot.get("gc_young") or {}
        gco = snapshot.get("gc_old") or {}
        osstat = snapshot.get("os") or {}
        point = {
            "ts": now,
            "time": datetime.now().strftime("%H:%M:%S"),
            "heap_used_mb": jvmh.get("used_mb"),
            "heap_pct": jvmh.get("pct"),
            "nonheap_used_mb": jvmnh.get("used_mb"),
            "nonheap_pct": jvmnh.get("pct"),
            "compile_time_ms": snapshot.get("compile_time_ms"),
            "jruby_active": snapshot.get("jruby_active"),
            "gc_young_time": gcy.get("time_ms"),
            "gc_young_count": gcy.get("count"),
            "gc_old_time": gco.get("time_ms"),
            "gc_old_count": gco.get("count"),
            "process_cpu_load": osstat.get("process_cpu_load"),
            "open_fds": osstat.get("open_file_descriptors"),
        }
        # carry current route means when present
        for hm in (snapshot.get("http_metrics") or []):
            r = (hm.get("route") or "").lower()
            if "catalog" in r:
                point["http_catalog_mean"] = hm.get("mean")
            elif "report" in r:
                point["http_report_mean"] = hm.get("mean")
            elif "file" in r:
                point["http_file_mean"] = hm.get("mean")
        _ps_health_history.append(point)
        if len(_ps_health_history) > _PS_HISTORY_MAX:
            del _ps_health_history[0]
    except Exception as e:
        # Non-fatal; collector keeps running
        logger.debug(f"PS health collector point failed: {e}")


async def _ps_health_collector_loop():
    """Background loop: collect every ~10s regardless of whether anyone is viewing the page."""
    global _ps_health_stop
    logger.info("PS health background collector starting (persistent history for OpenVox Server Health)")
    # Prime once quickly
    await _append_ps_health_point()
    while not _ps_health_stop:
        await asyncio.sleep(10)
        await _append_ps_health_point()
    logger.info("PS health background collector stopped")


async def start_ps_health_collector():
    """Idempotent starter for the background collection task. Safe to call from lifespan."""
    global _ps_health_collector_task, _ps_health_stop
    _ps_health_stop = False
    if _ps_health_collector_task and not _ps_health_collector_task.done():
        return
    import asyncio
    _ps_health_collector_task = asyncio.create_task(_ps_health_collector_loop())


async def stop_ps_health_collector():
    global _ps_health_stop, _ps_health_collector_task
    _ps_health_stop = True
    if _ps_health_collector_task:
        _ps_health_collector_task.cancel()
        try:
            await _ps_health_collector_task
        except Exception:
            pass
        _ps_health_collector_task = None


@router.get("/puppetserver-health")
async def get_puppetserver_health(_user: str = Depends(_AUTH)):
    """Puppet Server health snapshot + JVM + key stats. Returns current + recent history.
    Includes expanded metrics: more http routes, catalog/puppetdb phases, GC, nonheap, OS, etc.
    DB-related (puppetdb_* and http_client_*) are also present here but primarily surfaced
    on the OpenVoxDB Health page.
    """
    snapshot = await puppetserver_service.get_ps_health_snapshot()

    # Append via shared helper (also used by background collector). Snapshot already contains
    # the rich fields from service extraction.
    await _append_ps_health_point()

    snapshot["history"] = _ps_health_history[-_PS_HISTORY_MAX:]
    snapshot["server_time"] = datetime.now(timezone.utc).isoformat()

    return snapshot


@router.get("/puppetserver-metrics-list")
async def list_puppetserver_metrics(_user: str = Depends(_AUTH)):
    """List available mbeans from Puppet Server /metrics/v2."""
    return await puppetserver_service.list_ps_metrics()


@router.get("/puppetserver-metric")
async def get_puppetserver_metric(
    name: str = Query(..., description="MBean name e.g. java.lang:type=Memory"),
    _user: str = Depends(_AUTH),
):
    return await puppetserver_service.get_ps_metrics(name)


@router.get("/puppetserver-performance")
async def get_puppetserver_performance(_user: str = Depends(_AUTH)):
    """Richer set of Puppet Server metrics for detailed charts (Phase 2)."""
    cached = _get_cached("ps_performance")
    if cached is not None:
        return cached

    # Curated set of interesting mbeans (names may vary slightly by server-id; we try common)
    candidates = {
        "jvm_memory": "java.lang:type=Memory",
        "gc_young": "java.lang:name=G1 Young Generation,type=GarbageCollector",
        "gc_old": "java.lang:name=G1 Old Generation,type=GarbageCollector",
        # Compiler / catalog
        "compiler": "puppetlabs.localhost.compiler:name=compile",
        "compiler_mean": "puppetlabs.localhost.compiler:name=compile",
        # HTTP / requests
        "http_requests": "puppetlabs.localhost.http:name=requests",
        # JRuby
        "jruby_pool": "puppetlabs.localhost.jruby:name=server-pool",
        # Common fallbacks seen in status + metrics
        "http_client": "puppetlabs.localhost.http-client.experimental",
    }

    results: Dict[str, Any] = {}
    for key, mbean in candidates.items():
        try:
            data = await puppetserver_service.get_ps_metrics(mbean)
            results[key] = data.get("value", data) if isinstance(data, dict) else data
        except Exception:
            results[key] = None

    # Also pull fresh status for high-level
    status = await puppetserver_service.get_ps_status("master")
    results["status"] = status

    _set_cached("ps_performance", results)
    return results


# ─── 8. Node Status Heatmap ───────────────────────────────

@router.get("/heatmap")
async def get_node_heatmap(_user: str = Depends(_AUTH)):
    """Node status grid for heatmap visualization."""
    from ..services.fleet_insights import display_status

    nodes = distinct_node_rows(await puppetdb_service.get_live_nodes())
    grid = []
    for node in nodes:
        grid.append({
            "certname": node.get("certname"),
            "status": display_status(node),
            "environment": node.get("report_environment"),
            "report_timestamp": node.get("report_timestamp"),
            "corrective": node.get("latest_report_corrective_change", False),
        })
    grid.sort(key=lambda x: x["certname"])
    return {"nodes": grid, "total": len(grid)}


# ─── 9. Environment Comparison ────────────────────────────

@router.get("/environments")
async def get_environment_comparison(_user: str = Depends(_AUTH)):
    """Compare metrics across Puppet environments."""
    from ..services.fleet_insights import display_status

    nodes = distinct_node_rows(await puppetdb_service.get_live_nodes())
    envs: Dict[str, Dict[str, Any]] = defaultdict(lambda: {
        "total": 0, "changed": 0, "unchanged": 0, "failed": 0, "noop": 0, "unreported": 0,
    })

    for node in nodes:
        env = node.get("report_environment", "unknown") or "unknown"
        status = display_status(node)
        envs[env]["total"] += 1
        if status in envs[env]:
            envs[env][status] += 1
        else:
            envs[env]["unreported"] += 1

    return {
        "environments": [
            {"name": name, **data}
            for name, data in sorted(envs.items())
        ]
    }


# ─── 10. Class Coverage Report ────────────────────────────

@router.get("/class-coverage")
async def get_class_coverage(
    limit: int = Query(50, ge=1, le=500),
    _user: str = Depends(_AUTH),
):
    """Most-deployed Puppet classes across the fleet."""
    from .pql import router as pql_router

    try:
        query = 'resources[title, count()] { type = "Class" group by title }'
        client = await puppetdb_service._get_client()
        resp = await client.get("/pdb/query/v4", params={"query": query})
        resp.raise_for_status()
        result = resp.json()
        _SKIP = {"main", "settings"}
        classes = sorted(
            [{"class_name": r.get("title", ""), "node_count": r.get("count", 0)}
             for r in result if r.get("title", "").lower() not in _SKIP],
            key=lambda x: x["node_count"],
            reverse=True,
        )[:limit]
    except Exception as e:
        logger.warning(f"Class coverage PQL failed, falling back: {e}")
        classes = []

    return {"classes": classes, "total": len(classes)}


# ─── Node Health (Metrics | Node Health) ──────────────────────────────────────
#
# Detects disabled Puppet agents.
# - Uses custom fact "puppet_agent_disabled" (last known at report time)
# - Provides live checks via Bolt (independent of agent being enabled/disabled)
# - Combines with report/fact timestamp staleness signals.
#
# Installer/update scripts stage share/facts.d/puppet_agent_disabled (executable bash, exact filename)
# and auto-detect it in common control-repo locations (e.g. site/profiles/facts.d/) to avoid
# unnecessary reminders when relying on module facts.d/ autoloading + pluginsync.
# See docs/puppet-agent-disabled-fact.md.
# The fact approach alone has limitations (disabled agents don't run and thus
# don't send updated facts), which is why live Bolt checks are provided.


@router.get("/node-health")
async def get_node_health(_user: str = Depends(_AUTH)):
    """Node health overview focused on Puppet agent enabled/disabled status.

    Membership is the **same fleet as Overview | Nodes**, Insights |
    Inventory, and ENC: **active PuppetDB** (`get_live_nodes`).
    CA-cleaned or deactivated/expired hosts do not appear.

    Facts (agent disabled / message) are applied only for certnames on that fleet.
    Cached 15s so Insights trickle polls stay cheap.
    """
    cached = _get_cached("node_health")
    if cached is not None:
        return cached
    try:
        # Same source of truth as GET /api/nodes/ (Overview | Nodes)
        nodes = distinct_node_rows(await puppetdb_service.get_live_nodes())
        fleet_keys = {
            str(n.get("certname", "")).strip().lower()
            for n in nodes
            if n.get("certname")
        }

        # Get the agent disabled fact values (may be empty if fact not yet deployed)
        disabled_facts: List[Dict] = []
        try:
            disabled_facts = await puppetdb_service.get_facts(fact_name="puppet_agent_disabled")
        except Exception:
            pass

        fact_map: Dict[str, Any] = {}
        for f in disabled_facts:
            cn = f.get("certname")
            if not cn:
                continue
            # Ignore facts for nodes not on the official fleet (stale PDB ghosts)
            if str(cn).strip().lower() not in fleet_keys:
                continue
            val = f.get("value")
            # Normalize boolean-ish
            if isinstance(val, str):
                val = val.lower() in ("true", "1", "yes")
            fact_map[cn] = bool(val) if val is not None else None

        # Also try to get disable messages if the second fact is present
        msg_facts: List[Dict] = []
        try:
            msg_facts = await puppetdb_service.get_facts(fact_name="puppet_agent_disable_message")
        except Exception:
            pass
        msg_map: Dict[str, str] = {
            f.get("certname"): f.get("value")
            for f in msg_facts
            if f.get("certname")
            and str(f.get("certname")).strip().lower() in fleet_keys
        }

        result_nodes = []
        now = datetime.now(timezone.utc)
        disabled_count = 0
        stale_count = 0

        for n in nodes:
            cn = n.get("certname")
            if not cn:
                continue
            # Deactivated/expired PDB rows should not appear once CA is cleaned
            # (they never enter get_fleet_nodes). If a signed cert still maps to
            # a deactivated PDB record (rare), treat as not part of live health.
            if n.get("deactivated") or n.get("expired"):
                continue

            disabled = fact_map.get(cn)
            if disabled is True:
                disabled_count += 1

            # Staleness: no recent report or facts
            report_ts = n.get("report_timestamp") or n.get("latest_report_timestamp")
            facts_ts = n.get("facts_timestamp")
            last_seen = report_ts or facts_ts
            is_stale = False
            if last_seen:
                try:
                    ts = datetime.fromisoformat(last_seen.replace("Z", "+00:00"))
                    hours = (now - ts).total_seconds() / 3600
                    if hours > 2:  # > 2 hours without checkin is suspect
                        is_stale = True
                        stale_count += 1
                except Exception:
                    pass
            elif not report_ts and not facts_ts:
                # Signed cert with no PDB activity — unreported, count as stale for ops
                is_stale = True
                stale_count += 1

            entry = {
                "certname": cn,
                "agent_disabled": disabled,  # true/false/None (None = fact not present)
                "disable_message": msg_map.get(cn),
                "facts_timestamp": facts_ts,
                "report_timestamp": report_ts,
                "latest_report_status": n.get("latest_report_status"),
                "is_stale": is_stale,
                "environment": n.get("report_environment") or n.get("environment"),
            }
            result_nodes.append(entry)

        # Alphabetize the node list by certname
        result_nodes.sort(key=lambda x: (x.get("certname") or "").lower())

        payload = {
            "nodes": result_nodes,
            "summary": {
                "total": len(result_nodes),
                "disabled": disabled_count,
                "stale": stale_count,
                "fact_deployed": len(fact_map) > 0,
            },
            "source": "fleet",  # same membership as Overview | Nodes
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
        _set_cached("node_health", payload)
        return payload
    except Exception as e:
        logger.warning(f"node-health error: {e}")
        raise HTTPException(status_code=502, detail=f"Failed to load node health: {str(e)}")


class NodeHealthCheckRequest(BaseModel):
    targets: str = Field(..., description="certnames, groups, or 'all'")
    run_as: Optional[str] = None


@router.post("/node-health/check")
async def check_agent_disabled_live(
    req: NodeHealthCheckRequest,
    db: AsyncSession = Depends(get_db),
    _user: str = Depends(_AUTH),
):
    """Live check of the agent_disabled.lock file using Bolt (SSH).

    This works even if the Puppet agent is disabled on the target(s), because
    it uses the transport (SSH) configured in Bolt inventory, not the agent.
    """
    try:
        # Local import to keep module load clean (Bolt may have side effects or be optional in some deploys)
        from .bolt import resolve_targets, run_bolt_command

        resolved = await resolve_targets(req.targets, db)

        # Avoid /bin/sh -c on the controller (srdev1 S3). Run a single argv-safe
        # command on targets: test + cat via sudo so root-owned lock is readable.
        # Output is either DISABLED:<msg> or ENABLED (parsed below).
        command = (
            "sudo /usr/bin/test -f /opt/puppetlabs/puppet/cache/state/agent_disabled.lock "
            "&& sudo /usr/bin/head -n 1 /opt/puppetlabs/puppet/cache/state/agent_disabled.lock "
            "| /usr/bin/tr -d '\\n\\r' | /usr/bin/sed 's/\"/\\\\\"/g' "
            "| /usr/bin/awk '{print \"DISABLED:\" $0}' "
            "|| echo ENABLED"
        )

        args = ["command", "run", command, "--targets", resolved, "--format", "json"]

        result = await run_bolt_command(args, timeout=300)
        stdout = result.get("stdout", "") or ""
        stderr = result.get("stderr", "") or ""

        # Parse bolt json output. Typical structure has "items" with per target "stdout" or "result".
        # Bolt command json varies slightly by version; we try to extract per-target status.
        parsed: Dict[str, Dict[str, Any]] = {}
        try:
            data = json.loads(stdout) if stdout.strip().startswith("{") else {}
            items = data.get("items", []) if isinstance(data, dict) else []
            for item in items:
                target = item.get("target") or item.get("name")
                if not target:
                    continue
                out = ""
                item_stderr = ""
                item_exit = None
                if "stdout" in item:
                    out = item["stdout"] or ""
                elif "result" in item and isinstance(item["result"], dict):
                    r = item["result"]
                    out = r.get("stdout", "") or ""
                    item_stderr = r.get("stderr", "") or ""
                    item_exit = r.get("exit_code")
                if not item_stderr and "stderr" in item:
                    item_stderr = item.get("stderr") or ""
                out = out.strip()
                if out.startswith("DISABLED"):
                    parts = out.split(":", 1)
                    msg = parts[1] if len(parts) > 1 else ""
                    parsed[target] = {
                        "disabled": True,
                        "message": msg,
                        "checked_at": datetime.now(timezone.utc).isoformat(),
                        "stderr": item_stderr or None,
                        "exit_code": item_exit,
                    }
                elif out.startswith("ENABLED"):
                    parsed[target] = {
                        "disabled": False,
                        "message": None,
                        "checked_at": datetime.now(timezone.utc).isoformat(),
                        "stderr": item_stderr or None,
                        "exit_code": item_exit,
                    }
                else:
                    # fallback - include diagnostics so UI can show why it didn't parse
                    parsed[target] = {
                        "disabled": None,
                        "raw": out or None,
                        "stderr": (item_stderr or stderr)[:500] or None,
                        "exit_code": item_exit,
                        "checked_at": datetime.now(timezone.utc).isoformat(),
                    }
        except Exception as parse_err:
            logger.debug(f"node-health check parse warning: {parse_err}")
            # Fallback: return raw so UI can show it
            parsed["_raw"] = {"stdout": stdout[:2000], "stderr": stderr[:500]}

        return {
            "targets": resolved,
            "results": parsed,
            "returncode": result.get("returncode"),
        }
    except Exception as e:
        logger.warning(f"node-health live check error: {e}")
        raise HTTPException(status_code=502, detail=f"Live check failed: {str(e)}")


# ─── Host Health (serving estate) ───
# Local GUI host: /proc and pidstat. Remote compilers, OpenVoxDB, and CA:
# last agent facts. include_remote=true is the old Bolt scrape and stays off.


@router.get("/host-health")
async def get_host_health(
    refresh: bool = Query(True, description="Refresh the local /proc sample and fact cards"),
    include_remote: bool = Query(
        False,
        description="SSH every remote serving host. Leave false. Live sample is one host.",
    ),
    _user: str = Depends(_AUTH),
):
    """
    OS-level host metrics for the OpenVox **serving estate** only.

    The GUI host uses /proc (and pidstat when sysstat is installed).
    Remote compilers, OpenVoxDB, and CA use the last agent facts.
    Does **not** SSH the estate unless ``include_remote`` is true.
    """
    from ..services import host_metrics as hm

    return await hm.get_host_health(refresh=refresh, include_remote=include_remote)


@router.get("/host-health/targets")
async def get_host_health_targets(_user: str = Depends(_AUTH)):
    """List serving-estate hosts that Host Health will attempt to cover."""
    from ..services import host_metrics as hm

    return {
        "scope": "serving_estate",
        "targets": hm.serving_estate_targets(),
        "note": "Agent certnames are not included. Configure compilers/OpenVoxDB/CA under Settings → Cluster.",
    }


@router.post("/host-health/collect")
async def collect_host_health(
    include_remote: bool = Query(False),
    _user: str = Depends(require_role("admin", "operator")),
):
    """Refresh local /proc and fact cards. SSH only when include_remote is set."""
    from ..services import host_metrics as hm

    return await hm.collect_serving_estate(include_remote=include_remote)


@router.get("/host-health/census")
async def host_health_census(_user: str = Depends(_AUTH)):
    """Agent version and OS counts from facts already in OpenVoxDB."""
    from ..services.puppetdb import puppetdb_service

    census = await puppetdb_service.agent_census()
    census["source"] = "openvoxdb"
    return census


async def start_host_metrics_collector():
    """Started from app lifespan — local /proc samples only."""
    from ..services import host_metrics as hm

    await hm.start_host_metrics_collector()


async def stop_host_metrics_collector():
    from ..services import host_metrics as hm

    await hm.stop_host_metrics_collector()
