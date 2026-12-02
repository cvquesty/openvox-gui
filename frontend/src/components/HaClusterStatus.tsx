/**
 * OpenVox GUI - HaClusterStatus.tsx
 *
 * Settings → Services → Pacemaker / Corosync / DRBD pane. Renders the
 * structured health the backend parses from pcs, corosync and drbdadm
 * output, with the original text behind a "Show raw output" toggle.
 * Readability first: body-size text, color always paired with words and an
 * icon, and an expanded raw block whenever the output could not be parsed.
 */
import { useState, type ReactNode } from 'react';
import {
  Alert, Box, Button, Card, Code, Collapse, CopyButton, Group, Progress,
  SimpleGrid, Stack, Table, Text, Title,
} from '@mantine/core';
import {
  IconAlertTriangle, IconCheck, IconChevronDown, IconChevronRight, IconCircleCheck,
  IconCircleX, IconCopy, IconHelpCircle, IconInfoCircle,
} from '@tabler/icons-react';
import { StatusBadge } from './StatusBadge';
import { statusMantine } from '../utils/statusTheme';
import {
  drbdRows, haLevelLabel, normalizeHa, sortProblems,
  type CorosyncStatus, type DrbdResource, type DrbdStatus, type HaLevel, type HaProblem,
  type PacemakerStatus,
} from '../utils/haStatus';

function LevelIcon({ level, size = 18 }: { level: HaLevel; size?: number }) {
  switch (level) {
    case 'healthy': return <IconCircleCheck size={size} aria-hidden />;
    case 'degraded': return <IconAlertTriangle size={size} aria-hidden />;
    case 'critical': return <IconCircleX size={size} aria-hidden />;
    case 'neutral': return <IconInfoCircle size={size} aria-hidden />;
    case 'unknown': return <IconHelpCircle size={size} aria-hidden />;
    default: {
      const exhaustive: never = level;
      return exhaustive;
    }
  }
}

/** Color + icon + words, so state never depends on color alone. */
export function HaStateBadge({ level, label, size = 'xl' }: { level: HaLevel; label?: string; size?: 'lg' | 'xl' }) {
  const loud = level === 'critical' || level === 'degraded';
  return (
    <StatusBadge
      status={level}
      label={label ?? haLevelLabel(level)}
      size={size}
      variant={loud ? 'filled' : 'light'}
      color={level === 'critical' ? 'red.9' : undefined}
      leftSection={<LevelIcon level={level} size={size === 'xl' ? 18 : 15} />}
    />
  );
}

function RawOutputBlock({ text, command, defaultOpen = false }: { text: string; command?: string | null; defaultOpen?: boolean }) {
  const [open, setOpen] = useState(defaultOpen);
  if (!text.trim()) {
    return <Text size="md">The command returned no output.</Text>;
  }
  return (
    <Box data-testid="ha-raw-block">
      <Group gap="sm" wrap="wrap">
        <Button
          variant="subtle"
          size="md"
          px="xs"
          onClick={() => setOpen((o) => !o)}
          aria-expanded={open}
          leftSection={open ? <IconChevronDown size={18} /> : <IconChevronRight size={18} />}
        >
          {open ? 'Hide raw output' : 'Show raw output'}
        </Button>
        {open && (
          <CopyButton value={text} timeout={2000}>
            {({ copied, copy }) => (
              <Button
                variant="light"
                size="sm"
                color={copied ? 'teal' : 'gray'}
                onClick={copy}
                leftSection={copied ? <IconCheck size={16} /> : <IconCopy size={16} />}
              >
                {copied ? 'Copied' : 'Copy'}
              </Button>
            )}
          </CopyButton>
        )}
        {command && <Text size="md" ff="monospace">{command}</Text>}
      </Group>
      <Collapse expanded={open}>
        <Code
          block
          mt="xs"
          data-testid="ha-raw-output"
          style={{
            whiteSpace: 'pre',
            overflowX: 'auto',
            overflowY: 'auto',
            maxHeight: 480,
            fontSize: 'var(--mantine-font-size-md)',
            lineHeight: 1.6,
            tabSize: 8,
          }}
        >
          {text}
        </Code>
      </Collapse>
    </Box>
  );
}

