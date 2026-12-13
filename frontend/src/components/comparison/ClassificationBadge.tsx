import {
  AlertTriangle,
  CheckCircle2,
  CopyCheck,
  FileDiff,
  FilePlus2,
  FileX2,
} from 'lucide-react';
import type { DuplicateFlags, RecordClassification } from '../../types/api';
import { Badge } from '../ui/Badge';

interface ClassificationBadgeProps {
  classification: RecordClassification;
  duplicateFlags?: DuplicateFlags;
}

const CLASSIFICATION_STYLES: Record<
  RecordClassification,
  { label: string; tone: 'emerald' | 'amber' | 'rose' | 'sky' | 'crimson'; icon: typeof CheckCircle2 }
> = {
  MATCHED: { label: 'Matched', tone: 'emerald', icon: CheckCircle2 },
  CHANGED: { label: 'Changed', tone: 'amber', icon: FileDiff },
  MISSING: { label: 'Missing', tone: 'crimson', icon: FileX2 },
  NEW: { label: 'New', tone: 'sky', icon: FilePlus2 },
  INVALID: { label: 'Invalid Key', tone: 'rose', icon: AlertTriangle },
};

export function ClassificationBadge({
  classification,
  duplicateFlags,
}: ClassificationBadgeProps) {
  const cfg = CLASSIFICATION_STYLES[classification];
  const Icon = cfg.icon;

  return (
    <div className="inline-flex flex-wrap items-center gap-1.5">
      <Badge tone={cfg.tone}>
        <Icon className="h-3 w-3" />
        <span>{cfg.label}</span>
      </Badge>
      {duplicateFlags?.is_duplicate && (
        <Badge tone="amber">
          <CopyCheck className="h-3 w-3" />
          <span>
            Dup ({duplicateFlags.file_a_occurrence_count}A /{' '}
            {duplicateFlags.file_b_occurrence_count}B)
          </span>
        </Badge>
      )}
    </div>
  );
}
