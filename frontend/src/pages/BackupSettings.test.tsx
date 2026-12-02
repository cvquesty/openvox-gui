import { act } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { MantineProvider } from '@mantine/core';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { installDomShims } from '../test/domShims';
import { notifications } from '@mantine/notifications';
import { BackupSettings } from './BackupSettings';

const api = vi.hoisted(() => ({
  list: vi.fn(),
  create: vi.fn(),
  verify: vi.fn(),
  remove: vi.fn(),
  get: vi.fn(),
  savePolicy: vi.fn(),
  restore: vi.fn(),
  download: vi.fn(),
  policy: vi.fn(),
}));

vi.mock('../services/api', () => ({ backups: api }));

vi.mock('@mantine/notifications', () => ({
  notifications: { show: vi.fn() },
}));

const ROW = {
  id: '20260102T000000Z-gui-host',
  scope: 'gui',
  mode: 'single',
  label: 'nightly',
  created_at: '2026-01-02T00:00:00Z',
  created_by: 'admin',
  hostname: 'host',
  gui_version: '3.15.0-beta.2',
  size: 10,
};

function button(root: ParentNode, label: string) {
  return [...root.querySelectorAll('button')].find((node) => node.textContent?.includes(label));
}

describe('Settings → Backup', () => {
  let mounted: { el: HTMLDivElement; root: Root } | null = null;

  beforeEach(() => {
    installDomShims();
    api.list.mockReset();
    api.create.mockReset();
    api.verify.mockReset();
    api.restore.mockReset();
    api.savePolicy.mockReset();
    api.list.mockResolvedValue({
      backups: [ROW],
      policy: { retention: 5, schedule: 'nightly' },
    });
    api.create.mockResolvedValue({ ...ROW, id: '20260103T000000Z-gui-host' });
    api.verify.mockResolvedValue({ ok: true, id: ROW.id });
    api.savePolicy.mockResolvedValue({ retention: 5, schedule: 'weekly' });
    api.restore.mockImplementation(async (_id: string, body: { dry_run: boolean; confirm_token?: string }) => {
      if (body.dry_run) {
        return {
          dry_run: true,
          confirm_token: 'confirm-token',
          plan: {
            id: ROW.id,
            scope: 'gui',
            mode: 'single',
            gui_version: '3.15.0-beta.2',
            alembic_revision: '007_provisioning_presets',
            label: 'nightly',
            created_at: ROW.created_at,
            file_count: 3,
            database: 'sqlite',
            hostname: 'host',
          },
        };
      }
      return { ok: true, id: ROW.id, pre_restore_id: 'pre' };
    });
  });

  afterEach(() => {
    if (mounted) {
      act(() => mounted?.root.unmount());
      mounted.el.remove();
      mounted = null;
    }
  });

  async function mount() {
    const el = document.createElement('div');
    document.body.appendChild(el);
    const root = createRoot(el);
    await act(async () => {
      root.render(
        <MantineProvider>
          <BackupSettings />
        </MantineProvider>,
      );
    });
    await act(async () => {
      await Promise.resolve();
    });
    mounted = { el, root };
    return el;
  }

  it('lists backups and creates one', async () => {
    const el = await mount();
    expect(el.textContent).toContain('20260102T000000Z-gui-host');
    expect(el.textContent).toContain('nightly');
    const create = button(el, 'Create backup');
    expect(create).toBeTruthy();
    await act(async () => {
      create?.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    });
    expect(api.create).toHaveBeenCalledWith({ scope: 'gui', label: '' });
  });

  it('reports skipped paths when create returns warnings', async () => {
    api.create.mockResolvedValue({
      ...ROW,
      id: '20260103T000000Z-gui-host',
      warnings: ['skipped unreadable path /etc/systemd/system/openvox-gui.service: PermissionError'],
    });
    const el = await mount();
    await act(async () => {
      button(el, 'Create backup')?.dispatchEvent(new MouseEvent('click', { bubbles: true }));
      await Promise.resolve();
    });
    expect(notifications.show).toHaveBeenCalledWith(expect.objectContaining({
      title: 'Backup created with warnings',
      color: 'yellow',
    }));
    api.get.mockResolvedValue({
      ...ROW,
      entries: [],
      warnings: ['skipped unreadable path /etc/systemd/system/openvox-gui.service: PermissionError'],
    });
    await act(async () => {
      button(el, 'Inspect')?.dispatchEvent(new MouseEvent('click', { bubbles: true }));
      await Promise.resolve();
    });
    expect(el.querySelector('[data-testid="backup-warnings"]')?.textContent).toContain('openvox-gui.service');
  });

  it('verifies a backup', async () => {
    const el = await mount();
    const verify = button(el, 'Verify');
    await act(async () => {
      verify?.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    });
    expect(api.verify).toHaveBeenCalledWith(ROW.id);
  });

  it('previews a restore and then confirms it', async () => {
    const el = await mount();
    const restore = el.querySelector('[data-testid="open-restore"]') as HTMLButtonElement;
    await act(async () => {
      restore.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    });
    const panel = el.querySelector('[data-testid="backup-restore"]') as HTMLElement;
    expect(panel).toBeTruthy();
    const input = panel.querySelector('input') as HTMLInputElement;
    const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value')?.set;
    await act(async () => {
      setter?.call(input, 'reauth');
      input.dispatchEvent(new Event('input', { bubbles: true }));
      input.dispatchEvent(new Event('change', { bubbles: true }));
    });
    await act(async () => {
      button(panel, 'Preview restore')?.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    });
    expect(api.restore).toHaveBeenCalledWith(ROW.id, { dry_run: true }, 'reauth');
    expect(panel.textContent).toContain('sqlite');
    await act(async () => {
      button(panel, 'Restore now')?.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    });
    expect(api.restore).toHaveBeenCalledWith(
      ROW.id,
      { dry_run: false, confirm_token: 'confirm-token' },
      'reauth',
    );
  });

  it('saves the retention policy', async () => {
    const el = await mount();
    await act(async () => {
      button(el, 'Save policy')?.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    });
    expect(api.savePolicy).toHaveBeenCalled();
    const body = api.savePolicy.mock.calls[0][0];
    expect(body.retention).toBe(5);
    expect(body.schedule).toBe('nightly');
  });
});