function UnparsedNotice({ tool, error }: { tool: string; error: string | null }) {
  return (
    <Alert color="yellow" variant="light" icon={<IconHelpCircle size={22} />} title={`${tool} output could not be read as structured status`}>
      <Text size="md" style={{ whiteSpace: 'pre-line' }}>{error || 'The output format was not recognised.'}</Text>
      <Text size="md" mt={4}>The original output is shown below.</Text>
    </Alert>
  );
}

function ProblemList({ problems }: { problems: HaProblem[] }) {
  if (problems.length === 0) return null;
  const sorted = sortProblems(problems);
  const worst = sorted[0].level;
  return (
    <Alert
      color={statusMantine(worst)}
      variant="light"
      icon={<LevelIcon level={worst} size={22} />}
      title={(
        <Text fz="lg" fw={700} component="span">
          {problems.length} {problems.length === 1 ? 'issue needs' : 'issues need'} attention
        </Text>
      )}
    >
      <Stack gap={6}>
        {sorted.map((p, i) => (
          <Group key={i} gap="sm" wrap="nowrap" align="flex-start">
            <Box mt={2} c={`var(--mantine-color-${statusMantine(p.level)}-text)`}><LevelIcon level={p.level} /></Box>
            <Text size="md">
              <Text span fw={700}>{haLevelLabel(p.level)}:</Text> {p.text}
            </Text>
          </Group>
        ))}
      </Stack>
    </Alert>
  );
}

function SummaryItem({ label, children }: { label: string; children: ReactNode }) {
  return (
    <Box>
      <Text size="sm" fw={700} tt="uppercase" style={{ letterSpacing: '0.03em' }}>{label}</Text>
      <Box mt={4} fz="lg">{children}</Box>
    </Box>
  );
}

function HaTable({ head, children, label }: { head: string[]; children: ReactNode; label: string }) {
  return (
    <Table.ScrollContainer minWidth={560}>
      <Table className="ov-ha-table" withTableBorder striped highlightOnHover fz="md" verticalSpacing="sm" horizontalSpacing="md" aria-label={label}>
        <Table.Thead>
          <Table.Tr>{head.map((h) => <Table.Th key={h}>{h}</Table.Th>)}</Table.Tr>
        </Table.Thead>
        <Table.Tbody>{children}</Table.Tbody>
      </Table>
    </Table.ScrollContainer>
  );
}

function SectionHeading({ title, level }: { title: string; level: HaLevel }) {
  return (
    <Group justify="space-between" wrap="wrap" gap="sm">
      <Title order={4} fz="xl">{title}</Title>
      <HaStateBadge level={level} />
    </Group>
  );
}

function SubHeading({ children }: { children: ReactNode }) {
  return <Text fw={700} size="lg" mt="xs">{children}</Text>;
}

const mono = { fontFamily: 'var(--mantine-font-family-monospace)' };

/* ─────────────── Pacemaker ─────────────── */

