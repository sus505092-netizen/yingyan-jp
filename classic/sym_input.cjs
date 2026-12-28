const clean=s=>s.replace(/图片|画像/g,'image').replace(/视频|動画/g,'video').replace(/\s|@|\u200b|\ufeff/g,'').toLowerCase()
function split(prompt,media,v){
 const obj=JSON.parse(prompt)
 const s=obj.参数
 if(!s||s.模型!==v.model||s.时长秒!==v.seconds||s.画幅!==v.ratio||s.分辨率!==v.resolution||s.音频!==v.audio||!obj.分镜?.length)throw Error('Symphony JSON 参数与模型不匹配')
 const labels={image:0,video:0},pieces=[]
 let offset=0
 if(Object.keys(obj.素材).length!==media.length)throw Error('JSON 素材数不匹配')
 for(const [i,m] of media.entries()){
  const val='@'+m.kind+' '+(++labels[m.kind])
  if(obj.素材['参考'+(i+1)]!==val)throw Error('JSON 素材顺序不匹配')
  const pos=prompt.indexOf(val,offset)
  if(pos<0)throw Error('JSON 素材引用缺失')
  pieces.push(prompt.slice(offset,pos))
  offset=pos+val.length
 }
 return [...pieces,prompt.slice(offset)]
}
function verify(text,prompt){
 const intended=JSON.parse(prompt)
 let actual
 try{actual=JSON.parse(text.trim())}catch{throw Error('网页中的 JSON 格式不完整，已停止提交')}
 for(const [key,val] of Object.entries(intended.素材)){
  if(clean(actual?.素材?.[key]||'')!==clean(val))throw Error('网页 JSON 素材绑定不匹配')
  actual.素材[key]=val
 }
 if(JSON.stringify(actual)!==JSON.stringify(intended))throw Error('网页 JSON 指令与工作台不一致，已停止提交')
}
async function verifyEditor(editor,prompt){
 const value=await editor.evaluate(el=>{
  const copy=el.cloneNode(true)
  // Only replace verified mention chips. Never repair broken quotes or truncate content.
  for(const chip of copy.querySelectorAll('.node-mention')){
   const raw=chip.textContent.replace(/[\s\u200b\ufeff@]/g,'').replace(/图片|画像/g,'image').replace(/视频|動画/g,'video')
   const m=raw.match(/^(image|video)(\d+)$/i)
   if(!m)throw Error('无法识别引用节点')
   chip.replaceWith(document.createTextNode('@'+m[1].toLowerCase()+' '+m[2]))
  }
  return copy.textContent
 })
 verify(value,prompt)
}
module.exports={split,verify,verifyEditor}
