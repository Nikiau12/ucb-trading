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
 const input=page.getByRole('textbox',{name:'Вопрос ассистенту'});
 const send=page.locator('#advisor .ua-compose button');
 const history=page.locator('#advisor .ua-history');
 async function checkChat(){
   const bounds=await page.evaluate(()=>{
     const box=q=>document.querySelector(q).getBoundingClientRect();
     const bar=box('.bottom-nav'),form=box('#advisor .ua-compose'),chat=box('#advisor .ua-history');
     return [chat.bottom<=form.top,form.bottom<=bar.top,bar.top-form.bottom<16,form.width>=innerWidth-24,
       Math.abs(bar.bottom-innerHeight)<2,document.documentElement.scrollHeight<=innerHeight+1];
   });
   assert.ok(bounds.every(Boolean),'chat layout '+bounds);
   assert.equal(await page.locator('#advisor .ua-box,#advisor .ua-prompts,#advisor details').count(),0);
   assert.doesNotMatch(await page.locator('#advisor').innerText(),/Состояние рынка|Календарь и новости/);
 }
 const filterBar=page.locator('#diary .ua-filters');
 const showFilters=()=>filterBar.evaluate(x=>window.scrollBy(0,x.getBoundingClientRect().top-136));
 const check=async(label)=>{
  for(const width of [320,375,390,430,766,980]){
   await page.setViewportSize({width,height:830});
   if(label==='ua-diary-report')await showFilters();
   if(label==='ua-diary-long')await page.evaluate(()=>window.scrollTo(0,0));
   const app=await page.evaluate(()=>[innerWidth,document.documentElement.scrollWidth]);
   assert(app[1]<=app[0]+1,'overflow '+label+' '+app);
   if(label==='ua-chat'||label==='ua-response')await checkChat();
   if(label.startsWith('ua-diary')||label==='ua-equity'||label==='ua-scenario'){
     const layout=await page.locator('#diary').evaluate(root=>{
       const panels=[...root.querySelectorAll('.ua-box,.ua-stat')];
       return {
         flat:panels.every(x=>{
           const s=getComputedStyle(x);
           return !parseFloat(s.paddingLeft)&&!parseFloat(s.borderLeftWidth)&&s.backgroundColor==='rgba(0, 0, 0, 0)';
         }),
         widths:[...root.querySelectorAll('.ua-box,.ua-grid,.ua-filters,svg,.ua-box>.ua-go')].map(x=>x.getBoundingClientRect().width),
         rows:new Set([...root.querySelectorAll('.ua-filters .ua-periods button')].map(x=>x.getBoundingClientRect().top)).size,
         fits:[...root.querySelectorAll('.ua-stat,.ua-ends,.ua-position,.ua-row,summary')].every(x=>x.scrollWidth<=x.clientWidth+1)
       };
     });
     assert(layout.flat&&layout.fits,'framed or clipped journal at '+width);
     assert(layout.widths.length&&layout.widths.every(n=>n===width-(width<=370?20:24)),'unexpected journal inset at '+width);
     assert(layout.rows<=1,'wrapped period controls');
   }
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
 await input.waitFor();
 await check('ua-chat');
 assert(await send.isDisabled());
 await input.fill('Рынок BTC');
 await send.click();
 await page.locator('.ua-quote').filter({hasText:/свеч|закрыт/i}).waitFor();
 console.log((await page.locator('.ua-quote').last().innerText()).slice(0,200));
 await check('ua-response');
 await page.locator('[data-target="diary"]').click();
 await page.getByText('Подключи личную аналитику').waitFor();
 await check('ua-diary');
 // Keep the date controls usable without fabricating win rates or scenarios.
 const diary=page.locator('#diary');
 const refreshHistory=()=>diary.getByRole('button',{name:'Обновить'}).click();
 const emptyRoute='**/api/assistant?days=*';
 let failed=true;
 await page.route(emptyRoute,route=>{
   const days=Number(new URL(route.request().url()).searchParams.get('days'));
   const now=Math.floor(Date.now()/1000);
   const wallet=days===7?{net:-0.25,FUNDING_FEE:-0.25}:{net:0};
   return route.fulfill({json:{active:true,settings:{zone:'UTC'},coins:[],account_at:now,
     portfolio:{balance:100,equity:100,available:100,risk_pct:0,positions:[]},alert:{},
     history_error:failed,journal:failed?null:{since:now-86400*Math.min(days,30),updated:now,
       partial:days===90,stats:{count:0,win_rate:null},wallet,days:{},trades:[],observations:[],groups:{}}}});
 });
 await refreshHistory();
 await diary.getByText(/Не удалось загрузить историю .* BingX/).waitFor();
 assert.doesNotMatch(await diary.innerText(),/нет закрытых позиций/);
 failed=false;
 await refreshHistory();
 await diary.getByText('За выбранный период нет закрытых позиций.').waitFor();
 await diary.getByText('Открытых позиций нет.').waitFor();
 assert.doesNotMatch(await diary.innerText(),/История ещё не готова|Наблюдения|Profit Factor|Последние закрытия|NaN|undefined/);
 await check('ua-diary-empty');
 await diary.getByText('90 дн.',{exact:true}).click();
 await diary.getByText(/В загруженной части истории нет закрытых/).waitFor();
 await diary.getByText('7 дн.',{exact:true}).click();
 await diary.locator('.ua-row').filter({hasText:'Фандинг'}).getByText('-0,25',{exact:true}).waitFor();
 assert.doesNotMatch(await diary.innerText(),/Прибыльных|повторные входы|История неполная/);
 await diary.getByText('30 дн.',{exact:true}).click();
 await diary.locator('.ua-periods [aria-pressed=true]').filter({hasText:'30 дн.'}).waitFor();
 await page.unroute(emptyRoute);
 let filtered=false,usdcOnly=false;
 await page.route('**/api/assistant?days=*',async route=>{
   const params=new URL(route.request().url()).searchParams;
   const ts=Math.floor(Date.now()/1000);
   filtered=params.get('coin')==='BTC'&&params.get('days')==='7';
   const large=params.get('days')==='90';
   const pos={coin:'BTC',side:'LONG',unreal:large?1234567.012345:2.35,qty:0.005,entry:46000,stop:45800,loss:1,liquidation_gap:17.3};
   return route.fulfill({json:{active:true,settings:{zone:'UTC'},coins:['BTC','ETH'],account_at:ts,
     capabilities:{trade_review:true},
     trading_currencies:['USDC'],usdc_positions:[{coin:'ETH',symbol:'ETH-USDC',currency:'USDC',side:'LONG',unreal:1.25,qty:0.1,entry:1500}],
     portfolio:{balance:large?12345678.123456:100,equity:large?13580245.135801:102.35,available:89.15,risk_pct:large?null:1,positions:usdcOnly?[]:[pos]},alert:{},
     curve:[100,100.36,99.45,100.07,101.22,100.54,100.96,100.15,100.62,101.48,101.24,102.08,101.7,102.35]
       .map((equity,i)=>({equity:large?12345678.123456+equity:equity,at:ts-(13-i)*3600})),
     journal:{since:ts-86400*Number(params.get('days')),updated:ts,stats:{count:3,net:-1.6,drawdown:3,wins:1,loss_streak:2,win_rate:33.33,expectancy:-0.533,profit_factor:0.47},
       wallet:{net:-1.7,TRADING_FEE:-.1},days:{},scenario:{skipped:1,wins:1,net:-1,drawdown:2},observations:[],groups:{},
       trades:[{id:'01',coin:'BTC',side:'SHORT',opened:ts-7200,closed:ts-3600,entry:45000,exit:large?12345678.123456:45100,net:-1,phase:'R'}]},
     journal_usdc:{currency:'USDC',since:ts-86400*Number(params.get('days')),updated:ts,
       stats:{count:1,net:2.5,drawdown:0,wins:1,loss_streak:0,win_rate:100,expectancy:2.5},
       wallet:{net:2.5},days:{},scenario:{skipped:0,wins:1,net:2.5,drawdown:0},observations:[],groups:{},
       trades:[{id:'02',review_ref:'BTC-USDC02',coin:'BTC',symbol:'BTC-USDC',currency:'USDC',side:'LONG',opened:ts-7200,closed:ts-3600,entry:45000,exit:45500,net:2.5,phase:'R'}]}}});
 });
 await page.getByText('Обновить',{exact:true}).filter({visible:true}).first().click();
 await page.locator('#diary svg').waitFor();
 await check('ua-equity');
 await page.getByText('90 дн.',{exact:true}).click();
 await page.getByText('Неизвестен',{exact:true}).waitFor();
 await page.locator('#diary .ua-position').first().click();
 await page.locator('#diary .ua-position').last().click();
 await page.getByText('Объём',{exact:true}).filter({visible:true}).waitFor();
 await page.getByText('Вход / выход',{exact:true}).waitFor();
 await check('ua-diary-long');
 await page.getByText('7 дн.',{exact:true}).click();
 await page.locator('#diary .ua-periods [aria-pressed=true]').filter({hasText:'7 дн.'}).waitFor();
 await showFilters();
 const initialY=(await filterBar.boundingBox()).y;
 await page.locator('#diary select').selectOption('BTC');
 await page.getByText('Результат · BTC',{exact:true}).waitFor();
 assert.ok(filtered);
 assert(Math.abs((await filterBar.boundingBox()).y-initialY)<2,'filter bar moved after selecting a coin');
 await check('ua-diary-report');
 await diary.getByText('В истории закрытий за 30 дней · USDC',{exact:true}).waitFor();
 await diary.getByText('ETH-USDC',{exact:true}).waitFor();
 await diary.getByText('+1,25 USDC',{exact:true}).waitFor();
 usdcOnly=true;
 await refreshHistory();
 await diary.getByRole('button',{name:'USDC',exact:true,pressed:true}).waitFor();
 await diary.getByText('BTC-USDC',{exact:true}).waitFor();
 usdcOnly=false;
 await diary.getByRole('button',{name:'USDC',exact:true}).click();
 await diary.getByText('BTC-USDC',{exact:true}).waitFor();
 await diary.getByText('+2,5 USDC',{exact:true}).waitFor();
 await diary.getByText('Просадка, USDC',{exact:true}).first().waitFor();
 await diary.getByRole('button',{name:'USDT',exact:true}).click();
 await diary.getByText('Просадка, USDT',{exact:true}).first().waitFor();
 await page.getByText('Если пропускать повторные входы').click();
 await check('ua-scenario');
 let reviewRequests=0;
 await page.route('**/api/assistant/trade-review',r=>{
   assert.equal(r.request().method(),'POST');
   assert.equal(r.request().postDataJSON().trade_ref,'BTC-USDC02');
   reviewRequests++;
   return r.fulfill({json:{id:66}});
 });
 await page.route('**/api/assistant/answer/66',r=>r.fulfill({json:{answer:'Риск по первому снимку · 1%'}}));
 await diary.getByRole('button',{name:'USDC',exact:true}).click();
 await diary.locator('summary').filter({hasText:'BTC-USDC'}).click();
 await diary.getByRole('button',{name:'Разобрать в UCB AI'}).click();
 await history.getByText(/Риск по первому снимку · 1%/).waitFor();
 assert.equal(reviewRequests,1);
 await page.unroute('**/api/assistant/trade-review');
 await page.unroute('**/api/assistant/answer/66');
 await page.getByText('Настройки',{exact:true}).first().click();
 assert.equal(await page.locator('[name="goal"]').inputValue(),goal);
 assert.deepEqual(await watched(),['BTC','SOL']);
 assert(await style('detail').isChecked());
 await coin('BTC').click();await style('short').click();
 await page.locator('button[type="submit"].ua-go').click();
 await input.waitFor();
 await page.getByRole('button',{name:'Настройки',exact:true}).click();
 assert.deepEqual(await watched(),['SOL']);
 assert(await style('short').isChecked());
 await coin('SOL').click();
 await page.locator('button[type="submit"].ua-go').click();
 await input.waitFor();
 await page.getByRole('button',{name:'Настройки',exact:true}).click();
 assert.deepEqual(await watched(),[]);
 const legacy=await page.request.put(base+'/api/assistant/settings',{headers:{'X-Telegram-Init-Data':init},data:{watch:'ethereum, BTC-USDT, DOT'}});
 assert(legacy.ok());
 await page.reload();
 await page.getByRole('button',{name:'Настройки',exact:true}).click();
 assert.deepEqual(await watched(),['BTC','ETH']);
 await page.locator('[name="goal"]').fill(goal);
 await page.locator('button[type="submit"].ua-go').click();
 await input.waitFor();
 await page.getByRole('button',{name:'Настройки',exact:true}).click();
 await page.getByText(/прежнем списке.*DOT/).waitFor();
 await page.getByText('Сбросить список').click();
 assert.deepEqual(await watched(),[]);
 await page.locator('button[type="submit"].ua-go').click();
 await input.waitFor();
 await page.getByRole('button',{name:'Настройки',exact:true}).click();
 assert.equal(await page.getByText(/прежнем списке/).count(),0);
 const longMemory=page.locator('[name=long_memory]');
 assert(!await longMemory.isChecked());
 await longMemory.check();
 await page.locator('button[type="submit"].ua-go').click();
 await input.waitFor();
 await input.fill('Запомни, я обычно торгую утром');
 await send.click();
 await history.getByText(/Запомнил с твоих слов/).waitFor();
 await input.fill('Когда торгую, мне сложно соблюдать риск после убытка.');
 await send.click();
 await history.getByText(/Добавил в портрет/).waitFor();
 await input.fill('Мой портрет');
 await send.click();
 await history.getByText(/Твой портрет трейдера/).waitFor();
 const showMemories=async()=>{
   await page.getByRole('button',{name:'Настройки',exact:true}).click();
   await page.getByText('Что запомнил UCB AI',{exact:true}).click();
 };
 await showMemories();
 await page.getByText('я обычно торгую утром',{exact:true}).waitFor();
 await page.getByText('Ошибка · из переписки',{exact:true}).waitFor();
 await page.getByText('Что запомнил UCB AI',{exact:true}).evaluate(n=>n.scrollIntoView({block:'center'}));
 await check('ua-memory');
 await page.getByRole('button',{name:'Забыть запись'}).first().click();
 await page.getByRole('button',{name:'Подтвердить удаление'}).click();
 await page.getByText('Удалено из памяти.').waitFor();
 await page.reload();
 await showMemories();
 assert.equal(await page.getByRole('button',{name:'Забыть запись'}).count(),1);
 assert.equal(await page.getByText('Ошибка · из переписки',{exact:true}).count(),0);
 assert(await longMemory.isChecked());
 await page.getByRole('button',{name:'Очистить долгосрочную память'}).click();
 await page.getByRole('button',{name:'Подтвердить удаление'}).click();
 await page.getByText('Удалено из памяти.').waitFor();
 await page.getByText('Удалить все данные AI').click();
 await page.getByText('Подтвердить',{exact:true}).click();
 await page.getByText('Включить ассистента').first().waitFor();
 // Neither a provider-enabled profile nor reply metadata should change the product name.
 await page.route('**/api/assistant',r=>r.fulfill({json:{
   settings:{external:true,voice:true},capabilities:{openai:true},online:true,
   turns:[...Array.from({length:12},(_,i)=>({question:'Вопрос '+i,answer:'Старый ответ '.repeat(16)})),
     {question:'Тест',answer:'Сохранённый ответ',model:'OpenAI'}],
   market:{BTC:{daily:'D',h4:'U'}},news:[{title:'Тестовая новость',url:'https://example.test'}],feed_errors:[]
 }}));
 await page.route('**/api/assistant/ask',r=>r.fulfill({json:{id:7}}));
 await page.route('**/api/assistant/answer/7',r=>r.fulfill({json:{answer:'Длинный ответ. '.repeat(110)+'Новый ответ',model:'gpt-test'}}));
 await page.reload();
 await page.getByText('Сохранённый ответ',{exact:true}).waitFor();
 await checkChat();
 assert.equal(await history.locator('.ua-question').count(),13);
 const atBottom=()=>history.evaluate(x=>Math.abs(x.scrollHeight-x.clientHeight-x.scrollTop)<3);
 assert(await atBottom());
 await input.fill('Рынок BTC');
 await input.press('Shift+Enter');
 assert.equal(await input.inputValue(),'Рынок BTC\n');
 await input.press('Enter');
 await history.getByText(/Новый ответ/).waitFor();
 assert(await atBottom());
 if(process.env.UCB_SHOTS)await page.screenshot({path:process.env.UCB_SHOTS+'/ua-chat-history.png'});
 await history.evaluate(x=>x.scrollTop=0);
 await page.getByRole('button',{name:'К последнему сообщению'}).click();
 assert(await atBottom());
 assert.deepEqual(await history.locator('.ua-tag').allTextContents(),Array(14).fill('UCB AI'));
 await input.fill('Черновик\n'.repeat(12));
 await checkChat();
 await page.setViewportSize({width:390,height:390});
 await page.locator('body.ua-keyboard').waitFor();
 const field=await input.boundingBox();
 assert(field.y+field.height<=390&&field.height<110);
 if(process.env.UCB_SHOTS)await page.screenshot({path:process.env.UCB_SHOTS+'/ua-chat-compact.png'});
 await page.setViewportSize({width:390,height:830});
 await page.locator('.bottom-nav').waitFor();
 await page.getByRole('button',{name:'Настройки',exact:true}).click();
 assert.equal(await page.locator('body.ua-in-chat').count(),0);
 await page.getByRole('button',{name:'Назад',exact:true}).click();
 assert.equal(await input.inputValue(),'Черновик\n'.repeat(12));
 assert.doesNotMatch(await page.locator('#advisor').innerText(),/openai|gpt-test/i);
 assert.deepEqual(errors,[]);
 console.log('UCB assistant mobile and tablet OK');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
