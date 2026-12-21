/* No personal data or credential storage in the browser. */
window.ucbAdvisor=(()=>{
  let editing=false, version=0, draft='';
  function prefill(q){draft=q}
  let period=30, focus='';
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
    note.disabled=!memory.checked;memory.onchange=()=>{note.disabled=!memory.checked};
    el(form,'h2','ua-section','Текст и голос');
    const provider=field(form,'external','Разрешаю передавать в UCB AI мои вопросы, связанные с ними сводки, заметку и контекст беседы','check');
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
            try{await request(path,{method:'DELETE'});await open('assistant')}catch{error.textContent='Не удалось удалить данные.'}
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
    el(line,'b','',position.coin);
    el(line,'span','ua-direction',position.side);
    el(line,'span','ua-pnl '+tone(pnl),signed(pnl)+' USDT');
    return detail;
  }

  function trading(root,d){
    const p=d.settings||{};
    header(root,'Дневник','BingX · USDT','Обновить',()=>open('diary'));
    if(!d.active){
      const empty=box(root,'Подключи личную аналитику');
      sub(empty,'После разрешения UCB соберёт доступные сделки за 30 дней. Начисления и переводы учитываются отдельно.');
      action(empty,d.connected?'Настроить доступ':'Подключить BingX',()=>{
        if(d.connected){configure();showView('assistant')}else showView('settings');
      },'ua-go');return;
    }
    const a=d.portfolio;
    const account=box(root,'Открытые позиции');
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
    const r=d.journal;
    if(!r){sub(root,'История ещё не готова.');return}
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
    sub(report,date(r.since,p.zone)+' — '+date(r.updated,p.zone));
    if(r.partial)el(report,'p','ua-danger','История неполная. Показана доступная часть.');
    const grid=el(report,'div','ua-grid');
    stat(grid,'Итог по движениям',signed(r.wallet.net),tone(r.wallet.net));
    stat(grid,'Закрыто позиций',num(r.stats.count));
    stat(grid,'Прибыльных, %',num(r.stats.win_rate));
    stat(grid,'Просадка, USDT',num(r.stats.drawdown));
    row(report,'Комиссии',signed(r.wallet.TRADING_FEE||0));
    row(report,'Фандинг',signed(r.wallet.FUNDING_FEE||0));
    if(!focus)row(report,'Пополнения и выводы',signed(r.wallet.TRANSFER||0));
    row(report,'По закрытым позициям',signed(r.stats.net));
    row(report,'Убытков подряд',num(r.stats.loss_streak));
    row(report,'Средний результат',num(r.stats.expectancy));
    row(report,'Profit Factor',num(r.stats.profit_factor));
    sub(report,'Просадка по закрытым позициям. Итог денежных движений может отличаться из-за времени начислений.');
    const scenario=details(report,'Если пропускать повторные входы');
    sub(scenario,'Пропускаем входы по той же монете в течение 12 часов после убыточного закрытия. Объёмы остальных позиций сохраняются.');
    row(scenario,'Пропущено',num(r.scenario.skipped));
    row(scenario,'Из них прибыльных',num(r.stats.wins-r.scenario.wins));
    row(scenario,'Итог, USDT',signed(r.scenario.net),tone(r.scenario.net));
    row(scenario,'Просадка, USDT',num(r.scenario.drawdown));
    sub(scenario,'Исторический сценарий. Правила бота остаются прежними.');
    const days=details(report,'По дням');
    for(const [day,v] of Object.entries(r.days).reverse())row(days,day,signed(v),tone(v));
    const obs=box(root,'Наблюдения');
    sub(obs,'По подтверждённым закрытиям. Связь событий не доказывает, что одно вызвало другое.');
    for(const x of r.observations){
      const node=details(obs,x.title+' · '+x.n);
      if(x.avg!=null){
        row(node,'Среднее, USDT',num(x.avg));row(node,'Остальные',num(x.other_avg));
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
    }
    hydrateCoinIcons(list);
  }

  function conversation(root,d){
    const p=d.settings||{};
    const provider=p.external&&d.capabilities.openai;
    const favorites=watchlist(p.watch).filter(c=>Object.hasOwn(coins,c));
    header(root,'Ассистент',provider?'UCB AI · OpenAI':'UCB · локальные расчёты','Настройки',()=>settings(root,d));
    const dialog=el(root,'div');
    const ask=el(root,'div','ua-ask');
    el(ask,'h2','',d.settings?'Что разберём?':'Твой рынок и сделки');
    sub(ask,d.settings?(provider?(p.voice?'Голосовые можно отправить в Telegram.':'Голосовые сообщения можно включить в настройках.'):'Доступны отчёты по темам ниже. Свободный диалог и голос требуют OpenAI.'):'Выбери монеты и формат ответов. Подключить биржу можно позже.');
    if(!d.settings){
      action(el(ask,'div','ua-actions'),'Включить ассистента',()=>settings(root,d),'ua-go');
    }else{
      function turn(q,a,model){
        el(dialog,'div','ua-question',q);
        if(model)el(dialog,'div','ua-tag',model);
        const out=el(dialog,'div','ua-quote',a||'Готовлю ответ…');
        return out;
      }
      const past=d.turns.filter(t=>t.answer);
      if(past.length>1){
        const old=details(dialog,'Предыдущие сообщения · '+(past.length-1));
        for(const x of past.slice(0,-1)){
          el(old,'div','ua-question',x.question);el(old,'div','ua-quote',x.answer);
        }
      }
      if(past.length)turn(past.at(-1).question,past.at(-1).answer,past.at(-1).model);
      const form=el(ask,'form','ua-compose');
      const first=favorites[0]||'BTC';
      const text=el(form,'textarea');text.maxLength=2000;text.placeholder='Например, что с '+first+'?';text.setAttribute('aria-label','Вопрос ассистенту');
      const send=el(form,'button','ua-go','↑');send.type='submit';send.setAttribute('aria-label','Отправить');
      const prompts=el(ask,'div','ua-actions ua-prompts');
      if(draft){text.value=draft;draft='';requestAnimationFrame(()=>text.scrollIntoView({block:'center'}))}
      if(!d.online){send.disabled=true;sub(ask,'Связь с ботом восстанавливается. Обнови страницу позже.')}
      async function submit(q){
        if(!q||send.disabled)return;
        text.value='';send.disabled=true;
        const generation=version;
        const out=turn(q);out.setAttribute('aria-live','polite');out.scrollIntoView({block:'center'});
        try{
          const t=await request('/ask',{method:'POST',body:JSON.stringify({text:q,request_id:crypto.randomUUID()})});
          for(let i=0;i<45&&generation===version;i++){
            await new Promise(ok=>setTimeout(ok,1450));
            const result=await request('/answer/'+t.id);
            if(result.answer){
              out.textContent=result.answer;
              out.before(Object.assign(document.createElement('div'),{className:'ua-tag',textContent:result.model}));
              return;
            }
          }
          out.textContent='Запрос ещё обрабатывается. Открой вкладку позже.';
        }catch{out.textContent='Не удалось принять вопрос. Проверь лимит и подключение. Не отправляй ключи.'}
        finally{send.disabled=!d.online}
      }
      form.onsubmit=e=>{e.preventDefault();submit(text.value.trim())};
      for(const q of ['Рынок '+first,'Мой риск','Сделки за неделю','Новости','Без повторных входов 12 ч'])action(prompts,q,()=>submit(q));
    }
    const m=box(root,'Состояние рынка');
    sub(m,'День и 4 часа · последняя закрытая свеча BingX');
    const markets=Object.entries(d.market).sort(([a],[b])=>Number(favorites.includes(b))-Number(favorites.includes(a)));
    for(const [coin,x] of markets){
      const a=details(m,'');
      const line=a.querySelector('summary');line.className='ua-market';
      coinMark(line,coin);
      el(line,'b','',coin);
      el(line,'span','ua-regimes',phases[x.daily]+' / '+phases[x.h4]);
      el(line,'span',tone(x.change),signed(x.change)+'%');
      sub(a,date(x.at,p.zone)+' · '+(p.zone||'местное время'));
      row(a,'Закрытие',num(x.price));row(a,'Изменение за 24 ч',signed(x.change)+'%',tone(x.change));
      if(x.intraday){
        row(a,'1 час / 15 минут',phases[x.intraday.h1]+' / '+phases[x.intraday.m15]);
        row(a,'Закрытие 15 мин',num(x.intraday.price));
        sub(a,date(x.intraday.at,p.zone)+' · '+(p.zone||'местное время'));
      }
      row(a,'№8 · тренд 4ч',phases[x.h4]);row(a,'К2 · эффективность',phases[x.k2]);row(a,'К3 · сила',phases[x.k3]);
      row(a,'ADX / ATR',num(x.adx)+' / '+num(x.atr)+'%');
      row(a,'Диапазон 20 свечей',num(x.low)+' – '+num(x.high));
      if(x.daily!==x.h4)sub(a,'Направления на разных масштабах расходятся.');
    }
    hydrateCoinIcons(m);
    if(!markets.length)sub(m,'Свежие свечи пока недоступны.');
    const news=box(root,'Календарь и новости');
    for(const x of d.news){
      const card=el(news,'div','ua-box-link');
      const dt=x.date_only?new Date(x.time*1000).toLocaleDateString('ru-RU',{timeZone:'America/New_York'}):date(x.time,p.zone);
      sub(card,dt+' · '+x.source+(x.official?'':' · сообщение СМИ'));
      if(x.url.startsWith('https://')){
        const link=el(card,'a','',x.title);link.href=x.url;link.rel='noopener noreferrer';link.target='_blank';
      }
    }
    if(!d.news.length)sub(news,'Нет новых материалов по выбранным темам.');
    if(d.feed_errors.length)sub(news,'Недоступны '+d.feed_errors.join(', '));
  }

  async function open(name,keepFilters=false){
    const id=++version, root=document.getElementById(name==='diary'?'diary':'advisor');
    const prefs=editing;editing=false;
    const filters=keepFilters&&root.querySelector('.ua-filters');
    if(!filters){
      root.replaceChildren();
      if(!initData){const demo=box(root,'UCB · личная аналитика');sub(demo,'Открой приложение из личного чата с ботом в Telegram.');return}
      sub(root,'Загружаю сводку…');
    }else filters.setAttribute('aria-busy','true');
    try{
      const data=await request(name==='diary'?'?days='+period+'&coin='+encodeURIComponent(focus):'');
      if(id!==version)return;
      if(!data.active){period=30;focus=''}
      const top=filters&&filters.getBoundingClientRect().top;
      root.replaceChildren();
      if(prefs)settings(root,data);
      else if(name==='diary')trading(root,data);
      else conversation(root,data);
      const next=filters&&root.querySelector('.ua-filters');
      if(next&&root.classList.contains('active'))window.scrollBy(0,next.getBoundingClientRect().top-top);
    }catch{
      if(id!==version)return;
      root.replaceChildren();const error=box(root,'Данные пока недоступны');
      sub(error,'Проверь соединение или открой приложение заново из Telegram.');
      action(error,'Повторить',()=>open(name));
    }
  }
  return {open,configure,prefill};
})();