function PacemakerSection({ p }: { p: PacemakerStatus }) {
  if (!p.parsed) {
    return (
      <Stack gap="sm">
        <SectionHeading title="Pacemaker" level="unknown" />
        <UnparsedNotice tool="Pacemaker (pcs status)" error={p.error} />
        <RawOutputBlock text={p.raw} command={p.command} defaultOpen />
      </Stack>
    );
  }
  const online = p.nodes.filter((n) => n.state === 'online').length;
  const totalNodes = p.nodes_configured ?? p.nodes.length;
  return (
    <Stack gap="md">
      <SectionHeading title="Pacemaker" level={p.level} />
      <SimpleGrid cols={{ base: 1, xs: 2, md: 4 }} spacing="lg" verticalSpacing="md">
        <SummaryItem label="Quorum">
          {p.quorum === null
            ? <HaStateBadge level="unknown" label="Not reported" />
            : <HaStateBadge level={p.quorum ? 'healthy' : 'critical'} label={p.quorum ? 'Has quorum' : 'NO quorum'} />}
        </SummaryItem>
        <SummaryItem label="Designated controller (DC)">
          {p.dc
            ? <Text fz="lg" fw={600} style={mono}>{p.dc}</Text>
            : <HaStateBadge level="critical" label="None elected" />}
          {p.dc_version && <Text size="md">Pacemaker {p.dc_version.split('-')[0]}</Text>}
        </SummaryItem>
        <SummaryItem label="Nodes online">
          <Text fz="lg" fw={600}>{online} of {totalNodes}</Text>
        </SummaryItem>
        <SummaryItem label="Resources">
          <Text fz="lg" fw={600}>
            {p.resources_configured ?? p.resources.length} configured
            {p.resources_disabled ? `, ${p.resources_disabled} disabled` : ''}
          </Text>
        </SummaryItem>
        {p.primary_node && (
          <SummaryItem label="Primary (Promoted)">
            <Text fz="lg" fw={600} style={mono}>{p.primary_node}</Text>
          </SummaryItem>
        )}
        {p.vip_node && (
          <SummaryItem label="VIP running on">
            <Text fz="lg" fw={600} style={mono}>{p.vip_node}</Text>
          </SummaryItem>
        )}
        {p.cluster_name && (
          <SummaryItem label="Cluster name">
            <Text fz="lg" fw={600} style={mono}>{p.cluster_name}</Text>
          </SummaryItem>
        )}
        {p.last_updated && (
          <SummaryItem label="Last updated">
            <Text fz="md">{p.last_updated}</Text>
          </SummaryItem>
        )}
      </SimpleGrid>

      <ProblemList problems={p.problems} />

      {p.nodes.length > 0 && (
        <>
          <SubHeading>Nodes</SubHeading>
          <HaTable head={['Node', 'State']} label="Pacemaker nodes">
            {p.nodes.map((n) => (
              <Table.Tr key={n.name}>
                <Table.Td style={mono}>{n.name}</Table.Td>
                <Table.Td><HaStateBadge level={n.level} label={n.state.toUpperCase()} /></Table.Td>
              </Table.Tr>
            ))}
          </HaTable>
        </>
      )}

      <SubHeading>Resources</SubHeading>
      {p.resources.length === 0 ? (
        <Text size="md">No resources reported.</Text>
      ) : (
        <HaTable head={['Resource', 'Part of', 'State', 'Node']} label="Pacemaker resources">
          {p.resources.map((r, i) => {
            const stateLabel = [
              r.state + (r.role ? ` (${r.role})` : ''),
              r.disabled ? 'disabled' : null,
              r.unmanaged ? 'unmanaged' : null,
            ].filter(Boolean).join(', ');
            return (
              <Table.Tr key={`${r.name}-${r.node ?? 'none'}-${i}`}>
                <Table.Td>
                  <Text fw={600} style={mono}>{r.name}</Text>
                  {r.agent && <Text size="sm" style={mono}>{r.agent}</Text>}
                </Table.Td>
                <Table.Td>
                  {r.group && <Text size="md">Group {r.group}</Text>}
                  {r.clone && <Text size="md">{r.promotable ? 'Promotable clone' : 'Clone'}</Text>}
                  {!r.group && !r.clone && <Text size="md">—</Text>}
                </Table.Td>
                <Table.Td><HaStateBadge level={r.level} label={stateLabel} /></Table.Td>
                <Table.Td style={mono}>{r.node ?? '—'}</Table.Td>
              </Table.Tr>
            );
          })}
        </HaTable>
      )}

      {p.failed_actions.length > 0 && (
        <>
          <SubHeading>Failed actions</SubHeading>
          <HaTable head={['Resource', 'Operation', 'Node', 'Result', 'When']} label="Pacemaker failed actions">
            {p.failed_actions.map((f, i) => (
              <Table.Tr key={i}>
                {f.resource ? (
                  <>
                    <Table.Td style={mono}>{f.resource}</Table.Td>
                    <Table.Td>{f.operation ?? '—'}</Table.Td>
                    <Table.Td style={mono}>{f.node ?? '—'}</Table.Td>
                    <Table.Td>
                      <HaStateBadge level="critical" label={f.reason ?? 'failed'} />
                      {f.exit_reason && <Text size="md" mt={4}>{f.exit_reason}</Text>}
                    </Table.Td>
                    <Table.Td>{f.when ?? '—'}</Table.Td>
                  </>
                ) : (
                  <Table.Td colSpan={5} style={{ ...mono, whiteSpace: 'pre-wrap' }}>{f.raw}</Table.Td>
                )}
              </Table.Tr>
            ))}
          </HaTable>
        </>
      )}

      {p.daemons.length > 0 && (
        <>
          <SubHeading>Daemons on this node</SubHeading>
          <Group gap="sm">
            {p.daemons.map((d) => (
              <HaStateBadge key={d.name} level={d.level} label={`${d.name}: ${d.state}`} />
            ))}
          </Group>
        </>
      )}

      <RawOutputBlock text={p.raw} command={p.command} />
    </Stack>
  );
}

