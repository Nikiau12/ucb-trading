/* No personal data or credential storage in the browser. */
window.ucbAdvisor=(()=>{
  let editing=false, version=0, draft='';
  let review=null;
  function prefill(q){draft=q}
  let period=30, focus='', journalCurrency='';
  const request=(suffix='',options={})=>api('/api/assistant'+suffix,options);
  const phases={U:'Рост',D:'Падение',R:'Боковик',T:'Переход','?':'Нет данных'};
  const num=n=>Number.isFinite(n)?n.toLocaleString('ru-RU',{maximumFractionDigits:6}):'—';
  const signed=n=>Number.isFinite(n)?(n>0?'+':'')+num(n):'—';
  const date=(ts,zone)=>new Date(ts*1000).toLocaleString('ru-RU',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit',timeZone:zone});
  const el=(parent,tag,cls='',text='')=>{
    const a=document.createElement(tag);
    if(cls)a.className=cls;
    a.textContent=text;parent.append(a);return a;
  };
  function action(root,text,fn,cls=''){
    const b=el(root,'button',cls,text);
    b.type='button';b.onclick=fn;return b;
  }
  function row(root,key,value,color=''){
    const r=el(root,'div','ua-row');
    el(r,'span','',key);el(r,'b',color,value);
  }
  const tone=n=>n>0?'ua-good':n<0?'ua-danger':'';
  function stat(root,key,value,cls=''){
    const s=el(root,'div','ua-stat');el(s,'small','',key);el(s,'b',cls,value);
  }
  const box=(root,label)=>{const section=el(root,'div','ua-box');el(section,'h2','',label);return section};
  const sub=(root,text)=>el(root,'p','ua-sub',text);
  function details(root,title){
    const node=el(root,'details');el(node,'summary','',title);return node;
  }
  function header(root,title,tag,label,fn){
    const head=el(root,'div','ua-top'),left=el(head,'div');
    el(left,'div','ua-tag',tag);el(left,'h1','',title);
    action(head,label,fn);
  }
  function configure(){editing=true}
  function memoryList(form,data,profile){
    const panel=details(form,'Что запомнил UCB AI');
    const content=el(panel,'div');
    sub(panel,'Напиши «Мой портрет» в чате. Совпадения по сделкам не доказывают причину убытка.');
    sub(panel,'Очистка памяти не удаляет чат, цель и заметку из настроек. После сброса учитываются только новые закрытия.');
    const status=el(panel,'p','ua-sub');
    status.setAttribute('role','status');
    function remove(parent,label,path,done){
      const actions=el(parent,'div','ua-actions');
      function reset(){
        actions.replaceChildren();
        action(actions,label,()=>{
          actions.replaceChildren();
          const confirm=action(actions,'Подтвердить удаление',async()=>{
            confirm.disabled=cancel.disabled=true;
            try{
              await request(path,{method:'DELETE'});
              done();render();status.textContent='Удалено из памяти.';
            }catch{status.textContent='Не удалось удалить. Попробуй ещё раз.';reset()}
          },'ua-danger');
          const cancel=action(actions,'Отмена',reset);
        });
      }
      reset();
    }
    function render(){
      content.replaceChildren();
      if(profile.goal){
        sub(content,'Цель из настроек');
        el(content,'p','',profile.goal);
        if(data.goal_comparison)sub(content,'BingX · '+data.goal_comparison);
      }
      if(data.items.length)sub(content,'С твоих слов');
      for(const item of data.items){
        const entry=el(content,'div');
        el(entry,'b','',item.label+(item.automatic?' · из переписки':''));
        el(entry,'p','',item.body);
        if(item.comparison)sub(entry,'BingX · '+item.comparison);
        remove(entry,'Забыть запись','/memory/'+item.id,()=>{
          data.items=data.items.filter(x=>x.id!==item.id);
        });
      }
      if(data.patterns.length)sub(content,'Наблюдения BingX за доступную историю до года');
      for(const x of data.patterns){
        el(content,'p','',x.title);
        sub(content,x.n+' из '+x.total+' закрытий · с убытком '+x.losses+' · последний случай '+x.last);
      }
      if(!data.items.length&&!data.patterns.length)sub(content,'Сохранённых записей и повторяющихся наблюдений пока нет.');
      remove(content,'Очистить долгосрочную память','/memory',()=>{
        data.items=[];data.patterns=[];delete data.goal_comparison;
      });
    }
    render();
  }
  const coins={BTC:'Bitcoin',ETH:'Ethereum',SOL:'Solana'};
  // Keep the existing settings format so Telegram and the Mini App share one watchlist.
  function watchlist(value=''){
    const names={BITCOIN:'BTC',ETHEREUM:'ETH',SOLANA:'SOL',БИТКОИН:'BTC',ЭФИРИУМ:'ETH',СОЛАНА:'SOL'};
    const entries=value.toUpperCase().split(/[,;\s]+/).filter(Boolean).map(item=>{
      const symbol=item.replace(/[-_/]?USDT$/,'');
      return names[symbol]||symbol;
    });
    return [...new Set(entries)];
  }
  function coinMark(parent,coin){
    const mark=el(parent,'span','coin-dot');
    mark.setAttribute('aria-hidden','true');
    mark.innerHTML=coinIconMarkup(coin+'_USDT');
  }
  function choices(parent,legend,name,items,selected,multiple=false){
    const group=el(parent,'fieldset','ua-choice');
    el(group,'legend','',legend);
    const options=el(group,'div',multiple?'ua-coins':'ua-style');
    const inputs=[];
    for(const [value,title] of Object.entries(items)){
      const label=el(options,'label');
      const input=el(label,'input');
      input.type=multiple?'checkbox':'radio';
      input.name=name;input.value=value;input.checked=selected.includes(value);
      const face=el(label,'span','ua-option');
      if(multiple){
        coinMark(face,value);
        el(face,'span','',value);
        el(face,'span','sr-only',title);
        el(face,'span','ua-tick').setAttribute('aria-hidden','true');
      }else face.textContent=title;
      inputs.push(input);
    }
    if(multiple)hydrateCoinIcons(options);
    return {group,inputs,read:()=>inputs.filter(n=>n.checked).map(n=>n.value)};
  }
  function settings(root,d){
    leaveChat();
    root.replaceChildren();
    window.scrollTo(0,0);
    header(root,'Настройки','UCB AI','Назад',()=>open('assistant'));
    const form=el(root,'form','ua-form');
    const p=d.settings||{zone:Intl.DateTimeFormat().resolvedOptions().timeZone||'UTC',memory:true,morning:9,evening:21,quiet_start:23,quiet_end:8};
    const controls={};
    function field(group,k,label,type='text',options=null){
      const l=el(group,'label',type==='check'?'ua-toggle':'');
      const input=el(l,options?'select':type==='area'?'textarea':'input');
      const text=document.createTextNode(label);
      if(type==='check'){
        l.append(text);input.type='checkbox';input.checked=!!p[k];
      }else{
        l.prepend(text);
        if(options)for(const [name,title] of Object.entries(options))input.add(new Option(title,name));
        else if(type==='area'){input.maxLength=k==='note'?600:300;input.rows=3}
        else {input.type=type;if(type==='number'){input.step='any';input.min=0;input.max=200}}
        if(p[k]!=null)input.value=p[k];
      }
      input.name=k;
      controls[k]=input;
      return input;
    }
    const saved=watchlist(p.watch);
    const watch=choices(form,'Мои монеты','watch',coins,saved,true);
    const additional=saved.filter(symbol=>!Object.hasOwn(coins,symbol));
    const hint=sub(watch.group,'Можно выбрать несколько монет.');
    let watchChanged=false;
    function selectionChanged(){
      watchChanged=true;
      hint.textContent=watch.read().length?'Можно выбрать несколько монет.':'Без выбора новости по всем монетам.';
      watch.group.querySelector('.ua-reset')?.remove();
    }
    watch.group.addEventListener('change',selectionChanged);
    if(additional.length){
      hint.textContent='В прежнем списке также есть '+additional.join(', ')+'. Новый выбор заменит его.';
      action(watch.group,'Сбросить список',()=>{
        for(const input of watch.inputs)input.checked=false;
        selectionChanged();
      },'ua-reset');
    }
    field(form,'goal','Цели и предпочтения','area').placeholder='Например, следить за повторными входами после убытка';
    const style=choices(form,'Формат ответов','style',{short:'Коротко',detail:'Подробно'},[p.style||'short']);
    const profile=el(form,'div','ua-profile');
    field(profile,'experience','Торговый опыт','text',{'':'Не указан','начинаю':'Только начинаю','до года':'До года','1–3 года':'1–3 года','более 3 лет':'Больше трёх лет'});
    field(profile,'trading','Стиль торговли','text',{'':'Не выбран','скальпинг':'Скальпинг','внутри дня':'Внутри дня','среднесрочная':'Среднесрочная','долгосрочная':'Долгосрочная'});
    field(form,'zone','Часовой пояс').required=true;
    el(form,'h2','ua-section','Счёт и память');
    const acc=field(form,'account','Анализировать мой счёт BingX и историю до 93 дней, только чтение','check');
    acc.disabled=!d.connected;
    if(!d.connected) action(form,'Подключить BingX',()=>showView('settings'));
    sub(form,'При отключении анализа удаляются журнал и переписка UCB AI. Действующие ордера не затрагиваются.');
    const memory=field(form,'memory','Продолжать беседу в Telegram и Mini App','check');
    sub(form,'История в UCB хранится до 30 дней. При выключенной памяти ответы доступны до 10 минут без продолжения контекста.');
    const note=field(form,'note','Что запомнить обо мне','area');
    const longMemory=field(form,'long_memory','Долгосрочная память','check');
    sub(form,'UCB AI выделяет цели, привычки и ошибки из твоих сообщений, в том числе из доступной переписки за 30 дней. Можно также написать «Запомни…». До 20 записей хранятся до удаления, из них до 15 автоматических.');
    sub(form,'При анализе BingX храним дневные счётчики до года. Показываем повторы минимум в три разных дня. Очистка чата оставляет память, отключение удаляет её.');
    const warning=el(form,'p','ua-danger','После сохранения долгосрочные записи и наблюдения будут удалены.');
    function memoryState(){
      note.disabled=longMemory.disabled=!memory.checked;
      if(!memory.checked)longMemory.checked=false;
      warning.hidden=!p.long_memory||longMemory.checked;
    }
    memory.onchange=longMemory.onchange=memoryState;memoryState();
    if(d.long_term)memoryList(form,d.long_term,p);
    el(form,'h2','ua-section','Текст и голос');
    const provider=field(form,'external','Разрешаю передавать в UCB AI мои вопросы, связанные с ними сводки, заметку, контекст беседы и подходящие записи памяти','check');
    const voice=field(form,'voice','Разрешаю передавать в UCB AI мои голосовые сообщения для расшифровки','check');
    if(!d.capabilities.openai){
      sub(form,'Внешний сервис не подключён. Доступны локальные расчёты и сводки UCB.');
      provider.disabled=!provider.checked;
    }
    provider.onchange=()=>{if(!provider.checked)voice.checked=false;voice.disabled=!provider.checked};
    provider.onchange();
    sub(form,'UCB AI передаёт данные внешнему сервису для обработки. Голосовые сообщения из Telegram — до 3 минут. UCB AI не сохраняет аудио.');
    sub(form,'Служебные журналы UCB AI могут храниться до 30 дней. Не отправляй ключи и пароли.');
    const caps=details(form,'Мои ограничения');
    sub(caps,'Лимит на одну сделку берётся из аккаунта. Пустое поле отключает соответствующую проверку.');
    for(const [k,title] of Object.entries({total:'Общий риск до стопов, %',daily:'Дневной убыток, %',weekly:'Недельный убыток, %',max_open:'Количество позиций',liquidation:'Расстояние до ликвидации, %'})){
      const n=field(caps,k,title,'number');n.min=k==='max_open'?1:0.01;n.max=k==='max_open'?200:100;
      if(k==='max_open')n.step=1;
    }
    const notices=details(form,'Уведомления в Telegram');
    field(notices,'frequency','Частота','text',{minimal:'Минимальная',normal:'Стандартная',active:'Активная'}).value=p.frequency||'normal';
    sub(notices,'Минимальная оставляет только включённые отчёты и риск. Старые торговые сигналы настраиваются отдельно.');
    for(const [k,t] of Object.entries({critical:'Риск и потеря связи',overnight:'Разрешить риск и сбои ночью',important:'Рынок и события',behavior:'Мои торговые привычки',reports:'Утренний обзор и вечерние отчёты'}))field(notices,k,t,'check');
    for(const [k,t] of Object.entries({morning:'Утро',evening:'Вечер',quiet_start:'Тишина с',quiet_end:'Тишина до'})){
      const n=field(notices,k,t+' · час от 0 до 23','number');n.max=23;n.step=1;n.required=true;
    }
    const submit=el(el(form,'div','ua-actions'),'button','ua-go',d.settings?'Сохранить настройки':'Включить ассистента');
    submit.type='submit';
    sub(form,'Профиль хранится до отключения. Можно отозвать согласие и удалить данные в этом разделе. Копии в Telegram удаляются в самом чате.');
    const error=el(form,'div','ua-danger');error.setAttribute('role','alert');
    form.onsubmit=async e=>{
      e.preventDefault();submit.disabled=true;error.textContent='';
      const data={watch:watchChanged?watch.read().join(', '):(p.watch||''),style:style.read()[0]};
      for(const [k,n] of Object.entries(controls))data[k]=n.type==='checkbox'?n.checked:n.type==='number'?(n.value===''?null:n.valueAsNumber):n.value;
      try{
        await request('/settings',{method:'PUT',body:JSON.stringify(data)});
        await open('assistant');
        window.scrollTo(0,0);
      }catch{error.textContent='Проверь часовой пояс, лимиты и соединение с BingX.'}
      finally{submit.disabled=false}
    };
    if(d.settings){
      const destroy=el(root,'div','ua-actions');
      function confirm(text,path){
        action(destroy,text,()=>{
          destroy.replaceChildren();
          el(destroy,'span','','Подтверди удаление. Отменить его нельзя.');
          action(destroy,'Подтвердить',async()=>{
            try{await request(path,{method:'DELETE'});draft='';await open('assistant')}catch{error.textContent='Не удалось удалить данные.'}
          },'ua-danger');
          action(destroy,'Отмена',()=>settings(root,d));
        },'ua-danger');
      }
      confirm('Очистить диалог','/conversation');confirm('Удалить все данные AI','');
    }
  }

  function positionDetails(parent,position,pnl){
    const detail=details(parent,'');
    const line=el(detail.querySelector('summary'),'span','ua-position');
    if(AssetIcons.resolve(position.coin+'_USDT')?.startsWith('/static/'))coinMark(line,position.coin);
    el(line,'b','',position.symbol||position.coin);
    el(line,'span','ua-direction',position.side);
    el(line,'span','ua-pnl '+tone(pnl),signed(pnl)+' '+(position.currency||'USDT'));
    return detail;
  }

  function trading(root,d){
    const p=d.settings||{};
    header(root,'Дневник','BingX · USDT / USDC','Обновить',()=>open('diary'));
    if(!d.active){
      const empty=box(root,'Подключи личную аналитику');
      sub(empty,'После разрешения UCB соберёт доступные сделки за 30 дней. Начисления и переводы учитываются отдельно.');
      action(empty,d.connected?'Настроить доступ':'Подключить BingX',()=>{
        if(d.connected){configure();showView('assistant')}else showView('settings');
      },'ua-go');return;
    }
    if(d.trading_currencies?.length){
      sub(root,'В истории закрытий за 30 дней · '+d.trading_currencies.join(' и '));
    }
    const a=d.portfolio;
    const account=box(root,'Открытые позиции · USDT');
    if(a){
      sub(account,'Обновлено '+date(d.account_at,p.zone)+' · '+p.zone);
      const grid=el(account,'div','ua-grid');
      stat(grid,'Баланс, USDT',num(a.balance));
      stat(grid,'Капитал, USDT',num(a.equity));
      stat(grid,'Риск до стопов',a.risk_pct==null?'Неизвестен':num(a.risk_pct)+'%');
      stat(grid,'Доступно, USDT',num(a.available));
      for(const r of a.positions){
        const detail=positionDetails(account,r,r.unreal);
        row(detail,'Объём',num(r.qty));row(detail,'Вход',num(r.entry));row(detail,'Стоп',num(r.stop));
        row(detail,'Риск, USDT',num(r.loss));row(detail,'До ликвидации, %',num(r.liquidation_gap));
      }
      hydrateCoinIcons(account);
      for(const warning of Object.values(d.alert))el(account,'p','ua-danger',warning);
      if(!a.positions.length)sub(account,'Открытых позиций нет.');
      sub(account,'Риск от цены входа без учёта комиссий и проскальзывания. Стоп может исполниться по другой цене.');
    }else sub(account,d.status==='pending'?'Идёт первая синхронизация. Обнови через минуту.':'Нет свежей сверки с биржей. Проверь подключение.');
    if(d.usdc_positions?.length){
      const usdc=box(root,'Открытые позиции · USDC');
      for(const r of d.usdc_positions){
        const detail=positionDetails(usdc,r,r.unreal);
        row(detail,'Объём',num(r.qty));
        row(detail,'Вход, USDC',num(r.entry));
      }
      hydrateCoinIcons(usdc);
    }else if(a && d.usdc_positions===null){
      sub(account,'Данные об открытых позициях USDC пока недоступны.');
    }
    if(d.curve?.length>=2){
      const curve=box(root,'Капитал счёта · USDT');
      const points=d.curve;
      const values=points.map(x=>x.equity),lo=Math.min(...values),hi=Math.max(...values);
      const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
      svg.setAttribute('viewBox','0 0 300 82');svg.setAttribute('role','img');
      svg.setAttribute('class','ua-curve');svg.setAttribute('preserveAspectRatio','none');
      svg.setAttribute('aria-label','Капитал от '+num(values[0])+' до '+num(values.at(-1))+' USDT');
      const span=Math.max(1,points.at(-1).at-points[0].at);
      const path=document.createElementNS(svg.namespaceURI,'path');
      path.setAttribute('d',points.map((pt,i)=>
        (i===0||pt.at-points[i-1].at>7200?'M':'L')+
        ((pt.at-points[0].at)*296/span+2).toFixed(2)+' '+
        (hi===lo?41:78-(pt.equity-lo)*74/(hi-lo)).toFixed(2)).join(' '));
      path.setAttribute('stroke','var(--blue)');path.setAttribute('stroke-width','2');path.setAttribute('fill','none');
      path.setAttribute('vector-effect','non-scaling-stroke');path.setAttribute('stroke-linejoin','round');
      svg.append(path);curve.append(svg);
      const ends=el(curve,'div','ua-ends');
      for(const point of [points[0],points.at(-1)]){
        const label=el(ends,'div');
        el(label,'time','',date(point.at,p.zone)).dateTime=new Date(point.at*1000).toISOString();
        el(label,'span','',num(point.equity));
      }
      sub(curve,'Включает открытые позиции, пополнения и выводы с момента начала наблюдения. Разрывы показывают пропуски данных.');
    }
    const report=box(root,'Результат · '+(focus||'все монеты'));
    const filters=el(report,'div','ua-filters');
    const select=el(filters,'div','ua-periods');
    select.setAttribute('role','group');select.setAttribute('aria-label','Период отчёта');
    for(const n of [1,7,30,90]){
      const button=action(select,n===1?'24 ч':n+' дн.',()=>{period=n;open('diary',true)},period===n?'ua-go':'');
      button.setAttribute('aria-pressed',String(n===period));
    }
    const coins=el(filters,'select','ua-symbol');
    coins.setAttribute('aria-label','Монета дневника');
    coins.add(new Option('Все монеты',''));
    for(const coin of d.coins||[])coins.add(new Option(coin,coin));
    coins.value=focus;
    coins.onchange=()=>{focus=coins.value;open('diary',true)};
    const activeUsdc=d.usdc_positions?.length&&!a?.positions.length;
    const activeUsdt=a?.positions.length&&Array.isArray(d.usdc_positions)&&!d.usdc_positions.length;
    const onlyUsdc=d.journal_usdc?.stats.count&&!d.journal?.stats.count ||
      d.trading_currencies?.length===1&&d.trading_currencies[0]==='USDC'&&!d.journal?.stats.count;
    const currency=journalCurrency||(activeUsdc||(!activeUsdt&&onlyUsdc)?'USDC':'USDT');
    const currencies=el(report,'div','ua-periods ua-currencies');
    currencies.setAttribute('role','group');currencies.setAttribute('aria-label','Валюта фьючерсов');
    for(const value of ['USDT','USDC']){
      const button=action(currencies,value,()=>{journalCurrency=value;open('diary',true)},value===currency?'ua-go':'');
      button.setAttribute('aria-pressed',String(value===currency));
    }
    const r=currency==='USDC'?d.journal_usdc:d.journal;
    if(!r){
      const failed=currency==='USDC'?d.usdc_history_error:d.history_error;
      if(failed)el(report,'p','ua-danger','Не удалось загрузить историю '+currency+'-фьючерсов BingX.');
      else sub(report,'История '+currency+'-фьючерсов ещё загружается.');
      return;
    }
    renderJournal(root,report,r,currency,p,d.capabilities?.trade_review);
  }

  function renderJournal(root,report,r,currency,p,canReview){
    sub(report,date(r.since,p.zone)+' — '+date(r.updated,p.zone));
    if(r.partial)el(report,'p','ua-danger','История неполная. Показана доступная часть.');
    const empty=r.stats.count===0;
    if(empty){
      sub(report,r.partial?'В загруженной части истории нет закрытых позиций.':'За выбранный период нет закрытых позиций.');
      if(!Object.keys(r.wallet).some(key=>key!=='net'))return;
    }
    const grid=el(report,'div','ua-grid');
    stat(grid,'Итог по движениям',signed(r.wallet.net),tone(r.wallet.net));
    stat(grid,'Закрыто позиций',num(r.stats.count));
    if(!empty){
      stat(grid,'Прибыльных, %',num(r.stats.win_rate));
      stat(grid,'Просадка, '+currency,num(r.stats.drawdown));
    }
    row(report,'Комиссии',signed(r.wallet.TRADING_FEE||0));
    row(report,'Фандинг',signed(r.wallet.FUNDING_FEE||0));
    if(!focus)row(report,'Пополнения и выводы',signed(r.wallet.TRANSFER||0));
    function dailyFlows(){
      const days=details(report,'По дням');
      for(const [day,v] of Object.entries(r.days).reverse())row(days,day,signed(v),tone(v));
    }
    if(empty){
      if(Object.keys(r.days).length)dailyFlows();
      return;
    }
    row(report,'По закрытым позициям',signed(r.stats.net));
    row(report,'Убытков подряд',num(r.stats.loss_streak));
    row(report,'Средний результат',num(r.stats.expectancy));
    row(report,'Profit Factor',num(r.stats.profit_factor));
    sub(report,'Просадка по закрытым позициям. Итог денежных движений может отличаться из-за времени начислений.');
    const scenario=details(report,'Если пропускать повторные входы');
    sub(scenario,'Пропускаем входы по той же монете в течение 12 часов после убыточного закрытия. Объёмы остальных позиций сохраняются.');
    row(scenario,'Пропущено',num(r.scenario.skipped));
    row(scenario,'Из них прибыльных',num(r.stats.wins-r.scenario.wins));
    row(scenario,'Итог, '+currency,signed(r.scenario.net),tone(r.scenario.net));
    row(scenario,'Просадка, '+currency,num(r.scenario.drawdown));
    sub(scenario,'Исторический сценарий. Правила бота остаются прежними.');
    dailyFlows();
    const obs=box(root,'Наблюдения');
    sub(obs,'По подтверждённым закрытиям. Связь событий не доказывает, что одно вызвало другое.');
    for(const x of r.observations){
      const node=details(obs,x.title+' · '+x.n);
      if(x.avg!=null){
        row(node,'Среднее, '+currency,num(x.avg));row(node,'Остальные',num(x.other_avg));
        if(x.small)sub(node,'Мало данных для устойчивого вывода.');
        sub(node,'Позиции '+x.examples.map(n=>'#'+n).join(', '));
      }else row(node,'Значение',num(x.value));
    }
    if(!r.observations.length)sub(obs,'Ждём первые закрытые позиции.');
    const groups=details(obs,'По активам, времени и режимам');
    for(const [k,x] of Object.entries(r.groups))row(groups,k+' · '+x.count,signed(x.net),tone(x.net));
    const list=box(root,'Последние закрытия');
    for(const x of r.trades){
      const item=positionDetails(list,x,x.net);
      sub(item,'#'+x.id+' · '+date(x.opened,p.zone)+' — '+date(x.closed,p.zone));
      row(item,'Вход / выход',num(x.entry)+' / '+num(x.exit));
      row(item,'Рынок при входе',phases[x.phase]);
      sub(item,x.source||'Связь с сигналом не подтверждена');
      if(canReview&&x.review_ref)action(el(item,'div','ua-actions'),'Разобрать в UCB AI',()=>{
        const symbol=x.symbol||x.coin+'-'+currency;
        review={ref:x.review_ref,question:`Разбери сделку ${symbol} ${x.side}, закрытую ${date(x.closed,p.zone)}, с учётом моего риска.`};
        showView('assistant');
      });
    }
    hydrateCoinIcons(list);
  }

  let unmountChat;
  function leaveChat(){
    unmountChat?.();
    unmountChat=null;
  }

  function conversation(root,d,tradeReview){
    if(!d.settings){
      header(root,'Ассистент','UCB AI','Настройки',()=>settings(root,d));
      const start=el(root,'div','ua-ask');
      el(start,'h2','','Твой рынок и сделки');
      sub(start,'Выбери монеты и формат ответов. Подключить биржу можно позже.');
      action(el(start,'div','ua-actions'),'Включить ассистента',()=>settings(root,d),'ua-go');
      return;
    }

    const top=el(root,'div','ua-chat-head');
    el(top,'h1','','UCB AI');
    action(top,'Настройки',()=>{
      if(!d.settings.long_memory)return settings(root,d);
      configure();
      open('assistant');
    });
    const pane=el(root,'div','ua-pane');
    const dialog=el(pane,'div','ua-history');
    dialog.setAttribute('role','log');
    dialog.setAttribute('aria-label','Переписка с UCB AI');
    dialog.setAttribute('aria-relevant','additions text');
    const jump=action(pane,'↓',()=>bottom(),'ua-latest');
    jump.setAttribute('aria-label','К последнему сообщению');
    jump.hidden=true;
    const dock=el(root,'div','ua-dock');
    if(!d.online)sub(dock,'Связь с ботом восстанавливается. Обнови страницу позже.');
    else if(!d.capabilities.openai||!d.settings.external)sub(dock,d.capabilities.openai
      ?'Доступны отчёты. Для свободного диалога включи AI в настройках.'
      :'Сейчас доступны только локальные расчёты и отчёты.');
    const form=el(dock,'form','ua-compose');
    const text=el(form,'textarea');
    text.rows=1;text.maxLength=2000;text.placeholder='Напиши сообщение…';
    text.setAttribute('aria-label','Вопрос ассистенту');
    text.value=draft;
    const send=el(form,'button','ua-go','↑');
    send.type='submit';send.setAttribute('aria-label','Отправить');

    // The keyboard can resize the visual viewport without resizing the page.
    const body=document.body, viewport=window.visualViewport;
    let available=0,follow=true,pending=0;
    function bottom(){
      follow=true;dialog.scrollTop=dialog.scrollHeight;jump.hidden=true;
    }
    dialog.onscroll=()=>{
      const remaining=dialog.scrollHeight-dialog.scrollTop-dialog.clientHeight;
      follow=remaining<40;jump.hidden=follow;
    };
    function sync(){
      send.disabled=!d.online||pending>0||!text.value.trim();
    }
    function fit(){
      text.style.height='auto';
      text.style.height=text.scrollHeight+'px';
      if(follow)bottom();
    }
    function layout(){
      const height=Math.round(Math.min(window.innerHeight,viewport?.height||Infinity,tg?.viewportHeight||Infinity));
      if(document.activeElement!==text)available=height;
      const keyboard=document.activeElement===text&&height<Math.max(available,window.innerHeight)-85;
      body.classList.toggle('ua-keyboard',keyboard);
      body.classList.toggle('ua-compact',height<500);
      body.style.setProperty('--ua-height',height+'px');
      body.style.setProperty('--ua-offset',(viewport?.offsetTop||0)+'px');
      fit();
    }
    body.classList.add('ua-in-chat');
    window.addEventListener('resize',layout);
    viewport?.addEventListener('resize',layout);
    viewport?.addEventListener('scroll',layout);
    tg?.onEvent?.('viewportChanged',layout);
    text.onfocus=text.onblur=layout;
    unmountChat=()=>{
      window.removeEventListener('resize',layout);
      viewport?.removeEventListener('resize',layout);
      viewport?.removeEventListener('scroll',layout);
      tg?.offEvent?.('viewportChanged',layout);
      text.onfocus=text.onblur=null;
      body.classList.remove('ua-in-chat','ua-keyboard','ua-compact');
      body.style.removeProperty('--ua-height');body.style.removeProperty('--ua-offset');
    };

    function turn(q,a){
      dialog.querySelector('.ua-empty')?.remove();
      el(dialog,'div','ua-question',q);
      el(dialog,'div','ua-tag','UCB AI');
      return el(dialog,'div','ua-quote',a||'Готовлю ответ…');
    }
    async function answer(out,id){
      for(let i=0;i<45&&out.isConnected;i++){
        await new Promise(ok=>setTimeout(ok,1450));
        if(!out.isConnected)return;
        const result=await request('/answer/'+id);
        if(result.answer){out.textContent=result.answer;return}
      }
      out.textContent='Запрос ещё обрабатывается. Открой вкладку позже.';
    }
    async function waitForReply(out,q,id,tradeRef){
      pending++;sync();
      try{
        if(id==null){
          const request_id=crypto.randomUUID();
          const payload=tradeRef?{trade_ref:tradeRef,request_id}:{text:q,request_id};
          id=(await request(tradeRef?'/trade-review':'/ask',{method:'POST',body:JSON.stringify(payload)})).id;
        }
        await answer(out,id);
      }catch{
        if(id!=null)out.textContent='Не удалось загрузить ответ. Обнови чат.';
        else if(tradeRef)out.textContent='Не удалось отправить сделку на разбор. Открой её в дневнике и попробуй ещё раз.';
        else out.textContent='Не удалось принять вопрос. Проверь лимит и подключение. Не отправляй ключи.';
      }finally{
        pending--;sync();
        if(follow&&out.isConnected)bottom();
      }
    }
    text.oninput=()=>{draft=text.value;fit();sync()};
    text.onkeydown=e=>{
      if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing&&matchMedia('(pointer:fine)').matches){
        e.preventDefault();if(!send.disabled)form.requestSubmit();
      }
    };
    send.onpointerdown=e=>{
      if(document.activeElement===text)e.preventDefault();
    };
    form.onsubmit=e=>{
      e.preventDefault();
      const q=text.value.trim();
      if(!q||send.disabled)return;
      draft=text.value='';
      const out=turn(q);
      fit();bottom();
      waitForReply(out,q);
    };
    for(const x of d.turns){
      const out=turn(x.question,x.answer);
      if(!x.answer&&x.id)waitForReply(out,x.question,x.id);
    }
    if(tradeReview){
      const {question,ref}=tradeReview;
      waitForReply(turn(question),question,null,ref);
    }else if(!d.turns.length)el(dialog,'h2','ua-empty','Что разберём?');
    layout();sync();
  }

  async function open(name,keepFilters=false){
    leaveChat();
    const tradeReview=name==='assistant'?review:null;
    review=null;
    const id=++version, root=document.getElementById(name==='diary'?'diary':'advisor');
    const prefs=editing;editing=false;
    const filters=keepFilters&&root.querySelector('.ua-filters');
    if(!filters){
      root.replaceChildren();
      if(!initData){const demo=box(root,'UCB · личная аналитика');sub(demo,'Открой приложение из личного чата с ботом в Telegram.');return}
      sub(root,name==='diary'?'Загружаю сводку…':'Загружаю чат…');
    }else filters.setAttribute('aria-busy','true');
    try{
      const data=await request(name==='diary'?'?days='+period+'&coin='+encodeURIComponent(focus):'');
      if(id!==version||!root.classList.contains('active'))return;
      if(!data.active){period=30;focus=''}
      const top=filters&&filters.getBoundingClientRect().top;
      root.replaceChildren();
      if(prefs)settings(root,data);
      else if(name==='diary')trading(root,data);
      else conversation(root,data,tradeReview);
      const next=filters&&root.querySelector('.ua-filters');
      if(next&&root.classList.contains('active'))window.scrollBy(0,next.getBoundingClientRect().top-top);
    }catch{
      if(id!==version)return;
      root.replaceChildren();const error=box(root,'Данные пока недоступны');
      sub(error,'Проверь соединение или открой приложение заново из Telegram.');
      action(error,'Повторить',()=>{review=tradeReview;open(name)});
    }
  }
  return {open,configure,prefill,leaveChat};
})();
