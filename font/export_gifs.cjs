// GIF89a export from the same indexed glyph tiles used by the terminal.
// Node 18+. Every frame is full size, with a transparent palette entry and
// restore-to-background disposal, so WPF can read any one cel independently.
const fs = require("node:fs")
const path = require("node:path")
const root = __dirname
const input = JSON.parse(fs.readFileSync(path.join(root,"animation_tiles.json"),"utf8"))
const dir = path.resolve(process.argv[2] || path.join(root,"../animated"))
fs.mkdirSync(dir,{recursive:true})
const names = {
  0:'01-Wink',1:'02-Sunshine',2:'03-Oops',3:'04-Joy',
  4:'09-Sleepy',5:'10-Serious',6:'11-Shy',7:'12-Proud',8:'13-Puzzled',
  18:'05-Hisui',19:'06-Hisui-Blush',20:'07-Akiha',21:'08-Akiha-Soft'
}
// Entries: cel ID and duration in hundredths of a second.
const beats = {
  0:[[0,73],[4,16],[5,31],[4,14],[0,84],[1,7],[2,12],[1,7],[0,73],[3,54],[0,51],[4,16],[5,22],[4,15],[0,59]],
  1:[[0,85],[1,6],[2,11],[1,8],[0,68],[3,44],[4,19],[5,32],[4,21],[0,77],[4,19],[5,25],[4,15],[0,57]],
  2:[[0,60],[3,54],[0,32],[4,40],[5,36],[4,15],[0,90],[1,7],[2,11],[1,7],[0,57],[3,30],[0,50]],
  3:[[0,62],[1,9],[2,96],[1,9],[0,36],[4,18],[5,35],[4,18],[0,46],[3,53],[0,52],[4,19],[5,26],[4,16],[0,42]],
  4:[[0,88],[4,35],[5,67],[4,35],[0,35],[1,18],[2,40],[3,32],[1,15],[0,96],[4,36],[5,79],[4,35],[0,28]],
  5:[[0,74],[3,48],[0,29],[4,14],[5,29],[4,16],[0,38],[1,8],[2,13],[1,8],[0,95],[4,20],[5,39],[4,20],[0,42]],
  6:[[0,62],[1,10],[2,58],[3,39],[1,10],[0,35],[4,21],[5,52],[4,16],[0,80],[4,20],[5,38],[4,20],[0,32]],
  7:[[0,70],[4,17],[5,37],[4,14],[0,78],[1,7],[2,12],[1,7],[0,65],[3,46],[0,25],[4,14],[5,31],[4,19],[0,42]],
  8:[[0,84],[3,63],[0,40],[4,21],[5,38],[4,16],[0,63],[1,7],[2,12],[1,8],[0,55],[3,49],[0,32]],
  18:[[0,144],[1,7],[2,10],[1,7],[0,102],[3,57],[0,75],[4,19],[0,73],[5,43],[0,45]],
  19:[[0,86],[3,52],[0,47],[1,7],[2,12],[1,7],[0,53],[4,36],[5,47],[4,21],[0,88]],
  20:[[0,106],[3,57],[0,57],[1,7],[2,10],[1,7],[0,74],[4,26],[5,64],[4,23],[0,59]],
  21:[[0,83],[4,25],[5,56],[4,19],[0,53],[3,64],[0,39],[1,7],[2,12],[1,7],[0,84]]
}
const le=n=>Buffer.from([n&255,n>>8])
const bytes=(...a)=>Buffer.from(a)
function lzw(src){
  const out=[]
  let width=9, code=258, n=0, pack=0, table=new Map()
  function emit(v){
    pack|=v<<n;n+=width
    while(n>=8){out.push(pack&255);n-=8;pack>>>=8}
  }
  emit(256)
  let head=src[0]
  for(let i=1;i<src.length;i++){
    const v=src[i], key=head*256+v, saved=table.get(key)
    if(saved!==undefined){head=saved;continue}
    emit(head)
    if(code==1<<width && width<12)width++
    if(code<4096)table.set(key,code++)
    else{emit(256);table.clear();code=258;width=9}
    head=v
  }
  emit(head)
  if(code==1<<width && width<12)width++
  emit(257)
  if(n)out.push(pack&255)
  const pieces=[bytes(8)]
  for(let k=0;k<out.length;k+=255){
    let block=Buffer.from(out.slice(k,k+255))
    pieces.push(bytes(block.length),block)
  }
  pieces.push(bytes(0))
  return Buffer.concat(pieces)
}
function gif(filename,w,h,frames,timeline,palette){
  const table=Buffer.alloc(768)
  palette.forEach((rgb,k)=>table.set(rgb,k*3+3))
  const blob=[Buffer.from('GIF89a'),le(w),le(h),bytes(247,0,0),table,bytes(33,255,11),Buffer.from('NETSCAPE2.0'),bytes(3,1,0,0,0)]
  const packed=frames.map(lzw)
  for(let [index,delay] of timeline){
    blob.push(bytes(33,249,4,9),le(delay),bytes(0,0,44),le(0),le(0),le(w),le(h),bytes(0),packed[index])
  }
  blob.push(bytes(59))
  fs.writeFileSync(filename,Buffer.concat(blob))
}
function expand(single,scale) {
  const raw=Buffer.from(single,'base64')
  if(raw.length!==130*66)throw Error('Glyph bounds changed')
  const w=96*scale,h=72*scale,out=Buffer.alloc(w*h)
  for(let y=0;y<66;y++){
    const line=Buffer.alloc(w)
    for(let x=0;x<96;x++)line.fill(raw[y*130+17+x],x*scale,(x+1)*scale)
    for(let j=0;j<scale;j++)line.copy(out,((y+3)*scale+j)*w)
  }
  return out
}
let manifest={}
for(let [key,strip] of Object.entries(input.characters)){
  if(!names[key]||strip.length!==6||new Set(strip).size!==6)throw Error('Invalid frames for '+key)
  const timeline=beats[key]
  if(new Set(timeline.map(a=>a[0])).size!==6)throw Error('Incomplete timeline')
  let f=path.join(dir,names[key]+'.gif')
  gif(f,576,432,strip.map(x=>expand(x,6)),timeline,input.palette)
  manifest[names[key]]={frames:timeline.length, durationMs:timeline.reduce((sum,item)=>sum+10*item[1],0)}
}
fs.writeFileSync(path.join(dir,'timings.json'),JSON.stringify(manifest,null,2)+'\n')
console.log('Exported '+Object.keys(manifest).length+' transparent animations')

