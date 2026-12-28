import 'package:flutter/material.dart';
import 'api_service.dart';

class StudentRiskSignalsWidget extends StatefulWidget {
  const StudentRiskSignalsWidget({super.key});
  @override
  State<StudentRiskSignalsWidget> createState() => _StudentRiskSignalsWidgetState();
}

class _StudentRiskSignalsWidgetState extends State<StudentRiskSignalsWidget> {
  bool loading = false;
  String error = '';
  List<Map<String, dynamic>> students = [];

  Future<void> loadSignals() async {
    setState(() { loading = true; error = ''; });
    try {
      final result = await ApiService.instance.getJson('/agent/risk/overview');
      final raw = result['students'];
      if (mounted) setState(() => students = raw is List
        ? raw.whereType<Map>().map((item) => Map<String, dynamic>.from(item)).toList()
        : []);
    } catch (e) {
      if (mounted) setState(() => error = e.toString().replaceFirst('Exception: ', ''));
    } finally {
      if (mounted) setState(() => loading = false);
    }
  }

  @override
  Widget build(BuildContext context) => Card(
    child: ExpansionTile(
      title: const Text('AI risk signals'),
      subtitle: const Text('Explainable attendance, verified backlog and credit-data indicators'),
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            OutlinedButton.icon(
              onPressed: loading ? null : loadSignals,
              icon: loading
                ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2))
                : const Icon(Icons.refresh),
              label: Text(loading ? 'Checking records...' : 'Load risk signals'),
            ),
            if (error.isNotEmpty) Text(error, style: const TextStyle(color: Colors.red)),
            if (students.isEmpty && error.isEmpty && !loading)
              const Text('Load the overview to see evidence-based signals.'),
            ...students.where((s) => (s['signals'] as List? ?? []).isNotEmpty).map((student) {
              final signals = (student['signals'] as List? ?? []).whereType<Map>().toList();
              return Card(
                child: Padding(
                  padding: const EdgeInsets.all(10),
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text('\${student['student_name'] ?? 'Student'} · \${student['student_id'] ?? ''}',
                      style: const TextStyle(fontWeight: FontWeight.w700)),
                    Text('Year \${student['year'] ?? '-'} · Attendance \${student['attendance_status'] ?? 'NO DATA'}'),
                    ...signals.map((signal) => Padding(
                      padding: const EdgeInsets.only(top: 6),
                      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        const Icon(Icons.info_outline, size: 16),
                        const SizedBox(width: 6),
                        Expanded(child: Text('\${signal['severity'] ?? 'INFO'} · \${signal['message'] ?? ''}')),
                      ]),
                    )),
                  ]),
                ),
              );
            }),
            const Text('These are review signals, not automated academic decisions. Unverified data is not treated as failure.',
              style: TextStyle(fontSize: 11, color: Colors.grey)),
          ]),
        ),
      ],
    ),
  );
}
