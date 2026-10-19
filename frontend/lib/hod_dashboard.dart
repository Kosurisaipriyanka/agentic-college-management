import 'package:flutter/material.dart';
import 'services/dashboard_service.dart';

class HodDashboardScreen extends StatefulWidget {
 const HodDashboardScreen({super.key});
 @override State<HodDashboardScreen> createState()=>_HodDashboardScreenState();
}
class _HodDashboardScreenState extends State<HodDashboardScreen> {
 late Future<Map<String,dynamic>> future;
 @override void initState(){super.initState();future=DashboardService.load('hod');}
 void reload()=>setState(()=>future=DashboardService.load('hod'));
 @override Widget build(BuildContext context)=>Scaffold(appBar:AppBar(title:const Text('HOD Dashboard'),actions:[IconButton(onPressed:reload,icon:const Icon(Icons.refresh))]),body:FutureBuilder<Map<String,dynamic>>(future:future,builder:(context,snap){
 if(snap.connectionState==ConnectionState.waiting)return const Center(child:CircularProgressIndicator());
 if(snap.hasError)return Center(child:Text('Could not load dashboard: '+snap.error.toString()));
 final d=snap.data??{}; final years=d['year_summary'] as Map<String,dynamic>? ?? {}; final risks=d['risk_students'] as List<dynamic>? ?? []; final subjectRisks=d['subject_risks'] as List<dynamic>? ?? [];
 return ListView(padding:const EdgeInsets.all(16),children:[Card(child:ListTile(title:Text((d['hod']??'HOD').toString()),subtitle:Text((d['department']??'Department').toString()),trailing:Text('Total students: '+(d['total_students']??0).toString()))),Text('Year-wise summary',style:Theme.of(context).textTheme.titleLarge),...List.generate(4,(i){final row=years['year_'+(i+1).toString()] as Map<String,dynamic>? ?? {};return Card(child:ListTile(title:Text('Year '+(i+1).toString()),trailing:Text((row['total_students']??0).toString()+' students')));}),Text('Critical attendance risk (<75%)',style:Theme.of(context).textTheme.titleLarge),if(risks.isEmpty)const Text('No students in critical attendance risk.'),...risks.map((v){final s=Map<String,dynamic>.from(v as Map);return Card(child:ListTile(title:Text((s['student_id']??'Student').toString()),subtitle:Text('Year '+(s['year']??'-').toString()),trailing:Text(((s['attendance']??0) as num).toStringAsFixed(1)+'%')));}),Text('Subject alerts (<75%)',style:Theme.of(context).textTheme.titleLarge),if(subjectRisks.isEmpty)const Text('No subject alerts.'),...subjectRisks.map((v){final s=Map<String,dynamic>.from(v as Map);return Card(child:ListTile(title:Text((s['subject_name']??s['subject_code']??'Subject').toString()),subtitle:Text('Student '+(s['student_id']??'-').toString()),trailing:Text(((s['attendance']??0) as num).toStringAsFixed(1)+'%')));})]);
}));
}
