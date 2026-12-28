import 'package:flutter/material.dart';
import 'api_service.dart';

class HodAcademicOverview extends StatefulWidget {
  const HodAcademicOverview({super.key});
  @override State<HodAcademicOverview> createState()=>_HodAcademicOverviewState();
}
class _HodAcademicOverviewState extends State<HodAcademicOverview>{
  Map<String,dynamic>? data;
  bool loading=false;
  String error='';
  final search=TextEditingController();
  String category='';
  String semester='';
  int page=1;
  @override void initState(){super.initState();load();}
  @override void dispose(){search.dispose();super.dispose();}
  Future<void> load() async{
    setState(() { loading = true; error = ''; });
    final params=<String,String>{'page':'$page','page_size':'20'};
    if(search.text.trim().isNotEmpty)params['search']=search.text.trim();
    if(category.isNotEmpty)params['category']=category;
    if(semester.isNotEmpty)params['semester']=semester;
    final query=params.entries.map((e)=>'${Uri.encodeQueryComponent(e.key)}=${Uri.encodeQueryComponent(e.value)}').join('&');
    try{final result=await ApiService.instance.getJson('/hod/academics/dashboard?$query');if(mounted)setState(()=>data=result);}
    catch(e){if(mounted)setState(()=>error=e.toString().replaceFirst('Exception: ',''));}
    finally{if(mounted)setState(()=>loading=false);}
  }
  Widget metric(String title,dynamic value,IconData icon)=>Expanded(child:Card(child:Padding(padding:const EdgeInsets.all(12),child:Column(crossAxisAlignment:CrossAxisAlignment.start,children:[
    Icon(icon,color:const Color(0xFF5546A5)),const SizedBox(height:8),
    Text('${value??'—'}',style:const TextStyle(fontSize:22,fontWeight:FontWeight.w800)),
    Text(title,style:const TextStyle(fontSize:12))
  ]))));
  @override Widget build(BuildContext context){
    final summary=data?['summary'] is Map?Map<String,dynamic>.from(data!['summary']):<String,dynamic>{};
    final students=data?['students'] is List?data!['students'] as List:[];
    final pagination=data?['pagination'] is Map?Map<String,dynamic>.from(data!['pagination']):<String,dynamic>{};
    final filters=data?['filters'] is Map?Map<String,dynamic>.from(data!['filters']):<String,dynamic>{};
    final semesters=(filters['available_semesters'] as List? ?? []).map((e)=>e.toString()).toList();
    return Column(crossAxisAlignment:CrossAxisAlignment.stretch,children:[
      const Padding(padding:EdgeInsets.only(top:18,bottom:8),child:Text('HOD Marks & Academic Management',style:TextStyle(fontSize:18,fontWeight:FontWeight.w800))),
      Row(children:[metric('Students',summary['registered_students'],Icons.people_outline),metric('Registrations',summary['registrations'],Icons.menu_book),metric('Marks recorded',summary['marks_recorded'],Icons.fact_check)]),
      Row(children:[metric('Active backlogs',summary['active_backlogs'],Icons.warning_amber),metric('Verified detentions',summary['verified_detentions'],Icons.history)]),
      Card(child:Padding(padding:const EdgeInsets.all(12),child:Column(children:[
        TextField(controller:search,decoration:InputDecoration(labelText:'Search student ID or name',suffixIcon:IconButton(onPressed:loading?null:(){page=1;load();},icon:const Icon(Icons.search)))),
        const SizedBox(height:8),
        Row(children:[
          Expanded(child:DropdownButtonFormField<String>(value:semester.isEmpty?null:semester,decoration:const InputDecoration(labelText:'Semester'),items:semesters.map((s)=>DropdownMenuItem(value:s,child:Text(s))).toList(),onChanged:(v){setState(()=>semester=v??'');page=1;load();})),
          const SizedBox(width:8),
          Expanded(child:DropdownButtonFormField<String>(value:category.isEmpty?null:category,decoration:const InputDecoration(labelText:'Category'),items:const ['HONORS','REGULAR','EXPERIENTIAL'].map((s)=>DropdownMenuItem(value:s,child:Text(s))).toList(),onChanged:(v){setState(()=>category=v??'');page=1;load();})),
        ]),
      ]))),
      if(error.isNotEmpty)Padding(padding:const EdgeInsets.all(8),child:Text(error,style:const TextStyle(color:Colors.red))),
      if(loading)const LinearProgressIndicator(),
      ...students.map((raw){
        final s=Map<String,dynamic>.from(raw as Map);
        final courses=s['courses'] as List? ?? [];
        return Card(child:ExpansionTile(
          title:Text('${s['student_id']} · ${s['name']??'Name unavailable'}'),
          subtitle:Text('${s['current_category']??'Category unverified'} · ${s['specialization']??'No specialization recorded'} · CGPA ${s['cgpa']??'—'}'),
          children:[
            ListTile(title:const Text('Academic profile'),subtitle:Text('Semester ${s['semester']??'—'} · Section ${s['section']??'—'} · Credits ${(s['credit_progress'] as Map?)?['completed_credits']??'Not verified'}')),
            ListTile(title:Text('Active backlogs: ${s['active_backlog_count']} · Verified detentions: ${s['verified_detention_count']}')),
            ...courses.map((item){
              final c=Map<String,dynamic>.from(item as Map);
              final marks=c['marks'] as List? ?? [];
              return ExpansionTile(title:Text('${c['course_code']} · ${c['course_name']}'),subtitle:Text('Year ${c['academic_year']} · Semester ${c['semester']} · Credits ${c['credits']??'—'}'),children:marks.isEmpty?[const ListTile(title:Text('No marks recorded.'))]:marks.map((m){final mark=Map<String,dynamic>.from(m as Map);return ListTile(dense:true,title:Text('${mark['assessment']}'),subtitle:Text('${mark['obtained']??'—'} / ${mark['maximum']??'—'}'),trailing:Text('${mark['grade']??mark['result']??'—'}'));}).toList());
            })
          ]));
      }),
      Row(mainAxisAlignment:MainAxisAlignment.spaceBetween,children:[
        Text('Page ${pagination['page']??page} of ${pagination['pages']??1} · ${pagination['total']??0} students'),
        Row(children:[IconButton(onPressed:loading||page<=1?null:(){page--;load();},icon:const Icon(Icons.chevron_left)),IconButton(onPressed:loading||page>=(pagination['pages']??1)?null:(){page++;load();},icon:const Icon(Icons.chevron_right))])
      ])
    ]);
  }
}
