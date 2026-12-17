/**
 * OpenVox GUI - ClusterHealthPanel.tsx
 *
 * Settings → Services (clustered mode): per-FQDN service API health plus the
 * Pacemaker / Corosync / DRBD pane for each CA HA cluster. A CA standby that
 * Pacemaker keeps idle is shown as "Standby" (info), never as a failure.
 * Readability first: 16px badges and detail text, state always in words.
 */
import type { ReactNode } from 'react';
import { Box, Button, Card, Code, Group, Stack, Table, Text, Title } from '@mantine/core';
import { IconAlertTriangle, IconCircleCheck, IconCircleX, IconPlayerPause, IconRefresh } from '@tabler/icons-react';
import { StatusBadge } from './StatusBadge';
import { HaClusterStatus, HaStateBadge } from './HaClusterStatus';
import { haLevelLabel, toHaLevel } from '../utils/haStatus';
import {
  caCounts, caSummaryLabel, countStates, haClusterTitle, haClusters, memberDetail,
  memberRawError, memberState, memberStateLabel, roleSummaryLabel,
  type ClusterMember, type MemberState, type StateCounts,
} from '../utils/clusterHealth';

const mono = { fontFamily: 'var(--mantine-font-family-monospace)' };

const ROLE_LABELS: Record<string, string> = { ca: 'CA', compiler: 'Compiler', puppetdb: 'OpenVoxDB' };
const roleLabel = (role: string) => ROLE_LABELS[role] ?? role;

function stateIcon(state: MemberState): ReactNode {
  switch (state) {
    case 'active': return <IconCircleCheck size={18} aria-hidden />;
    case 'standby': return <IconPlayerPause size={18} aria-hidden />;
    case 'failed': return <IconCircleX size={18} aria-hidden />;
    default: {
      const exhaustive: never = state;
      return exhaustive;
    }
  }
}

/** Standby is information, not a problem: dark blue with white text, distinct from green and red. */
export function MemberStateBadge({ state, role }: { state: MemberState; role: string }) {
  const style = {
    active: { status: 'healthy', variant: 'light' as const, color: undefined },
    standby: { status: 'noop', variant: 'filled' as const, color: 'blue.8' },
    failed: { status: 'critical', variant: 'filled' as const, color: 'red.9' },
  }[state];
  return (
    <StatusBadge
      status={style.status}
      label={memberStateLabel(state, role)}
      size="xl"
      variant={style.variant}
      color={style.color}
      leftSection={stateIcon(state)}
    />
  );
}

function CountBadge({ label, counts }: { label: string; counts: StateCounts }) {
  if (counts.total === 0) return null;
  const failed = counts.failed > 0;
  return (
    <StatusBadge
      status={failed ? 'critical' : 'healthy'}
      label={label}
      size="xl"
      variant={failed ? 'filled' : 'light'}
      color={failed ? 'red.9' : undefined}
      leftSection={failed ? <IconAlertTriangle size={18} aria-hidden /> : <IconCircleCheck size={18} aria-hidden />}
    />
  );
}

function MemberDetail({ m }: { m: ClusterMember }) {
  const raw = memberRawError(m);
  return (
    <Stack gap={4}>
      <Text size="md">{memberDetail(m)}</Text>
      {raw && (
        <Box component="details" fz="md">
          <Box component="summary" style={{ cursor: 'pointer' }}>Raw error</Box>
          <Code block mt={4} fz="md" style={{ whiteSpace: 'pre-wrap' }}>{raw}</Code>
        </Box>
      )}
    </Stack>
  );
}

