/**
 * Helpers for Settings → Services → Cluster member health.
 *
 * CA members in a Pacemaker active/passive pair report ``state`` (active,
 * standby, failed) from the backend (backend/app/services/ca_member_state.py).
 * An older backend sends only ``healthy``; these helpers fall back to it.
 */

export type MemberState = 'active' | 'standby' | 'failed';

export interface ClusterMember {
  fqdn: string;
  role: string;
  port: string | number;
  healthy?: boolean | null;
  state?: string | null;
  state_detail?: string | null;
  error?: string | null;
  error_raw?: string | null;
  body?: string | null;
  http_status?: number | null;
  version?: string | null;
  query_nodes?: { ok?: boolean; error?: string | null } | null;
}

export interface StateCounts {
  active: number;
  standby: number;
  failed: number;
  total: number;
}

const STATES: readonly MemberState[] = ['active', 'standby', 'failed'];

export function memberState(m: ClusterMember): MemberState {
  if (typeof m.state === 'string' && (STATES as readonly string[]).includes(m.state)) {
    return m.state as MemberState;
  }
  return m.healthy ? 'active' : 'failed';
}

export function memberStateLabel(state: MemberState, role: string): string {
  switch (state) {
    case 'active': return role === 'ca' ? 'Active' : 'Healthy';
    case 'standby': return 'Standby';
    case 'failed': return 'Failed';
    default: {
      const exhaustive: never = state;
      return exhaustive;
    }
  }
}

/** The sentence shown in the Detail column. */
export function memberDetail(m: ClusterMember): string {
  if (m.state_detail) return m.state_detail;
  const parts: string[] = [];
  if (m.version) parts.push(`v${m.version}`);
  if (m.error) parts.push(m.error);
  else if (m.body) parts.push(m.body);
  else if (m.http_status != null) parts.push(`HTTP ${m.http_status}`);
  if (m.query_nodes && !m.query_nodes.ok) parts.push(`query: ${m.query_nodes.error || 'failed'}`);
  return parts.length ? parts.join(' · ') : '—';
}

/** The untranslated probe error, when it says something the detail does not. */
export function memberRawError(m: ClusterMember): string | null {
  const raw = m.error_raw?.trim();
  if (!raw) return null;
  return raw === memberDetail(m) || raw === m.error ? null : raw;
}

export function countStates(members: ClusterMember[], role: string): StateCounts {
  const counts: StateCounts = { active: 0, standby: 0, failed: 0, total: 0 };
  for (const m of members) {
    if (m.role !== role) continue;
    counts[memberState(m)] += 1;
    counts.total += 1;
  }
  return counts;
}

/** CA counts from the backend summary, or from the member rows on an older backend. */
export function caCounts(summary: Record<string, any> | null | undefined, members: ClusterMember[]): StateCounts {
  const s = summary || {};
  if (typeof s.ca_standby === 'number') {
    return {
      active: Number(s.ca_active ?? 0),
      standby: s.ca_standby,
      failed: Number(s.ca_failed ?? 0),
      total: Number(s.ca_total ?? 0),
    };
  }
  return countStates(members, 'ca');
}

export function caSummaryLabel(c: StateCounts): string {
  return `CA: ${c.active} active, ${c.standby} standby, ${c.failed} failed`;
}

export function roleSummaryLabel(name: string, c: StateCounts): string {
  return `${name}: ${c.active + c.standby} of ${c.total} healthy`;
}

export interface HaClusterEntry {
  key: string;
  name: string | null;
  site: string | null;
  members: string[];
  activeNodes: string[];
  ha: unknown;
}

/** One entry per CA HA cluster; an older backend sends a single ``ha`` block. */
export function haClusters(full: Record<string, any> | null | undefined): HaClusterEntry[] {
  if (!full) return [];
  const list: any[] = Array.isArray(full.ha_clusters) && full.ha_clusters.length > 0
    ? full.ha_clusters
    : (full.ha ? [full.ha] : []);
  return list
    .filter((c) => typeof c === 'object' && c !== null)
    .map((c, i) => ({
      key: `${c.name ?? c.site ?? 'cluster'}-${i}`,
      name: typeof c.name === 'string' ? c.name : null,
      site: typeof c.site === 'string' && c.site ? c.site : null,
      members: Array.isArray(c.members) ? c.members.map(String) : [],
      activeNodes: Array.isArray(c.active_nodes) ? c.active_nodes.map(String) : [],
      ha: c,
    }));
}

export function haClusterTitle(c: HaClusterEntry): string {
  const label = [c.name, c.site && c.site !== c.name ? `(${c.site})` : null].filter(Boolean).join(' ');
  return label ? `Cluster ${label}` : 'CA HA cluster';
}
