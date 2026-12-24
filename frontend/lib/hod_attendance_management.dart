import 'dart:io';
import 'package:flutter/material.dart';
import 'package:path_provider/path_provider.dart';
import 'api_service.dart';

class HodAttendanceManagement extends StatefulWidget {
  const HodAttendanceManagement({super.key});
  @override
  State<HodAttendanceManagement> createState() => _HodAttendanceManagementState();
}

class _HodAttendanceManagementState extends State<HodAttendanceManagement> {
  Map<String, dynamic> summary = {};
  List<Map<String, dynamic>> students = [];
  List<Map<String, dynamic>> subjects = [];
  Map<String, dynamic>? selected;
  final search = TextEditingController();
  int? year;
  String status = '';
  bool loading = false;
  bool exporting = false;
  String error = '';

  @override
  void initState() { super.initState(); refresh(); }
  @override
  void dispose() { search.dispose(); super.dispose(); }

  Future<void> refresh() async {
    setState(() { loading = true; error = ''; });
    try {
      final results = await Future.wait([
        ApiService.instance.getJson('/hod/attendance/dashboard'),
        ApiService.instance.getJson('/hod/attendance/filters'),
      ]);
      final s = Map<String, dynamic>.from(results[0]['summary'] as Map? ?? {});
      final rawSubjects = results[1]['subjects'] as List? ?? [];
      if (mounted) setState(() {
        summary = s;
        subjects = rawSubjects.whereType<Map>().map((x) => Map<String, dynamic>.from(x)).toList();
      });
      await loadStudents();
    } catch (e) {
      if (mounted) setState(() => error = e.toString().replaceFirst('Exception: ', ''));
    } finally {
      if (mounted) setState(() => loading = false);
    }
  }

  Future<void> loadStudents() async {
    final params = <String, String>{'page': '1', 'page_size': '100'};
    if (year != null) params['year'] = year.toString();
    if (search.text.trim().isNotEmpty) params['search'] = search.text.trim();
    if (status.isNotEmpty) params['status'] = status;
    final uri = Uri(path: '/hod/attendance/students', queryParameters: params);
    final result = await ApiService.instance.getJson(uri.toString());
    if (mounted) setState(() => students = (result['students'] as List? ?? [])
      .whereType<Map>().map((x) => Map<String, dynamic>.from(x)).toList());
  }

  Color statusColor(String value) {
    switch (value) {
      case 'ALERT': return const Color(0xFFC62828);
      case 'MODERATE': return const Color(0xFFB7791F);
      case 'GOOD': return const Color(0xFF23834A);
      default: return const Color(0xFF64748B);
    }
  }

  Widget metric(String label, String key, Color color, IconData icon) {
    final value = (summary[key] as num?)?.toInt() ?? 0;
    return Expanded(child: Card(child: Padding(padding: const EdgeInsets.all(12), child: Column(
      crossAxisAlignment: CrossAxisAlignment.start, children: [
        Icon(icon, color: color), const SizedBox(height: 8),
        Text(value.toString(), style: const TextStyle(fontSize: 23, fontWeight: FontWeight.w800)),
        Text(label, style: const TextStyle(fontSize: 11, color: Color(0xFF64748B))),
      ],
    ))));
  }

