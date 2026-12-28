import 'package:flutter/material.dart';
import 'api_service.dart';

class StudentSupportWidget extends StatefulWidget {
  final String registrationNumber;
  const StudentSupportWidget({super.key, required this.registrationNumber});

  @override
  State<StudentSupportWidget> createState() => _StudentSupportWidgetState();
}

class _StudentSupportWidgetState extends State<StudentSupportWidget> {
  final question = TextEditingController();
  final scroll = ScrollController();
  bool loading = false;
  String answer = '';
  String topic = '';
  String source = '';

  @override
  void dispose() {
    question.dispose();
    scroll.dispose();
    super.dispose();
  }

  Future<void> ask() async {
    final text = question.text.trim();
    if (text.isEmpty || loading) return;
    setState(() { loading = true; answer = ''; topic = ''; source = ''; });
    try {
      final result = await ApiService.instance.postJson('/agent/student-support/ask', {
        'registration_number': widget.registrationNumber,
        'question': text,
      });
      if (!mounted) return;
      setState(() {
        answer = (result['answer'] ?? 'No answer returned.').toString();
        topic = (result['topic'] ?? '').toString();
        source = (result['source'] ?? '').toString();
      });
    } catch (e) {
      if (mounted) setState(() => answer = e.toString().replaceFirst('Exception: ', ''));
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
          const Icon(Icons.auto_awesome, color: Color(0xFF2457C5)),
          const SizedBox(width: 8),
          Expanded(child: Text('Student Support Assistant',
            style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700))),
        ]),
        const SizedBox(height: 6),
        const Text('Ask about attendance, credits, marks, results, backlogs or your academic profile. Answers use available college records only.'),
        const SizedBox(height: 12),
        TextField(
          controller: question,
          minLines: 1,
          maxLines: 3,
          textInputAction: TextInputAction.send,
          onSubmitted: (_) => ask(),
          decoration: const InputDecoration(
            labelText: 'Ask your academic question',
            hintText: 'Example: What is my overall attendance?',
            border: OutlineInputBorder(),
          ),
        ),
        const SizedBox(height: 8),
        FilledButton.icon(
          onPressed: loading ? null : ask,
          icon: loading
            ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2))
            : const Icon(Icons.send),
          label: Text(loading ? 'Checking records...' : 'Ask assistant'),
        ),
        if (answer.isNotEmpty) ...[
          const SizedBox(height: 12),
          Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: Theme.of(context).colorScheme.surfaceContainerHighest,
              borderRadius: BorderRadius.circular(12),
            ),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(answer),
              if (topic.isNotEmpty || source.isNotEmpty) ...[
                const SizedBox(height: 8),
                Text('Topic: $topic · Source: $source',
                  style: Theme.of(context).textTheme.bodySmall),
              ],
              const SizedBox(height: 6),
              const Text('Only imported or verified information is used. Missing values are not estimated.',
                style: TextStyle(fontSize: 11, color: Colors.grey)),
            ]),
          ),
        ],
      ]),
    ),
  );
}
