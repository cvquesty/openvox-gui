import { describe, expect, it } from 'vitest';
import {
  drbdRows, haLevelLabel, normalizeDrbd, normalizeHa, normalizePacemaker, sortProblems,
  toHaLevel, worstHaLevel,
} from './haStatus';
import { HA_DEGRADED, HA_HEALTHY, HA_UNPARSED } from '../test/haSamples';

describe('haStatus levels', () => {
  it('accepts only known levels', () => {
    expect(toHaLevel('critical')).toBe('critical');
    expect(toHaLevel('CRITICAL')).toBe('unknown');
    expect(toHaLevel(undefined)).toBe('unknown');
    expect(toHaLevel(3)).toBe('unknown');
  });

  it('labels every level', () => {
    expect(haLevelLabel('healthy')).toBe('Healthy');
    expect(haLevelLabel('degraded')).toBe('Degraded');
    expect(haLevelLabel('critical')).toBe('Critical');
    expect(haLevelLabel('neutral')).toBe('Info');
    expect(haLevelLabel('unknown')).toBe('Unknown');
  });

  it('picks the worst level', () => {
    expect(worstHaLevel(['healthy', 'degraded', 'neutral'])).toBe('degraded');
    expect(worstHaLevel(['healthy', 'critical'])).toBe('critical');
    expect(worstHaLevel(['neutral'])).toBe('healthy');
    expect(worstHaLevel([])).toBe('unknown');
  });

  it('sorts problems most severe first and keeps order within a level', () => {
    const sorted = sortProblems([
      { level: 'degraded', text: 'a' },
      { level: 'critical', text: 'b' },
      { level: 'degraded', text: 'c' },
    ]);
    expect(sorted.map((p) => p.text)).toEqual(['b', 'a', 'c']);
  });
});

describe('normalizeHa', () => {
  it('returns null for missing payloads', () => {
    expect(normalizeHa(null)).toBeNull();
    expect(normalizeHa('nope')).toBeNull();
    expect(normalizeHa([])).toBeNull();
  });

  it('keeps the parsed healthy sample intact', () => {
    const ha = normalizeHa(HA_HEALTHY)!;
    expect(ha.level).toBe('healthy');
    expect(ha.pcs?.parsed).toBe(true);
    expect(ha.pcs?.nodes.map((n) => n.state)).toEqual(['online', 'online']);
    expect(ha.corosync?.quorum.quorate).toBe(true);
    expect(ha.drbd?.resources[0].name).toBe('ca_data');
  });

  it('keeps the degraded sample problems', () => {
    const ha = normalizeHa(HA_DEGRADED)!;
    expect(ha.level).toBe('critical');
    expect(ha.pcs?.problems.some((p) => p.text.includes('puppetserver is FAILED'))).toBe(true);
    expect(ha.drbd?.resources[0].peers[0].connection).toBe('StandAlone');
  });

  it('marks unparsed output and keeps raw text', () => {
    const ha = normalizeHa(HA_UNPARSED)!;
    expect(ha.pcs?.parsed).toBe(false);
    expect(ha.pcs?.raw).toContain('is pacemaker running');
    expect(ha.drbd?.parsed).toBe(false);
    expect(ha.level).toBe('unknown');
  });

  it('treats a legacy pcs payload (no structured fields) as unparsed with raw', () => {
    const p = normalizePacemaker({ raw: 'Online: [ a b ]', online: ['a', 'b'], resources: [{ name: 'x' }] })!;
    expect(p.parsed).toBe(false);
    expect(p.error).toMatch(/without structured fields/);
    expect(p.raw).toBe('Online: [ a b ]');
    const d = normalizeDrbd({ raw: 'r0 role:Primary' })!;
    expect(d.parsed).toBe(false);
    expect(d.raw).toBe('r0 role:Primary');
  });

  it('survives garbage field types', () => {
    const ha = normalizeHa({
      level: 'bogus',
      pcs: { parsed: true, nodes: 'x', resources: [null, 5, { name: 'r', level: 'weird' }], problems: [{}, { text: 'ok' }] },
      corosync: { parsed: true, links: 'x', quorum: null },
      drbd: { parsed: true, resources: [{ peers: [{ volumes: [{}] }] }] },
    })!;
    expect(ha.level).toBe('unknown');
    expect(ha.pcs?.nodes).toEqual([]);
    expect(ha.pcs?.resources).toHaveLength(1);
    expect(ha.pcs?.resources[0].level).toBe('unknown');
    expect(ha.pcs?.problems).toEqual([{ level: 'unknown', text: 'ok' }]);
    expect(ha.corosync?.links.links).toEqual([]);
    expect(ha.corosync?.quorum.members).toEqual([]);
    expect(drbdRows(ha.drbd!.resources[0])).toHaveLength(1);
  });

  it('derives the overall level when the server omits it', () => {
    const { level: _drop, ...rest } = HA_DEGRADED as Record<string, unknown>;
    expect(normalizeHa(rest)!.level).toBe('critical');
  });
});

describe('drbdRows', () => {
  it('lists this node first, then each peer volume with sync progress', () => {
    const ha = normalizeHa(HA_DEGRADED)!;
    const logs = ha.drbd!.resources.find((r) => r.name === 'ca_logs')!;
    const rows = drbdRows(logs);
    expect(rows.map((r) => r.node)).toEqual(['This node', 'ovca2.example.com']);
    expect(rows[1]).toMatchObject({ replication: 'SyncSource', syncPercent: 42.2, disk: 'Inconsistent', connection: 'Connected' });
  });

  it('keeps a row for a peer without volumes (StandAlone)', () => {
    const ha = normalizeHa(HA_DEGRADED)!;
    const rows = drbdRows(ha.drbd!.resources[0]);
    expect(rows[1]).toMatchObject({ node: 'ovca2.example.com', connection: 'StandAlone', connectionLevel: 'critical', volume: '—' });
  });
});
