// Local TestClient-equivalent end-to-end smoke. Always uses a dummy token on loopback.
const {chromium}=require('playwright');
const crypto=require('node:crypto');
const assert=require('node:assert/strict');
const base=process.env.UI_TEST_URL||'http://127.0.0.1:8714';
assert.equal(new URL(base).hostname,'127.0.0.1');
const data={auth_date:Math.floor(Date.now()/1000),user:JSON.stringify({id:Math.floor(Date.now()/100),language_code:'ru',first_name:'Тест'})};
const signature=crypto.createHmac('sha256','WebAppData').update('1234:local-dummy').digest();
data.hash=crypto.createHmac('sha256',signature).update('auth_date='+data.auth_date+'\nuser='+data.user).digest('hex');
const init=new URLSearchParams(data).toString();
(async()=>{
 const browser=await chromium.launch({headless:true,channel:'chrome'});
 try{
 const page=await browser.newPage({viewport:{width:390,height:850}});
 page.setDefaultTimeout(11000);
 const errors=[];
 page.on('pageerror',e=>errors.push(String(e)));
 page.on('response',r=>{if(r.status()>=400) console.log('response',r.status(),r.url().slice(0,80))});
 await page.route('**/*',async r=>{
  const u=new URL(r.request().url());
  if(u.origin!==base)return r.abort();
  if(u.pathname.endsWith('telegram-web-app.js'))return r.fulfill({contentType:'application/javascript',body:'window.Telegram={WebApp:{ready(){},expand(){},initData:'+JSON.stringify(init)+'}}'});
  if(u.pathname.startsWith('/api/market/'))return r.fulfill({json:[]});
  return r.continue();
 });
 await page.goto(base+'/?view=assistant');
 const check=async(label)=>{
  for(const width of [320,375,390,430,766,980]){
   await page.setViewportSize({width,height:830});
   const app=await page.evaluate(()=>[innerWidth,document.documentElement.scrollWidth]);
   assert(app[1]<=app[0]+1,'overflow '+label+' '+app);
   if(label==='ua-settings'){
     const field=await page.locator('[name="goal"]').boundingBox();
     assert(field.width>=width-24,'double inset at '+width);
     const line=await page.locator('.ua-coins label').evaluateAll(items=>items.map(x=>x.getBoundingClientRect().top));
     assert.equal(new Set(line).size,1);
   }
   if([320,390].includes(width)&&process.env.UCB_SHOTS)await page.screenshot({path:process.env.UCB_SHOTS+'/'+label+(width===390?'':'-small')+'.png'});
  }
  await page.setViewportSize({width:390,height:830});
 };
 await page.getByText('Включить ассистента').first().waitFor();
 await check('ua-new');
 await page.getByText('Включить ассистента').first().click();
 const watched=()=>page.locator('input[name=watch]:checked').evaluateAll(items=>items.map(x=>x.value));
 const coin=value=>page.locator('input[name=watch][value='+value+']');
 const style=value=>page.locator('input[name=style][value='+value+']');
 const goal='Следить за повторными входами после убытка';
 assert.deepEqual(await page.locator('input[name=watch]').evaluateAll(items=>items.map(x=>x.value)),['BTC','ETH','SOL']);
 assert(await style('short').isChecked());
 await coin('BTC').click();await coin('SOL').click();await coin('ETH').click();
 assert.deepEqual(await watched(),['BTC','ETH','SOL']);
 await coin('ETH').click();await style('detail').click();
 await page.locator('[name="goal"]').fill(goal);
 await page.locator('#advisor h1').click();
 await check('ua-settings');
 await page.locator('button[type="submit"].ua-go').click();
 await page.getByRole('button',{name:'Рынок BTC',exact:true}).waitFor();
 await check('ua-chat');
 await page.getByRole('button',{name:'Рынок BTC',exact:true}).click();
 await page.locator('.ua-quote').filter({hasText:/свеч|закрыт/i}).waitFor();
 console.log((await page.locator('.ua-quote').last().innerText()).slice(0,200));
 await check('ua-response');
 await page.locator('[data-target="diary"]').click();
 await page.getByText('Подключи личную аналитику').waitFor();
 await check('ua-diary');
 let filtered=false;
 await page.route('**/api/assistant?days=*',async route=>{
   const params=new URL(route.request().url()).searchParams;
   const ts=Math.floor(Date.now()/1000);
   filtered=params.get('coin')==='BTC'&&params.get('days')==='7';
   return route.fulfill({json:{active:true,settings:{zone:'UTC'},coins:['BTC','ETH'],account_at:ts,portfolio:{balance:100,equity:98.4,available:89.15,risk_pct:1.23,positions:[]},alert:{},
     curve:[100,103,99,101,98.4].map((equity,i)=>({equity,at:ts-(4-i)*3600})),
     journal:{since:ts-86400,updated:ts,stats:{count:3,net:-1.6,drawdown:3,wins:1,loss_streak:2,win_rate:33.33},wallet:{net:-1.7,TRADING_FEE:-.1},days:{},scenario:{skipped:1,wins:1,net:-1,drawdown:2},observations:[],groups:{},trades:[]}}});
 });
 await page.getByText('Обновить',{exact:true}).filter({visible:true}).first().click();
 await page.locator('#diary svg').waitFor();
 await check('ua-equity');
 await page.getByText('7 дн.',{exact:true}).click();
 await page.locator('#diary select').selectOption('BTC');
 await page.getByText('Результат · BTC',{exact:true}).waitFor();
 assert.ok(filtered);
 await page.getByText('Если пропускать повторные входы').click();
 await check('ua-scenario');
 await page.locator('[data-target="assistant"]').click();
 await page.getByText('Настройки',{exact:true}).first().click();
 assert.equal(await page.locator('[name="goal"]').inputValue(),goal);
 assert.deepEqual(await watched(),['BTC','SOL']);
 assert(await style('detail').isChecked());
 await coin('BTC').click();await style('short').click();
 await page.locator('button[type="submit"].ua-go').click();
 await page.getByRole('button',{name:'Рынок SOL',exact:true}).waitFor();
 await page.getByRole('button',{name:'Настройки',exact:true}).click();
 assert.deepEqual(await watched(),['SOL']);
 assert(await style('short').isChecked());
 await coin('SOL').click();
 await page.locator('button[type="submit"].ua-go').click();
 await page.getByRole('button',{name:'Рынок BTC',exact:true}).waitFor();
 await page.getByRole('button',{name:'Настройки',exact:true}).click();
 assert.deepEqual(await watched(),[]);
 const legacy=await page.request.put(base+'/api/assistant/settings',{headers:{'X-Telegram-Init-Data':init},data:{watch:'ethereum, BTC-USDT, DOT'}});
 assert(legacy.ok());
 await page.reload();
 await page.getByRole('button',{name:'Настройки',exact:true}).click();
 assert.deepEqual(await watched(),['BTC','ETH']);
 await page.locator('[name="goal"]').fill(goal);
 await page.locator('button[type="submit"].ua-go').click();
 await page.getByRole('button',{name:'Рынок ETH',exact:true}).waitFor();
 await page.getByRole('button',{name:'Настройки',exact:true}).click();
 await page.getByText(/прежнем списке.*DOT/).waitFor();
 await page.getByText('Сбросить список').click();
 assert.deepEqual(await watched(),[]);
 await page.locator('button[type="submit"].ua-go').click();
 await page.getByRole('button',{name:'Рынок BTC',exact:true}).waitFor();
 await page.getByRole('button',{name:'Настройки',exact:true}).click();
 assert.equal(await page.getByText(/прежнем списке/).count(),0);
 await page.getByText('Удалить все данные AI').click();
 await page.getByText('Подтвердить',{exact:true}).click();
 await page.getByText('Включить ассистента').first().waitFor();
 assert.deepEqual(errors,[]);
 console.log('UCB assistant mobile and tablet OK');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
