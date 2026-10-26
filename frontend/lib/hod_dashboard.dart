import 'package:flutter/material.dart';
import 'services/api_service.dart';

import 'services/dashboard_service.dart';
import 'hod_year_students_screen.dart';

class HodDashboardScreen extends StatefulWidget {
  const HodDashboardScreen({super.key});

  @override
  State<HodDashboardScreen> createState() => _HodDashboardScreenState();
}

class _HodDashboardScreenState extends State<HodDashboardScreen> {
  late Future<Map<String, dynamic>> future;
  late Future<Map<String, dynamic>> academicFuture;

  @override
  void initState() {
    super.initState();
    _loadData();
  }

  void _loadData() {
    future = DashboardService.load('hod');
    academicFuture = DashboardService.loadEndpoint('/hod/academic-risk');
  }

  void reload() {
    setState(_loadData);
  }


 Future<void> logout() async { await ApiService.logout(); if (!mounted) return; Navigator.of(context).pushNamedAndRemoveUntil('/', (route) => false); }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('HOD Dashboard'),
        actions: [
          IconButton(
            onPressed: reload,
            icon: const Icon(Icons.refresh),
            tooltip: 'Refresh dashboard',
          ),
          IconButton(
            tooltip: 'Log out',
            onPressed: logout,
            icon: const Icon(Icons.logout),
          ),
        ],
      ),
      body: FutureBuilder<Map<String, dynamic>>(
        future: future,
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
                    Text(
                      'Could not load HOD dashboard: ${snapshot.error}',
                    ),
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
          final years =
              data['year_summary'] as Map<String, dynamic>? ?? {};
          final risks = data['risk_students'] as List<dynamic>? ?? [];
          final subjectRisks =
              data['subject_risks'] as List<dynamic>? ?? [];

          return ListView(
            padding: const EdgeInsets.all(16),
            children: [
              Card(
                child: ListTile(
                  title: Text((data['hod'] ?? 'HOD').toString()),
                  subtitle:
                      Text((data['department'] ?? 'Department').toString()),
                  trailing: Text(
                    'Total students: ${data['total_students'] ?? 0}',
                  ),
                ),
              ),
              Text(
                'Year-wise summary',
                style: Theme.of(context).textTheme.titleLarge,
              ),
              ...List.generate(4, (index) {
                final yearKey = 'year_${index + 1}';
                final row =
                    years[yearKey] as Map<String, dynamic>? ?? {};
                return Card(
                  child: ListTile(
                    leading: const Icon(Icons.school_outlined),
                    title: Text('Year ${index + 1}'),
                    trailing: const Icon(Icons.chevron_right),
                    subtitle: Text('${row['total_students'] ?? 0} students'),
                    onTap: () => Navigator.of(context).push(
                      MaterialPageRoute(
                        builder: (_) => HodYearStudentsScreen(year: index + 1),
                      ),
                    ),
                  ),
                );
              }),
              Text(
                'Critical attendance risk (<75%)',
                style: Theme.of(context).textTheme.titleLarge,
              ),
              if (risks.isEmpty)
                const Text('No students in critical attendance risk.'),
              ...risks.map((value) {
                final student = Map<String, dynamic>.from(value as Map);
                final attendance = student['attendance'];
                final percentage =
                    attendance is num ? attendance.toDouble() : 0.0;
                return Card(
                  child: ListTile(
                    title: Text(
                      (student['student_id'] ?? 'Student').toString(),
                    ),
                    subtitle: Text(
                      'Year ${student['year'] ?? '-'}',
                    ),
                    trailing: Text('${percentage.toStringAsFixed(1)}%'),
                  ),
                );
              }),
              Text(
                'Subject alerts (<75%)',
                style: Theme.of(context).textTheme.titleLarge,
              ),
              if (subjectRisks.isEmpty) const Text('No subject alerts.'),
              ...subjectRisks.map((value) {
                final subject = Map<String, dynamic>.from(value as Map);
                final attendance = subject['attendance'];
                final percentage =
                    attendance is num ? attendance.toDouble() : 0.0;
                return Card(
                  child: ListTile(
                    title: Text(
                      (subject['subject_name'] ??
                              subject['subject_code'] ??
                              'Subject')
                          .toString(),
                    ),
                    subtitle: Text(
                      'Student ${subject['student_id'] ?? '-'}',
                    ),
                    trailing: Text('${percentage.toStringAsFixed(1)}%'),
                  ),
                );
              }),
              Text(
                'Academic risk: marks and backlogs',
                style: Theme.of(context).textTheme.titleLarge,
              ),
              FutureBuilder<Map<String, dynamic>>(
                future: academicFuture,
                builder: (context, academicSnapshot) {
                  if (academicSnapshot.connectionState ==
                      ConnectionState.waiting) {
                    return const Padding(
                      padding: EdgeInsets.all(16),
                      child: LinearProgressIndicator(),
                    );
                  }

                  if (academicSnapshot.hasError) {
                    return Card(
                      child: ListTile(
                        title: const Text(
                          'Academic-risk details unavailable',
                        ),
                        subtitle: Text(
                          academicSnapshot.error.toString(),
                        ),
                        trailing: IconButton(
                          onPressed: reload,
                          icon: const Icon(Icons.refresh),
                        ),
                      ),
                    );
                  }

                  final students =
                      academicSnapshot.data?['students'] as List<dynamic>? ??
                          [];

                  if (students.isEmpty) {
                    return const Card(
                      child: ListTile(
                        leading: Icon(Icons.check_circle, color: Colors.green),
                        title: Text(
                          'No academic-risk students reported.',
                        ),
                      ),
                    );
                  }

                  return Column(
                    children: students.map((value) {
                      final student =
                          Map<String, dynamic>.from(value as Map);
                      final reasons =
                          student['risk_reasons'] as List<dynamic>? ?? [];
                      final marks = student['marks_percentage'];
                      final marksText = marks is num
                          ? '${marks.toStringAsFixed(1)}%'
                          : 'Marks N/A';

                      return Card(
                        child: ListTile(
                          leading: const Icon(
                            Icons.warning_amber,
                            color: Colors.orange,
                          ),
                          title: Text(
                            (student['name'] ??
                                    student['student_id'] ??
                                    'Student')
                                .toString(),
                          ),
                          subtitle: Text(
                            'ID: ${student['student_id'] ?? '-'}'
                            ' • Year ${student['year'] ?? '-'}'
                            '\nRisk: ${reasons.join(', ')}'
                            '\nBacklogs: ${student['backlog_count'] ?? 0}',
                          ),
                          isThreeLine: true,
                          trailing: Text(marksText),
                        ),
                      );
                    }).toList(),
                  );
                },
              ),
            ],
          );
        },
      ),
    );
  }
}
