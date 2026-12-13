import { FileSpreadsheet, FileText, Printer } from 'lucide-react';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '../components/ui/Card';
import { EmptyState } from '../components/ui/EmptyState';

const EXPORT_TARGETS = [
  {
    name: 'Excel Comparison Workbook',
    engine: 'OpenPyXL (.xlsx)',
    description:
      'Multi-sheet workbook containing Executive Summary, Missing, New, Changed Fields (Previous vs Current), Duplicate IDs, and Invalid IDs.',
    icon: FileSpreadsheet,
    status: 'Exporter Interface Ready',
  },
  {
    name: 'PDF Audit Report',
    engine: 'ReportLab (.pdf)',
    description:
      'Formatted executive audit report with period metadata, identifier configuration, and change tables.',
    icon: FileText,
    status: 'Exporter Interface Ready',
  },
  {
    name: 'Print-Ready Browser Report',
    engine: 'CSS Print Stylesheet',
    description:
      'High-contrast landscape print layout stripping navigation chrome for clean paper or Save-as-PDF printing.',
    icon: Printer,
    status: 'Stylesheet Active',
  },
];

export function ReportsPage() {
  return (
    <div className="space-y-6 animate-fade-up">
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {EXPORT_TARGETS.map((target) => {
          const Icon = target.icon;
          return (
            <Card key={target.name}>
              <CardHeader>
                <div className="flex items-center gap-2.5">
                  <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-red-50 text-red-600 dark:bg-red-500/10 dark:text-rose-400">
                    <Icon className="h-4 w-4" />
                  </div>
                  <div>
                    <CardTitle>{target.name}</CardTitle>
                    <CardDescription>{target.engine}</CardDescription>
                  </div>
                </div>
              </CardHeader>
              <CardContent className="space-y-3">
                <p className="text-xs leading-relaxed text-zinc-500 dark:text-zinc-400">
                  {target.description}
                </p>
                <Badge tone="neutral">{target.status}</Badge>
              </CardContent>
            </Card>
          );
        })}
      </div>

      <Card>
        <CardHeader>
          <div>
            <CardTitle>Generated Comparison Reports</CardTitle>
            <CardDescription>
              Downloadable Excel/PDF artifacts and browser print views appear here after a comparison run.
            </CardDescription>
          </div>
          <Button
            variant="outline"
            size="sm"
            className="no-print"
            onClick={() => window.print()}
            icon={<Printer className="h-3.5 w-3.5" />}
          >
            Preview Print Stylesheet
          </Button>
        </CardHeader>
        <CardContent>
          <EmptyState
            icon={<FileText className="h-6 w-6" />}
            title="No reports generated yet"
            description="Run a comparison between two workbooks to generate downloadable Excel (.xlsx), PDF (.pdf), and print-ready audit reports."
          />
        </CardContent>
      </Card>
    </div>
  );
}
