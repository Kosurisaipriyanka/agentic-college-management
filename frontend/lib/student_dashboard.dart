import 'package:flutter/material.dart';

import 'services/api_service.dart';
import 'services/dashboard_service.dart';

class StudentDashboardScreen extends StatefulWidget {
  const StudentDashboardScreen({super.key});

  @override
  State<StudentDashboardScreen> createState() => _StudentDashboardScreenState();
}

class _StudentDashboardScreenState extends State<StudentDashboardScreen> {
  Color attendanceColor(double value) {
    if (value >= 85) return Colors.green;
    if (value >= 75) return Colors.orange;
    return Colors.red;
  }

  String attendanceLabel(double value) {
    if (value >= 85) return 'Good attendance';
    if (value >= 75) return 'Warning: below 85%';
    return 'Critical: below 75%';
  }
  late Future<Map<String, dynamic>> dashboard;

  @override
  void initState() {
    super.initState();
    dashboard = DashboardService.load('student');
  }

  void reload() {
    setState(() {
      dashboard = DashboardService.load('student');
    });
  }

  Future<void> logout() async {
    await ApiService.logout();
    if (!mounted) return;
    Navigator.of(context).pushNamedAndRemoveUntil('/', (route) => false);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Student Dashboard'),
        actions: [
          IconButton(
            tooltip: 'Refresh dashboard',
            onPressed: reload,
            icon: const Icon(Icons.refresh),
          ),
          IconButton(
            tooltip: 'Log out',
            onPressed: logout,
            icon: const Icon(Icons.logout),
          ),
        ],
      ),
      body: FutureBuilder<Map<String, dynamic>>(
        future: dashboard,
        builder: (context, snapshot) {
          if (snapshot.connectionState == ConnectionState.waiting) {
            return const Center(child: CircularProgressIndicator());
          }

          if (snapshot.hasError) {
            return Center(
              child: Padding(
                padding: const EdgeInsets.all(20),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Text('Could not load dashboard: ${snapshot.error}'),
                    const SizedBox(height: 12),
                    FilledButton(
                      onPressed: reload,
                      child: const Text('Retry'),
                    ),
                  ],
                ),
              ),
            );
          }

          final data = snapshot.data ?? <String, dynamic>{};
          final subjects = data['subjects'] as List<dynamic>? ?? [];
          final overall =
              (data['overall_attendance'] as num?)?.toDouble() ?? 0;

          return ListView(
            padding: const EdgeInsets.all(16),
            children: [
              Card(
                child: ListTile(
                  title: Text((data['name'] ?? 'Student').toString()),
                  subtitle: Text(
                    'Registration ID: ${data['student_id'] ?? '-'}',
                  ),
                  leading: const CircleAvatar(child: Icon(Icons.school)),
                ),
              ),
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text('Overall attendance',
                          style: TextStyle(fontSize: 16, fontWeight: FontWeight.w600)),
                      const SizedBox(height: 8),
                      Row(children: [
                        Text('${overall.toStringAsFixed(1)}%',
                            style: TextStyle(fontSize: 28, fontWeight: FontWeight.bold,
                                color: attendanceColor(overall))),
                        const SizedBox(width: 12),
                        Expanded(child: Text(attendanceLabel(overall),
                            style: TextStyle(color: attendanceColor(overall)))),
                      ]),
                      const SizedBox(height: 8),
                      LinearProgressIndicator(
                        value: (overall / 100).clamp(0.0, 1.0),
                        color: attendanceColor(overall),
                        backgroundColor: attendanceColor(overall).withValues(alpha: 0.15),
                        minHeight: 8,
                      ),
                    ],
                  ),
                ),
              ),
              Text(
                'Subject-wise attendance',
                style: Theme.of(context).textTheme.titleLarge,
              ),
              if (subjects.isEmpty)
                const Padding(
                  padding: EdgeInsets.symmetric(vertical: 12),
                  child: Text('No subject attendance data is available yet.'),
                ),
              ...subjects.map((value) {
                final subject = Map<String, dynamic>.from(value as Map);
                final percentage =
                    (subject['attendance_percentage'] as num?)?.toDouble() ??
                        0;
                final color = attendanceColor(percentage);
                return Card(
                  child: ListTile(
                    leading: CircleAvatar(
                      backgroundColor: color.withValues(alpha: 0.15),
                      child: Icon(Icons.event_available, color: color),
                    ),
                    title: Text((subject['subject_name'] ?? 'Subject').toString()),
                    subtitle: Text(attendanceLabel(percentage)),
                    trailing: Text('${percentage.toStringAsFixed(1)}%',
                        style: TextStyle(color: color, fontWeight: FontWeight.bold)),
                  ),
                );
              }),
              const SizedBox(height: 12),
              const Text('Green: 85% or above  •  Orange: 75–84%  •  Red: below 75%',
                  style: TextStyle(fontSize: 12)),
            ],
          );
        },
      ),
    );
  }
}
