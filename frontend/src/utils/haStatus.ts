/**
 * Types and helpers for the Pacemaker / Corosync / DRBD health block that
 * ``/api/config/services`` returns under ``cluster_health.ha``.
 *
 * The backend parses the raw command output (backend/app/services/ha_status_parse.py).
 * These helpers only normalise shapes so the UI never crashes on an older
 * backend, a partial payload, or text the parser could not read.
 */

export type HaLevel = 'healthy' | 'degraded' | 'critical' | 'neutral' | 'unknown';

export interface HaProblem {
  level: HaLevel;
  text: string;
}

export interface PacemakerNode {
  name: string;
  state: string;
  level: HaLevel;
  detail?: string;
}

export interface PacemakerResource {
  name: string;
  agent: string | null;
  state: string;
  role: string | null;
  node: string | null;
  group: string | null;
  clone: string | null;
  promotable?: boolean;
  unmanaged?: boolean;
  disabled?: boolean;
  level: HaLevel;
  detail?: string;
}

export interface PacemakerFailedAction {
  resource: string | null;
  operation: string | null;
  node: string | null;
  reason: string | null;
  exit_reason: string | null;
  when: string | null;
  raw: string;
}

export interface PacemakerDaemon {
  name: string;
  state: string;
  level: HaLevel;
}

export interface PacemakerStatus {
  parsed: boolean;
  level: HaLevel;
  problems: HaProblem[];
  error: string | null;
  cluster_name: string | null;
  stack: string | null;
  dc: string | null;
  dc_version: string | null;
  quorum: boolean | null;
  last_updated: string | null;
  nodes_configured: number | null;
  resources_configured: number | null;
  resources_disabled: number | null;
  nodes: PacemakerNode[];
  resources: PacemakerResource[];
  failed_actions: PacemakerFailedAction[];
  daemons: PacemakerDaemon[];
  primary_node: string | null;
  vip_node: string | null;
  raw: string;
  command: string | null;
}

export interface CorosyncPeer {
  nodeid: number;
  status: string;
  level: HaLevel;
  detail?: string;
}

export interface CorosyncLink {
  kind: 'link' | 'ring' | string;
  id: number;
  transport: string | null;
  address: string | null;
  status_text: string | null;
  peers: CorosyncPeer[];
  level: HaLevel;
}

export interface CorosyncMember {
  nodeid: number;
  votes: number;
  qdevice: string | null;
  name: string;
  local: boolean;
}

export interface CorosyncQuorum {
  parsed: boolean;
  level: HaLevel;
  error: string | null;
  quorate: boolean | null;
  expected_votes: number | null;
  total_votes: number | null;
  quorum: number | null;
  activity_blocked: boolean;
  flags: string[];
  members: CorosyncMember[];
}

export interface CorosyncStatus {
  parsed: boolean;
  level: HaLevel;
  problems: HaProblem[];
  error: string | null;
  links: { parsed: boolean; error: string | null; local_node_id: number | null; transport: string | null; links: CorosyncLink[] };
  quorum: CorosyncQuorum;
  raw: string;
  command: string | null;
}

export interface DrbdVolume {
  volume: string;
  disk: string | null;
  sync_percent: number | null;
  level: HaLevel;
}

export interface DrbdPeerVolume {
  volume: string;
  peer_disk: string | null;
  replication: string | null;
  sync_percent: number | null;
  level: HaLevel;
}

export interface DrbdPeer {
  name: string;
  role: string | null;
  connection: string;
  connection_level: HaLevel;
  level: HaLevel;
  volumes: DrbdPeerVolume[];
}

export interface DrbdResource {
  name: string;
  role: string | null;
  suspended: string | null;
  level: HaLevel;
  volumes: DrbdVolume[];
  peers: DrbdPeer[];
}

export interface DrbdStatus {
  parsed: boolean;
  level: HaLevel;
  problems: HaProblem[];
  error: string | null;
  format: string | null;
  resources: DrbdResource[];
  raw: string;
  command: string | null;
}

export interface HaStatus {
  available: boolean;
  method: string | null;
  level: HaLevel;
  error: string | null;
  pcs: PacemakerStatus | null;
  corosync: CorosyncStatus | null;
  drbd: DrbdStatus | null;
}

const LEVELS: readonly HaLevel[] = ['healthy', 'degraded', 'critical', 'neutral', 'unknown'];

const isObj = (v: unknown): v is Record<string, any> => typeof v === 'object' && v !== null && !Array.isArray(v);
const arr = <T>(v: unknown): T[] => (Array.isArray(v) ? (v as T[]) : []);
const str = (v: unknown): string | null => (typeof v === 'string' && v !== '' ? v : null);
const num = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : null);