/* ─────────────── Corosync ─────────────── */

function CorosyncSection({ c }: { c: CorosyncStatus | null }) {
  if (!c) {
    return (
      <Stack gap="sm">
        <SectionHeading title="Corosync" level="unknown" />
        <Text size="md">Corosync status was not collected for this cluster.</Text>
      </Stack>
    );
  }
  if (!c.parsed) {
    return (
      <Stack gap="sm">
        <SectionHeading title="Corosync" level="unknown" />
        <UnparsedNotice tool="Corosync (corosync-cfgtool / corosync-quorumtool)" error={c.error} />
        <RawOutputBlock text={c.raw} command={c.command} defaultOpen />
      </Stack>
    );
  }
  const q = c.quorum;
  const links = c.links.links;
  return (
    <Stack gap="md">
      <SectionHeading title="Corosync" level={c.level} />
      {q.parsed && (
        <SimpleGrid cols={{ base: 1, xs: 2, md: 4 }} spacing="lg" verticalSpacing="md">
          <SummaryItem label="Quorate">
            <HaStateBadge
              level={q.quorate && !q.activity_blocked ? 'healthy' : 'critical'}
              label={q.quorate ? (q.activity_blocked ? 'Yes, activity blocked' : 'Yes') : 'NO'}
            />
          </SummaryItem>
          <SummaryItem label="Votes present">
            <Group gap="sm">
              <Text fz="lg" fw={600}>{q.total_votes ?? '?'} of {q.expected_votes ?? '?'} expected</Text>
              {q.level === 'degraded' && <HaStateBadge level="degraded" label="Votes missing" />}
            </Group>
          </SummaryItem>
          <SummaryItem label="Votes needed for quorum">
            <Text fz="lg" fw={600}>{q.quorum ?? '?'}</Text>
          </SummaryItem>
          {q.flags.length > 0 && (
            <SummaryItem label="Flags">
              <Text fz="md">{q.flags.join(', ')}</Text>
            </SummaryItem>
          )}
        </SimpleGrid>
      )}

      <ProblemList problems={c.problems} />
      {c.error && (
        <Alert color="yellow" variant="light" icon={<IconHelpCircle size={22} />}>
          <Text size="md" style={{ whiteSpace: 'pre-line' }}>Part of the Corosync output could not be read:{'\n'}{c.error}</Text>
        </Alert>
      )}

      {links.length > 0 && (
        <>
          <SubHeading>{links[0].kind === 'ring' ? 'Rings' : 'Links'}</SubHeading>
          <HaTable head={[links[0].kind === 'ring' ? 'Ring' : 'Link', 'Local address', 'Peer', 'Status']} label="Corosync links">
            {links.flatMap((lk) => {
              const name = `${lk.kind === 'ring' ? 'Ring' : 'Link'} ${lk.id}${lk.transport ? ` (${lk.transport})` : ''}`;
              if (lk.peers.length === 0) {
                return [(
                  <Table.Tr key={`${lk.kind}-${lk.id}`}>
                    <Table.Td fw={600}>{name}</Table.Td>
                    <Table.Td style={mono}>{lk.address ?? '—'}</Table.Td>
                    <Table.Td>—</Table.Td>
                    <Table.Td>
                      <HaStateBadge level={lk.level} label={lk.level === 'critical' ? 'FAULTY' : lk.level === 'healthy' ? 'Active, no faults' : (lk.status_text ?? 'Unknown')} />
                      {lk.status_text && lk.level !== 'healthy' && <Text size="md" mt={4}>{lk.status_text}</Text>}
                    </Table.Td>
                  </Table.Tr>
                )];
              }
              return lk.peers.map((peer, i) => {
                const member = q.members.find((m) => m.nodeid === peer.nodeid);
                return (
                  <Table.Tr key={`${lk.kind}-${lk.id}-${peer.nodeid}`}>
                    <Table.Td fw={600}>{i === 0 ? name : ''}</Table.Td>
                    <Table.Td style={mono}>{i === 0 ? (lk.address ?? '—') : ''}</Table.Td>
                    <Table.Td>
                      <Text style={mono}>{member ? member.name : `Node ${peer.nodeid}`}</Text>
                      {member && <Text size="sm">Node ID {peer.nodeid}</Text>}
                    </Table.Td>
                    <Table.Td>
                      <HaStateBadge level={peer.level} label={peer.status === 'this node' ? 'This node' : peer.status.toUpperCase()} />
                    </Table.Td>
                  </Table.Tr>
                );
              });
            })}
          </HaTable>
        </>
      )}

      {q.members.length > 0 && (
        <>
          <SubHeading>Quorum members</SubHeading>
          <HaTable head={['Node ID', 'Name', 'Votes', ...(q.members.some((m) => m.qdevice) ? ['Qdevice'] : [])]} label="Corosync quorum members">
            {q.members.map((m) => (
              <Table.Tr key={`${m.nodeid}-${m.name}`}>
                <Table.Td>{m.nodeid}</Table.Td>
                <Table.Td>
                  <Group gap="sm">
                    <Text style={mono}>{m.name}</Text>
                    {m.local && <StatusBadge status="neutral" label="This node" size="xl" />}
                  </Group>
                </Table.Td>
                <Table.Td>{m.votes}</Table.Td>
                {q.members.some((x) => x.qdevice) && <Table.Td>{m.qdevice ?? '—'}</Table.Td>}
              </Table.Tr>
            ))}
          </HaTable>
        </>
      )}

      <RawOutputBlock text={c.raw} command={c.command} />
    </Stack>
  );
}

