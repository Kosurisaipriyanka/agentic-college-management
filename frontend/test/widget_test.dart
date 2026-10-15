import 'package:flutter_test/flutter_test.dart';
import 'package:agentic_college_management/main.dart';

void main() {
  testWidgets('login screen shows college connect title and inputs', (tester) async {
    await tester.pumpWidget(const CollegeApp());
    expect(find.text('College Connect'), findsOneWidget);
    expect(find.text('College user ID'), findsOneWidget);
    expect(find.text('Password'), findsOneWidget);
    expect(find.text('Sign in securely'), findsOneWidget);
  });
}
