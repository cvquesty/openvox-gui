/**
 * Settings → Backup. Thin client of /api/v1/backups.
 */
import { useCallback, useEffect, useState } from 'react';
import {
  Alert, Badge, Button, Card, Group, NumberInput, PasswordInput, Select,
  Stack, Table, Text, TextInput, Title,
} from '@mantine/core';
import { notifications } from '@mantine/notifications';
import {
  backups,
  type BackupManifest,
  type BackupPlan,
  type BackupSummary,
} from '../services/api';

const SCOPES = [
  { value: 'gui', label: 'GUI' },
  { value: 'estate', label: 'Estate (local files; remote Bolt is scaffolded)' },
];

const SCHEDULES = [
  { value: 'nightly', label: 'Nightly' },
  { value: 'weekly', label: 'Weekly' },
  { value: 'disabled', label: 'Disabled' },
];

function notifyError(err: unknown) {
  const message = err instanceof Error ? err.message : 'Request failed';
  notifications.show({ title: 'Backup', message, color: 'red' });
}

export function BackupSettings() {
  const [rows, setRows] = useState<BackupSummary[]>([]);
  const [retention, setRetention] = useState<number>(5);
  const [schedule, setSchedule] = useState<string>('nightly');
  const [scope, setScope] = useState<string>('gui');
  const [label, setLabel] = useState('');
  const [busy, setBusy] = useState(false);
  const [manifest, setManifest] = useState<BackupManifest | null>(null);
  const [restoreId, setRestoreId] = useState<string | null>(null);
  const [password, setPassword] = useState('');
  const [plan, setPlan] = useState<BackupPlan | null>(null);
  const [confirmToken, setConfirmToken] = useState('');
  const [downloadId, setDownloadId] = useState<string | null>(null);

  const load = useCallback(async () => {
    const data = await backups.list();
    setRows(data.backups);
    setRetention(data.policy.retention);
    setSchedule(data.policy.schedule);
  }, []);

  useEffect(() => {
    load().catch(notifyError);
  }, [load]);

  async function onCreate() {
    setBusy(true);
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
        notifications.show({ title: 'Backup created', message: created.id, color: 'green' });
      }
      setLabel('');
      await load();
    } catch (err) {
      notifyError(err);
    } finally {
      setBusy(false);
    }
  }

  async function onVerify(id: string) {
    setBusy(true);
    try {
      await backups.verify(id);
      notifications.show({ title: 'Verified', message: id, color: 'green' });
    } catch (err) {
      notifyError(err);
    } finally {
      setBusy(false);
    }
  }

  async function onDelete(id: string) {
    setBusy(true);
    try {
      await backups.remove(id);
      await load();
    } catch (err) {
      notifyError(err);
    } finally {
      setBusy(false);
    }
  }

  async function onShow(id: string) {
    try {
      setManifest(await backups.get(id));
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
      notifications.show({ title: 'Policy saved', message: `Keep ${saved.retention}`, color: 'green' });
    } catch (err) {
      notifyError(err);
    } finally {
      setBusy(false);
    }
  }

  async function onPreview() {
    if (!restoreId) return;
    setBusy(true);
    try {
      const preview = await backups.restore(restoreId, { dry_run: true }, password);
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
    if (!restoreId || !confirmToken) return;
    setBusy(true);
    try {
      const applied = await backups.restore(
        restoreId,
        { dry_run: false, confirm_token: confirmToken },
        password,
      );
      notifications.show({
        title: 'Restore finished',
        message: 'pre_restore_id' in applied && applied.pre_restore_id
          ? `Pre-restore backup ${applied.pre_restore_id}`
          : restoreId,
        color: 'green',
      });
      setRestoreId(null);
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
    if (!downloadId) return;
    setBusy(true);
    try {
      const blob = await backups.download(downloadId, password);
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = `${downloadId}.ovbk`;
      anchor.click();
      URL.revokeObjectURL(url);
      setDownloadId(null);
      setPassword('');
    } catch (err) {
      notifyError(err);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Stack data-testid="backup-settings" data-restore={restoreId ?? ''}>
      <div>
        <Title order={3}>Backup</Title>
        <Text size="sm" c="dimmed">
          Encrypted age archives of the GUI. The passphrase stays in config/backup.conf and is never stored in the archive.
          Estate scope collects local role files; remote Bolt collection is scaffolded until a live cluster is available.
        </Text>
      </div>

      <Card withBorder>
        <Stack>
          <Text fw={600}>Create backup</Text>
          <Group align="flex-end">
            <Select label="Scope" data={SCOPES} value={scope} onChange={(value) => setScope(value || 'gui')} w={360} />
            <TextInput label="Label" value={label} onChange={(event) => setLabel(event.currentTarget.value)} w={240} />
            <Button onClick={onCreate} loading={busy}>Create backup</Button>
          </Group>
        </Stack>
      </Card>

      <Card withBorder>
        <Stack>
          <Text fw={600}>Retention</Text>
          <Group align="flex-end">
            <NumberInput
              label="Keep"
              min={1}
              max={100}
              value={retention}
              onChange={(value) => setRetention(typeof value === 'number' ? value : 5)}
              w={120}
            />
            <Select label="Schedule" data={SCHEDULES} value={schedule} onChange={(value) => setSchedule(value || 'nightly')} w={200} />
            <Button variant="light" onClick={onSavePolicy} loading={busy}>Save policy</Button>
          </Group>
          <Text size="xs" c="dimmed">
            The nightly timer runs ovox backup create and ovox backup prune --keep 5. Saving the policy updates retention for API creates.
          </Text>
        </Stack>
      </Card>

      <Card withBorder>
        <Table striped highlightOnHover>
          <Table.Thead>
            <Table.Tr>
              <Table.Th>Created</Table.Th>
              <Table.Th>Scope</Table.Th>
              <Table.Th>Mode</Table.Th>
              <Table.Th>Label</Table.Th>
              <Table.Th>Actions</Table.Th>
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {rows.length === 0 && (
              <Table.Tr>
                <Table.Td colSpan={5}>
                  <Text size="sm" c="dimmed">No backups yet.</Text>
                </Table.Td>
              </Table.Tr>
            )}
            {rows.map((row) => (
              <Table.Tr key={row.id}>
                <Table.Td>
                  <Text size="sm">{row.created_at}</Text>
                  <Text size="xs" c="dimmed">{row.id}</Text>
                </Table.Td>
                <Table.Td><Badge variant="light">{row.scope}</Badge></Table.Td>
                <Table.Td>{row.mode}</Table.Td>
                <Table.Td>{row.label}</Table.Td>
                <Table.Td>
                  <Group gap="xs">
                    <Button size="xs" variant="subtle" onClick={() => onShow(row.id)}>Inspect</Button>
                    <Button size="xs" variant="subtle" onClick={() => onVerify(row.id)}>Verify</Button>
                    <Button size="xs" variant="subtle" onClick={() => { setDownloadId(row.id); setPassword(''); }}>Download</Button>
                    <Button size="xs" variant="subtle" color="orange" data-testid="open-restore" onClick={() => { setRestoreId(row.id); setPlan(null); setConfirmToken(''); setPassword(''); }}>Restore</Button>
                    <Button size="xs" variant="subtle" color="red" onClick={() => onDelete(row.id)}>Delete</Button>
                  </Group>
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      </Card>

      {manifest && (
        <Card withBorder data-testid="backup-manifest">
          <Stack>
            <Group justify="space-between">
              <Text fw={600}>Backup manifest</Text>
              <Button size="xs" variant="subtle" onClick={() => setManifest(null)}>Close</Button>
            </Group>
            <Text size="sm">Version {manifest.gui_version} · schema {manifest.alembic_revision || 'unknown'}</Text>
            <Text size="sm">Host {manifest.hostname} · by {manifest.created_by}</Text>
            {manifest.estate?.note && <Alert color="blue">{manifest.estate.note}</Alert>}
            {(manifest.warnings || []).length > 0 && (
              <Alert color="yellow" title="Skipped unreadable paths" data-testid="backup-warnings">
                {(manifest.warnings || []).map((warning) => (
                  <Text key={warning} size="sm">{warning}</Text>
                ))}
              </Alert>
            )}
            <Text size="sm">{(manifest.entries || []).length} entries</Text>
            <Table>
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

      {restoreId && (
        <Card withBorder data-testid="backup-restore">
          <Stack>
            <Group justify="space-between">
              <Text fw={600}>Restore backup</Text>
              <Button size="xs" variant="subtle" onClick={() => setRestoreId(null)}>Close</Button>
            </Group>
            <Text size="sm">Preview the archive, then confirm. A pre-restore backup is taken before files are replaced.</Text>
            <PasswordInput label="Password" value={password} onChange={(event) => setPassword(event.currentTarget.value)} />
            <Group>
              <Button variant="light" onClick={onPreview} loading={busy} disabled={!password}>Preview restore</Button>
              <Button color="orange" onClick={onApplyRestore} loading={busy} disabled={!confirmToken || !password}>Restore now</Button>
            </Group>
            {plan && (
              <Alert color="orange" title="Dry run">
                {plan.file_count} files, database {plan.database}, mode {plan.mode}, GUI {plan.gui_version}.
              </Alert>
            )}
          </Stack>
        </Card>
      )}

      {downloadId && (
        <Card withBorder data-testid="backup-download">
          <Stack>
            <Group justify="space-between">
              <Text fw={600}>Download backup</Text>
              <Button size="xs" variant="subtle" onClick={() => setDownloadId(null)}>Close</Button>
            </Group>
            <PasswordInput label="Password" value={password} onChange={(event) => setPassword(event.currentTarget.value)} />
            <Button onClick={onDownload} loading={busy} disabled={!password}>Download</Button>
          </Stack>
        </Card>
      )}
    </Stack>
  );
}
