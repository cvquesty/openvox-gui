/**
 * OpenVox GUI - StatusBadge.tsx
 * 
 * Component documentation to be expanded.
 */
import type { ReactNode } from 'react';
import { Badge } from '@mantine/core';
import { statusMantine } from '../utils/statusTheme';

interface StatusBadgeProps {
  status: string | null | undefined;
  size?: 'xs' | 'sm' | 'md' | 'lg' | 'xl';
  /** Text shown instead of the status key (color still follows ``status``). */
  label?: string;
  leftSection?: ReactNode;
  variant?: 'light' | 'filled' | 'outline';
  /** Mantine color override, e.g. a darker shade for white-on-color contrast. */
  color?: string;
}

export function StatusBadge({ status, size = 'sm', label, leftSection, variant = 'light', color }: StatusBadgeProps) {
  const s = (status || '').toString().toLowerCase() || 'unreported';
  const key = s === 'unreported' || s === 'unknown' ? 'unreported' : s;
  return (
    <Badge
      color={color ?? statusMantine(key)}
      variant={variant}
      size={size}
      tt={label ? 'none' : 'capitalize'}
      fw={600}
      autoContrast={variant === 'filled'}
      leftSection={leftSection}
    >
      {label ?? key}
    </Badge>
  );
}
