import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:agentic_college_management/main.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('login screen shows college connect title and inputs',
      (tester) async {
    tester.view.physicalSize = const Size(320, 800);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    await tester.pumpWidget(const CollegeApp());
    expect(find.text('College Connect'), findsOneWidget);
    expect(find.text('College user ID'), findsOneWidget);
    expect(find.text('Password'), findsOneWidget);
    expect(find.text('Sign in securely'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('dual-role login allows opening the counsellor dashboard', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(800, 1200);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    String? submittedUserId;
    String? submittedPassword;
    const storageChannel = MethodChannel(
      'plugins.it_nomads.com/flutter_secure_storage',
    );
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(storageChannel, (_) async => null);
    addTearDown(
      () => TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
          .setMockMethodCallHandler(storageChannel, null),
    );

    await tester.pumpWidget(
      MaterialApp(
        home: LoginPage(
          onLogin: (userId, password) async {
            submittedUserId = userId;
            submittedPassword = password;
            return {
              'access_token': 'test-token',
              'role': 'hod',
              'roles': ['hod', 'counsellor'],
              'must_change_password': false,
            };
          },
        ),
      ),
    );

    await tester.enterText(find.byType(TextField).at(0), '2462');
    await tester.enterText(find.byType(TextField).at(1), 'test-password');
    await tester.tap(find.text('Sign in securely'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 300));

    expect(submittedUserId, '2462');
    expect(submittedPassword, 'test-password');
    expect(find.text('Choose dashboard'), findsOneWidget);
    expect(find.text('HOD Dashboard'), findsOneWidget);
    expect(find.text('Counsellor Dashboard'), findsOneWidget);

    await tester.tap(find.text('Counsellor Dashboard'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 300));

    expect(find.text('Counsellor Dashboard'), findsOneWidget);
  });

  testWidgets('all dashboards fit a narrow Android-sized viewport', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(320, 800);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    const storageChannel = MethodChannel(
      'plugins.it_nomads.com/flutter_secure_storage',
    );
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(storageChannel, (call) async {
      if (call.method == 'read') return 'mobile-test-token';
      return null;
    });
    addTearDown(
      () => TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
          .setMockMethodCallHandler(storageChannel, null),
    );

    await http.runWithClient(
      () async {
        for (final role in ['student', 'parent', 'counsellor', 'hod']) {
          await tester.pumpWidget(
            MaterialApp(home: DashboardPage(role: role, userId: 'MOBILE100')),
          );
          await tester.pumpAndSettle();
          expect(tester.takeException(), isNull, reason: '$role dashboard');
        }

        await tester.tap(find.byTooltip('Sign out'));
        await tester.pumpAndSettle();
        expect(find.text('College Connect'), findsOneWidget);
        expect(tester.takeException(), isNull);
      },
      () => MockClient((request) async {
        return http.Response(
          jsonEncode({
            'name': 'Mobile User',
            'overall_attendance': 70,
            'overall_status': 'ALERT',
            'subjects': [
              {
                'subject_name': 'Mobile-friendly subject name',
                'attendance_percentage': 70,
                'status': 'ALERT',
                'classes_attended': 7,
                'classes_conducted': 10,
              },
            ],
            'students': [
              {
                'name': 'Student with a longer name',
                'student_id': 'STUDENT2300100001',
                'year': 2,
                'overall_attendance': 70,
              },
            ],
            'total_students': 1,
            'risk_students': [
              {
                'name': 'Student with a longer name',
                'student_id': 'STUDENT2300100001',
                'year': 2,
                'attendance': 70,
              },
            ],
          }),
          200,
        );
      }),
    );
  });
}
