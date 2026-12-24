import 'package:flutter/material.dart';
import 'api_service.dart';

class AcademicDashboard extends StatefulWidget {
  final String role;
  const AcademicDashboard({super.key, required this.role});

  @override
  State<AcademicDashboard> createState() => _AcademicDashboardState();
}

class _AcademicDashboardState extends State<AcademicDashboard> {
  final searchController = TextEditingController();
  Map<String, dynamic>? record;
  List<Map<String, dynamic>> children = [];
  String? selectedStudentId;
  bool loading = false;
  String error = '';

  @override
  void initState() {
    super.initState();
    if (widget.role == 'student') {
      loadStudent('/academics/me');
    } else if (widget.role == 'parent') {
      loadChildren();
    }
  }

  @override
  void dispose() {
    searchController.dispose();
    super.dispose();
  }

  Future<void> loadStudent(String path) async {
    setState(() { loading = true; error = ''; });
    try {
      final result = await ApiService.instance.getJson(path);
      if (mounted) setState(() => record = result);
    } catch (e) {
      if (mounted) setState(() => error = e.toString().replaceFirst('Exception: ', ''));
    } finally {
      if (mounted) setState(() => loading = false);
    }
  }

  Future<void> loadChildren() async {
    setState(() { loading = true; error = ''; });
    try {
      final result = await ApiService.instance.getJson('/parent/children');
      final raw = result['children'];
      final values = raw is List
          ? raw.whereType<Map>().map((item) => Map<String, dynamic>.from(item)).toList()
          : <Map<String, dynamic>>[];
      if (mounted) setState(() => children = values);
      if (values.isNotEmpty) {
        final id = values.first['student_id'].toString();
        selectedStudentId = id;
        await loadStudent('/academics/students/$id');
      }
    } catch (e) {
      if (mounted) setState(() => error = e.toString().replaceFirst('Exception: ', ''));
    } finally {
      if (mounted && loading) setState(() => loading = false);
    }
  }

  Future<void> searchStudent() async {
    final id = searchController.text.trim();
    if (id.isEmpty) {
      setState(() => error = 'Enter a student registration number.');
      return;
    }
    await loadStudent('/academics/students/$id');
  }

  Color _statusColor(String status) {
    if (status == 'ACTIVE' || status == 'DETAINED' || status == 'FAILED') return Colors.red;
    if (status == 'PENDING' || status == 'RESULT_PENDING') return Colors.orange;
    return Colors.green;
  }

