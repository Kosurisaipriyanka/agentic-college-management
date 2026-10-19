import 'package:flutter/material.dart';
import 'services/dashboard_service.dart';

class StudentDashboardScreen extends StatefulWidget {
  const StudentDashboardScreen({super.key});
  @override
  State<StudentDashboardScreen> createState() => _StudentDashboardScreenState();
}

class _StudentDashboardScreenState extends State<StudentDashboardScreen> {
  late Future<Map<String, dynamic>> dashboard;
  @override
  void initState() { super.initState(); dashboard = DashboardService.load('student'); }
  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Student Dashboard')),
      body: FutureBuilder<Map<String, dynamic>>(
        future: dashboard,
        builder: (context, snapshot) {
          if (snapshot.connectionState == ConnectionState.waiting) return const Center(child: CircularProgressIndicator());
          if (snapshot.hasError) return Center(child: Text(snapshot.error.toString()));
          final d = snapshot.data ?? {};
          final subjects = d['subjects'] as List<dynamic>? ?? [];
          final overall = (d['overall_attendance'] as num?)?.toDouble() ?? 0;
          return ListView(padding: const EdgeInsets.all(16), children: [
            Card(child: ListTile(title: Text((d['name'] ?? 'Student').toString()), subtitle: Text('Registration ID: ' + (d['student_id'] ?? '-').toString()), trailing: Text(overall.toStringAsFixed(1) + '%'))),
            Text('Subject-wise attendance', style: Theme.of(context).textTheme.titleLarge),
            ...subjects.map((v) {
              final s = Map<String, dynamic>.from(v as Map);
              return Card(child: ListTile(title: Text((s['subject_name'] ?? 'Subject').toString()), subtitle: Text((s['status'] ?? 'ALERT').toString()), trailing: Text(((s['attendance_percentage'] as num?)?.toDouble() ?? 0).toStringAsFixed(1) + '%')));
            }),
          ]);
        },
      ),
    );
  }
}