export function toHaLevel(v: unknown): HaLevel {
  return typeof v === 'string' && (LEVELS as readonly string[]).includes(v) ? (v as HaLevel) : 'unknown';
}

export function haLevelLabel(level: HaLevel): string {
  switch (level) {
    case 'healthy': return 'Healthy';
    case 'degraded': return 'Degraded';
    case 'critical': return 'Critical';
    case 'neutral': return 'Info';
    case 'unknown': return 'Unknown';
    default: {
      const exhaustive: never = level;
      return exhaustive;
    }
  }
}

const LEVEL_RANK: Record<HaLevel, number> = { neutral: 0, healthy: 0, unknown: 1, degraded: 2, critical: 3 };

export function worstHaLevel(levels: HaLevel[]): HaLevel {
  if (levels.length === 0) return 'unknown';
  const worst = levels.reduce((a, b) => (LEVEL_RANK[b] > LEVEL_RANK[a] ? b : a));
  return worst === 'neutral' ? 'healthy' : worst;
}

function problems(v: unknown): HaProblem[] {
  return arr<any>(v)
    .filter((p) => isObj(p) && typeof p.text === 'string')
    .map((p) => ({ level: toHaLevel(p.level), text: p.text }));
}

export function normalizePacemaker(v: unknown): PacemakerStatus | null {
  if (!isObj(v)) return null;
  const raw = typeof v.raw === 'string' ? v.raw : '';
  return {
    parsed: v.parsed === true,
    level: toHaLevel(v.level),
    problems: problems(v.problems),
    error: str(v.error) ?? (v.parsed === undefined ? 'This server returned Pacemaker status without structured fields.' : null),
    cluster_name: str(v.cluster_name),
    stack: str(v.stack),
    dc: str(v.dc),
    dc_version: str(v.dc_version),
    quorum: typeof v.quorum === 'boolean' ? v.quorum : null,
    last_updated: str(v.last_updated),
    nodes_configured: num(v.nodes_configured),
    resources_configured: num(v.resources_configured),
    resources_disabled: num(v.resources_disabled),
    nodes: arr<any>(v.nodes).filter(isObj).map((n) => ({
      name: String(n.name ?? '?'), state: String(n.state ?? 'unknown'), level: toHaLevel(n.level), detail: str(n.detail) ?? undefined,
    })),
    resources: arr<any>(v.resources).filter(isObj).map((r) => ({
      name: String(r.name ?? '?'),
      agent: str(r.agent),
      state: String(r.state ?? 'Unknown'),
      role: str(r.role),
      node: str(r.node),
      group: str(r.group),
      clone: str(r.clone),
      promotable: r.promotable === true,
      unmanaged: r.unmanaged === true,
      disabled: r.disabled === true,
      level: toHaLevel(r.level),
      detail: str(r.detail) ?? undefined,
    })),
    failed_actions: arr<any>(v.failed_actions).filter(isObj).map((f) => ({
      resource: str(f.resource), operation: str(f.operation), node: str(f.node),
      reason: str(f.reason), exit_reason: str(f.exit_reason), when: str(f.when), raw: String(f.raw ?? ''),
    })),
    daemons: arr<any>(v.daemons).filter(isObj).map((d) => ({
      name: String(d.name ?? '?'), state: String(d.state ?? '?'), level: toHaLevel(d.level),
    })),
    primary_node: str(v.primary_node),
    vip_node: str(v.vip_node),
    raw,
    command: str(v.command),
  };
}

export function normalizeCorosync(v: unknown): CorosyncStatus | null {
  if (!isObj(v)) return null;
  const links = isObj(v.links) ? v.links : {};
  const q = isObj(v.quorum) ? v.quorum : {};
  return {
    parsed: v.parsed === true,
    level: toHaLevel(v.level),
    problems: problems(v.problems),
    error: str(v.error),
    links: {
      parsed: links.parsed === true,
      error: str(links.error),
      local_node_id: num(links.local_node_id),
      transport: str(links.transport),
      links: arr<any>(links.links).filter(isObj).map((l) => ({
        kind: String(l.kind ?? 'link'),
        id: num(l.id) ?? 0,
        transport: str(l.transport),
        address: str(l.address),
        status_text: str(l.status_text),
        level: toHaLevel(l.level),
        peers: arr<any>(l.peers).filter(isObj).map((p) => ({
          nodeid: num(p.nodeid) ?? 0, status: String(p.status ?? 'unknown'), level: toHaLevel(p.level), detail: str(p.detail) ?? undefined,
        })),
      })),
    },
    quorum: {
      parsed: q.parsed === true,
      level: toHaLevel(q.level),
      error: str(q.error),
      quorate: typeof q.quorate === 'boolean' ? q.quorate : null,
      expected_votes: num(q.expected_votes),
      total_votes: num(q.total_votes),
      quorum: num(q.quorum),
      activity_blocked: q.activity_blocked === true,
      flags: arr<any>(q.flags).map(String),
      members: arr<any>(q.members).filter(isObj).map((m) => ({
        nodeid: num(m.nodeid) ?? 0, votes: num(m.votes) ?? 0, qdevice: str(m.qdevice), name: String(m.name ?? '?'), local: m.local === true,
      })),
    },
    raw: typeof v.raw === 'string' ? v.raw : '',
    command: str(v.command),
  };
}

