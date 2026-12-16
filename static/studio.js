const $ = id => document.getElementById(id)
const icons = {
  mix:'M3 6h5m4 0h9M3 12h11m4 0h3M3 18h3m4 0h11M8 3v6m10 0v6M6 15v6',
  up:'M12 16V3m-5 5 5-5 5 5M3 15v5h18v-5',
  library:'M4 4v16M9 4v16M14 5l6 15',
  chart:'M4 20v-8m5 8V4m5 16V9m5 11V6',
  model:'M3 7l9-5 9 5-9 5zM3 12l9 5 9-5M3 17l9 5 9-5'
}
document.querySelectorAll('[data-icon]').forEach(a=>{
 a.insertAdjacentHTML('afterbegin','<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="'+icons[a.dataset.icon]+'"/></svg>')
})
let cfg, tracks=[], current, settings, peaks=[], timer, generation=0, toastTimer
const audio=$('audio'), lime='#c0f479', lilac='#b59cf8'
function notify(msg){
 $('notice').textContent=msg
 $('notice').hidden=false
 clearTimeout(toastTimer)
 toastTimer=setTimeout(()=>$('notice').hidden=true,3500)
}
async function api(path,method='GET',data){
 const headers={'X-Studio':'1'}
 let body=data
 if(data && !(data instanceof FormData)){
   headers['Content-Type']='application/json'
   body=JSON.stringify(data)
 }
 const r=await fetch('/'+path,{method,headers,body})
 if(!r.ok)throw Error(({413:'File exceeds 40 MB.',422:'Choose a readable recording with at least four seconds of audio.',400:'Check the file format or input values.'})[r.status]||'Request failed. Check your local server.')
 return r.json()
}
window.addEventListener('unhandledrejection',e=>notify(e.reason.message))
function route(){
 let tab=location.hash.slice(1)
 if(!document.querySelector('section#'+CSS.escape(tab||'none')))tab='studio'
 document.querySelectorAll('section').forEach(s=>s.hidden=s.id!==tab)
 document.querySelectorAll('nav a').forEach(a=>{
   a.classList.toggle('active',a.hash==='#'+tab)
   if(a.hash==='#'+tab)$('crumb').textContent='Workspace     /     '+a.firstChild.nextSibling.textContent
 })
 window.scrollTo(0,0)
 if(tab==='library')refresh()
 draw()
}
function node(tag,text,cls=''){
 const n=document.createElement(tag)
 n.className=cls
 n.textContent=text
 return n
}
const nice=k=>k[0].toUpperCase()+k.slice(1).replaceAll('_',' ')
function sliders(){
 $('sliders').replaceChildren()
 for(const k of Object.keys(cfg.defaults)){
  const box=node('div',''), line=node('div',nice(k),'between'), out=node('output',''), input=node('input','')
  const [min,max,step,unit]=({tempo:[0,300,.1,' BPM'],loudness:[-60,6,.1,' dB']})[k]||[0,1,.01,'']
  Object.assign(input,{type:'range',min,max,step,value:settings[k]})
  input.setAttribute('aria-label',nice(k))
  function paint(){
    out.textContent=(unit?Number(input.value):Number(input.value).toFixed(2))+unit
    input.style.setProperty('--v',(input.value-min)/(max-min)*100+'%')
  }
  paint()
  input.oninput=()=>{settings[k]=+input.value;paint();schedule()}
  line.append(out);box.append(line,input);$('sliders').append(box)
 }
 $('artist').value=settings.artist||''
 $('genre').value=settings.track_genre||''
 predict()
}
function schedule(){
 generation++
 clearTimeout(timer)
 timer=setTimeout(predict,125)
}
function bars(id,rows){
 const root=$(id)
 root.replaceChildren()
 const scale=Math.max(.01,...rows.map(r=>Math.abs(r[1])))
 for(const [key,n] of rows){
   const d=node('div','','driver'), line=node('div',nice(key),'between'), num=node('output',(n>0?'+':'')+n.toFixed(2))
   const bg=node('div','','track'), bar=node('i','')
   num.style.color=bar.style.background=n>=0?lime:lilac
   const width=49*Math.abs(n)/scale
   bar.style.width=width+'%'
   bar.style.left=(n>=0?50:50-width)+'%'
   bg.append(bar);line.append(num);d.append(line,bg);root.append(d)
 }
}
async function predict(){
 const rev=++generation
 const r=await api('predict','POST',settings)
 if(rev!==generation)return
 $('score').textContent=r.score
 $('arc').style.strokeDasharray=r.score+' 100'
 $('band').textContent=r.score>=75?'Hit':r.score>=50?'Solid':r.score>=25?'Average':'Needs work'
 $('mode').textContent=r.mode==='audio'?'Audio only · MAE '+cfg.audio.mae.toFixed(1):'Catalog · MAE '+cfg.catalog.holdout.mae.toFixed(1)
 $('hint').textContent=settings.artist&&!r.known?'No artist history found.':r.known?'Artist history included.':''
 $('meta').textContent=settings.tempo+' BPM  ·  '+settings.loudness+' dB'
 const rows=Object.entries(r.factors).sort((a,b)=>Math.abs(b[1])-Math.abs(a[1]))
 bars('drivers',rows.slice(0,6))
 bars('all',rows.filter(([,v])=>Math.abs(v)>=.005))
 $('baseline').textContent='From a '+r.base.toFixed(1)+' baseline to '+r.score+' points. Effects under 0.005 points hidden.'
 draw()
}
function canvas(id){
 const el=$(id),w=el.clientWidth,h=el.clientHeight
 el.width=w*2;el.height=h*2
 const c=el.getContext('2d');c.scale(2,2)
 return [c,w,h]
}
function wave(){
 if($('studio').hidden)return
 const [c,w,h]=canvas('wave')
 const n=Math.floor(w/4), end=audio.currentTime/audio.duration||0
 for(let i=0;i<n;i++){
   const v=peaks[Math.floor(i/n*peaks.length)]||0
   c.fillStyle=i/n<end?'#fff':lilac
   c.fillRect(i*4,(h-v*h)/2,2.6,Math.max(2,v*h))
 }
}
function draw(){
 wave()
 if($('insights').hidden||!settings)return
 const [c,w,h]=canvas('radar'), keys=['energy','valence','liveness','speechiness','danceability','acousticness']
 c.translate(w/2,h/2);c.font='11px Arial';c.textAlign='center'
 for(const r of [.25,.5,.75,1,0]){
   c.beginPath()
   keys.forEach((k,i)=>{
     const a=i*Math.PI/3,x=Math.sin(a),y=-Math.cos(a),l=Math.min(98,w*.33)*(r||settings[k])
     c.lineTo(l*x,l*y)
     if(!r){c.fillStyle='#eee';c.fillText(nice(k),Math.min(w*.39,128)*x,117*y+4)}
   })
   c.closePath();c.strokeStyle=r?'#484854':lime;c.stroke()
   if(!r){c.fillStyle='#c0f47933';c.fill()}
 }
}
function stamp(s){return Math.floor(s/60)+':'+String(Math.floor(s%60)).padStart(2,'0')}
audio.ontimeupdate=()=>{
 $('elapsed').textContent=stamp(audio.currentTime)
 $('seek').value=1000*audio.currentTime/audio.duration||0
 wave()
}
audio.onloadedmetadata=()=>{$('duration').textContent=stamp(audio.duration)}
audio.onplay=()=>{$('play').classList.add('playing');$('play').setAttribute('aria-label','Pause')}
audio.onpause=()=>{$('play').classList.remove('playing');$('play').setAttribute('aria-label','Play')}
$('play').onclick=()=>audio.paused?audio.play():audio.pause()
$('seek').oninput=()=>{if(audio.duration)audio.currentTime=audio.duration*$('seek').value/1000}
async function openTrack(t){
 current=t
 settings={...t.settings}
 $('save').hidden=!t.id
 $('source').textContent=t.id?'Library track':'Demo recording'
 $('title').textContent=$('subtitle').textContent=t.title
 audio.src=t.id?'/tracks/'+t.id:'/static/afterhours.wav'
 peaks=[]
 sliders()
 const ctx=new OfflineAudioContext(1,1,11025)
 try{
   const buffer=await ctx.decodeAudioData(await (await fetch(audio.src)).arrayBuffer())
   if(current!==t)return
   const data=buffer.getChannelData(0), vals=[]
   const width=Math.ceil(data.length/900)
   for(let i=0;i<data.length;i+=width){
     let sum=0
     for(let j=i;j<Math.min(data.length,i+width);j++)sum+=data[j]**2
     vals.push(Math.sqrt(sum/width))
   }
   const max=Math.max(...vals,.001)
   peaks=vals.map(v=>v/max)
   wave()
 }catch{notify('Waveform unavailable for this format in your browser.')}
}
function demo(){openTrack({title:'After Hours',settings:{...cfg.defaults,tempo:120,loudness:-11}})}
$('reset').onclick=()=>{settings={...current.settings};sliders()}
$('save').onclick=async()=>{
 const t=current,r=await api('tracks/'+t.id,'PUT',settings)
 t.settings=r.settings
 notify('Changes saved to your library.')
 await refresh()
}
$('artist').oninput=async()=>{
 const q=settings.artist=$('artist').value
 schedule()
 const names=await api('artists?q='+encodeURIComponent(q))
 if(q===$('artist').value)$('names').replaceChildren(...names.map(n=>new Option(n,n)))
}
$('genre').onchange=()=>{settings.track_genre=$('genre').value;schedule()}
async function refresh(){
 tracks=await api('tracks')
 $('count').textContent=tracks.length
 renderList()
}
function renderList(){
 const list=$('list')
 list.replaceChildren()
 for(const t of tracks){
   if(!(t.title+' '+(t.settings.artist||'')).toLowerCase().includes($('search').value.toLowerCase()))continue
   const row=node('div','','row'),title=node('div',t.title)
   title.append(node('small',(t.settings.artist||'Unknown artist')+' · '+t.created+' UTC'))
   const open=node('button','Open in studio','primary'),del=node('button','Delete','plain')
   open.onclick=()=>{location.hash='studio';openTrack(t)}
   del.onclick=async()=>{
     if(!confirm('Delete '+t.title+' and its recording permanently?'))return
     await api('tracks/'+t.id,'DELETE')
     if(current.id===t.id)demo()
     await refresh()
   }
   row.append(title,node('b',t.score+' / 100'),open,del)
   list.append(row)
 }
 if(!list.children.length)list.append(node('p',tracks.length?'No matching recordings.':'No saved tracks yet. Import audio to start your library.'))
}
$('search').oninput=renderList
async function upload(file){
 if(!file||$('choose').disabled)return
 $('status').textContent='Analyzing recording… The first run can take a minute.'
 $('choose').disabled=true
 try{
   const data=new FormData()
   data.append('audio',file)
   const res=await api('tracks','POST',data)
   await refresh()
   openTrack(tracks.find(t=>t.id===res.id))
   location.hash='studio'
   notify('Saved. Estimated '+Object.keys(res.measures).join(', ')+'. Review other defaults.')
   $('status').textContent=''
 }catch(e){$('status').textContent=e.message}
 finally{$('choose').disabled=false;$('file').value=''}
}
$('choose').onclick=()=>$('file').click()
$('file').onchange=()=>upload($('file').files[0])
$('drop').ondragover=e=>e.preventDefault()
$('drop').ondrop=e=>{e.preventDefault();upload(e.dataTransfer.files[0])}
async function start(){
 cfg=await api('config')
 for(const g of cfg.genres)$('genre').add(new Option(g,g))
 const c=cfg.catalog
 for(const [name,stats,n] of [['Catalog · held out',c.holdout,c.test],['Catalog · five-fold validation',c.cv,c.train],['Audio only · held out',cfg.audio,cfg.audio.test]]){
   const box=node('div','','panel'),row=node('div','','stat')
   for(const [key,value] of [['Tracks',n.toLocaleString()],['R²',stats.r2.toFixed(3)],['MAE',stats.mae.toFixed(2)]]){
     const d=node('div','');d.append(node('small',key),value);row.append(d)
   }
   box.append(node('h3',name),row);$('metrics').append(box)
 }
 demo();route();refresh()
}
window.onhashchange=route
window.onresize=draw
start()
