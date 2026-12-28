async function acquire({url,v,token}){
 let tab=await chrome.tabs.create({url,active:false})
 let error='达人精灵未提供可识别的下载控件',sent=false,blocked=false
 try{
 for(let i=0;i<9;i++){
 await sleep(2300)
 let [{result:x}]=await chrome.scripting.executeScript({target:{tabId:tab.id},args:[url],func:async target=>{
 if(location.origin+location.pathname!==target)return '地址不匹配'
 if(document.querySelector('iframe[src*="captcha"]')||/拖动滑块|请完成验证|登录后继续|访问频繁/.test(document.body.innerText))return '验证或限流'
 let root=document.querySelector('#tk-app')
 let b=root?.querySelector('button')
 if(!b||!b.getBoundingClientRect().width||!document.querySelector('video'))return ''
 b.dispatchEvent(new MouseEvent('mouseover',{bubbles:true}))
 await new Promise(r=>setTimeout(r,550))
 let text=[...document.querySelectorAll('[role=tooltip],.ant-tooltip')].map(e=>e.innerText).join(' ')
 if(!/点击下载视频|Click to download video|クリックして動画をダウンロード/i.test(text)||location.origin+location.pathname!==target)return ''
 b.click()
 return 'ok'
 }})
 if(x==='ok'){sent=true;break}
 if(x){error=x;blocked=x==='验证或限流';break}
 }
 await api({v,token,asset:sent?'等待达人精灵自动保存':error,blocked,sent})
 if(sent)for(let i=0;i<40;i++){await sleep(3000);if((await api({poll:v,token})).end)break}
 }catch(e){await api({v,token,asset:String(e)})}
 finally{let t=await chrome.tabs.get(tab.id).catch(()=>null);if(!blocked&&t?.windowId===tab.windowId&&t.url?.split('?')[0]===url)await chrome.tabs.remove(tab.id)}
}
let downloading=false
async function pull(){
 if(downloading)return
 downloading=true
 try{for(;;){let x=await api({take:true});if(!x.v)break;await acquire(x)}}catch(e){console.info(String(e))}finally{downloading=false}
}
chrome.alarms.onAlarm.addListener(pull)
chrome.action.onClicked.addListener(pull)
chrome.runtime.onInstalled.addListener(pull)
chrome.runtime.onStartup.addListener(pull)
