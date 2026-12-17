import { act, type ReactNode } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { MantineProvider } from '@mantine/core';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { ClusterHealthPanel } from './ClusterHealthPanel';
import { installDomShims } from '../test/domShims';
import { HA_HEALTHY } from '../test/haSamples';
import type { ClusterMember } from '../utils/clusterHealth';

const REFUSED = 'Port 8140 closed (connection refused)';
const STANDBY_DETAIL = 'Standby (Pacemaker) — puppetserver active on ovca1.example.com';

function caRow(fqdn: string, state: string, detail: string, extra: Partial<ClusterMember> = {}): ClusterMember {
  return {
    fqdn, role: 'ca', port: '8140', state, state_detail: detail,
    healthy: state !== 'failed', ...extra,
  };
}

const PAIR: ClusterMember[] = [
  { fqdn: 'ovcompiler1.example.com', role: 'compiler', port: '8140', healthy: true, state: 'active', body: 'running' },
  caRow('ovca1.example.com', 'active', 'Active (Pacemaker) — puppetserver running'),
  caRow('ovca2.example.com', 'standby', STANDBY_DETAIL, { error: REFUSED, error_raw: 'All connection attempts failed' }),
];

const PAIR_FULL = {
  summary: { ca_active: 1, ca_standby: 1, ca_failed: 0, ca_total: 2, ha_level: 'healthy' },
  ha: HA_HEALTHY,
  ha_clusters: [{ ...HA_HEALTHY, name: 'ovca', site: 'example.com', members: ['ovca1.example.com', 'ovca2.example.com'], active_nodes: ['ovca1.example.com'] }],
};

function mount(ui: ReactNode) {
  const el = document.createElement('div');
  document.body.appendChild(el);
  const root = createRoot(el);
  act(() => {
    root.render(<MantineProvider>{ui}</MantineProvider>);
  });
  return { el, root };
}

function row(el: HTMLElement, fqdn: string): HTMLTableRowElement {
  const tr = Array.from(el.querySelectorAll('table[aria-label="Cluster members"] tbody tr'))
    .find((r) => r.textContent?.includes(fqdn));
  expect(tr).toBeTruthy();
  return tr as HTMLTableRowElement;
}

function badgeIn(tr: HTMLElement): HTMLElement {
  const badge = tr.querySelector('.mantine-Badge-root');
  expect(badge).not.toBeNull();
  return badge as HTMLElement;
}