export function ClusterHealthPanel({
  members,
  full,
  onRefresh,
}: {
  members: ClusterMember[];
  full?: any;
  onRefresh: () => void;
}) {
  const rows = members || [];
  const summary = full?.summary || {};
  const clusters = haClusters(full);
  const ca = caCounts(summary, rows);
  const haLevel = summary.ha_level ? toHaLevel(summary.ha_level) : null;

  return (
    <Stack>
      <Card withBorder shadow="sm" padding="md">
        <Group justify="space-between" mb="sm">
          <Title order={3}>Cluster member health</Title>
          <Button variant="light" size="sm" leftSection={<IconRefresh size={16} />} onClick={onRefresh}>
            Refresh
          </Button>
        </Group>
        <Text size="md" mb="sm">
          Each member is checked on its own FQDN (not the VIP): compilers and CA on :8140, OpenVoxDB on :8081.
          A CA member that Pacemaker keeps as the standby of an HA pair has nothing listening on :8140;
          it is shown as <strong>Standby</strong>, not as a failure.
        </Text>
        <Group gap="sm" mb="md" wrap="wrap" data-testid="cluster-summary">
          <CountBadge label={roleSummaryLabel('Compilers', countStates(rows, 'compiler'))} counts={countStates(rows, 'compiler')} />
          <CountBadge label={roleSummaryLabel('OpenVoxDB', countStates(rows, 'puppetdb'))} counts={countStates(rows, 'puppetdb')} />
          <CountBadge label={caSummaryLabel(ca)} counts={ca} />
          {haLevel && (
            <HaStateBadge level={haLevel} label={`HA: ${haLevelLabel(haLevel)}`} size="xl" />
          )}
          {clusters.filter((c) => c.activeNodes.length > 0).map((c) => (
            <StatusBadge
              key={c.key}
              status="neutral"
              size="xl"
              label={`${c.name ?? c.site ?? 'CA'}: puppetserver on ${c.activeNodes.join(', ')}`}
            />
          ))}
        </Group>
        <Table.ScrollContainer minWidth={720}>
          <Table striped highlightOnHover withTableBorder fz="md" verticalSpacing="sm" aria-label="Cluster members">
            <Table.Thead>
              <Table.Tr>
                <Table.Th>FQDN</Table.Th>
                <Table.Th>Role</Table.Th>
                <Table.Th>Port</Table.Th>
                <Table.Th style={{ minWidth: 160 }}>Status</Table.Th>
                <Table.Th>Detail</Table.Th>
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {rows.length === 0 ? (
                <Table.Tr>
                  <Table.Td colSpan={5}>
                    <Text size="md">No members configured — add FQDNs under Settings → Cluster.</Text>
                  </Table.Td>
                </Table.Tr>
              ) : (
                rows.map((m) => {
                  const state = memberState(m);
                  return (
                    <Table.Tr key={`${m.role}-${m.fqdn}`} data-state={state}>
                      <Table.Td style={mono}>{m.fqdn}</Table.Td>
                      <Table.Td>{roleLabel(m.role)}</Table.Td>
                      <Table.Td>{m.port}</Table.Td>
                      <Table.Td style={{ minWidth: 160, whiteSpace: 'nowrap' }}><MemberStateBadge state={state} role={m.role} /></Table.Td>
                      <Table.Td><MemberDetail m={m} /></Table.Td>
                    </Table.Tr>
                  );
                })
              )}
            </Table.Tbody>
          </Table>
        </Table.ScrollContainer>
      </Card>

      {(clusters.length > 0 ? clusters : [null]).map((c) => (
        <Card key={c?.key ?? 'none'} withBorder shadow="sm" padding="lg">
          <Group justify="space-between" mb="md">
            <Title order={3}>
              Pacemaker / Corosync / DRBD (CA HA){c && clusters.length > 1 ? ` — ${haClusterTitle(c)}` : ''}
            </Title>
            <Button variant="light" size="sm" leftSection={<IconRefresh size={16} />} onClick={onRefresh}>
              Refresh
            </Button>
          </Group>
          {c && c.members.length > 0 && (
            <Text size="md" mb="sm">CA members: <Text span style={mono}>{c.members.join(', ')}</Text></Text>
          )}
          <HaClusterStatus ha={c?.ha ?? null} />
        </Card>
      ))}
    </Stack>
  );
}
