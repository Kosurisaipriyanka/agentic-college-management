import 'package:flutter/material.dart';
import 'services/dashboard_service.dart';

class HodYearStudentsScreen extends StatefulWidget {
  const HodYearStudentsScreen({super.key, required this.year});
  final int year;

  @override
  State<HodYearStudentsScreen> createState() => _HodYearStudentsScreenState();
}

class _HodYearStudentsScreenState extends State<HodYearStudentsScreen> {
  late Future<Map<String, dynamic>> _future;
  String _query = '';

  @override
  void initState() {
    super.initState();
    _load();
  }

  void _load() {
    _future = DashboardService.loadEndpoint('/hod/students/year/${widget.year}');
  }

  void _retry() => setState(_load);

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(
          title: Text('Year ${widget.year} Students'),
          actions: [
            IconButton(
              tooltip: 'Refresh',
              onPressed: _retry,
              icon: const Icon(Icons.refresh),
            ),
          ],
        ),
        body: FutureBuilder<Map<String, dynamic>>(
          future: _future,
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
                      Text('Could not load students: ${snapshot.error}'),
                      const SizedBox(height: 12),
                      FilledButton(onPressed: _retry, child: const Text('Retry')),
                    ],
                  ),
                ),
              );
            }
            final data = snapshot.data ?? <String, dynamic>{};
            final students = (data['students'] as List<dynamic>? ?? [])
                .whereType<Map>()
                .map((item) => Map<String, dynamic>.from(item))
                .where((student) {
                  final q = _query.trim().toLowerCase();
                  return q.isEmpty ||
                      (student['name'] ?? '').toString().toLowerCase().contains(q) ||
                      (student['student_id'] ?? '').toString().toLowerCase().contains(q);
                })
                .toList();

            return ListView(
              padding: const EdgeInsets.all(16),
              children: [
                Card(
                  child: ListTile(
                    leading: const Icon(Icons.groups_outlined),
                    title: Text('Year ${widget.year}'),
                    subtitle: Text('${data['total_students'] ?? 0} students in this year'),
                  ),
                ),
                TextField(
                  onChanged: (value) => setState(() => _query = value),
                  decoration: const InputDecoration(
                    prefixIcon: Icon(Icons.search),
                    labelText: 'Search name or registration ID',
                  ),
                ),
                const SizedBox(height: 12),
                if (students.isEmpty)
                  const Padding(
                    padding: EdgeInsets.all(20),
                    child: Text('No matching students found.'),
                  ),
                ...students.map((student) => Card(
                      child: ListTile(
                        leading: const CircleAvatar(child: Icon(Icons.person_outline)),
                        title: Text((student['name'] ?? 'Name unavailable').toString()),
                        subtitle: Text('ID: ${student['student_id'] ?? '-'}'),
                        trailing: Text('Year ${student['year'] ?? widget.year}'),
                      ),
                    )),
              ],
            );
          },
        ),
      );
}