  Future<void> export(String kind, String format) async {
    setState(() => exporting = true);
    try {
      final params = <String, String>{'format': format};
      if (year != null) params['year'] = year.toString();
      if (subjects.isNotEmpty) {
        // Subject filtering is intentionally user-selected; no hidden default is applied.
      }
      final uri = Uri(path: '/hod/attendance/reports/$kind', queryParameters: params);
      final bytes = await ApiService.instance.getBytes(uri.toString());
      final directory = await getApplicationDocumentsDirectory();
      final file = File('${directory.path}/${kind}_attendance_report.$format');
      await file.writeAsBytes(bytes, flush: true);
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Report saved: ${file.path}')),
      );
    } catch (e) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(e.toString().replaceFirst('Exception: ', ''))),
      );
    } finally { if (mounted) setState(() => exporting = false); }
  }

  Widget detail(Map<String, dynamic> student) {
    final rows = student['subjects'] as List? ?? [];
    return AlertDialog(
      title: Text((student['name'] ?? student['student_id']).toString()),
      content: SizedBox(width: 520, child: SingleChildScrollView(child: Column(
        mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text('ID: ${student['student_id']} · Year ${student['year']}'),
          const SizedBox(height: 8),
          Text('Overall: ${student['overall_attendance'] ?? 'No data'}% · ${student['attendance_status']}'),
          const Divider(),
          ...rows.map((raw) {
            final row = Map<String, dynamic>.from(raw as Map);
            final value = row['status'].toString();
            return ListTile(
              dense: true, contentPadding: EdgeInsets.zero,
              title: Text('${row['course_code']} · ${row['course_name']}'),
              subtitle: Text('${row['classes_attended'] ?? 0}/${row['classes_conducted'] ?? 0} classes'),
              trailing: Text(row['attendance_percentage'] == null ? '—' : '${row['attendance_percentage']}%',
                style: TextStyle(fontWeight: FontWeight.bold, color: statusColor(value))),
            );
          }),
        ],
      ))),
      actions: [TextButton(onPressed: () => Navigator.pop(context), child: const Text('Close'))],
    );
  }

  @override
  Widget build(BuildContext context) {
    if (loading && summary.isEmpty) return const Center(child: Padding(
      padding: EdgeInsets.all(20), child: CircularProgressIndicator()));
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Padding(padding: const EdgeInsets.fromLTRB(4, 16, 4, 8), child: Row(children: [
        const Expanded(child: Text('Attendance Management', style: TextStyle(fontSize: 19, fontWeight: FontWeight.w800))),
        IconButton(onPressed: refresh, icon: const Icon(Icons.refresh), tooltip: 'Refresh'),
      ])),
      if (error.isNotEmpty) Card(child: ListTile(
        leading: const Icon(Icons.error_outline, color: Colors.red),
        title: const Text('Could not load attendance management'),
        subtitle: Text(error),
        trailing: TextButton(onPressed: refresh, child: const Text('Retry')),
      )),
      if (summary.isNotEmpty) Wrap(spacing: 2, runSpacing: 2, children: [
        metric('Total', 'total_students', const Color(0xFF2457C5), Icons.groups),
        metric('Alert', 'alert_students', const Color(0xFFC62828), Icons.warning),
        metric('Moderate', 'moderate_students', const Color(0xFFB7791F), Icons.info),
        metric('Good', 'good_students', const Color(0xFF23834A), Icons.check_circle),
        metric('Risk', 'risk_students', const Color(0xFF8B3D9B), Icons.health_and_safety),
      ]),
      if (summary['data_freshness'] is Map) Card(child: ListTile(
        leading: const Icon(Icons.cloud_done_outlined),
        title: const Text('Attendance data freshness'),
        subtitle: Text((summary['data_freshness']['uploaded_at'] ?? 'No successful import recorded').toString()),
        trailing: Text((summary['data_freshness']['status'] ?? 'NO DATA').toString()),
      )),
      Card(child: Padding(padding: const EdgeInsets.all(12), child: Column(children: [
        TextField(controller: search, decoration: const InputDecoration(
          labelText: 'Search student ID or name', prefixIcon: Icon(Icons.search)),
          onSubmitted: (_) => loadStudents()),
        const SizedBox(height: 8),
        Row(children: [
          Expanded(child: DropdownButtonFormField<int?>(
            value: year, decoration: const InputDecoration(labelText: 'Academic year'),
            items: [const DropdownMenuItem<int?>(value: null, child: Text('All years')),
              ...[1,2,3,4].map((v) => DropdownMenuItem<int?>(value: v, child: Text('Year $v')))],
            onChanged: (v) { setState(() => year = v); loadStudents(); })),
          const SizedBox(width: 8),
          Expanded(child: DropdownButtonFormField<String>(
            value: status, decoration: const InputDecoration(labelText: 'Status'),
            items: const [
              DropdownMenuItem(value: '', child: Text('All statuses')),
              DropdownMenuItem(value: 'ALERT', child: Text('Alert')),
              DropdownMenuItem(value: 'MODERATE', child: Text('Moderate')),
              DropdownMenuItem(value: 'GOOD', child: Text('Good')),
              DropdownMenuItem(value: 'NO DATA', child: Text('No data')),
            ],
            onChanged: (v) { setState(() => status = v ?? ''); loadStudents(); })),
        ]),
        const SizedBox(height: 8),
        Align(alignment: Alignment.centerRight, child: FilledButton.icon(
          onPressed: loadStudents, icon: const Icon(Icons.filter_alt), label: const Text('Apply filters'))),
      ]))),
      Card(child: Padding(padding: const EdgeInsets.all(12), child: Column(
        crossAxisAlignment: CrossAxisAlignment.start, children: [
          const Text('Student attendance', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w800)),
          Text('${students.length} students shown · sorted by alert and moderate subjects'),
          if (students.isEmpty) const Padding(padding: EdgeInsets.all(16), child: Text('No students match these filters.')),
          ...students.map((s) => ListTile(
            contentPadding: EdgeInsets.zero,
            title: Text('${s['name'] ?? 'Student'} · ${s['student_id']}'),
            subtitle: Text('Year ${s['year']} · Alert ${s['alert_subject_count']} · Moderate ${s['moderate_subject_count']}'),
            trailing: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
              Text((s['attendance_status'] ?? 'NO DATA').toString(),
                style: TextStyle(fontSize: 10, fontWeight: FontWeight.w800,
                  color: statusColor((s['attendance_status'] ?? 'NO DATA').toString()))),
              Text(s['overall_attendance'] == null ? '—' : '${s['overall_attendance']}%'),
            ]),
            onTap: () => showDialog(context: context, builder: (_) => detail(s)),
          )),
        ],
      ))),
      Card(child: Padding(padding: const EdgeInsets.all(12), child: Column(
        crossAxisAlignment: CrossAxisAlignment.start, children: [
          const Text('Download reports', style: TextStyle(fontWeight: FontWeight.w800)),
          const SizedBox(height: 8),
          Wrap(spacing: 8, children: [
            OutlinedButton(onPressed: exporting ? null : () => export('complete', 'xlsx'), child: const Text('Complete Excel')),
            OutlinedButton(onPressed: exporting ? null : () => export('risk', 'xlsx'), child: const Text('Risk Excel')),
            OutlinedButton(onPressed: exporting ? null : () => export('complete', 'csv'), child: const Text('Complete CSV')),
            OutlinedButton(onPressed: exporting ? null : () => export('risk', 'csv'), child: const Text('Risk CSV')),
          ]),
          if (exporting) const LinearProgressIndicator(),
          const Text('Semester and section filters will appear when those fields are available in the verified source data.',
            style: TextStyle(fontSize: 11, color: Color(0xFF64748B))),
        ],
      ))),
    ]);
  }
}
