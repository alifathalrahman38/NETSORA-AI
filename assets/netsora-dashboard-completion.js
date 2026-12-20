/* NETSORA AI dashboard completion layer — evidence-aware visual topology */
(function(){
'use strict';
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const classifySection=a=>{
 const s=[a.site,a.name,a.type,a.host].filter(Boolean).join(' ').toLowerCase();
 if(/إدار|admin|management|office/.test(s))return 'admin';
 if(/بنين|boys|male section/.test(s))return 'boys';
 if(/بنات|girls|female section/.test(s))return 'girls';
 return 'other';
};
const sectionMeta={
 admin:{label:'الإدارة',color:'#24a8ff',icon:'▣'},
 boys:{label:'البنين',color:'#23d9a0',icon:'▤'},
 girls:{label:'البنات',color:'#b36cff',icon:'▥'},
 other:{label:'أجهزة غير مصنفة',color:'#8da4bd',icon:'⌘'}
};
const kind=a=>{
 const s=[a.type,a.name,a.vendor].filter(Boolean).join(' ').toLowerCase();
 if(/router|راوتر|gateway|mikrotik/.test(s))return 'router';
 if(/switch|سويتش/.test(s))return 'switch';
 if(/access point|نقطة وصول|wi.?fi|wireless/.test(s))return 'ap';
 if(/nvr|dvr|كاميرا|camera/.test(s))return 'camera';
 return 'device';
};
const state=a=>String(a.pingStatus||a.status||'').startsWith('يرد')?'متصل':a.pingStatus?'لم يرد':'غير مفحوص';
function deviceButton(a,meta){
 const b=document.createElement('button');b.type='button';b.className='netsora-tree-device';
 const k=kind(a),glyph={router:'◈',switch:'▤',ap:'⌁',camera:'◉',device:'▣'}[k];
 b.innerHTML='<span class="netsora-tree-glyph">'+glyph+'</span><span class="netsora-tree-copy"><b></b><small></small></span><i></i>';
 b.querySelector('b').textContent=a.name||a.host||a.type||'جهاز شبكة';
 b.querySelector('small').textContent=[a.host||'IP غير متاح',a.mac||'MAC غير متاح',state(a)].join(' · ');
 b.querySelector('i').className='netsora-tree-state '+(state(a)==='متصل'?'up':state(a)==='لم يرد'?'down':'unknown');
 b.style.setProperty('--branch',meta.color);
 b.addEventListener('click',()=>{if(typeof window.showMapDevice==='function')window.showMapDevice(a,b);else if($('mapInspector'))$('mapInspector').textContent=[a.name,a.host,a.mac,a.type].filter(Boolean).join(' · ')});
 return b;
}
function renderTopology(){
 const host=$('networkMap');if(!host||typeof window.getAssets!=='function')return;
 const assets=window.getAssets();
 const buckets={admin:[],boys:[],girls:[],other:[]};
 assets.forEach(a=>buckets[classifySection(a)].push(a));
 const routers=assets.filter(a=>kind(a)==='router');
 const root=routers[0]||null;
 host.className='network-map netsora-tree-map';host.innerHTML='';
 const head=document.createElement('div');head.className='netsora-tree-heading';
 head.innerHTML='<b>الخريطة الهرمية للأجهزة المرصودة</b><small></small>';
 head.querySelector('small').textContent=assets.length+' أصل مسجل · الروابط بين الأقسام تنظيم بصري وليست إثباتاً لوصلات فيزيائية';
 host.append(head);
 const rootNode=document.createElement('div');rootNode.className='netsora-tree-root';
 rootNode.innerHTML='<span>◈</span><b></b><small></small>';
 rootNode.querySelector('b').textContent=root?(root.name||root.host||'بوابة الشبكة'):'بوابة الشبكة غير محددة';
 rootNode.querySelector('small').textContent=root?[root.host||'IP غير متاح',root.mac||'MAC غير متاح'].join(' · '):'أضف/اكتشف الراوتر لعرض هويته';
 if(root){rootNode.tabIndex=0;rootNode.role='button';rootNode.addEventListener('click',()=>window.showMapDevice&&window.showMapDevice(root,rootNode))}
 host.append(rootNode);
 const connector=document.createElement('div');connector.className='netsora-tree-trunk';host.append(connector);
 const branches=document.createElement('div');branches.className='netsora-tree-branches';
 ['admin','boys','girls','other'].forEach(key=>{
  const meta=sectionMeta[key],items=buckets[key],col=document.createElement('section');col.className='netsora-tree-branch';col.style.setProperty('--branch',meta.color);
  const stem=document.createElement('div');stem.className='netsora-tree-stem';
  const title=document.createElement('div');title.className='netsora-tree-branch-title';title.innerHTML='<span></span><b></b><small></small>';
  title.querySelector('span').textContent=meta.icon;title.querySelector('b').textContent=meta.label;title.querySelector('small').textContent=items.length+' جهاز';
  col.append(stem,title);
  const list=document.createElement('div');list.className='netsora-tree-branch-devices';
  if(!items.length){const empty=document.createElement('div');empty.className='netsora-tree-empty';empty.textContent='لا توجد أجهزة مصنفة هنا';list.append(empty)}
  items.slice(0,30).forEach(a=>list.append(deviceButton(a,meta)));
  if(items.length>30){const more=document.createElement('small');more.className='netsora-tree-more';more.textContent='يعرض 30 من '+items.length+' جهازاً؛ راجع إدارة الأجهزة للقائمة الكاملة';list.append(more)}
  col.append(list);branches.append(col);
 });
 host.append(branches);
 const foot=document.createElement('p');foot.className='netsora-tree-footnote';foot.textContent='الألوان مبنية على حقل الموقع/اسم الجهاز. لا تُعرض وصلة فعلية بين الراوتر والسويتش إلا عندما يثبتها LLDP/MNDP أو بيانات Bridge المتاحة.';host.append(foot);
}
function renderDeviceServices(){
 const host=$('networkOpsCenter');if(!host||typeof window.getAssets!=='function')return;
 const assets=window.getAssets(),cameras=assets.filter(a=>kind(a)==='camera'),aps=assets.filter(a=>kind(a)==='ap');
 const connected=arr=>arr.filter(a=>state(a)==='متصل').length;
 const sumKnown=(rows,keys)=>rows.reduce((n,a)=>{for(const key of keys){const v=a[key];if(Number.isFinite(Number(v))&&v!==''&&v!==null)return n+Number(v)}return n},0);
 const cameraChannels=sumKnown(cameras,['camera_count','channels_total','channel_count','channels']);
 const apClients=sumKnown(aps,['connected_clients','client_count','clients_count','stations']);
 const hasCameraChannels=cameras.some(a=>['camera_count','channels_total','channel_count','channels'].some(k=>Number.isFinite(Number(a[k]))&&a[k]!==''&&a[k]!==null));
 const hasApClients=aps.some(a=>['connected_clients','client_count','clients_count','stations'].some(k=>Number.isFinite(Number(a[k]))&&a[k]!==''&&a[k]!==null));
 const cards=[
  {title:'أنظمة الكاميرات وNVR',total:cameras.length,online:connected(cameras),extra:hasCameraChannels?' · '+cameraChannels+' قناة/كاميرا حسب المصدر':'',note:'أجهزة التسجيل والكاميرات المسجلة',icon:'◉'},
  {title:'نقاط الوصول Wi-Fi',total:aps.length,online:connected(aps),extra:hasApClients?' · '+apClients+' عميل حسب المصدر':'',note:'نقاط الوصول المسجلة',icon:'⌁'}
 ];
 let panel=host.querySelector('.netsora-services-summary');if(!panel){panel=document.createElement('section');panel.className='netsora-services-summary';host.append(panel)}
 panel.innerHTML='';
 cards.forEach(x=>{
  const card=document.createElement('article');card.className='netsora-service-card';
  card.innerHTML='<span class="netsora-service-icon"></span><div><b></b><strong></strong><small></small></div>';
  card.querySelector('.netsora-service-icon').textContent=x.icon;card.querySelector('b').textContent=x.title;
  card.querySelector('strong').textContent=x.online+' متصل من '+x.total+(x.extra||'');
  card.querySelector('small').textContent=x.note+' · الحالة حسب آخر Ping / بيانات الموصل';
  panel.append(card);
 });
 const disclaimer=document.createElement('p');disclaimer.className='netsora-service-note';
 disclaimer.textContent='عدد قنوات الكاميرات والعملاء المتصلين بكل نقطة وصول لا يمكن تأكيده من سجل IP وحده؛ يلزم ربط API الخاص بالـ NVR أو وحدة تحكم Wi-Fi وتوفير صلاحيات قراءة.';panel.append(disclaimer);
}
const original=window.renderHomeInsights;
window.renderHomeInsights=function(){if(typeof original==='function')original();renderTopology();renderDeviceServices()};
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',()=>window.renderHomeInsights());else window.renderHomeInsights();
})();