  Widget _sectionTitle(String title, IconData icon) => Padding(
    padding: const EdgeInsets.only(top: 16, bottom: 8),
    child: Row(children: [
      Icon(icon, color: const Color(0xFF5546A5)),
      const SizedBox(width: 8),
      Text(title, style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w800)),
    ]),
  );

  Widget _profileCard() {
    final r = record!;
    final credits = r['credits'] is Map ? Map<String, dynamic>.from(r['credits']) : <String, dynamic>{};
    final category = (r['current_academic_category'] ?? 'Not verified').toString();
    return Card(child: Padding(
      padding: const EdgeInsets.all(16),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text((r['student_id'] ?? '').toString(), style: const TextStyle(fontWeight: FontWeight.w800, color: Color(0xFF5546A5))),
        const SizedBox(height: 8),
        Wrap(spacing: 8, runSpacing: 8, children: [
          _chip('Department', r['department']),
          _chip('Year', r['study_year']),
          _chip('Semester', r['current_semester']),
          _chip('Category', category),
          _chip('Specialization', r['specialization']),
          _chip('CGPA', r['cgpa']),
        ]),
        const Divider(height: 24),
        if (credits['status'] == 'VERIFIED')
          Text('Credits: ${credits['completed_credits']} / ${credits['required_credits']}  ·  ${credits['remaining_credits']} remaining',
            style: const TextStyle(fontWeight: FontWeight.w700))
        else
          const Text('Credit information is pending verification.'),
        if (credits['status'] == 'VERIFIED')
          LinearProgressIndicator(value: ((credits['progress_percentage'] as num).toDouble() / 100).clamp(0.0, 1.0)),
        if (category == 'REGULAR' && r['original_admission_category'] == 'HONORS')
          const Padding(padding: EdgeInsets.only(top: 10), child: Text(
            'Permanently reclassified from Honors to Regular. Review the recorded academic history below.',
            style: TextStyle(color: Colors.deepOrange, fontWeight: FontWeight.w600))),
      ]),
    ));
  }

  Widget _chip(String label, dynamic value) => Container(
    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 7),
    decoration: BoxDecoration(color: const Color(0xFFF1EEFC), borderRadius: BorderRadius.circular(12)),
    child: Text('$label: ${value ?? '—'}', style: const TextStyle(fontSize: 12)),
  );

  Widget _courses() {
    final raw = record?['registered_courses'];
    final courses = raw is List ? raw.whereType<Map>().toList() : [];
    return Card(child: courses.isEmpty
      ? const Padding(padding: EdgeInsets.all(16), child: Text('No registered course records have been imported yet.'))
      : Column(children: courses.map((item) {
          final course = Map<String, dynamic>.from(item);
          final marks = course['marks'] is List ? (course['marks'] as List) : [];
          return ExpansionTile(
            title: Text((course['course_code'] ?? '').toString() + ' · ' + (course['course_name'] ?? '').toString()),
            subtitle: Text('Semester ${course['semester'] ?? '—'} · Credits ${course['applicable_credits'] ?? '—'} · ${course['registration_status'] ?? '—'}'),
            children: marks.isEmpty
              ? [const ListTile(title: Text('Marks or grades are not available.'))]
              : marks.map((m) {
                  final mark = Map<String, dynamic>.from(m as Map);
                  return ListTile(
                    dense: true,
                    title: Text((mark['assessment_name'] ?? 'Assessment').toString()),
                    subtitle: Text('Marks: ${mark['marks_obtained'] ?? 'Not available'} / ${mark['maximum_marks'] ?? 'Not available'}'),
                    trailing: Text((mark['grade'] ?? mark['result'] ?? '—').toString()),
                  );
                }).toList(),
          );
        }).toList()));
  }

  Widget _officialResults() {
    final raw = record?['official_result_evidence'];
    final results = raw is List ? raw.whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList() : <Map<String, dynamic>>[];
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      _sectionTitle('Official university result evidence', Icons.verified_outlined),
      Card(child: results.isEmpty
        ? const Padding(padding: EdgeInsets.all(16), child: Text('No official result evidence has been imported.'))
        : Column(children: results.map((item) => ListTile(
            title: Text('${item['course_code'] ?? 'Course'} · ${item['grade'] ?? 'Grade not parsed'}'),
            subtitle: Text('Academic year ${item['academic_year'] ?? '—'} · ${item['semester'] ?? '—'} · Earned credits ${item['earned_credits'] ?? '—'}\nSource: ${item['source_file'] ?? '—'} / ${item['source_sheet'] ?? '—'} / row ${item['source_row'] ?? '—'}'),
            isThreeLine: true,
            trailing: const Icon(Icons.description_outlined),
            onTap: () => showDialog<void>(context: context, builder: (context) => AlertDialog(
              title: Text('Original result cell · ${item['course_code'] ?? ''}'),
              content: SelectableText((item['raw_result_cell'] ?? 'No raw source value').toString()),
              actions: [TextButton(onPressed: () => Navigator.pop(context), child: const Text('Close'))],
            )),
          )).toList())),
      const Padding(padding: EdgeInsets.symmetric(horizontal: 8, vertical: 4), child: Text('This is preserved university result evidence. It is displayed separately and is not automatically converted into marks, backlog status, or official credit eligibility.', style: TextStyle(fontSize: 11, color: Color(0xFF64748B)))),
    ]);
  }

  Widget _history(String key, String title, IconData icon) {
    final raw = record?[key];
    final items = raw is List ? raw.whereType<Map>().toList() : [];
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      _sectionTitle(title, icon),
      Card(child: items.isEmpty
        ? const Padding(padding: EdgeInsets.all(16), child: Text('No verified history records available.'))
        : Column(children: items.map((value) {
            final item = Map<String, dynamic>.from(value);
            final label = (item['course_code'] ?? item['reason'] ?? item['triggering_event_type'] ?? title).toString();
            final status = (item['status'] ?? item['new_category'] ?? 'RECORDED').toString();
            return ListTile(
              title: Text(label),
              subtitle: Text([
                if (item['course_name'] != null) item['course_name'].toString(),
                if (item['original_semester'] != null) 'Semester ${item['original_semester']}',
                if (item['reason'] != null) item['reason'].toString(),
                if (item['changed_at'] != null) item['changed_at'].toString().split('T').first,
              ].join(' · ')),
              trailing: Text(status, style: TextStyle(color: _statusColor(status), fontWeight: FontWeight.w700)),
            );
          }).toList())),
    ]);
  }

  @override
  Widget build(BuildContext context) {
    final canSearch = widget.role == 'hod' || widget.role == 'counsellor';
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      _sectionTitle('Academic records', Icons.school_outlined),
      if (canSearch) Card(child: Padding(
        padding: const EdgeInsets.all(12),
        child: Row(children: [
          Expanded(child: TextField(controller: searchController, decoration: const InputDecoration(
            labelText: 'Student registration number', isDense: true))),
          const SizedBox(width: 8),
          FilledButton(onPressed: loading ? null : searchStudent, child: const Text('Search')),
        ]),
      )),
      if (widget.role == 'parent' && children.length > 1)
        Card(child: Padding(
          padding: const EdgeInsets.all(12),
          child: DropdownButtonFormField<String>(
            value: selectedStudentId,
            decoration: const InputDecoration(labelText: 'Select linked child'),
            items: children.map((child) => DropdownMenuItem<String>(
              value: child['student_id'].toString(),
              child: Text('${child['name']} · ${child['student_id']}'),
            )).toList(),
            onChanged: (value) {
              if (value == null) return;
              setState(() => selectedStudentId = value);
              loadStudent('/academics/students/$value');
            },
          ),
        )),
      if (loading) const Padding(padding: EdgeInsets.all(20), child: Center(child: CircularProgressIndicator())),
      if (error.isNotEmpty) Card(child: Padding(padding: const EdgeInsets.all(12), child: Text(error, style: const TextStyle(color: Colors.red)))),
      if (record != null) ...[
        _profileCard(),
        _sectionTitle('Registered courses and marks', Icons.menu_book_outlined),
        _courses(),
        _officialResults(),
        _history('backlog_history', 'Backlog history', Icons.history),
        _history('detention_history', 'Detention history', Icons.warning_amber_outlined),
        _history('academic_category_history', 'Academic category history', Icons.swap_horiz),
      ],
    ]);
  }
}
