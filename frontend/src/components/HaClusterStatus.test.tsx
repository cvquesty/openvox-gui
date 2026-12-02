import { act, type ReactNode } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { MantineProvider } from '@mantine/core';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { HaClusterStatus } from './HaClusterStatus';
import { installDomShims } from '../test/domShims';
import { HA_DEGRADED, HA_HEALTHY, HA_UNPARSED } from '../test/haSamples';

function mount(ui: ReactNode) {
  const el = document.createElement('div');
  document.body.appendChild(el);
  const root = createRoot(el);
  act(() => {
    root.render(<MantineProvider>{ui}</MantineProvider>);
  });
  return { el, root };
}

function buttonByText(el: HTMLElement, text: string): HTMLButtonElement[] {
  return Array.from(el.querySelectorAll('button')).filter((b) => b.textContent?.trim() === text) as HTMLButtonElement[];
}

describe('HaClusterStatus', () => {
  let mounted: { el: HTMLDivElement; root: Root } | null = null;

  beforeEach(() => installDomShims());

  afterEach(() => {
    if (mounted) {
      act(() => mounted?.root.unmount());
      mounted.el.remove();
      mounted = null;
    }
  });

  it('renders a structured healthy cluster', () => {
    mounted = mount(<HaClusterStatus ha={HA_HEALTHY} />);
    const text = mounted.el.textContent || '';
    expect(text).toContain('Overall HA health');
    expect(text).toContain('Has quorum');
    expect(text).toContain('2 of 2');
    expect(text).toContain('Collected over Bolt from ovca1.example.com');
    expect(text).toContain('drbd_ca-clone');
    expect(text).toContain('Promoted');
    expect(text).toContain('UpToDate');
    expect(text).not.toContain('need attention');
    expect(mounted.el.querySelectorAll('table[aria-label="Pacemaker resources"] tbody tr')).toHaveLength(7);
  });

  it('spells out problem states in words, not only color', () => {
    mounted = mount(<HaClusterStatus ha={HA_DEGRADED} />);
    const text = mounted.el.textContent || '';
    expect(text).toContain('Critical');
    expect(text).toContain('OFFLINE');
    expect(text).toContain('FAILED');
    expect(text).toContain('StandAlone');
    expect(text).toContain('DISCONNECTED');
    expect(text).toContain('Votes missing');
    expect(text).toContain('SyncSource — 42.2% done');
    expect(text).toContain('Unable to connect to vCenter');
    expect(text).toMatch(/issues need attention/);
    expect(mounted.el.querySelector('[aria-label="Resync 42.2% complete"]')).not.toBeNull();
  });

  it('keeps raw output behind a toggle and offers copy', () => {
    mounted = mount(<HaClusterStatus ha={HA_HEALTHY} />);
    const toggles = buttonByText(mounted.el, 'Show raw output');
    expect(toggles).toHaveLength(3);
    expect(toggles[0].getAttribute('aria-expanded')).toBe('false');
    expect(buttonByText(mounted.el, 'Copy')).toHaveLength(0);
    act(() => toggles[0].click());
    expect(toggles[0].getAttribute('aria-expanded')).toBe('true');
    expect(toggles[0].textContent).toContain('Hide raw output');
    expect(buttonByText(mounted.el, 'Copy')).toHaveLength(1);
    const raw = mounted.el.querySelector('[data-testid="ha-raw-output"]');
    expect(raw?.textContent).toContain('Full List of Resources:');
  });

  it('falls back to readable raw output when nothing could be parsed', () => {
    mounted = mount(<HaClusterStatus ha={HA_UNPARSED} />);
    const text = mounted.el.textContent || '';
    expect(text).toContain('Pacemaker (pcs status) output could not be read as structured status');
    expect(text).toContain('DRBD (drbdadm status) output could not be read');
    expect(text).toContain('Corosync');
    expect(buttonByText(mounted.el, 'Hide raw output').length).toBe(3);
    const raws = Array.from(mounted.el.querySelectorAll('[data-testid="ha-raw-output"]')).map((n) => n.textContent);
    expect(raws.some((r) => r?.includes('is pacemaker running'))).toBe(true);
    expect(raws.some((r) => r?.includes('not defined in your config'))).toBe(true);
  });

  it('shows the older backend shape as raw text instead of crashing', () => {
    mounted = mount(
      <HaClusterStatus ha={{ available: true, method: 'local_pcs', pcs: { raw: 'Online: [ a b ]', online: ['a', 'b'] }, drbd: { raw: 'r0 role:Primary' } }} />,
    );
    const text = mounted.el.textContent || '';
    expect(text).toContain('without structured fields');
    expect(text).toContain('Corosync status was not collected');
    expect(text).toContain('Online: [ a b ]');
  });

  it('handles empty and malformed payloads', () => {
    mounted = mount(<HaClusterStatus ha={null} />);
    expect(mounted.el.textContent).toContain('No high-availability data yet');
    act(() => {
      mounted!.root.render(
        <MantineProvider><HaClusterStatus ha={{ pcs: 'x', corosync: 7, drbd: [], error: 'bolt HA probe failed: timeout' }} /></MantineProvider>,
      );
    });
    const text = mounted.el.textContent || '';
    expect(text).toContain('bolt HA probe failed: timeout');
    expect(text).toContain('Pacemaker status was not collected');
  });
});
