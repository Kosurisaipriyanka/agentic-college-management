import 'package:flutter/material.dart';
import 'services/api_service.dart';
import 'services/dashboard_service.dart';
import 'message_screen.dart';
import 'voice_message_screen.dart';

class ParentDashboardScreen extends StatefulWidget {
 const ParentDashboardScreen({super.key});
 @override State<ParentDashboardScreen> createState() => _ParentDashboardScreenState();
}
class _ParentDashboardScreenState extends State<ParentDashboardScreen> {
 late Future<Map<String,dynamic>> future;
 @override void initState(){super.initState();future=DashboardService.load('parent');}
 void reload()=>setState(()=>future=DashboardService.load('parent'));
 
 Future<void> logout() async { await ApiService.logout(); if (!mounted) return; Navigator.of(context).pushNamedAndRemoveUntil('/', (route) => false); }
 @override Widget build(BuildContext context)=>Scaffold(appBar:AppBar(title:const Text('Parent Dashboard'),actions:[IconButton(tooltip:'Messages',onPressed:()=>Navigator.of(context).push(MaterialPageRoute(builder:(_)=>const MessageScreen())),icon:const Icon(Icons.message_outlined)),IconButton(tooltip:'Voice messages',onPressed:()=>Navigator.of(context).push(MaterialPageRoute(builder:(_)=>const VoiceMessageScreen())),icon:const Icon(Icons.mic_none)),IconButton(onPressed:reload,icon:const Icon(Icons.refresh)),IconButton(tooltip:'Log out',onPressed:logout,icon:const Icon(Icons.logout))]),body:FutureBuilder<Map<String,dynamic>>(future:future,builder:(context,snap){
 if(snap.connectionState==ConnectionState.waiting)return const Center(child:CircularProgressIndicator());
 if(snap.hasError)return Center(child:Column(mainAxisSize:MainAxisSize.min,children:[Text('Could not load dashboard: '+snap.error.toString()),ElevatedButton(onPressed:reload,child:const Text('Retry'))]));
 final d=snap.data??{}; final subjects=d['subjects'] as List<dynamic>? ?? []; final pct=(d['overall_attendance'] as num?)?.toDouble();
 return ListView(padding:const EdgeInsets.all(16),children:[Card(child:ListTile(title:Text((d['student_name']??d['name']??'Linked student').toString()),subtitle:Text('Student ID: '+(d['student_id']??'-').toString()),trailing:pct==null?const Text('--'):Text(pct.toStringAsFixed(1)+'%'))),Text('Subject-wise attendance',style:Theme.of(context).textTheme.titleLarge),if(subjects.isEmpty)const Text('No subject attendance data returned.'),...subjects.map((item){final s=Map<String,dynamic>.from(item as Map);final p=((s['attendance_percentage']??0) as num).toDouble();return Card(child:ListTile(title:Text((s['subject_name']??s['subject_code']??'Subject').toString()),subtitle:Text((s['status']??(p>=85?'GOOD':p>=75?'NEEDS ATTENTION':'ALERT')).toString()),trailing:Text(p.toStringAsFixed(1)+'%')));})]);
}));
}
