/* NETSORA AI evidence-grounded diagnostic UI */
(function(){
'use strict';
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function snapshot(){
 const assets=typeof window.getAssets==='function'?window.getAssets():[];
 const devices=assets.slice(0,2000).map(a=>({
  ip:a.ip||a.host||'',hostname:a.name||'',vendor:a.vendor||'',
  model:a.model||'',type:a.type||'',status:a.pingStatus||a.status||'unknown',
  ping_latency_ms:a.pingLatencyMs??a.latency_ms,
  port_status:a.portStatus||a.interfaceStatus||'',
  interface:a.interface||'',protocol:a.protocol||'',source:a.source||'',
  open_ports:Array.isArray(a.openPorts)?a.openPorts:(Array.isArray(a.open_ports)?a.open_ports:[]),
  evidence:Array.isArray(a.evidence)?a.evidence:[]
 }));
 const metrics={};
 const metricMap={latency_ms:['latency_ms','pingLatencyMs'],packet_loss_percent:['packet_loss_percent','packetLossPercent'],download_mbps:['download_mbps','downloadMbps'],upload_mbps:['upload_mbps','uploadMbps'],cpu_percent:['cpu_percent','cpuPercent'],memory_used_percent:['memory_used_percent','memoryUsedPercent']};
 for(const [target,keys] of Object.entries(metricMap)){
  const values=assets.flatMap(a=>keys.map(k=>Number(a[k])).filter(v=>Number.isFinite(v)&&v>=0));
  if(values.length)metrics[target]=values.reduce((a,b)=>a+b,0)/values.length;
 }
 const history=assets.flatMap(a=>(Array.isArray(a.history)?a.history:[])
  .filter(h=>h&&typeof h==='object'&&h.metrics&&typeof h.metrics==='object')
  .map(h=>({time:h.time||h.timestamp||'',metrics:h.metrics,source:h.source||'local inventory'})));
 return {devices,metrics,history:history.slice(-5000),context:{source:'NETSORA local inventory',generated_at:new Date().toISOString()}};
}
function renderResult(result,host){
 const findings=Array.isArray(result.findings)?result.findings:[];
 const summary=document.createElement('div');summary.className='netsora-ai-summary';
 summary.textContent=result.summary||'اكتمل تحليل البيانات المتاحة.';
 host.append(summary);
 if(!findings.length){const p=document.createElement('p');p.className='hint';p.textContent='لم تظهر مؤشرات مشكلة في البيانات الحالية. هذا لا يعني أن الشبكة سليمة بالكامل؛ قد تكون بيانات القياس غير متوفرة.';host.append(p)}
 findings.forEach(f=>{
  const card=document.createElement('article');card.className='netsora-ai-finding';
  const title=document.createElement('h4');title.textContent=(f.title||f.id||'مؤشر يحتاج مراجعة')+' · '+(f.severity||'info');
  const facts=document.createElement('p');facts.textContent='الأدلة: '+(f.observed_facts||[]).join('، ');
  const confidence=document.createElement('p');confidence.textContent='الثقة التقديرية: '+(Number.isFinite(Number(f.confidence))?Math.round(Number(f.confidence)*100)+'%':'غير محددة')+' · الأصل: '+(f.asset||'عام');
  const causes=document.createElement('p');causes.textContent='أسباب محتملة: '+(f.possible_causes||[]).join('؛ ');
  const checks=document.createElement('p');checks.textContent='فحوصات آمنة: '+(f.safe_checks||[]).join('؛ ');
  card.append(title,facts,confidence,causes,checks);
  if(f.caveat){const note=document.createElement('small');note.textContent='تنبيه: '+f.caveat;card.append(note)}
  host.append(card);
 });
 const foot=document.createElement('p');foot.className='netsora-ai-foot';
 foot.textContent='المحرك: '+(result.engine||'NETSORA')+' · جودة البيانات: '+(result.data_quality||'غير محددة')+' · تغييرات منفذة: 0. التشخيص استشاري ويعتمد على البيانات المتاحة فقط.';
 host.append(foot);
}
function median(values){const a=values.slice().sort((x,y)=>x-y),m=Math.floor(a.length/2);return a.length?(a.length%2?a[m]:(a[m-1]+a[m])/2):0}
function localDiagnose(data){
 const findings=[];
 (data.devices||[]).forEach(d=>{
  const latency=Number(d.ping_latency_ms);
  if(Number.isFinite(latency)&&latency>=150)findings.push({id:'device_high_latency',title:'زمن استجابة مرتفع · '+(d.hostname||d.ip||'جهاز'),severity:latency>=300?'warning':'info',confidence:0.72,asset:d.ip||d.hostname||'',observed_facts:[ 'Ping '+latency+' ms',d.vendor||'',d.model||'',d.source||''].filter(Boolean),possible_causes:['ازدحام الشبكة أو ضعف Wi-Fi','مسار طويل أو حمل مرتفع على الجهاز','تأخير في نقطة الوصول أو الوصلة الصاعدة'],safe_checks:['قارن Ping من جهاز سلكي وآخر لاسلكي','افحص حمل نقطة الوصول والسويتش','كرر القياس في أوقات مختلفة'],caveat:'قراءة واحدة لا تحدد سبب التأخير.'});
  const status=String(d.status||'').toLowerCase();
  if(/لم يرد|offline|unreachable|down/.test(status))findings.push({id:'device_not_responding',title:'الجهاز لم يستجب للفحص · '+(d.hostname||d.ip||'جهاز'),severity:'info',confidence:0.48,asset:d.ip||d.hostname||'',observed_facts:[String(d.status||'')],possible_causes:['قد يكون ICMP محجوباً','قد يكون الجهاز نائماً أو خارج الشبكة','قد توجد سياسة عزل بين العملاء أو VLAN'],safe_checks:['تحقق من جدول ARP أو DHCP في الراوتر','اختبر الوصول من نفس VLAN','افحص خدمة الجهاز من واجهته الإدارية'],caveat:'عدم رد Ping لا يثبت أن الجهاز متوقف.'});
  if(/down|disabled|متوقف|غير متصل/i.test(String(d.port_status||'')))findings.push({id:'interface_down',title:'منفذ يحتاج مراجعة · '+(d.interface||d.ip||'منفذ'),severity:'info',confidence:0.55,asset:d.ip||'',observed_facts:[String(d.port_status),String(d.interface||'')].filter(Boolean),possible_causes:['كابل مفصول أو منفذ معطل','قد يكون المنفذ غير مستخدم عمداً'],safe_checks:['راجع حالة المنفذ من السويتش','تحقق من الكابل والطرف المقابل'],caveat:'لا يتم اقتراح تفعيل المنفذ تلقائياً.'});
 });
 const avg=Number(data.metrics&&data.metrics.latency_ms);
 if(Number.isFinite(avg)&&avg>=150)findings.push({id:'network_latency',title:'متوسط زمن الاستجابة مرتفع',severity:'warning',confidence:0.66,observed_facts:['متوسط Ping المتاح '+avg.toFixed(1)+' ms'],possible_causes:['ازدحام أو فقد في المسار','ضعف الإشارة اللاسلكية','ضغط على البوابة أو مزود الخدمة'],safe_checks:['نفذ Ping للبوابة ثم وجهة خارجية','قارن الاتصال السلكي واللاسلكي','شغّل Speed Test في نفس الفترة'],caveat:'المتوسط يعتمد فقط على القياسات المحفوظة في التطبيق.'});
 return {engine:'NETSORA On-device Rule Analysis',summary:findings.length?'ظهر '+findings.length+' مؤشر يحتاج تحققاً من القراءات المحلية.':'لم تظهر مؤشرات واضحة في البيانات المحلية الحالية.',data_quality:'محلية ومحدودة بما استطاع الهاتف جمعه',findings,actions_executed:0,requires_human_approval_for_changes:true};
}
function localAnomalies(history){
 const keys=[...new Set((history||[]).flatMap(h=>Object.keys(h.metrics||{})))],anomalies=[];
 keys.forEach(metric=>{
  const samples=(history||[]).map(h=>Number(h.metrics&&h.metrics[metric])).filter(v=>Number.isFinite(v)&&v>=0);
  if(samples.length<5)return;
  const current=samples[samples.length-1],base=samples.slice(0,-1),center=median(base),mad=median(base.map(v=>Math.abs(v-center)));
  const threshold=Math.max(3*1.4826*mad,metric==='latency_ms'?40:Math.max(1,Math.abs(center)*0.2));
  const delta=current-center;
  if(Math.abs(delta)>threshold)anomalies.push({metric,current,baseline_median:center,direction:delta>0?'ارتفاع':'انخفاض',severity:delta>0?'warning':'info',explanation:'انحراف عن خط الأساس المحلي باستخدام وسيط القراءات؛ يحتاج مراجعة ولا يمثل تنبؤاً مؤكداً.'});
 });
 return {engine:'NETSORA On-device Historical Analysis',samples_received:(history||[]).length,anomalies};
}
function init(){
 const section=$('diagnostics');if(!section||$('netsoraAiPanel'))return;
 const panel=document.createElement('div');panel.id='netsoraAiPanel';panel.className='panel';panel.style.marginTop='14px';
 panel.innerHTML='<div class="head"><h3>NETSORA AI · التشخيص الذكي</h3><span class="tag">قراءة فقط</span></div><p class="hint">يحلل سجل الأجهزة والقياسات الحقيقية المتاحة، ويعرض الأدلة والأسباب المحتملة وخطوات التحقق. لا ينفذ إصلاحات.</p><div style="display:flex;gap:8px;flex-wrap:wrap"><button type="button" class="btn primary" id="netsoraAiRun">ابدأ التشخيص الذكي</button><button type="button" class="btn" id="netsoraAiAnomalies">حلل التغيرات التاريخية</button></div><div id="netsoraAiStatus" class="log" aria-live="polite">جاهز لتحليل سجل الأجهزة الحالي.</div><div id="netsoraAiOutput" class="stack"></div>';
 section.append(panel);
 const style=document.createElement('style');style.textContent='.netsora-ai-summary{padding:13px;border:1px solid #28618a;border-radius:12px;background:#0b2136;font-weight:700;margin:12px 0}.netsora-ai-finding{padding:13px;margin:10px 0;border:1px solid #29445e;border-radius:12px;background:#0c1b2c}.netsora-ai-finding h4{margin:0 0 9px;color:#8edcff}.netsora-ai-finding p{font-size:12px;line-height:1.8;margin:7px 0}.netsora-ai-finding small,.netsora-ai-foot{display:block;color:#a8bfd2;font-size:11px;line-height:1.8;margin-top:9px}';document.head.append(style);
 $('netsoraAiAnomalies').addEventListener('click',async()=>{
  const btn=$('netsoraAiAnomalies'),status=$('netsoraAiStatus'),output=$('netsoraAiOutput');
  btn.disabled=true;output.replaceChildren();
  try{
   const data=snapshot();
   if(data.history.length<5){status.textContent='نحتاج خمس قراءات Ping تاريخية على الأقل. شغّل تحديث المراقبة عدة مرات ثم أعد التحليل.';return}
   status.textContent='جارٍ تحليل '+data.history.length+' قراءة تاريخية...';
   if(typeof window.agentRequest!=='function')throw new Error('واجهة الاتصال بالـ Agent غير متاحة.');
   let result,localFallback=false;
   try{result=await window.agentRequest('/ai/anomalies',{method:'POST',timeoutMs:30000,body:JSON.stringify({history:data.history,min_samples:5})})}
   catch(error){if(!window.NetsoraNative)throw error;result=localAnomalies(data.history);localFallback=true}
   const summary=document.createElement('div');summary.className='netsora-ai-summary';
   summary.textContent=result.anomalies&&result.anomalies.length?'تم رصد '+result.anomalies.length+' تغيرات تستحق المراجعة.':'لم يظهر انحراف واضح في القراءات المتاحة.';
   output.append(summary);
   (result.anomalies||[]).forEach(a=>{
    const card=document.createElement('article');card.className='netsora-ai-finding';
    const h=document.createElement('h4');h.textContent=a.metric+' · '+a.severity;
    const p=document.createElement('p');p.textContent='القراءة الحالية: '+a.current+' · خط الأساس: '+a.baseline_median+' · الاتجاه: '+a.direction;
    const note=document.createElement('p');note.textContent=a.explanation||'يلزم التحقق من القياس.';
    card.append(h,p,note);output.append(card);
   });
   status.textContent=(localFallback?'اكتمل التحليل المحلي على الهاتف':'اكتمل تحليل التاريخ عبر Agent')+'. عدد العينات: '+result.samples_received+' · لم يتم تنفيذ أي تغيير.';
  }catch(error){status.textContent='تعذر تحليل التاريخ: '+(error&&error.message?error.message:String(error))}
  finally{btn.disabled=false}
 });
 $('netsoraAiRun').addEventListener('click',async()=>{
  const btn=$('netsoraAiRun'),status=$('netsoraAiStatus'),output=$('netsoraAiOutput');
  btn.disabled=true;output.replaceChildren();status.textContent='جارٍ جمع سجل الأجهزة والقياسات المتاحة...';
  try{
   const data=snapshot();
   if(!data.devices.length){status.textContent='لا توجد أجهزة في السجل. نفّذ اكتشاف الشبكة أولاً ثم أعد التشخيص.';return}
   status.textContent='جارٍ تحليل '+data.devices.length+' جهازاً عبر NETSORA Local Agent...';
   if(typeof window.agentRequest!=='function')throw new Error('واجهة الاتصال بالـ Agent غير متاحة في هذه الجلسة.');
   let result,localFallback=false;
   try{result=await window.agentRequest('/ai/diagnose',{method:'POST',timeoutMs:30000,body:JSON.stringify(data)})}
   catch(error){if(!window.NetsoraNative)throw error;result=localDiagnose(data);localFallback=true}
   renderResult(result,output);
   status.textContent=(localFallback?'اكتمل التشخيص المحلي على الهاتف':'اكتمل التشخيص عبر Agent')+'. تمت قراءة '+data.devices.length+' سجل جهاز؛ لم يتم تغيير أي إعداد.';
  }catch(error){status.textContent='تعذر تشغيل التشخيص الذكي: '+(error&&error.message?error.message:String(error))+' — تأكد من تشغيل NETSORA Local Agent على الجهاز المتصل بالشبكة.'}
  finally{btn.disabled=false}
 });
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init);else init();
})();
