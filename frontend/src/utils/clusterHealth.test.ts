import { describe, expect, it } from 'vitest';
import {
  caCounts, caSummaryLabel, haClusterTitle, haClusters, memberDetail, memberRawError,
  memberState, memberStateLabel, roleSummaryLabel, countStates,
} from './clusterHealth';

describe('clusterHealth helpers', () => {
  it('reads backend state and falls back to healthy', () => {
    expect(memberState({ fqdn: 'a', role: 'ca', port: 8140, state: 'standby', healthy: true })).toBe('standby');
    expect(memberState({ fqdn: 'a', role: 'ca', port: 8140, state: 'bogus', healthy: false })).toBe('failed');
    expect(memberState({ fqdn: 'a', role: 'compiler', port: 8140, healthy: true })).toBe('active');
    expect(memberStateLabel('active', 'ca')).toBe('Active');
    expect(memberStateLabel('active', 'puppetdb')).toBe('Healthy');
    expect(memberStateLabel('standby', 'ca')).toBe('Standby');
  });

  it('prefers the state detail and hides a raw error that repeats it', () => {
    const m = { fqdn: 'a', role: 'ca', port: 8140, state_detail: 'Standby (Pacemaker)', error: 'Port 8140 closed (connection refused)', error_raw: 'All connection attempts failed' };
    expect(memberDetail(m)).toBe('Standby (Pacemaker)');
    expect(memberRawError(m)).toBe('All connection attempts failed');
    expect(memberRawError({ ...m, error_raw: m.error })).toBeNull();
    expect(memberDetail({ fqdn: 'b', role: 'puppetdb', port: 8081, version: '8.9.0', body: 'running', query_nodes: { ok: false, error: 'HTTP 500' } }))
      .toBe('v8.9.0 · running · query: HTTP 500');
  });

  it('counts CA states from the summary or from rows', () => {
    expect(caSummaryLabel(caCounts({ ca_active: 2, ca_standby: 2, ca_failed: 0, ca_total: 4 }, []))).toBe('CA: 2 active, 2 standby, 0 failed');
    const rows = [
      { fqdn: 'a', role: 'ca', port: 8140, healthy: true },
      { fqdn: 'b', role: 'ca', port: 8140, healthy: false },
      { fqdn: 'c', role: 'compiler', port: 8140, healthy: true },
    ];
    expect(caSummaryLabel(caCounts({ ca_healthy: 1, ca_total: 2 }, rows))).toBe('CA: 1 active, 0 standby, 1 failed');
    expect(roleSummaryLabel('Compilers', countStates(rows, 'compiler'))).toBe('Compilers: 1 of 1 healthy');
  });

  it('lists HA clusters from either backend shape', () => {
    expect(haClusters(null)).toEqual([]);
    expect(haClusters({ ha: { available: true } })).toHaveLength(1);
    const list = haClusters({ ha_clusters: [{ name: 'ovca', site: 'atlc.example.com', members: ['x'], active_nodes: ['x'] }] });
    expect(list[0].activeNodes).toEqual(['x']);
    expect(haClusterTitle(list[0])).toBe('Cluster ovca (atlc.example.com)');
    expect(haClusterTitle({ ...list[0], name: null, site: null })).toBe('CA HA cluster');
  });
});