export function normalizeDrbd(v: unknown): DrbdStatus | null {
  if (!isObj(v)) return null;
  return {
    parsed: v.parsed === true,
    level: toHaLevel(v.level),
    problems: problems(v.problems),
    error: str(v.error) ?? (v.parsed === undefined ? 'This server returned DRBD status without structured fields.' : null),
    format: str(v.format),
    resources: arr<any>(v.resources).filter(isObj).map((r) => ({
      name: String(r.name ?? '?'),
      role: str(r.role),
      suspended: str(r.suspended),
      level: toHaLevel(r.level),
      volumes: arr<any>(r.volumes).filter(isObj).map((vol) => ({
        volume: String(vol.volume ?? '0'), disk: str(vol.disk), sync_percent: num(vol.sync_percent), level: toHaLevel(vol.level),
      })),
      peers: arr<any>(r.peers).filter(isObj).map((p) => ({
        name: String(p.name ?? '?'),
        role: str(p.role),
        connection: String(p.connection ?? 'Unknown'),
        connection_level: toHaLevel(p.connection_level),
        level: toHaLevel(p.level),
        volumes: arr<any>(p.volumes).filter(isObj).map((pv) => ({
          volume: String(pv.volume ?? '0'), peer_disk: str(pv.peer_disk), replication: str(pv.replication),
          sync_percent: num(pv.sync_percent), level: toHaLevel(pv.level),
        })),
      })),
    })),
    raw: typeof v.raw === 'string' ? v.raw : '',
    command: str(v.command),
  };
}

export function normalizeHa(v: unknown): HaStatus | null {
  if (!isObj(v)) return null;
  const pcs = normalizePacemaker(v.pcs);
  const corosync = normalizeCorosync(v.corosync);
  const drbd = normalizeDrbd(v.drbd);
  const parsedLevels = [pcs, corosync, drbd].filter((x) => x?.parsed).map((x) => x!.level);
  return {
    available: v.available === true,
    method: str(v.method),
    level: v.level ? toHaLevel(v.level) : worstHaLevel(parsedLevels),
    error: str(v.error),
    pcs,
    corosync,
    drbd,
  };
}

export interface DrbdRow {
  key: string;
  node: string;
  isLocal: boolean;
  role: string | null;
  volume: string;
  disk: string | null;
  diskLevel: HaLevel;
  connection: string | null;
  connectionLevel: HaLevel | null;
  replication: string | null;
  syncPercent: number | null;
}

/** One table row per (node, volume): this node first, then each peer. */
export function drbdRows(res: DrbdResource): DrbdRow[] {
  const rows: DrbdRow[] = res.volumes.map((v) => ({
    key: `local-${v.volume}`,
    node: 'This node',
    isLocal: true,
    role: res.role,
    volume: v.volume,
    disk: v.disk,
    diskLevel: v.level,
    connection: null,
    connectionLevel: null,
    replication: null,
    syncPercent: v.sync_percent,
  }));
  for (const p of res.peers) {
    if (p.volumes.length === 0) {
      rows.push({
        key: `${p.name}-none`,
        node: p.name,
        isLocal: false,
        role: p.role,
        volume: '—',
        disk: null,
        diskLevel: 'unknown',
        connection: p.connection,
        connectionLevel: p.connection_level,
        replication: null,
        syncPercent: null,
      });
      continue;
    }
    for (const v of p.volumes) {
      rows.push({
        key: `${p.name}-${v.volume}`,
        node: p.name,
        isLocal: false,
        role: p.role,
        volume: v.volume,
        disk: v.peer_disk,
        diskLevel: v.level,
        connection: p.connection,
        connectionLevel: p.connection_level,
        replication: v.replication,
        syncPercent: v.sync_percent,
      });
    }
  }
  return rows;
}

/** Problems sorted most severe first, keeping parser order within a level. */
export function sortProblems(list: HaProblem[]): HaProblem[] {
  return list
    .map((p, i) => ({ p, i }))
    .sort((a, b) => LEVEL_RANK[b.p.level] - LEVEL_RANK[a.p.level] || a.i - b.i)
    .map(({ p }) => p);
}
