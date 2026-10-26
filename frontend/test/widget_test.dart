import 'package:flutter_test/flutter_test.dart';
import 'package:agentic_college_management/main.dart';

void main() {
  testWidgets('login screen renders expected controls', (tester) async {
    await tester.pumpWidget(const CollegeApp());

    expect(find.text('College Management'), findsOneWidget);
    expect(find.text('User ID'), findsOneWidget);
    expect(find.text('Password'), findsOneWidget);
    expect(find.text('Sign in'), findsOneWidget);
  });

  testWidgets('empty login form displays required-field errors',
      (tester) async {
    await tester.pumpWidget(const CollegeApp());

    await tester.tap(find.text('Sign in'));
    await tester.pump();

    expect(find.text('Enter your user ID'), findsOneWidget);
    expect(find.text('Enter your password'), findsOneWidget);
  });
}