// The sampler staggers blinks and characteristic gestures in a shared six-second loop.
const cast = [
 [0, [[0,0],[35,4],[54,5],[87,4],[109,0],[158,1],[166,2],[178,1],[186,0],[267,3],[319,0],[430,4],[446,5],[475,4],[493,0]]],
 [19,[[0,0],[69,3],[138,0],[203,4],[234,5],[277,4],[310,0],[373,1],[381,2],[393,1],[401,0],[466,3],[530,0]]],
 [20,[[0,0],[93,1],[101,2],[112,1],[120,0],[187,3],[246,0],[334,4],[359,5],[412,4],[438,0],[532,3],[577,0]]]
]
const cuts=[...new Set(cast.flatMap(([,times])=>times.map(([t])=>t)))].sort((a,b)=>a-b)
const scale = 4, w=240*scale,h=72*scale
const samples=cast.map(([id,times])=>input.characters[id].map(frame=>expand(frame,scale)))
const frames=cuts.map(time=>{
  const pixels=Buffer.alloc(w*h)
  cast.forEach(([,times],k)=>{
    const index=times.filter(([t])=>t<=time).at(-1)[1],src=samples[k][index]
    for(let y=0;y<h;y++){
      for(let x=0;x<96*scale;x++){
        const pixel=src[y*96*scale+x]
        if(pixel) pixels[y*w+x+72*k*scale]=pixel
      }
    }
  })
  return pixels
})
const previews=path.join(dir,'../preview')
fs.mkdirSync(previews,{recursive:true})
gif(path.join(previews,'trio.gif'),w,h,frames,cuts.map((t,i)=>[i,(cuts[i+1]||600)-t]),input.palette)
// Keep the offline gallery in sync without network access or file:// requests.
const gallery=path.join(previews,'motion.html')
if(fs.existsSync(gallery)){
  const html=fs.readFileSync(gallery,'utf8')
  const strips=Object.keys(names).sort((a,b)=>names[a].localeCompare(names[b]))
  const library={palette:input.palette, poses:strips.map(k=>({
    key:names[k],frames:input.characters[k].map(c=>expand(c,1).toString('base64')),script:beats[k]
  }))}
  const marker=/\/\*cel-data\*\/.*?\/\*end-data\*\//
  if(!marker.test(html))throw new Error('Invalid motion gallery')
  fs.writeFileSync(gallery,html.replace(marker,'/*cel-data*/'+JSON.stringify(library)+'/*end-data*/'))
}
