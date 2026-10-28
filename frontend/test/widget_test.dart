import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:agentic_college_management/main.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('login screen shows college connect title and inputs', (tester) async {
    await tester.pumpWidget(const CollegeApp());
    expect(find.text('College Connect'), findsOneWidget);
    expect(find.text('College user ID'), findsOneWidget);
    expect(find.text('Password'), findsOneWidget);
    expect(find.text('Sign in securely'), findsOneWidget);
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
}
