import 'package:agentic_college_management/main.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('parent retains text and voice messaging without image messaging',
      (tester) async {
    tester.view.physicalSize = const Size(320, 800);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    const storageChannel = MethodChannel(
      'plugins.it_nomads.com/flutter_secure_storage',
    );
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(storageChannel, (call) async {
      if (call.method == 'read') return 'parent-access-token';
      return null;
    });
    addTearDown(
      () => TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
          .setMockMethodCallHandler(storageChannel, null),
    );

    await http.runWithClient(
      () async {
        await tester.pumpWidget(
          const MaterialApp(
            home: DashboardPage(role: 'parent', userId: 'PARENT100'),
          ),
        );
        await tester.pumpAndSettle();

        expect(find.text('Messages'), findsOneWidget);
        expect(find.text('Image messages'), findsNothing);
        expect(find.text('Send image to parent'), findsNothing);
        expect(find.text('Choose image'), findsNothing);
        expect(tester.takeException(), isNull);

        await tester.dragUntilVisible(
          find.text('Voice messages'),
          find.byType(ListView),
          const Offset(0, -500),
        );
        expect(find.text('Voice messages'), findsOneWidget);
        await tester.tap(find.text('Voice messages'));
        await tester.pumpAndSettle();
        expect(find.text('Start recording'), findsOneWidget);
        expect(find.text('Send voice'), findsOneWidget);
        expect(tester.takeException(), isNull);
      },
      () => MockClient((request) async {
        expect(request.url.path, '/parent/dashboard');
        return http.Response('{}', 200);
      }),
    );
  });
}
