const $ = id => document.getElementById(id)
const icons = {
  film:'M3 4h18v16H3z M7 4v16m10 0V4M3 9h4m10 0h4M3 15h4m10 0h4M7 12h10',
  save:'M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5',
  back:'M5 9V3m0 6h6M5 9a8 8 0 1 1-1 7',
  next:'M19 9V3m0 6h-6M19 9a8 8 0 1 0 1 7',
  search:"M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0M16 16l6 6",compare:"M4 6h16l-4-4M20 18H4l4 4",user:"M16 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0M4 21a8 7 0 0 1 16 0",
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
 if(!r.ok)throw Error(({401:'Check your login.',409:'Username already taken.',413:'File exceeds 40 MB.',422:'Choose an audible MP3, WAV, FLAC or OGG between four seconds and ten minutes.',400:'Check the file format or input values.'})[r.status]||'Request failed. Check your local server.')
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
 if(tab==='films')browseFilms()
 const active=document.querySelector('nav .active')
 if(active&&innerWidth<=870)active.parentElement.scrollLeft=active.offsetLeft-35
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
   c.fillStyle=i/n<end?'#ffc18e':'hsl('+(268+36*i/n)+' 76% 79%)'
   c.fillRect(i*4,(h-v*h)/2,2.6,Math.max(2,v*h))
 }
}
function stamp(s){return Math.floor(s/60)+':'+String(Math.floor(s%60)).padStart(2,'0')}
audio.ontimeupdate=()=>{
 $('elapsed').textContent=stamp(audio.currentTime)
 if(review)$('marker').style.left=Math.min(100,100*audio.currentTime/review.metrics['Analyzed (s)'])+'%'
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
 $('art').style.filter=t.id?'hue-rotate('+(t.id*47%360)+'deg)':'none'
 $('duration').textContent=''
 $('marker').style.left='0'
 changeView('overview')
 $('source').textContent=t.id?'Library track':'Demo recording'
 $('title').textContent=t.title
 audio.src=t.id?'/tracks/'+t.id:'/static/afterhours.wav'
 peaks=[]; loadReport(t)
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
const demo={id:0,title:'After Hours'}
let review, lookupId=0
function measure(key,...v){
 const row=node('div','','measure')
 row.append(node('span',key),...v.map(x=>node('b',x??'Unavailable')))
 return row
}
function table(id,values){
 $(id).replaceChildren(...Object.entries(values).map(([k,v])=>measure(k,v)))
}
async function loadReport(t){
 review=null
 for(const id of ['cues','notes','readings','features','summary','duplicate','paired','examples','range'])$(id).replaceChildren()
 $('meta').textContent='Analyzing recording…'
 $('pdf').href='/pdf/'+t.id
 draw()
 const r=await api('report/'+t.id)
 if(t!==current)return
 review=r
 $('matches').replaceChildren();reference()
 const m=r.metrics
 $('meta').textContent=(m['Tempo (BPM)']||'—')+' BPM · '+stamp(m['Duration (s)'])
 $('end').textContent=stamp(m['Analyzed (s)'])
 for(const [key,title,unit] of [['RMS (dBFS)','RMS level',' dBFS'],['Peak (dBFS)','Sample peak',' dBFS'],['Active spread (dB)','Active spread',' dB'],['Near-limit samples','Near-limit samples','']]){
   const item=node('div','')
   const label=node('small',title)
   label.title=({'RMS level':'Average signal strength. Different from perceived loudness.','Sample peak':'Highest sample relative to digital full scale.','Active spread':'Level difference between quieter and louder active frames.','Near-limit samples':'Individual channel samples very close to full scale, a cue to check for distortion.'})[title]
   item.append(node('b',m[key]+unit),label)
   $('summary').append(item)
 }
 $('nNotes').textContent=r.notes.length+' checks'
 for(const cue of r.cues||[]){
  const b=node('button',stamp(cue.seconds)+'  ·  '+cue.label)
  b.onclick=()=>jump(Math.max(0,cue.seconds-1),true)
  $('cues').append(b)
 }
 table('readings',m)
 table('features',r.features)
 $('featureTitle').textContent=Object.keys(r.features).length+' audio features'
 $('notes').replaceChildren(...r.notes.map(s=>node('p',s)))
 $('duplicate').textContent=(r.duplicates.length?'Possible matches in your library — '+r.duplicates.join(', '):'No repeat found in your library.')+' '+(r.chromaprint?'Chromaprint compares similar recordings in this library.':'Only identical files can be detected here.')+' Catalog search uses tags or file names. Verify the artist and version.'
 draw()
}
function draw(){
 wave()
 if($('studio').hidden)return
 const [c,w,h]=canvas('spec')
 if(!review||$('overview').hidden)return
 const s=review.spectrum
 for(let y=0;y<s.length;y++)for(let x=0;x<s[y].length;x++){
   const v=Math.max(0,1+s[y][x]/80)
   c.fillStyle='hsl('+(252+147*v**2)+' 82% '+(8+v*61)+'%)'
   c.fillRect(x*w/120,h-(y+1)*h/64,w/120+1,h/64+1)
 }
}
function listSongs(id,rows){
 const box=$(id)
 box.replaceChildren()
 if(!rows.length)box.append(node('p','No match. Try a shorter title or artist name.'))
 for(const r of rows){
   const row=node('div','','row'),item=node('div',r.track_name),use=node('button','Simulate','plain')
   item.append(node('small',r.artist+' · '+(r.track_genre||'Archive · released '+r.year)))
   if(id==='examples')item.append(node('small',r.tempo.toFixed(1)+' BPM · '+(r.year?'Archive':'Main catalog')))
   const score=node('div',r.popularity+' / 100')
   score.append(node('small','Recorded popularity'))
   use.onclick=()=>{
     settings={...r}
     $('scenario').textContent=r.track_name+' · Recorded score '+r.popularity+'. These catalog inputs may have appeared in training. This is an illustration, not a blind test.'
     sliders();location.hash='simulator'
   }
   row.append(item,score,use);box.append(row)
 }
}
async function find(){
 const q=$('term').value.trim(),version=++lookupId
 if(q.length<2){$('results').replaceChildren();return}
 const rows=await api('search?q='+encodeURIComponent(q))
 if(version===lookupId)listSongs('results',rows)
}
$('term').oninput=find
$('lookup').onclick=()=>{
 $('term').value=current.title.split(/\s+[-–|]\s+/).pop().split('(')[0].trim()
 location.hash='catalog';find()
}
async function market(){
 const g=$('marketGenre').value,r=await api('market?genre='+encodeURIComponent(g))
 if(g!==$('marketGenre').value)return
 const m=r.typical
 $('bench').replaceChildren(node('h3',r.count+' tracks · '+g),
     measure('Median popularity',m.popularity),measure('Median tempo',m.tempo+' BPM'),
     measure('Median energy',m.energy),measure('Median loudness',m.loudness+' dB'))
 if(r.model)$('bench').append(measure('Genre model MAE',r.model.mae.toFixed(2)+' pts · '+r.model.rows+' test tracks'),measure('Genre mean baseline MAE',r.model.genreMeanMAE.toFixed(2)),measure('Within-genre R²',r.model.r2.toFixed(3)))
 listSongs('top',r.top)
}
$('marketGenre').onchange=market
async function predict(){
 const revision=++generation
 const r=await api('predict','POST',settings)
 if(revision!==generation)return
 $('score').textContent=r.score+' / 100'
 $('interval').textContent='Approx. 90% reference range · '+r.low+' – '+r.high
 $('context').textContent=(r.context===undefined?'No artist-history estimate.':'With artist history · '+r.context+' / 100.')+' This models historical scores, not future streams. The interval was calibrated on catalog features.'
 const m=r.byGenre
 if(m){
   const extra=node('p','Including genre, without artist history: '+m.score+' / 100. Reference range '+Math.max(0,Math.round(m.score-m.radius))+' – '+Math.min(100,Math.round(m.score+m.radius))+'. '+(m.calibration<50?'Range calibrated across genres. ':'')+(m.mae>=m.genreMeanMAE?'The simple genre average performed better on this subset. Treat this score cautiously.':''))
   $('context').append(extra)
 }
 bars('drivers',Object.entries(r.factors).sort((a,b)=>Math.abs(b[1])-Math.abs(a[1])).slice(0,6))
 $('base').textContent='Mean SHAP effects · baseline '+r.base.toFixed(1)+' points'
 listSongs('similar',r.similar)
}
function reset(){
 settings={...cfg.defaults}
 $('scenario').textContent='Manual scenario with example values. Uploads do not reveal Spotify’s proprietary features. Adjust these inputs or load a song from Song catalog.'
 sliders()
}
$('reset').onclick=reset
$('artist').oninput=async()=>{
 const q=settings.artist=$('artist').value
 schedule()
 const names=await api('artists?q='+encodeURIComponent(q))
 if(q===$('artist').value)$('names').replaceChildren(...names.map(n=>new Option(n,n)))
}
$('genre').onchange=()=>{settings.track_genre=$('genre').value;schedule()}
function compare(){
 const items=[{...demo,metrics:demo.metrics},...tracks]
 const [a,b]=['first','second'].map(id=>items.find(t=>t.id===+$(id).value))
 const d=$('diff')
 d.replaceChildren()
 if(!a?.metrics||!b?.metrics||a.id===b.id)return d.append(node('p','Select two different tracks. Import a recording to compare it with the demo.'))
 d.append(measure('Measurement','Mix A','Mix B'))
 for(const k of Object.keys(a.metrics))d.append(measure(k,a.metrics[k],b.metrics[k]))
}
$('first').onchange=$('second').onchange=compare
async function refresh(){
 tracks=await api('tracks')
 $('count').textContent=tracks.length
 const summary=$('progress')
 summary.replaceChildren()
 for(const [k,v] of [['Saved mixes',tracks.length],['Listening time',stamp(tracks.reduce((sum,t)=>sum+t.metrics['Duration (s)'],0))],['Last upload',tracks[0]?.created.slice(0,10)||'—'],['Account',cfg.name?'Artist':'Guest']]){
  const entry=node('div','');entry.append(node('b',v),node('small',k));summary.append(entry)
 }
 for(const k of ['first','second'])$(k).replaceChildren(...[demo,...tracks].map(t=>new Option(t.title,t.id)))
 if(tracks.length)$('second').value=tracks[0].id
 compare();renderList()
}
function renderList(){
 const list=$('list')
 list.replaceChildren()
 for(const t of tracks){
   if(!(t.title+' '+t.artist).toLowerCase().includes($('search').value.toLowerCase()))continue
   const row=node('div','','row'),title=node('div',t.title)
   title.append(node('small',t.created+' UTC · '+stamp(t.metrics['Duration (s)'])))
   const open=node('button','Open mix','primary'),del=node('button','Delete','plain')
   open.onclick=()=>{location.hash='studio';openTrack(t)}
   del.onclick=async()=>{
     if(!confirm('Permanently delete '+t.title+'?'))return
     await api('tracks/'+t.id,'DELETE')
     if(current.id===t.id)openTrack(demo)
     await refresh()
   }
   row.append(title,open,del);list.append(row)
 }
 if(!list.children.length)list.append(node('p',tracks.length?'No matches.':'Import audio to start your library.'))
}
$('search').oninput=renderList
async function upload(file){
 if(!file||$('choose').disabled)return
 if(file.size>40*1024*1024){$('status').textContent='Choose a file under 40 MB.';return}
 $('status').textContent='Analyzing recording… The first run can take a minute.'
 $('choose').disabled=true
 try{
   const data=new FormData()
   data.append('audio',file)
   const res=await api('tracks','POST',data)
   await refresh()
   openTrack(tracks.find(t=>t.id===res.id))
   location.hash='studio'
   notify('Mix report saved to your library.')
   $('status').textContent=''
 }catch(e){$('status').textContent=e.message}
 finally{$('choose').disabled=false;$('file').value=''}
}
$('choose').onclick=()=>$('file').click()
$('file').onchange=()=>upload($('file').files[0])
$('drop').ondragover=e=>e.preventDefault()
$('drop').ondrop=e=>{e.preventDefault();upload(e.dataTransfer.files[0])}
$('login').onsubmit=async e=>{
 e.preventDefault()
 await api('account/'+e.submitter.value,'POST',{name:$('username').value,password:$('password').value})
 location.reload()
}
$('logout').onclick=async()=>{await api('account/logout','POST',{});location.reload()}
async function start(){
 cfg=await api('config')
 $('who').textContent=cfg.name||'Guest session'
 $('identity').textContent=cfg.name?'Signed in as '+cfg.name:'Save your library across sessions'
 $('login').hidden=!!cfg.name
 $('logout').hidden=!cfg.name
 $('filmCount').textContent=cfg.counts.filmCredits.toLocaleString()+' song credits  ·  '+cfg.counts.films.toLocaleString()+' film titles  ·  '+cfg.counts.singers.toLocaleString()+' singer names'
 $('catalogText').textContent=cfg.total.toLocaleString()+' historical tracks · '+cfg.counts.artists.toLocaleString()+' artist names. Compare the artist and version before using a score. Archive and main catalog values reflect different snapshots.'
 for(const g of cfg.genres)for(const id of ['marketGenre','genre','refGenre'])$(id).add(new Option(g,g))
 $('marketGenre').value='indian'
 $('refGenre').prepend(new Option('Bollywood · song matches','bollywood'),new Option('Bollywood artists · wider selection','bollywood-artists'))
 $('refGenre').value='bollywood';$('identify').hidden=!cfg.identify
 const ind=cfg.independent
 for(const [name,m] of [['Independent · held-out artists',ind.ensemble],...Object.entries(ind.models),["Genre model · held-out artists",cfg.genreModel],['Artist history · random split',cfg.commercial],['Archive · later releases',cfg.time]]){
   const card=node('div','','panel')
   card.append(node('h3',name),measure('Evaluated tracks',m.rows||m.test||16269),measure('R²',m.r2.toFixed(3)),measure('Mean absolute error',m.mae.toFixed(2)+' points'))
   if(m===ind.ensemble)card.append(measure('Reference range coverage',(100*ind.coverage).toFixed(1)+'%'))
   $('metrics').append(card)
 }
 reset();market();route();openTrack(demo)
 demo.metrics=(await api('report/0')).metrics
 refresh()
}
function changeView(name){
 document.querySelectorAll('.view').forEach(v=>v.hidden=v.id!==name)
 document.querySelectorAll('[data-view]').forEach(b=>{
  b.classList.toggle('selected',b.dataset.view===name)
  b.setAttribute('aria-pressed',String(b.dataset.view===name))
 })
 draw()
}
document.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>changeView(b.dataset.view))
$('goRefs').onclick=()=>{changeView('references');document.querySelector('.views').scrollIntoView({block:'start'})}
function jump(seconds,play=false){
 if(!Number.isFinite(audio.duration))return
 audio.currentTime=Math.max(0,Math.min(audio.duration,seconds))
 if(play)audio.play()
}
$('back').onclick=()=>jump(audio.currentTime-10)
$('forward').onclick=()=>jump(audio.currentTime+10)
const atMap=e=>e.offsetX/$('spec').clientWidth*(review?.metrics['Analyzed (s)']||0)
$('spec').onclick=e=>jump(atMap(e),true)
$('spec').onmousemove=e=>$('cursor').textContent=stamp(atMap(e))+' · Click to play'
$('spec').onmouseleave=()=>$('cursor').textContent='Mel spectrogram'
$('spec').onkeydown=e=>{
 if(e.key==='ArrowRight'||e.key==='ArrowLeft'){e.preventDefault();jump(audio.currentTime+(e.key==='ArrowRight'?5:-5))}
}
let filmVersion=0,filmTimer
async function browseFilms(page=0){
 const v=++filmVersion
 const result=await api('films?'+new URLSearchParams({q:$('filmQuery').value,decade:$('decade').value,page}))
 if(filmVersion!==v)return
 const container=$('filmRows')
 container.replaceChildren()
 const prev=node('button','Previous','plain'),next=node('button','Next','plain')
 prev.disabled=!page;next.disabled=page+1>=result.pages
 prev.onclick=()=>browseFilms(page-1);next.onclick=()=>browseFilms(page+1)
 $('filmNav').replaceChildren(prev,node('small',result.total?result.total.toLocaleString()+' results · '+(page+1)+' / '+result.pages:'No matching credits'),next)
 for(const r of result.rows){
  const row=node('div','','row'),track=node('div',r.track_name),film=node('div',r.film)
  track.append(node('small',r.artist.replaceAll(';',', ')))
  const findSong=node('button','Find recording','plain')
  findSong.onclick=()=>{
   $('term').value=r.track_name.split(' (')[0].trim()
   location.hash='catalog';find()
  }
  row.append(node('span',r.year,'filmYear'),track,film,findSong);container.append(row)
 }
}
for(let year=2020;year>=1930;year-=10)$('decade').add(new Option(year+'s',year))
$('filmQuery').oninput=()=>{clearTimeout(filmTimer);filmTimer=setTimeout(()=>browseFilms(),200)}
$('decade').onchange=()=>browseFilms()
for(const who of ['Arijit Singh','Shreya Ghoshal','Lata Mangeshkar','A. R. Rahman','Kishore Kumar','All credits']){
 const button=node('button',who)
 button.onclick=()=>{$('filmQuery').value=who==='All credits'?'':who;$('decade').value=0;browseFilms()}
 $('quick').append(button)
}
window.onhashchange=route
window.onresize=draw
start()
let refRequest=0
async function reference(page=0){
 const track=current,g=$('refGenre').value,rev=++refRequest
 const data=await api('reference/'+track.id+'?genre='+encodeURIComponent(g)+'&page='+page)
 if(current!==track||g!==$('refGenre').value||rev!==refRequest)return
 const description=data.tempoFiltered?data.count+' of '+data.total+' tracks within 5 BPM of '+data.tempo+' BPM.':data.tempo?'Fewer than 20 matches within 5 BPM. Showing all '+data.total+' tracks.':'No steady tempo detected. Showing all '+data.total+' tracks alphabetically.'
 const note=g==='bollywood'?' Bollywood matches use track IDs or title and singer credits.':g==='bollywood-artists'?' Includes non-film and regional music by Bollywood artists.':''
 $('range').textContent=description+(data.tempo?' Closest tempos first.':'')+note
 const stats=node('div','')
 for(const s of data.snapshots){
   stats.append(measure(s.source+' · '+s.count+' tracks','Median '+s.median+' / 100 · Middle half '+s.quartiles.join(' – ')))
 }
 stats.append(node('p','These historical scores describe the comparison tracks. They do not predict your recording’s popularity.'))
 const p=data.paired
 if(p)stats.append(node('p','Your paired-audio model estimates '+p.score+' ± '+p.radius.toFixed(1)+' points. Held-out MAE '+p.mae.toFixed(1)+'.'))
 if(data.pages>1){
   const pager=node('div','','between')
   const prev=node('button','Previous','plain'),next=node('button','Next','plain')
   prev.disabled=page===0
   next.disabled=page+1>=data.pages
   for(const b of [prev,next])if(b.disabled)b.style.opacity='.4'
   prev.onclick=()=>reference(page-1)
   next.onclick=()=>reference(page+1)
   pager.append(prev,node('small','Page '+(page+1)+' of '+data.pages),next)
   stats.append(pager)
 }
 $('paired').replaceChildren(stats)
 listSongs('examples',data.examples)
}
$('refGenre').onchange=()=>reference()
$('identify').onclick=async()=>{
 if(!confirm('Send this recording’s fingerprint and duration to AcoustID for matching? No raw audio is sent.'))return
 const track=current
 const rows=await api('identify/'+track.id,'POST',{consent:true})
 if(track!==current)return
 $('matches').replaceChildren()
 if(!rows.length)$('matches').textContent='No match found.'
 for(const song of rows){
   const b=node('button',song.title+' · '+song.artists+' · '+Math.round(100*song.similarity)+'% match','plain')
   b.onclick=()=>{$('term').value=song.title;location.hash='catalog';find()}
   $('matches').append(b)
 }
}
