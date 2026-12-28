// Only the initial read-only navigation is eligible for retry. No interaction,
// upload or generation controls are executed by this module.
const studio='https://ads.tiktok.com/creative/creativestudio/image-to-video'
// Diagnostics must never copy a URL, referrer, query, fragment, user info
// or a dynamic path segment into task errors and their persistent history.
const trusted=new Set(['ads.tiktok.com','business.tiktok.com','www.tiktok.com','login.tiktok.com'])
const root='/creative/creativestudio'
function route(url){
 let u
 try{u=new URL(url)}catch{return {kind:'unknown'}}
 if(u.protocol!=='https:'||!trusted.has(u.host)||u.username||u.password)return {kind:'unknown'}
 const site=u.host,path=u.pathname.replace(/\/$/,'')
 if(/(^|\/)(captcha|challenge)(\/|$)/i.test(path))return {kind:'challenge',site}
 if(/(^|\/)(login|signin)(\/|$)/i.test(path))return {kind:'login',site}
 if(site==='ads.tiktok.com'){
  if(path===root+'/image-to-video')return {kind:'studio',site:site+path}
  if(path===root+'/create')return {kind:'create',site:site+path}
  if(path===root+'/home'||path.startsWith(root+'/home/'))return {kind:'home',site:site+root+'/home'}
 }
 return {kind:'other',site}
}
const transient=new Set(['ERR_CONNECTION_CLOSED','ERR_CONNECTION_RESET','ERR_CONNECTION_TIMED_OUT','ERR_TIMED_OUT','ERR_NETWORK_CHANGED','ERR_HTTP2_PROTOCOL_ERROR'])
function failure(code,message){
 return Object.assign(new Error('[SYM_'+code+'] '+message),{code})
}
function httpFailure(status){
 if(status===401)return failure('AUTH','HTTP 401，平台要求身份验证。')
 if(status===403)return failure('DENIED','HTTP 403，平台拒绝访问。请核实账号权限和网络环境。')
 if(status===429)return failure('LIMIT','HTTP 429，请等待平台解除访问限制。')
 return failure('HTTP','Symphony 网页返回 HTTP '+status+'，请稍后重试。')
}
async function navigate(page,notify,recover=false){
 const retries=recover?0:2
 for(let n=0;n<=retries;n++){
  let response
  try{
   response=await page.goto(studio,{waitUntil:'domcontentloaded',timeout:15000})
  }catch(e){
   const reason=e.message.match(/net::(ERR_[A-Z0-9_]+)/)?.[1]||(e.name==='TimeoutError'?'ERR_TIMED_OUT':'')
   if(!reason)throw failure('NAVIGATION','无法打开 Symphony，请检查专用浏览器窗口。')
   if(!transient.has(reason)||n===retries)throw failure('NETWORK','Symphony 网络连接失败（'+reason+'）。请检查网络后重试。')
   notify('后台连接 Symphony · 网络重试 '+(n+1)+'/2')
   await page.waitForTimeout([800,2200][n])
   continue
  }
  if(!response)throw failure('NAVIGATION','Symphony 未返回页面，无法确认访问状态。')
  if(response.status()>=400)throw httpFailure(response.status())
  return
 }
}
function access(url,body,loginVisible,composer=false){
 const {kind,site}=route(url)
 if(kind==='unknown')return failure('REDIRECT','跳转到未识别的页面，未进行网页操作。')
 if(kind==='challenge'||/captcha|验证码|セキュリティ認証|verify you are human/i.test(body))return failure('CHALLENGE','请在专用 Chrome 中完成平台验证。')
 if(kind==='login'||loginVisible)return failure('AUTH','请在专用 Chrome 登录 Symphony 后刷新模型（'+site+'）。')
 if(kind==='home')return failure('LANDING','当前为 '+site+' 首页，未进入创作页。请手动登录并确认创作入口。')
 if(kind!=='studio'&&!(kind==='create'&&composer))return failure('REDIRECT','当前为 '+site+'，未确认目标创作页，请检查访问权限。')
 if(/积分不足|insufficient credits/i.test(body))return failure('CREDITS','当前账户积分不足。')
 return null
}
async function pageAccess(page,settle=false){
 const initial=route(page.url()).kind
 if(['unknown','challenge','login'].includes(initial))return access(page.url(),'')
 const login=page.getByText(/^(Log ?in|Sign in|ログイン|登录|登入|登入帳號)$/i).filter({visible:true})
 const challenge=page.getByText(/captcha|验证码|セキュリティ認証|verify you are human/i).filter({visible:true})
 const credits=page.getByText(/积分不足|insufficient credits/i).filter({visible:true})
 const box=page.locator('[data-chatbox-part=container]:visible')
 const seedance=box.locator('[data-chatbox-part=footer]').getByText(/^(?:Dreamina\s+)?Seedance\b/i).filter({visible:true})
 if(settle){
  // The signed-out landing page may initially be blank, with no login button.
  // Wait for a positive signal instead of blaming a transient SPA redirect.
  const start=page.getByRole('button',{name:'Get started',exact:true}).filter({visible:true})
  let ready=login.or(challenge).or(credits).or(seedance)
  if(initial==='studio')ready=ready.or(start)
  await ready.first().waitFor({timeout:12000}).catch(e=>{if(e.name!=='TimeoutError')throw e})
 }
 const marker=await challenge.count()?'captcha':await credits.count()?'积分不足':''
 const needsLogin=await login.count()>0
 // The /create entry may serve multiple tools. Require the complete
 // Seedance composer signature on this exact route; never accept /home.
 const composer=await box.count()===1&&await box.locator('[contenteditable=true]:visible').count()===1&&
  await box.locator('[data-chatbox-part=header]').count()===1&&await seedance.count()===1
 return access(page.url(),marker,needsLogin,composer)
}
module.exports={navigate,access,pageAccess}
