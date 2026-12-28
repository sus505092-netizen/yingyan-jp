// A draft is confined to this dialog. Only the final save writes a product and its photo.
function newProduct(){
 modal(`
  <form id="new-product" autocomplete="off">
   <h2>新增商品</h2>
   <p class="photo-intro">上传一张商品图，自动填写商品资料。保存前可以修改每一项。</p>
   <div class="photo-editor">
    <div class="photo-column">
     <div class="photo-label">商品主图<button type="button" id="photo-clear" hidden>移除</button></div>
     <input id="product-photo" type="file" accept="image/jpeg,image/png,image/webp" hidden>
     <button type="button" id="photo-dropzone" aria-label="上传商品图" aria-describedby="photo-privacy">
      <span id="photo-empty">
       <svg viewBox="0 0 32 32" width="36" height="36" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M16 5H8a4 4 0 0 0-4 4v14a4 4 0 0 0 4 4h16a4 4 0 0 0 4-4v-8M4 22l7-7 8 8 5-5 4 4M24 3v9m-4.5-4.5h9"/>
        <circle cx="15.5" cy="10" r="1.7"/>
       </svg>
       <strong>选择图片</strong>
       <span>也可将图片拖到这里或直接粘贴</span>
       <span>JPG / PNG / WebP · 最大 10 MB</span>
      </span>
      <img id="photo-preview" alt="商品主图预览" hidden>
      <span id="photo-replace" hidden>更换图片</span>
     </button>
     <div id="photo-status" data-state="empty" role="status" aria-live="polite"></div>
     <select id="photo-kind" aria-label="选择商品种类补全资料" hidden></select>
     <button id="photo-retry" type="button" hidden>重新识别</button>
     <p id="photo-privacy">优先在本机识别。若已授权视觉模型，程序可能向该服务发送所选图片。</p>
    </div>
    <div class="photo-fields">
     <label>商品名称 <span>必填</span><input id="name" placeholder="商品名称" required></label>
     <label>分类<input id="category" placeholder="所属品类"></label>
     <label>真实卖点<textarea id="selling" rows="2" placeholder="能从图片或资料中确认的特点"></textarea></label>
     <label>禁止宣传<textarea id="prohibited" rows="2" placeholder="不宜使用的表述"></textarea></label>
     <label>真实规格、结构与用途<textarea id="rule" rows="3" placeholder="请核实尺寸、材质和使用方式"></textarea></label>
     <label>补充检索词 <span>用顿号分隔</span><textarea id="kw" rows="2" placeholder="别名、用途或相关关键词"></textarea></label>
    </div>
   </div>
   <div class="photo-actions">
    <span id="product-note" role="status"></span>
    <button id="product-save" class="prime" type="submit">保存资料</button>
   </div>
  </form>`)
 const form=$('#new-product'), dialog=form.closest('dialog')
 const file=$('#product-photo'), zone=$('#photo-dropzone'), preview=$('#photo-preview')
 const status=$('#photo-status'), retry=$('#photo-retry'), clear=$('#photo-clear')
 const save=$('#product-save'), note=$('#product-note'), fields=[...form.querySelectorAll('.photo-fields input,textarea')]
 const edited=new Set(), kind=$('#photo-kind')
 function applyFields(data,keywords){
  for(const field of fields){
   if(!edited.has(field.id))field.value=data[field.id] || ''
  }
  terms=keywords || {}
 }
 function showCategories(result){
  const catalog=result.catalog || {}
  kind.replaceChildren(new Option(result.source==='manual'?'选择商品种类，自动补全':'识别有误？切换商品种类',''))
  kind.hidden=!Object.keys(catalog).length
  const suggested=new Set(result.suggestions || [])
  for(const name of new Set([...suggested,...Object.keys(catalog)])){
   if(Object.hasOwn(catalog,name))kind.add(new Option((suggested.has(name)?'可能是 · ':'')+name,name))
  }
  kind.onchange=()=>{
   const item=catalog[kind.value]
   if(!item)return
   applyFields(item,item.terms)
   setStatus('ready','已按「'+kind.value+'」补全，请核对实物。')
   kind.selectedIndex=0
  }
 }
 let serial=0, image='', terms={}, fingerprint='', saving=false
 // A second drop, retry, cancel or opening another product invalidates late responses.
 const current=id=>serial===id && dialog.open && form.isConnected
 function updateNote(){
  const name=form.querySelector('#name').value.trim()
  const duplicate=name && st.products.some(p=>p.name===name)
  note.classList.toggle('warning',!!duplicate)
  if(duplicate)note.textContent='已有同名商品。请修改名称，或在商品库中编辑原商品。'
  else if(edited.size && image)note.textContent='已保留手动修改的内容，请核对后保存。'
  else if(image)note.textContent='保存后主图将自动用于该商品的复刻任务。'
  else note.textContent='也可以先手动填写，之后再补充主图。'
 }
 for(const field of fields)field.oninput=()=>{edited.add(field.id);updateNote()}
 function setStatus(state,text){
  status.dataset.state=state
  status.textContent=text
  save.disabled=['reading','scanning','error','saving'].includes(state)
  retry.hidden=!image || !['ready','review','error'].includes(state)
  updateNote()
 }
 function resetPhoto(){
  serial++
  image=fingerprint=''
  terms={}
  kind.hidden=true
  kind.onchange=null
  for(const field of fields)if(!edited.has(field.id))field.value=''
  preview.removeAttribute('src')
  preview.hidden=$('#photo-replace').hidden=clear.hidden=true
  $('#photo-empty').hidden=false
  zone.setAttribute('aria-label','上传商品图')
  setStatus('empty','')
 }
 async function scan(){
  const id=++serial
  kind.hidden=true
  setStatus('scanning','正在识别商品并填写资料…')
  try{
   const result=await req('product-scan',{image})
   if(!current(id))return
   applyFields(result.fields || {},result.terms)
   showCategories(result)
   fingerprint=result.fingerprint || ''
   const manual=result.source==='manual'
   setStatus(manual?'review':'ready',result.message || (manual?'暂未识别出商品，请手动补充资料。':'已识别，请核对商品资料。'))
  }catch(error){
   if(current(id))setStatus('error',error.message || '识别失败，请重试或更换图片。')
  }
 }
 async function choose(files){
  if(!files.length || saving)return
  resetPhoto()
  clear.hidden=false
  const photo=files[0], id=serial
  if(files.length!==1)return setStatus('error','请一次选择一张商品主图。')
  if(!/^image\/(jpeg|png|webp)$/i.test(photo.type))return setStatus('error','请使用 JPG、PNG 或 WebP 静态图片。')
  if(!photo.size || photo.size>10*1024*1024)return setStatus('error','图片为空或超过 10 MB，请更换图片。')
  setStatus('reading','正在读取图片…')
  const reader=new FileReader()
  reader.onload=()=>{
   if(!current(id))return
   image=preview.src=reader.result
   preview.hidden=$('#photo-replace').hidden=false
   $('#photo-empty').hidden=true
   zone.setAttribute('aria-label','更换图片')
   scan()
  }
  reader.onerror=()=>{if(current(id))setStatus('error','无法读取图片，请重新选择。')}
  reader.readAsDataURL(photo)
 }
 zone.onclick=()=>file.click()
 file.onchange=()=>{choose(file.files);file.value=''}
 zone.ondragover=e=>{e.preventDefault();zone.classList.add('dragging')}
 zone.ondragleave=()=>zone.classList.remove('dragging')
 zone.ondrop=e=>{e.preventDefault();zone.classList.remove('dragging');choose(e.dataTransfer.files)}
 form.onpaste=e=>{if(e.clipboardData.files.length){e.preventDefault();choose(e.clipboardData.files)}}
 clear.onclick=resetPhoto
 retry.onclick=scan
 form.onsubmit=async e=>{
  e.preventDefault()
  if(saving || save.disabled)return
  const data=Object.fromEntries(fields.map(f=>[f.id,f.value.trim()]))
  if(!data.name){form.querySelector('#name').focus();note.textContent='请输入商品名称。';return}
  data.kw ||= data.name
  const close=dialog.querySelector('.close'), block=e=>e.preventDefault()
  const previous=[status.dataset.state,status.textContent]
  saving=true
  dialog.addEventListener('cancel',block)
  for(const el of [...form.elements,close])el.disabled=true
  setStatus('saving','正在保存商品资料…')
  let saved
  try{
   saved=await req('product',{p:0,...data,terms,...(image?{image,fingerprint}:{})})
  }catch(error){
   setStatus(...previous)
   note.classList.add('warning')
   note.textContent=error.message || '保存未成功，请重试。'
   return
  }finally{
   saving=false
   for(const el of [...form.elements,close])el.disabled=false
   dialog.removeEventListener('cancel',block)
  }
  closeD()
  try{
   await refresh(true)
   if(page===0){
    cat=productQ=''
    const position=st.products.findIndex(p=>p.id===saved.p)
    offset=Math.floor(Math.max(0,position)/(innerWidth<=1150?6:8))
    render()
   }
   msg('已保存「'+data.name+'」')
  }catch{msg('商品已保存。请刷新商品库查看。')}
 }
 resetPhoto()
 zone.focus()
}
