import 'package:flutter/material.dart';
import 'api_service.dart';

class CourseTutorWidget extends StatefulWidget {
  final String registrationNumber;
  const CourseTutorWidget({super.key, required this.registrationNumber});

  @override
  State<CourseTutorWidget> createState() => _CourseTutorWidgetState();
}

class _CourseTutorWidgetState extends State<CourseTutorWidget> {
  final question = TextEditingController();
  bool loading = false;
  String answer = '';
  String error = '';
  List<Map<String, dynamic>> courses = [];

  @override
  void dispose() {
    question.dispose();
    super.dispose();
  }

  Future<void> askTutor() async {
    final text = question.text.trim();
    if (text.isEmpty || loading) return;
    setState(() { loading = true; answer = ''; error = ''; courses = []; });
    try {
      final result = await ApiService.instance.postJson('/agent/tutor/ask', {
        'registration_number': widget.registrationNumber,
        'question': text,
      });
      final raw = result['courses'];
      if (!mounted) return;
      setState(() {
        answer = (result['answer'] ?? 'No guidance returned.').toString();
        courses = raw is List
          ? raw.whereType<Map>().map((item) => Map<String, dynamic>.from(item)).toList()
          : [];
      });
    } catch (e) {
      if (mounted) setState(() => error = e.toString().replaceFirst('Exception: ', ''));
    } finally {
      if (mounted) setState(() => loading = false);
    }
  }

  @override
  Widget build(BuildContext context) => Card(
    child: Padding(
      padding: const EdgeInsets.all(16),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Row(children: [
          const Icon(Icons.school_outlined),
          const SizedBox(width: 8),
          Expanded(child: Text('Course Tutor',
            style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700))),
        ]),
        const SizedBox(height: 6),
        const Text('Ask about a course using its exact name or course code. Guidance is based on your registered courses and recorded assessments.'),
        const SizedBox(height: 10),
        TextField(
          controller: question,
          minLines: 1,
          maxLines: 3,
          textInputAction: TextInputAction.send,
          onSubmitted: (_) => askTutor(),
          decoration: const InputDecoration(
            labelText: 'Course name or code',
            hintText: 'Example: Introduction to IoT',
            border: OutlineInputBorder(),
          ),
        ),
        const SizedBox(height: 8),
        FilledButton.icon(
          onPressed: loading ? null : askTutor,
          icon: loading
            ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2))
            : const Icon(Icons.search),
          label: Text(loading ? 'Checking course records...' : 'Ask course tutor'),
        ),
        if (error.isNotEmpty) Padding(
          padding: const EdgeInsets.only(top: 8),
          child: Text(error, style: const TextStyle(color: Colors.red)),
        ),
        if (answer.isNotEmpty) ...[
          const SizedBox(height: 12),
          Text(answer),
          ...courses.map((course) {
            final assessments = (course['assessments'] as List? ?? []).whereType<Map>().toList();
            return ExpansionTile(
              tilePadding: EdgeInsets.zero,
              title: Text((course['course_name'] ?? course['course_code'] ?? 'Course').toString()),
              subtitle: Text('Code: \${course['course_code'] ?? '-'} · Semester: \${course['semester'] ?? '-'}'),
              children: assessments.isEmpty
                ? [const ListTile(title: Text('No assessment marks recorded.'))]
                : assessments.map((item) => ListTile(
                    dense: true,
                    title: Text((item['assessment_name'] ?? 'Assessment').toString()),
                    subtitle: Text('Marks: \${item['marks_obtained'] ?? '—'} / \${item['maximum_marks'] ?? '—'} · Grade: \${item['grade'] ?? '—'}'),
                  )).toList(),
            );
          }),
          const SizedBox(height: 6),
          const Text('Confirm syllabus topics and assessment rules with your faculty. Registration alone does not mean course completion.',
            style: TextStyle(fontSize: 11, color: Colors.grey)),
        ],
      ]),
    ),
  );
}
