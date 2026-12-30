const $ = id => document.getElementById(id);
const themes = {
 cyber:{name:'⚡ Cyber Blue',bg1:'#050817',bg2:'#182c57',glow:'#00d9ff55',accent:'#00eaff'},
 galaxy:{name:'🌌 Purple Galaxy',bg1:'#120524',bg2:'#4c1b82',glow:'#a855f766',accent:'#c084fc'},
 racing:{name:'🏎 Racing Red',bg1:'#150408',bg2:'#58101c',glow:'#ff174455',accent:'#ff405e'},
 emerald:{name:'💚 Emerald',bg1:'#031b18',bg2:'#07594b',glow:'#00ff9955',accent:'#00ff99'},
 gold:{name:'👑 Golden Luxury',bg1:'#171007',bg2:'#574015',glow:'#ffbb3355',accent:'#ffd166'},
 midnight:{name:'🌙 Midnight',bg1:'#02040b',bg2:'#182038',glow:'#627aff55',accent:'#8ba5ff'},
 sunset:{name:'🌅 Sunset',bg1:'#260b19',bg2:'#823a27',glow:'#ff784f55',accent:'#ff9b71'},
 ocean:{name:'🌊 Deep Ocean',bg1:'#001525',bg2:'#004d69',glow:'#00d9ff55',accent:'#00d9ff'},
 toxic:{name:'☢ Toxic Green',bg1:'#071500',bg2:'#244900',glow:'#a3ff0055',accent:'#b6ff39'},
 pink:{name:'💗 Pink Dream',bg1:'#260c27',bg2:'#702b75',glow:'#ff4de155',accent:'#ff75dc'},
 ice:{name:'❄ Ice Crystal',bg1:'#071b2d',bg2:'#245c83',glow:'#8beaff55',accent:'#8beaff'},
 fire:{name:'🔥 Firestorm',bg1:'#230900',bg2:'#792000',glow:'#ff4c0055',accent:'#ff7138'}
};
const root = document.documentElement;
// Preserve the supplied app's device-local preferences; no server data is collected.
const storage = {
 get(key){try{return localStorage.getItem(key);}catch{return null;}},
 set(key,value){try{localStorage.setItem(key,value);}catch{toast('Browser storage unavailable. Changes apply for this session.');}},
 remove(key){try{localStorage.removeItem(key);}catch{}}
};
let soundOn=true, audioContext=null, toastTimeout;
function toast(message){$('message').textContent=message;$('message').classList.add('show');clearTimeout(toastTimeout);toastTimeout=setTimeout(()=>$('message').classList.remove('show'),3000);}
function showTab(name){
 document.querySelectorAll('.section').forEach(s=>s.classList.toggle('active',s.id===name));
 document.querySelectorAll('.nav button').forEach(b=>{const active=b.dataset.tab===name;b.classList.toggle('active',active);b.setAttribute('aria-pressed',String(active));});
}
function updateClock(){
 const now=new Date();
 const parts=Object.fromEntries(new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Dhaka',hour:'2-digit',minute:'2-digit',second:'2-digit',hourCycle:$('format24').checked?'h23':'h12'}).formatToParts(now).map(p=>[p.type,p.value]));
 $('clock').textContent=parts.hour+':'+parts.minute+($('secondsEnabled').checked?':'+parts.second:'');
 $('ampm').textContent=$('format24').checked?'24-HOUR MODE':parts.dayPeriod.toUpperCase();
 $('date').textContent=new Intl.DateTimeFormat('en-US',{timeZone:'Asia/Dhaka',weekday:'long',year:'numeric',month:'long',day:'numeric'}).format(now);
}
function applyTheme(name,persist=true){
 const t=themes[name];if(!t)return;
 for(const key of ['bg1','bg2','glow','accent'])root.style.setProperty('--'+key,t[key]);
 if(persist){storage.set('neonTheme',name);storage.remove('neonCustomColor');}
 $('customColor').value=t.accent;
 document.querySelectorAll('#themeGrid button').forEach(b=>{const active=b.dataset.theme===name;b.classList.toggle('active',active);b.setAttribute('aria-pressed',String(active));});
}
function renderThemes(){Object.entries(themes).forEach(([key,t])=>{const b=document.createElement('button');b.textContent=t.name;b.dataset.theme=key;b.onclick=()=>applyTheme(key);$('themeGrid').appendChild(b);});}
function applyCustomColor(){const color=$('customColor').value;root.style.setProperty('--accent',color);storage.set('neonCustomColor',color);toast('Custom color applied!');}
async function toggleFullscreen(){try{if(!document.fullscreenElement){if(!document.documentElement.requestFullscreen){toast('Fullscreen unavailable');return;}await document.documentElement.requestFullscreen();}else await document.exitFullscreen();}catch{toast('Fullscreen unavailable');}}
function getAudio(){try{if(!audioContext){const Audio=window.AudioContext||window.webkitAudioContext;if(Audio)audioContext=new Audio();}if(audioContext?.state==='suspended')audioContext.resume().catch(()=>{});return audioContext;}catch{return null;}}
function beep(frequency=660,duration=.2){if(!soundOn)return;const ctx=getAudio();if(!ctx)return;const osc=ctx.createOscillator(),gain=ctx.createGain();osc.type='sine';osc.frequency.value=frequency;gain.gain.setValueAtTime(.12,ctx.currentTime);gain.gain.exponentialRampToValueAtTime(.001,ctx.currentTime+duration);osc.connect(gain);gain.connect(ctx.destination);osc.start();osc.stop(ctx.currentTime+duration);}
function alarmSound(){if(!soundOn)return;let count=0;const play=()=>{if(count++>=8)return;beep(count%2?880:660,.3);setTimeout(play,450);};play();}
function toggleSound(){$('soundEnabled').checked=!soundOn;saveSettings();if(soundOn)beep();}
function saveSettings(){const settings={};for(const key of ['format24','rainbowEnabled','starsEnabled','soundEnabled','secondsEnabled'])settings[key]=$(key).checked;storage.set('neonSettings',JSON.stringify(settings));storage.remove('neonSound');applySettings();}
function applySettings(){soundOn=$('soundEnabled').checked;$('soundButton').textContent=soundOn?'🔊 SOUND ON':'🔇 SOUND OFF';root.classList.toggle('no-rainbow',!$('rainbowEnabled').checked);document.querySelector('.stars').style.display=$('starsEnabled').checked?'block':'none';updateClock();}
function loadSettings(){try{const s=JSON.parse(storage.get('neonSettings')||'{}');for(const key of ['format24','rainbowEnabled','starsEnabled','soundEnabled','secondsEnabled'])if(typeof s?.[key]==='boolean')$(key).checked=s[key];}catch{}const savedSound=storage.get('neonSound');if(savedSound!==null)$('soundEnabled').checked=savedSound==='true';applySettings();}
function resetSettings(){if(!confirm('Reset all settings and themes?'))return;for(const key of ['neonSettings','neonTheme','neonCustomColor','neonSound'])storage.remove(key);location.reload();}
let swStart=0,swElapsed=0,swRunning=false,swInterval=null,laps=[];
function formatStopwatch(ms){return String(Math.floor(ms/60000)).padStart(2,'0')+':'+String(Math.floor(ms/1000)%60).padStart(2,'0')+'.'+String(Math.floor(ms/10)%100).padStart(2,'0');}
function updateStopwatch(){$('stopwatchDisplay').textContent=formatStopwatch(swElapsed+(swRunning?performance.now()-swStart:0));}
function startStopwatch(){if(swRunning)return;getAudio();beep(600);swStart=performance.now();swRunning=true;swInterval=setInterval(updateStopwatch,30);}
function pauseStopwatch(){if(!swRunning)return;swElapsed+=performance.now()-swStart;swRunning=false;clearInterval(swInterval);updateStopwatch();}
function resetStopwatch(){pauseStopwatch();swElapsed=0;laps=[];$('laps').replaceChildren();updateStopwatch();}
function lapStopwatch(){if(!swRunning&&!swElapsed)return;laps.unshift(formatStopwatch(swElapsed+(swRunning?performance.now()-swStart:0)));$('laps').replaceChildren();laps.forEach((lap,i)=>{const div=document.createElement('div'),name=document.createElement('span'),value=document.createElement('strong');div.className='lap-item';name.textContent='LAP '+(laps.length-i);value.textContent=lap;div.append(name,value);$('laps').appendChild(div);});beep(900);}
let timerRemaining=300000,timerEnd=0,timerRunning=false,timerInterval=null;
function formatTimer(ms){const total=Math.max(0,Math.ceil(ms/1000)),h=Math.floor(total/3600),m=Math.floor(total%3600/60),s=total%60;return(h?String(h).padStart(2,'0')+':':'')+String(m).padStart(2,'0')+':'+String(s).padStart(2,'0');}
function updateTimerDisplay(){$('timerDisplay').textContent=formatTimer(timerRemaining);}
function timerDuration(){let total=0;for(const [id,max,multiplier] of [['timerHours',99,3600],['timerMinutes',59,60],['timerSeconds',59,1]]){const value=Math.min(max,Math.max(0,Math.floor(Number($(id).value)||0)));$(id).value=value;total+=value*multiplier;}return total*1000;}
function notify(title,body){try{if('Notification'in window&&Notification.permission==='granted')new Notification(title,{body});}catch{}}
function tickTimer(){if(!timerRunning)return;timerRemaining=Math.max(0,timerEnd-Date.now());updateTimerDisplay();if(timerRemaining<=0){pauseTimer();window.TahirRanks.increment();alarmSound();toast('⏰ COUNTDOWN FINISHED!');notify('Timer finished!','Your countdown has ended.');}}
function startTimer(){if(timerRunning)return;if(timerRemaining<=0)timerRemaining=timerDuration();if(timerRemaining<=0){toast('Enter a timer duration first!');return;}getAudio();timerEnd=Date.now()+timerRemaining;timerRunning=true;timerInterval=setInterval(tickTimer,100);}
function pauseTimer(){if(!timerRunning)return;timerRemaining=Math.max(0,timerEnd-Date.now());timerRunning=false;clearInterval(timerInterval);updateTimerDisplay();}
function resetTimer(){pauseTimer();timerRemaining=timerDuration();updateTimerDisplay();}
for(const id of ['timerHours','timerMinutes','timerSeconds'])$(id).addEventListener('input',()=>{if(!timerRunning){timerRemaining=timerDuration();updateTimerDisplay();}});
let alarms=[];
try{const saved=JSON.parse(storage.get('neonAlarms')||'[]');if(Array.isArray(saved))alarms=saved.filter(a=>a&&typeof a.time==='string'&&/^([01]\d|2[0-3]):[0-5]\d$/.test(a.time)).map(a=>({...a,id:a.id||crypto.randomUUID(),name:typeof a.name==='string'?a.name:'Alarm',enabled:!!a.enabled}));}catch{}
let triggeredAlarms=new Set(),lastAlarmDay='';
function saveAlarms(){storage.set('neonAlarms',JSON.stringify(alarms));}
function renderAlarms(){
 $('alarmList').replaceChildren();if(!alarms.length){$('alarmList').textContent='No alarms yet. Add your first alarm!';return;}
 alarms.forEach(alarm=>{
 const div=document.createElement('div'),info=document.createElement('div'),strong=document.createElement('strong'),name=document.createElement('div'),actions=document.createElement('div'),toggle=document.createElement('input'),del=document.createElement('button');
 div.className='alarm-item';info.className='alarm-info';strong.textContent=alarm.time;name.className='alarm-name';name.textContent=alarm.name||'Alarm';info.append(strong,name);actions.className='alarm-actions';toggle.type='checkbox';toggle.checked=alarm.enabled;toggle.setAttribute('aria-label','Enable '+alarm.name);toggle.onchange=()=>{alarm.enabled=toggle.checked;saveAlarms();};del.className='small danger';del.textContent='✕';del.setAttribute('aria-label','Delete '+alarm.name);del.onclick=()=>{alarms=alarms.filter(a=>a.id!==alarm.id);saveAlarms();renderAlarms();};actions.append(toggle,del);div.append(info,actions);$('alarmList').appendChild(div);
 });
}
function addAlarm(){const time=$('alarmTime').value;if(!/^([01]\d|2[0-3]):[0-5]\d$/.test(time)){toast('Choose an alarm time!');return;}alarms.push({id:crypto.randomUUID(),time,name:$('alarmName').value.trim()||'Alarm',enabled:true});saveAlarms();renderAlarms();$('alarmName').value='';toast('Alarm saved!');getAudio();beep();}
function checkAlarms(){const now=new Date(),localTime=new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Dhaka',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).format(now),day=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Dhaka',year:'numeric',month:'2-digit',day:'2-digit'}).format(now);if(day!==lastAlarmDay){triggeredAlarms.clear();lastAlarmDay=day;}alarms.forEach(alarm=>{const key=alarm.id+'-'+day+'-'+alarm.time;if(alarm.enabled&&alarm.time===localTime&&!triggeredAlarms.has(key)){triggeredAlarms.add(key);alarmSound();toast('🔔 '+alarm.name+'!');notify('🔔 '+alarm.name,'Your Dhaka alarm is ringing!');}});}
async function notifyPermission(){if(!('Notification'in window)){toast('Notifications are not supported.');return;}try{const result=await Notification.requestPermission();toast('Notification permission: '+result);}catch{toast('Notifications unavailable in this browser.');}}
renderThemes();loadSettings();renderAlarms();
const savedTheme=storage.get('neonTheme')||'cyber';applyTheme(themes[savedTheme]?savedTheme:'cyber',false);
const custom=storage.get('neonCustomColor');if(custom&&/^#[0-9a-f]{6}$/i.test(custom)){root.style.setProperty('--accent',custom);$('customColor').value=custom;}
updateClock();updateStopwatch();updateTimerDisplay();setInterval(updateClock,200);setInterval(checkAlarms,500);
document.addEventListener('visibilitychange',()=>{if(!document.hidden){updateClock();tickTimer();checkAlarms();}});
window.addEventListener('beforeunload',()=>{clearInterval(swInterval);clearInterval(timerInterval);});