/* ─────────────── DRBD ─────────────── */

function SyncCell({ replication, pct }: { replication: string | null; pct: number | null }) {
  if (!replication) return <Text size="md">—</Text>;
  const syncing = /^(sync|pausedsync|wfbitmap|startingsync)/i.test(replication);
  if (!syncing) return <Text size="md">{replication}</Text>;
  return (
    <Stack gap={4} miw={160}>
      <Text size="md" fw={600}>{replication}{pct !== null ? ` — ${pct}% done` : ''}</Text>
      {pct !== null && (
        <Progress value={pct} size="lg" color="orange" aria-label={`Resync ${pct}% complete`} />
      )}
    </Stack>
  );
}

function DrbdResourceCard({ res }: { res: DrbdResource }) {
  const rows = drbdRows(res);
  return (
    <Card withBorder padding="md" radius="md">
      <Stack gap="sm">
        <Group justify="space-between" wrap="wrap" gap="sm">
          <Group gap="sm">
            <Text fw={700} fz="lg" style={mono}>{res.name}</Text>
            {res.role && <StatusBadge status="neutral" label={`This node: ${res.role}`} size="xl" />}
            {res.suspended && <HaStateBadge level="critical" label={`I/O suspended (${res.suspended})`} />}
          </Group>
          <HaStateBadge level={res.level} />
        </Group>
        <HaTable head={['Node', 'Role', 'Volume', 'Disk', 'Connection', 'Replication / sync']} label={`DRBD resource ${res.name}`}>
          {rows.map((r) => (
            <Table.Tr key={r.key}>
              <Table.Td fw={r.isLocal ? 700 : 400} style={r.isLocal ? undefined : mono}>{r.node}</Table.Td>
              <Table.Td>{r.role ?? '—'}</Table.Td>
              <Table.Td>{r.volume}</Table.Td>
              <Table.Td>
                {r.disk ? <HaStateBadge level={r.diskLevel} label={r.disk} /> : <Text size="md">—</Text>}
              </Table.Td>
              <Table.Td>
                {r.connection && r.connectionLevel
                  ? <HaStateBadge level={r.connectionLevel} label={r.connection} />
                  : <Text size="md">—</Text>}
              </Table.Td>
              <Table.Td><SyncCell replication={r.replication} pct={r.syncPercent} /></Table.Td>
            </Table.Tr>
          ))}
        </HaTable>
      </Stack>
    </Card>
  );
}

