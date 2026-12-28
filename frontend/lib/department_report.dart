import 'package:flutter/material.dart';
import 'api_service.dart';

class DepartmentReportWidget extends StatefulWidget {
  const DepartmentReportWidget({super.key});
  @override
  State<DepartmentReportWidget> createState() => _DepartmentReportWidgetState();
}

class _DepartmentReportWidgetState extends State<DepartmentReportWidget> {
  bool loading = false;
  String error = '';
  Map<String, dynamic>? report;

  Future<void> loadReport() async {
    setState(() { loading = true; error = ''; });
    try {
      final result = await ApiService.instance.getJson('/agent/reports/department');
      if (mounted) setState(() => report = result);
    } catch (e) {
      if (mounted) setState(() => error = e.toString().replaceFirst('Exception: ', ''));
    } finally {
      if (mounted) setState(() => loading = false);
    }
  }

  Widget metric(String title, dynamic value, IconData icon) => Expanded(
    child: Card(child: Padding(
      padding: const EdgeInsets.all(12),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Icon(icon, size: 20),
        const SizedBox(height: 8),
        Text(value?.toString() ?? '—', style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w800)),
        Text(title, style: const TextStyle(fontSize: 11)),
      ]),
    )),
  );

  @override
  Widget build(BuildContext context) => Card(
    child: ExpansionTile(
      title: const Text('AI department report'),
      subtitle: const Text('Attendance, verified backlog and credit verification summary'),
      children: [
        Padding(
          padding: const EdgeInsets.all(12),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            OutlinedButton.icon(
              onPressed: loading ? null : loadReport,
              icon: loading
                ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2))
                : const Icon(Icons.assessment_outlined),
              label: Text(loading ? 'Preparing report...' : 'Generate department report'),
            ),
            if (error.isNotEmpty) Text(error, style: const TextStyle(color: Colors.red)),
            if (report != null) ...[
              Text('Department: \${report!['department'] ?? 'IoT'}',
                style: const TextStyle(fontWeight: FontWeight.w700)),
              Row(children: [
                metric('Students', report!['total_students'], Icons.groups_outlined),
                metric('With signals', report!['students_with_signals'], Icons.info_outline),
              ]),
              Row(children: [
                metric('Attendance alerts', (report!['attendance_status_counts'] as Map?)?['ALERT'], Icons.warning_amber),
                metric('No attendance data', (report!['attendance_status_counts'] as Map?)?['NO DATA'], Icons.help_outline),
              ]),
              Row(children: [
                metric('Verified active backlog records', report!['verified_active_backlog_records'], Icons.menu_book_outlined),
                metric('Credits pending verification', report!['credit_progress_pending_verification'], Icons.pending_actions),
              ]),
              const Text('Year-wise summary', style: TextStyle(fontWeight: FontWeight.w700)),
              ...((report!['year_breakdown'] as Map?)?.entries ?? const Iterable.empty()).map((entry) {
                final row = entry.value as Map;
                return ListTile(
                  dense: true,
                  title: Text('Year \${entry.key} · \${row['total_students']} students'),
                  subtitle: Text('Alert: \${row['attendance_alert']} · Moderate: \${row['attendance_moderate']} · Good: \${row['attendance_good']} · No data: \${row['attendance_no_data']}'),
                );
              }),
              const Text('This is a descriptive report, not an automated decision about detention, eligibility or graduation.',
                style: TextStyle(fontSize: 11, color: Colors.grey)),
            ],
          ]),
        ),
      ],
    ),
  );
}
