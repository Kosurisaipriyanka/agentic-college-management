import 'dart:io';
import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'api_service.dart';

class SrcRegistrationImportPanel extends StatefulWidget {
  const SrcRegistrationImportPanel({super.key});
  @override
  State<SrcRegistrationImportPanel> createState() => _SrcRegistrationImportPanelState();
}

class _SrcRegistrationImportPanelState extends State<SrcRegistrationImportPanel> {
  Map<String, dynamic>? preview;
  bool busy = false;
  String error = '';

  Future<void> chooseFile() async {
    final picked = await FilePicker.pickFiles(type: FileType.custom, allowedExtensions: ['xlsx']);
    if (picked == null || picked.files.isEmpty || picked.files.first.path == null) return;
    setState(() { busy = true; error = ''; preview = null; });
    try {
      final result = await ApiService.instance.uploadRoster(
        '/hod/academics/imports/src-registrations/preview', File(picked.files.first.path!));
      if (mounted) setState(() => preview = result);
    } catch (e) {
      if (mounted) setState(() => error = e.toString().replaceFirst('Exception: ', ''));
    } finally { if (mounted) setState(() => busy = false); }
  }

  Future<void> approve() async {
    final id = preview?['batch_id'];
    if (id == null) return;
    final confirmed = await showDialog<bool>(context: context, builder: (context) => AlertDialog(
      title: const Text('Approve SRC registrations?'),
      content: Text('This will create ${preview?['distinct_student_course_terms']} course registrations and preserve ${preview?['source_rows']} original L/T/P/S component rows.'),
      actions: [TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Cancel')),
        FilledButton(onPressed: () => Navigator.pop(context, true), child: const Text('Approve import'))]));
    if (confirmed != true) return;
    setState(() => busy = true);
    try {
      final result = await ApiService.instance.postJson('/hod/academics/imports/src-registrations/$id/approve', {});
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Created ${result['registrations_created']} registrations; preserved ${result['component_source_rows_preserved']} component rows.')));
        setState(() => preview = null);
      }
    } catch (e) {
      if (mounted) setState(() => error = e.toString().replaceFirst('Exception: ', ''));
    } finally { if (mounted) setState(() => busy = false); }
  }

  @override
  Widget build(BuildContext context) => Card(child: Padding(padding: const EdgeInsets.all(16), child: Column(
    crossAxisAlignment: CrossAxisAlignment.start, children: [
      const Text('University SRC registration import', style: TextStyle(fontWeight: FontWeight.w800, fontSize: 16)),
      const SizedBox(height: 6),
      const Text('Upload the original SRC XLSX workbook. Only Sheet1 is imported; Print and other sheets are ignored. L/T/P/S rows are grouped into one course registration while each source component row is retained. Bucket and Group remain source labels, not verified degree category or specialization.'),
      const SizedBox(height: 12),
      OutlinedButton.icon(onPressed: busy ? null : chooseFile, icon: const Icon(Icons.upload_file), label: const Text('Choose SRC workbook')),
      if (busy) const Padding(padding: EdgeInsets.all(12), child: LinearProgressIndicator()),
      if (error.isNotEmpty) Padding(padding: const EdgeInsets.only(top: 8), child: Text(error, style: const TextStyle(color: Colors.red))),
      if (preview != null) ...[
        const SizedBox(height: 12),
        Text('Batch #${preview!['batch_id']} · ${preview!['status']}'),
        Text('Source rows: ${preview!['source_rows']} · Valid: ${preview!['valid_source_rows']} · Invalid: ${preview!['invalid_source_rows']}'),
        Text('Distinct student-course terms: ${preview!['distinct_student_course_terms']}'),
        if ((preview!['ignored_sheets'] as List? ?? []).isNotEmpty)
          Text('Ignored sheets: ${(preview!['ignored_sheets'] as List).join(', ')}'),
        const SizedBox(height: 8),
        ...((preview!['grouped_preview'] as List? ?? []).take(8)).map((raw) {
          final row = Map<String, dynamic>.from(raw as Map);
          final errors = (row['errors'] as List? ?? []).join('; ');
          return ListTile(dense: true,
            leading: Icon(errors.isEmpty ? Icons.check_circle : Icons.error, color: errors.isEmpty ? Colors.green : Colors.red),
            title: Text('${row['student_id']} · ${row['course_code']}'),
            subtitle: Text('Components: ${(row['components'] as List? ?? []).join(', ')} · Source rows: ${row['source_row_count']}${errors.isEmpty ? '' : '\n$errors'}'));
        }),
        if ((preview!['grouped_preview'] as List? ?? []).length > 8)
          const Text('Showing the first 8 grouped registrations; full validation is applied to every source row.'),
        if (preview!['invalid_source_rows'] == 0)
          FilledButton.icon(onPressed: busy ? null : approve, icon: const Icon(Icons.verified), label: const Text('Approve SRC import'))
        else
          const Text('Approval is disabled because the preview contains invalid source rows. Correct the source and upload it again.'),
      ],
    ])));
}