function DrbdSection({ d }: { d: DrbdStatus | null }) {
  if (!d) {
    return (
      <Stack gap="sm">
        <SectionHeading title="DRBD" level="unknown" />
        <Text size="md">DRBD status was not collected (drbdadm was not found or returned nothing).</Text>
      </Stack>
    );
  }
  if (!d.parsed) {
    return (
      <Stack gap="sm">
        <SectionHeading title="DRBD" level={d.level} />
        <ProblemList problems={d.problems} />
        <UnparsedNotice tool="DRBD (drbdadm status)" error={d.error} />
        <RawOutputBlock text={d.raw} command={d.command} defaultOpen />
      </Stack>
    );
  }
  return (
    <Stack gap="md">
      <SectionHeading title="DRBD" level={d.level} />
      <ProblemList problems={d.problems} />
      {d.resources.map((res) => <DrbdResourceCard key={res.name} res={res} />)}
      <RawOutputBlock text={d.raw} command={d.command} />
    </Stack>
  );
}

/* ─────────────── Pane ─────────────── */

function methodLabel(method: string | null): string | null {
  if (!method) return null;
  if (method === 'local_pcs') return 'Collected on this host';
  if (method.startsWith('bolt:')) return `Collected over Bolt from ${method.slice(5)}`;
  return method;
}

export function HaClusterStatus({ ha: haRaw }: { ha: unknown }) {
  const ha = normalizeHa(haRaw);
  if (!ha) {
    return <Text size="md">No high-availability data yet. Press Refresh to collect it.</Text>;
  }
  const source = methodLabel(ha.method);
  return (
    <Stack gap="lg">
      <Group gap="md" wrap="wrap">
        <Text fw={700} fz="lg">Overall HA health</Text>
        <HaStateBadge level={ha.level} size="xl" />
        {source && <Text size="md">{source}</Text>}
      </Group>
      {ha.error && ha.error !== ha.pcs?.error && (
        <Alert color="orange" variant="light" icon={<IconAlertTriangle size={22} />} title="Problem collecting cluster status">
          <Text size="md" style={{ whiteSpace: 'pre-wrap' }}>{ha.error}</Text>
        </Alert>
      )}
      {ha.pcs ? <PacemakerSection p={ha.pcs} /> : (
        <Stack gap="sm">
          <SectionHeading title="Pacemaker" level="unknown" />
          <Text size="md">Pacemaker status was not collected.</Text>
        </Stack>
      )}
      <CorosyncSection c={ha.corosync} />
      <DrbdSection d={ha.drbd} />
    </Stack>
  );
}
