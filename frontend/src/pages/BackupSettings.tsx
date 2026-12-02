/**
 * Settings → Backup. Thin client of /api/v1/backups.
 *
 * On clustered installs each console keeps its own archives. The API merges
 * every console into one list; actions carry the owning console (`node`).
 */
import { useCallback, useEffect, useState } from 'react';
import {
  Alert, Box, Button, Card, Group, Loader, NumberInput, PasswordInput, Select,
  Stack, Table, Text, TextInput, Title,
} from '@mantine/core';
import { notifications } from '@mantine/notifications';
import {
  backups,
  type BackupConsoleStatus,
  type BackupManifest,
  type BackupPlan,
  type BackupSummary,
} from '../services/api';
import { StatusBadge } from '../components/StatusBadge';

const SCOPES = [
  { value: 'gui', label: 'GUI' },
  { value: 'estate', label: 'Estate (local files; remote Bolt is scaffolded)' },
];

const SCOPE_LABEL: Record<string, string> = { gui: 'GUI', estate: 'Estate' };
const NOWRAP = { whiteSpace: 'nowrap' } as const;
const BADGE_MIN = 130;

const SCHEDULES = [
  { value: 'nightly', label: 'Nightly' },
  { value: 'weekly', label: 'Weekly' },
  { value: 'disabled', label: 'Disabled' },
];

interface Target {
  id: string;
  node?: string;
}

interface PendingBackup {
  scope: string;
  label: string;
  startedAt: Date;
}

/** Turn `API Error 400: {"code":"error","message":"..."}` into the message text. */
function errorText(err: unknown): string {
  const raw = err instanceof Error ? err.message : String(err ?? 'Request failed');
  const match = /^API Error (\d+): ([\s\S]*)$/.exec(raw);
  if (!match) return raw;
  const [, status, rest] = match;
  try {
    const parsed = JSON.parse(rest) as { message?: unknown };
    if (parsed && typeof parsed.message === 'string') return `${parsed.message} (HTTP ${status})`;
  } catch {
    // plain-text detail
  }
  return `${rest} (HTTP ${status})`;
}

function formatBytes(n: number): string {
  if (!n || n < 0) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB', 'TB'];
  let i = 0;
  let v = n;
  while (v >= 1024 && i < units.length - 1) {
    v /= 1024;
    i++;
  }
  return `${v.toFixed(v >= 100 || i === 0 ? 0 : v >= 10 ? 1 : 2)} ${units[i]}`;
}

function formatWhen(value: string | Date): string {
  const when = value instanceof Date ? value : new Date(value);
  if (Number.isNaN(when.getTime())) return String(value || '');
  return when.toLocaleString(undefined, {
    year: 'numeric', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit',
  });
}

function notifyError(err: unknown) {
  notifications.show({ title: 'Backup', message: errorText(err), color: 'red', autoClose: false });
}