describe('ClusterHealthPanel', () => {
  let mounted: { el: HTMLDivElement; root: Root } | null = null;

  beforeEach(() => installDomShims());

  afterEach(() => {
    if (mounted) {
      act(() => mounted?.root.unmount());
      mounted.el.remove();
      mounted = null;
    }
  });

  it('shows a Pacemaker standby as Standby, never as failed', () => {
    mounted = mount(<ClusterHealthPanel members={PAIR} full={PAIR_FULL} onRefresh={() => {}} />);
    const standby = row(mounted.el, 'ovca2.example.com');
    expect(standby.dataset.state).toBe('standby');
    const badge = badgeIn(standby);
    expect(badge.textContent).toBe('Standby');
    expect(badge.getAttribute('data-size')).toBe('xl');
    expect(badge.getAttribute('data-variant')).toBe('filled');
    expect(standby.textContent).toContain(STANDBY_DETAIL);
    expect(standby.textContent).not.toMatch(/unhealthy|Failed/);
    expect(badgeIn(row(mounted.el, 'ovca1.example.com')).textContent).toBe('Active');
    expect(badgeIn(row(mounted.el, 'ovcompiler1.example.com')).textContent).toBe('Healthy');
  });

  it('summarises CA members as active, standby and failed', () => {
    mounted = mount(<ClusterHealthPanel members={PAIR} full={PAIR_FULL} onRefresh={() => {}} />);
    const summary = mounted.el.querySelector('[data-testid="cluster-summary"]')!;
    expect(summary.textContent).toContain('CA: 1 active, 1 standby, 0 failed');
    expect(summary.textContent).toContain('Compilers: 1 of 1 healthy');
    expect(summary.textContent).toContain('HA: Healthy');
    expect(summary.textContent).toContain('ovca: puppetserver on ovca1.example.com');
    expect(summary.textContent).not.toMatch(/ca \d+\/\d+/);
    const badges = Array.from(summary.querySelectorAll('.mantine-Badge-root'));
    expect(badges.every((b) => b.getAttribute('data-size') === 'xl')).toBe(true);
    const caBadge = badges.find((b) => b.textContent?.startsWith('CA:'))!;
    expect(caBadge.getAttribute('data-variant')).toBe('light');
  });

  it('marks a failed member red and keeps the raw error behind a disclosure', () => {
    const members = [
      caRow('ovca1.example.com', 'failed', `Active node (Pacemaker), but Puppet Server is not answering: ${REFUSED}`, {
        error: REFUSED, error_raw: 'All connection attempts failed',
      }),
      caRow('ovca2.example.com', 'standby', STANDBY_DETAIL),
    ];
    const full = { ...PAIR_FULL, summary: { ...PAIR_FULL.summary, ca_active: 0, ca_failed: 1 } };
    mounted = mount(<ClusterHealthPanel members={members} full={full} onRefresh={() => {}} />);
    const failed = row(mounted.el, 'ovca1.example.com');
    expect(badgeIn(failed).textContent).toBe('Failed');
    expect(failed.querySelector('details summary')?.textContent).toBe('Raw error');
    expect(failed.querySelector('details pre')?.textContent).toBe('All connection attempts failed');
    const caBadge = Array.from(mounted.el.querySelectorAll('[data-testid="cluster-summary"] .mantine-Badge-root'))
      .find((b) => b.textContent?.startsWith('CA:'))!;
    expect(caBadge.textContent).toBe('CA: 0 active, 1 standby, 1 failed');
    expect(caBadge.getAttribute('data-variant')).toBe('filled');
  });

  it('falls back to healthy flags from an older backend', () => {
    const members: ClusterMember[] = [
      { fqdn: 'ovca1.example.com', role: 'ca', port: '8140', healthy: true, body: 'running' },
      { fqdn: 'ovca2.example.com', role: 'ca', port: '8140', healthy: false, error: 'All connection attempts failed' },
    ];
    mounted = mount(<ClusterHealthPanel members={members} full={{ summary: { ca_healthy: 1, ca_total: 2 }, ha: HA_HEALTHY }} onRefresh={() => {}} />);
    expect(mounted.el.textContent).toContain('CA: 1 active, 0 standby, 1 failed');
    expect(badgeIn(row(mounted.el, 'ovca2.example.com')).textContent).toBe('Failed');
    expect(row(mounted.el, 'ovca2.example.com').querySelector('details')).toBeNull();
    expect(mounted.el.textContent).toContain('Overall HA health');
  });

  it('renders one HA pane per CA cluster', () => {
    const atlc = { ...HA_HEALTHY, name: 'ovca', site: 'atlc.example.com', members: ['ovca1.atlc.example.com', 'ovca2.atlc.example.com'], active_nodes: ['ovca1.atlc.example.com'] };
    const pdxc = { ...HA_HEALTHY, name: 'ovca', site: 'pdxc.example.com', members: ['ovca1.pdxc.example.com', 'ovca2.pdxc.example.com'], active_nodes: ['ovca2.pdxc.example.com'] };
    mounted = mount(<ClusterHealthPanel members={[]} full={{ summary: {}, ha: atlc, ha_clusters: [atlc, pdxc] }} onRefresh={() => {}} />);
    const headings = Array.from(mounted.el.querySelectorAll('h3')).map((h) => h.textContent);
    expect(headings).toContain('Pacemaker / Corosync / DRBD (CA HA) — Cluster ovca (atlc.example.com)');
    expect(headings).toContain('Pacemaker / Corosync / DRBD (CA HA) — Cluster ovca (pdxc.example.com)');
    expect(mounted.el.textContent).toContain('CA members: ovca1.pdxc.example.com, ovca2.pdxc.example.com');
    expect(mounted.el.textContent).toContain('ovca: puppetserver on ovca2.pdxc.example.com');
    expect(mounted.el.textContent).toContain('No members configured');
  });
});
