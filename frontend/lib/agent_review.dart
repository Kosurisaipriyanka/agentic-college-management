import 'package:flutter/material.dart';
import 'api_service.dart';

class AgentReviewWidget extends StatefulWidget {
  const AgentReviewWidget({super.key});
  @override
  State<AgentReviewWidget> createState() => _AgentReviewWidgetState();
}

class _AgentReviewWidgetState extends State<AgentReviewWidget> {
  final registration = TextEditingController();
  List<Map<String, dynamic>> drafts = [];
  bool loading = false;

  @override
  void dispose() { registration.dispose(); super.dispose(); }

  void notice(String message) {
    if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(message)));
  }

  Future<void> refreshDrafts() async {
    setState(() => loading = true);
    try {
      final result = await ApiService.instance.getJson('/agent/drafts/pending');
      final raw = result['drafts'];
      if (mounted) setState(() => drafts = raw is List
        ? raw.whereType<Map>().map((m) => Map<String, dynamic>.from(m)).toList()
        : []);
    } catch (e) { notice(e.toString().replaceFirst('Exception: ', '')); }
    finally { if (mounted) setState(() => loading = false); }
  }

  Future<void> createDraft() async {
    final id = registration.text.trim();
    if (id.isEmpty) { notice('Enter a student registration number.'); return; }
    try {
      final result = await ApiService.instance.postJson('/agent/attendance/' + Uri.encodeComponent(id) + '/draft-parent-message', {});
      notice('Draft #' + (result['draft_id'] ?? '').toString() + ' saved for human review. It has not been sent.');
      await refreshDrafts();
    } catch (e) { notice(e.toString().replaceFirst('Exception: ', '')); }
  }

  Widget attendanceEvidence(Map<String, dynamic> draft) {
    final raw = draft['verified_summary'];
    if (raw is! Map) {
      return const Text('Verified attendance summary is unavailable. Do not approve until the source records are checked.');
    }
    final summary = Map<String, dynamic>.from(raw);
    final subjects = summary['subjects'] is List
        ? (summary['subjects'] as List).whereType<Map>()
            .map((item) => Map<String, dynamic>.from(item)).toList()
        : <Map<String, dynamic>>[];
    final overall = summary['overall_attendance'];
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(
        color: Theme.of(context).colorScheme.surface,
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: Theme.of(context).colorScheme.outlineVariant),
      ),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        const Text('Verified attendance facts', style: TextStyle(fontWeight: FontWeight.w700)),
        const SizedBox(height: 4),
        Text('Overall: ${overall == null ? 'Unavailable' : '${overall.toString()}%'} · '
          '${summary['classes_attended'] ?? 0}/${summary['classes_conducted'] ?? 0} classes · '
          '${summary['overall_status'] ?? 'NO DATA'}'),
        const Divider(),
        if (subjects.isEmpty) const Text('No subject attendance records available.'),
        ...subjects.map((subject) => Padding(
          padding: const EdgeInsets.symmetric(vertical: 3),
          child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Expanded(child: Text((subject['subject_name'] ?? subject['subject_code'] ?? 'Subject').toString())),
            Text('${subject['attendance_percentage'] == null ? 'N/A' : '${subject['attendance_percentage']}%'}'
              ' · ${subject['classes_attended'] ?? 0}/${subject['classes_conducted'] ?? 0}'),
            const SizedBox(width: 6),
            Text((subject['status'] ?? 'NO DATA').toString(),
              style: const TextStyle(fontWeight: FontWeight.w600)),
          ]),
        )),
      ]),
    );
  }

  Future<void> reviewDraft(Map<String, dynamic> draft, bool approve) async {
    final id = draft['draft_id'];
    try {
      final result = await ApiService.instance.postJson('/agent/drafts/' + id.toString() + (approve ? '/approve' : '/reject'), {
        'note': approve ? 'Reviewed by staff in dashboard' : 'Rejected by staff in dashboard'
      });
      notice((result['message'] ?? 'Review saved').toString());
      await refreshDrafts();
    } catch (e) { notice(e.toString().replaceFirst('Exception: ', '')); }
  }

  @override
  Widget build(BuildContext context) => Card(child: ExpansionTile(
    title: const Text('Attendance AI assistant'),
    subtitle: const Text('Create a draft, review its verified facts, then approve or reject.'),
    children: [
      Padding(padding: const EdgeInsets.all(16), child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        TextField(controller: registration, decoration: const InputDecoration(labelText: 'Student registration number', border: OutlineInputBorder())),
        const SizedBox(height: 8),
        Wrap(spacing: 8, children: [
          FilledButton.icon(onPressed: createDraft, icon: const Icon(Icons.auto_awesome), label: const Text('Create draft')),
          OutlinedButton.icon(onPressed: loading ? null : refreshDrafts, icon: const Icon(Icons.refresh), label: const Text('Refresh pending')),
        ]),
        if (drafts.isEmpty) const Padding(padding: EdgeInsets.all(8), child: Text('No pending drafts loaded. Tap Refresh pending.')),
        ...drafts.map((draft) => Card(color: Theme.of(context).colorScheme.surfaceContainerHighest, child: Padding(
          padding: const EdgeInsets.all(12), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text('Draft #' + (draft['draft_id'] ?? '').toString() + ' · Student ' + (draft['student_id'] ?? '').toString(),
              style: Theme.of(context).textTheme.titleSmall),
            const SizedBox(height: 6),
            Text((draft['draft_text'] ?? '').toString()),
            const SizedBox(height: 10),
            attendanceEvidence(draft),
            const SizedBox(height: 8),
            const Text('Compare these figures with the source records before approving. Approval sends this exact draft to the linked parent.'),
            const SizedBox(height: 8),
            Wrap(spacing: 8, children: [
              FilledButton.icon(onPressed: () => reviewDraft(draft, true), icon: const Icon(Icons.check), label: const Text('Approve and send')),
              OutlinedButton.icon(onPressed: () => reviewDraft(draft, false), icon: const Icon(Icons.close), label: const Text('Reject')),
            ])
          ])
        )))
      ]))
    ]
  ));
}