export function BackupSettings() {
  const [rows, setRows] = useState<BackupSummary[]>([]);
  const [clustered, setClustered] = useState(false);
  const [consoles, setConsoles] = useState<BackupConsoleStatus[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [listError, setListError] = useState<string | null>(null);
  const [retention, setRetention] = useState<number>(5);
  const [schedule, setSchedule] = useState<string>('nightly');
  const [scope, setScope] = useState<string>('gui');
  const [label, setLabel] = useState('');
  const [busy, setBusy] = useState(false);
  const [pending, setPending] = useState<PendingBackup | null>(null);
  const [createError, setCreateError] = useState<string | null>(null);
  const [manifest, setManifest] = useState<BackupManifest | null>(null);
  const [restore, setRestore] = useState<Target | null>(null);
  const [password, setPassword] = useState('');
  const [plan, setPlan] = useState<BackupPlan | null>(null);
  const [confirmToken, setConfirmToken] = useState('');
  const [download, setDownload] = useState<Target | null>(null);

  const load = useCallback(async () => {
    try {
      const data = await backups.list();
      setRows([...data.backups].sort((a, b) => (b.created_at || '').localeCompare(a.created_at || '')));
      setClustered(Boolean(data.clustered));
      setConsoles(data.nodes || []);
      setRetention(data.policy.retention);
      setSchedule(data.policy.schedule);
      setListError(null);
    } catch (err) {
      setListError(errorText(err));
    } finally {
      setLoaded(true);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function onCreate() {
    setBusy(true);
    setCreateError(null);
    setPending({ scope, label, startedAt: new Date() });
    try {
      const created = await backups.create({ scope, label });
      const warnings = created.warnings || [];
      if (warnings.length > 0) {
        notifications.show({
          title: 'Backup created with warnings',
          message: warnings.join('\n'),
          color: 'yellow',
        });
      } else {
        notifications.show({ title: 'Backup created', message: created.label || created.id, color: 'green' });
      }
      setLabel('');
    } catch (err) {
      setCreateError(errorText(err));
    } finally {
      setPending(null);
      await load();
      setBusy(false);
    }
  }

  async function onVerify(row: BackupSummary) {
    setBusy(true);
    try {
      await backups.verify(row.id, row.node);
      notifications.show({ title: 'Verified', message: row.label || row.id, color: 'green' });
    } catch (err) {
      notifyError(err);
    } finally {
      setBusy(false);
    }
  }

  async function onDelete(row: BackupSummary) {
    setBusy(true);
    try {
      await backups.remove(row.id, row.node);
    } catch (err) {
      notifyError(err);
    } finally {
      await load();
      setBusy(false);
    }
  }

  async function onShow(row: BackupSummary) {
    try {
      setManifest(await backups.get(row.id, row.node));
    } catch (err) {
      notifyError(err);
    }
  }

  async function onSavePolicy() {
    setBusy(true);
    try {
      const saved = await backups.savePolicy({ retention, schedule });
      setRetention(saved.retention);
      setSchedule(saved.schedule);
      const failed = (saved.nodes || []).filter((node) => !node.ok);
      if (failed.length > 0) {
        notifications.show({
          title: 'Policy saved on some consoles',
          message: failed.map((node) => `${node.node}: ${node.error}`).join('\n'),
          color: 'yellow',
          autoClose: false,
        });
      } else {
        notifications.show({ title: 'Policy saved', message: `Keep ${saved.retention}`, color: 'green' });
      }
    } catch (err) {
      notifyError(err);
    } finally {
      setBusy(false);
    }
  }

  async function onPreview() {
    if (!restore) return;
    setBusy(true);
    try {
      const preview = await backups.restore(restore.id, { dry_run: true }, password, restore.node);
      if (!('confirm_token' in preview)) {
        throw new Error('Dry run did not return a confirm token');
      }
      setPlan(preview.plan);
      setConfirmToken(preview.confirm_token);
    } catch (err) {
      notifyError(err);
    } finally {
      setBusy(false);
    }
  }

  async function onApplyRestore() {
    if (!restore || !confirmToken) return;
    setBusy(true);
    try {
      const applied = await backups.restore(
        restore.id,
        { dry_run: false, confirm_token: confirmToken },
        password,
        restore.node,
      );
      notifications.show({
        title: 'Restore finished',
        message: 'pre_restore_id' in applied && applied.pre_restore_id
          ? `Pre-restore backup ${applied.pre_restore_id}`
          : restore.id,
        color: 'green',
      });
      setRestore(null);
      setPlan(null);
      setConfirmToken('');
      setPassword('');
      await load();
    } catch (err) {
      notifyError(err);
    } finally {
      setBusy(false);
    }
  }

  async function onDownload() {
    if (!download) return;
    setBusy(true);
    try {
      const blob = await backups.download(download.id, password, download.node);
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = `${download.id}.ovbk`;
      anchor.click();
      URL.revokeObjectURL(url);
      setDownload(null);
      setPassword('');
    } catch (err) {
      notifyError(err);
    } finally {
      setBusy(false);
    }
  }

  const unreachable = consoles.filter((node) => !node.ok);
  const columns = clustered ? 7 : 6;

  return (
    <Stack data-testid="backup-settings" data-restore={restore?.id ?? ''}>
      <div>
        <Title order={3}>Backup</Title>
        <Text size="md" c="dimmed">
          Encrypted age archives of the GUI. The passphrase stays in config/backup.conf and is never stored in the archive.
          Estate scope collects local role files; remote Bolt collection is scaffolded until a live cluster is available.
        </Text>
      </div>

      <Card withBorder>
        <Stack>
          <Text fw={600} size="lg">Create backup</Text>
          <Group align="flex-end">
            <Select label="Scope" size="md" data={SCOPES} value={scope} onChange={(value) => setScope(value || 'gui')} w={380} />
            <TextInput label="Label" size="md" value={label} onChange={(event) => setLabel(event.currentTarget.value)} w={260} />
            <Button size="md" onClick={onCreate} loading={busy} disabled={busy}>Create backup</Button>
          </Group>
          {pending && (
            <Alert color="blue" data-testid="backup-running" icon={<Loader size="sm" />}>
              <Text size="md">
                Backup running ({SCOPE_LABEL[pending.scope] || pending.scope}
                {pending.label ? `, "${pending.label}"` : ''}). The list below refreshes when it finishes.
              </Text>
            </Alert>
          )}
          {createError && (
            <Alert
              color="red"
              title="Backup failed"
              data-testid="backup-create-error"
              withCloseButton
              onClose={() => setCreateError(null)}
            >
              <Text size="md">{createError}</Text>
            </Alert>
          )}
        </Stack>
      </Card>

      <Card withBorder>
        <Stack>
          <Text fw={600} size="lg">Retention</Text>
          <Group align="flex-end">
            <NumberInput
              label="Keep"
              size="md"
              min={1}
              max={100}
              value={retention}
              onChange={(value) => setRetention(typeof value === 'number' ? value : 5)}
              w={120}
            />
            <Select label="Schedule" size="md" data={SCHEDULES} value={schedule} onChange={(value) => setSchedule(value || 'nightly')} w={200} />
            <Button size="md" variant="light" onClick={onSavePolicy} loading={busy}>Save policy</Button>
          </Group>
          <Text size="sm" c="dimmed">
            The nightly timer runs ovox backup create and ovox backup prune --keep 5. Saving the policy updates retention for API creates
            {clustered ? ' on every console' : ''}.
          </Text>
        </Stack>
      </Card>

      <Card withBorder data-testid="backup-list">
        <Stack>
          <Group justify="space-between">
            <Text fw={600} size="lg">Backups{loaded && !listError ? ` (${rows.length})` : ''}</Text>
            <Button size="sm" variant="subtle" onClick={() => void load()} disabled={busy}>Refresh</Button>
          </Group>
          {listError && (
            <Alert color="red" title="Could not load backups" data-testid="backup-list-error">
              <Text size="md">{listError}</Text>
            </Alert>
          )}
          {unreachable.length > 0 && (
            <Alert color="yellow" title="Some consoles did not answer" data-testid="backup-consoles-warning">
              {unreachable.map((node) => (
                <Text key={node.node} size="md">
                  {node.node}: {node.error || 'no response'}. Its backups are not listed.
                </Text>
              ))}
            </Alert>
          )}
          <Table striped highlightOnHover fz="md" verticalSpacing="sm">
            <Table.Thead>
              <Table.Tr>
                <Table.Th>Created</Table.Th>
                <Table.Th>Label</Table.Th>
                <Table.Th>Scope</Table.Th>
                {clustered && <Table.Th>Console</Table.Th>}
                <Table.Th>Size</Table.Th>
                <Table.Th>Status</Table.Th>
                <Table.Th>Actions</Table.Th>
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {pending && (
                <Table.Tr data-testid="backup-row-running">
                  <Table.Td><Text size="md">{formatWhen(pending.startedAt)}</Text></Table.Td>
                  <Table.Td><Text size="md">{pending.label || '—'}</Text></Table.Td>
                  <Table.Td style={NOWRAP}><Text size="md">{SCOPE_LABEL[pending.scope] || pending.scope}</Text></Table.Td>
                  {clustered && <Table.Td style={NOWRAP}><Text size="md" c="dimmed">this console</Text></Table.Td>}
                  <Table.Td style={NOWRAP}><Text size="md" c="dimmed">—</Text></Table.Td>
                  <Table.Td><Box miw={BADGE_MIN}><StatusBadge status="running" size="lg" /></Box></Table.Td>
                  <Table.Td />
                </Table.Tr>
              )}
              {loaded && !listError && rows.length === 0 && !pending && (
                <Table.Tr>
                  <Table.Td colSpan={columns}>
                    <Text size="md" c="dimmed">No backups yet.</Text>
                  </Table.Td>
                </Table.Tr>
              )}
              {rows.map((row) => {
                const warnings = row.warnings || [];
                return (
                  <Table.Tr key={`${row.node || ''}/${row.id}`}>
                    <Table.Td>
                      <Text size="md" style={NOWRAP}>{formatWhen(row.created_at)}</Text>
                      <Text size="sm" c="dimmed" style={{ wordBreak: 'break-all' }}>{row.id}</Text>
                    </Table.Td>
                    <Table.Td><Text size="md">{row.label || '—'}</Text></Table.Td>
                    <Table.Td style={NOWRAP}><Text size="md">{SCOPE_LABEL[row.scope] || row.scope}</Text></Table.Td>
                    {clustered && <Table.Td style={NOWRAP}><Text size="md">{row.node}</Text></Table.Td>}
                    <Table.Td style={NOWRAP}><Text size="md">{formatBytes(row.size)}</Text></Table.Td>
                    <Table.Td>
                      <Box miw={BADGE_MIN}>
                        <StatusBadge status={warnings.length > 0 ? 'warnings' : 'complete'} size="lg" />
                      </Box>
                      {warnings.length > 0 && (
                        <Text size="sm" c="dimmed">{warnings.length} skipped path{warnings.length === 1 ? '' : 's'}</Text>
                      )}
                    </Table.Td>
                    <Table.Td>
                      <Group gap="xs">
                        <Button size="sm" variant="subtle" onClick={() => onShow(row)}>Inspect</Button>
                        <Button size="sm" variant="subtle" onClick={() => onVerify(row)}>Verify</Button>
                        <Button size="sm" variant="subtle" onClick={() => { setDownload({ id: row.id, node: row.node }); setPassword(''); }}>Download</Button>
                        <Button size="sm" variant="subtle" color="orange" data-testid="open-restore" onClick={() => { setRestore({ id: row.id, node: row.node }); setPlan(null); setConfirmToken(''); setPassword(''); }}>Restore</Button>
                        <Button size="sm" variant="subtle" color="red" onClick={() => onDelete(row)}>Delete</Button>
                      </Group>
                    </Table.Td>
                  </Table.Tr>
                );
              })}
            </Table.Tbody>
          </Table>
        </Stack>
      </Card>

      {manifest && (
        <Card withBorder data-testid="backup-manifest">
          <Stack>
            <Group justify="space-between">
              <Text fw={600} size="lg">Backup manifest</Text>
              <Button size="sm" variant="subtle" onClick={() => setManifest(null)}>Close</Button>
            </Group>
            <Text size="md">Version {manifest.gui_version} · schema {manifest.alembic_revision || 'unknown'}</Text>
            <Text size="md">Host {manifest.hostname} · by {manifest.created_by}</Text>
            {manifest.estate?.note && <Alert color="blue">{manifest.estate.note}</Alert>}
            {(manifest.warnings || []).length > 0 && (
              <Alert color="yellow" title="Skipped unreadable paths" data-testid="backup-warnings">
                {(manifest.warnings || []).map((warning) => (
                  <Text key={warning} size="md">{warning}</Text>
                ))}
              </Alert>
            )}
            <Text size="md">{(manifest.entries || []).length} entries</Text>
            <Table fz="md">
              <Table.Tbody>
                {(manifest.entries || []).slice(0, 30).map((entry) => (
                  <Table.Tr key={entry.path}>
                    <Table.Td>{entry.path}</Table.Td>
                    <Table.Td>{entry.mode}</Table.Td>
                    <Table.Td>{entry.owner}</Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
          </Stack>
        </Card>
      )}

      {restore && (
        <Card withBorder data-testid="backup-restore">
          <Stack>
            <Group justify="space-between">
              <Text fw={600} size="lg">Restore backup</Text>
              <Button size="sm" variant="subtle" onClick={() => setRestore(null)}>Close</Button>
            </Group>
            <Text size="md">
              Preview the archive, then confirm. A pre-restore backup is taken before files are replaced.
              {restore.node && clustered ? ` The restore runs on ${restore.node}, the console that made this backup.` : ''}
            </Text>
            <PasswordInput label="Password" size="md" value={password} onChange={(event) => setPassword(event.currentTarget.value)} />
            <Group>
              <Button size="md" variant="light" onClick={onPreview} loading={busy} disabled={!password}>Preview restore</Button>
              <Button size="md" color="orange" onClick={onApplyRestore} loading={busy} disabled={!confirmToken || !password}>Restore now</Button>
            </Group>
            {plan && (
              <Alert color="orange" title="Dry run">
                <Text size="md">
                  {plan.file_count} files, database {plan.database}, mode {plan.mode}, GUI {plan.gui_version}.
                </Text>
              </Alert>
            )}
          </Stack>
        </Card>
      )}

      {download && (
        <Card withBorder data-testid="backup-download">
          <Stack>
            <Group justify="space-between">
              <Text fw={600} size="lg">Download backup</Text>
              <Button size="sm" variant="subtle" onClick={() => setDownload(null)}>Close</Button>
            </Group>
            <PasswordInput label="Password" size="md" value={password} onChange={(event) => setPassword(event.currentTarget.value)} />
            <Button size="md" onClick={onDownload} loading={busy} disabled={!password}>Download</Button>
          </Stack>
        </Card>
      )}
    </Stack>
  );
}
