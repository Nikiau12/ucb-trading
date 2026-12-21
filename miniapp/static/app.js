const tg = window.Telegram?.WebApp;
tg?.ready(); tg?.expand();

const translations = {
  en:{btcChart:'BITCOIN MARKET',majorTrades:'BTC, ETH AND SOL TRADES',waitingSetup:'Waiting for a 4H/1D setup',workspace:'PRIVATE WORKSPACE',hello:'Hello',marketLive:'BingX LIVE',deposit:'Deposit',riskTrade:'Risk / trade',leverage:'Leverage',access:'Access',cross:'Cross',isolated:'Isolated',scanner:'MARKET SCANNER',latestSignals:'Latest signals',viewAll:'View all',signalHistory:'Signal history',all:'All',riskProfile:'RISK PROFILE',settings:'Settings',depositUsdt:'Deposit, USDT',riskPercent:'Risk per trade, %',leverageX:'Leverage',marginMode:'Margin mode',saveSettings:'Save settings',subscription:'SUBSCRIPTION',monthlyAccess:'Monthly access',subscriptionCopy:'Automatic signals, scanner and full position plans.',paymentInstructions:'Payment instructions',overview:'Overview',signals:'Signals',trial:'Trial',signalsLeft:'signals left',active:'Active',inactive:'Inactive',entry:'Entry',stop:'Stop',confidence:'Confidence',saved:'Settings saved',paymentHelp:'Opening payment instructions in the bot...',paymentUnavailable:'Could not open the bot. Close the app and send /subscribe.',noSignals:'No signals yet',noSetupFor:'No setup for {symbol}.',currentPrice:'Current price',tp1:'TP1',tp2:'TP2',positionSize:'Position size',marginRequired:'Margin required',stopRisk:'Stop risk',backToSignals:'Back to signals',tradeSetup:'TRADE SETUP',livePrice:'LIVE PRICE',signalLevels:'SIGNAL LEVELS',executionPlan:'Execution plan',personalSizing:'PERSONAL SIZING',positionPlan:'Position plan',trialComplete:'Free trial completed',trialCompleteCopy:'You used 5 free signals. Subscribe to continue receiving new setups.',unlockSignals:'Unlock signals',marketOffline:'BingX OFFLINE',bullish:'BULLISH',bearish:'BEARISH',marketView:'MARKET VIEW',legendEntry:'Entry',legendStop:'Stop',legendTargets:'TP1 / TP2',trendLabel:'TREND',setupLabel:'SETUP',timeframeLabel:'TIMEFRAME',requestPlan:'Request a plan',payExact:'Exact amount',copyAddress:'Copy',txHash:'Transaction hash',submitHash:'Submit hash',paymentFailed:'Payment was not confirmed. Check the hash and try again.',retryPayment:'Try again',accessOpen:'Access open',accessOpenCopy:'Access is open on this screen.',listing:'Listing',copied:'Address copied',filterEmpty:'No {side} signals in this filter.',saveFailed:'Could not save settings.',settingsAccessCopy:'Access is open. You do not need to pay again.',levCapped:'Leverage was reduced to the BingX maximum for this market.',minContract:'The minimum BingX contract is too large for this risk. Do not open the trade.',sizeDisclaimer:'The bot calculates the size. You place the order.',regimeLabel:'Regime',network:'Network',flat:'Flat',regimeTrend:'Trend',regimeRange:'Range',needAccess:'Need access',openMexc:'Copy setup',copiedSetup:'Setup copied',confidenceNote:'Rules estimate, not a probability.',tf1d:'1D trend',tf4h:'4H trend',tfStruct:'4H structure',languageLabel:'Language',paymentWaiting:'Waiting for the check',paymentMismatch:'It did not match.',accessOpenUntil:'Access is open until {date}.',scannerSilent:'The scanner was silent.',lastScan:'Last scan {time}.',scanNever:'not yet',ageMinute:'m',ageHour:'h',ageDay:'d'},
  ru:{btcChart:'ГРАФИК БИТКОИНА',majorTrades:'СДЕЛКИ BTC, ETH И SOL',waitingSetup:'Ожидаем сетап 4Ч/1Д',workspace:'ЛИЧНЫЙ КАБИНЕТ',hello:'Привет',marketLive:'BingX ОНЛАЙН',deposit:'Депозит',riskTrade:'Риск / сделку',leverage:'Плечо',access:'Доступ',cross:'Кросс',isolated:'Изолированная',scanner:'СКАНЕР РЫНКА',latestSignals:'Последние сигналы',viewAll:'Все сигналы',signalHistory:'История сигналов',all:'Все',riskProfile:'РИСК-ПРОФИЛЬ',settings:'Настройки',depositUsdt:'Депозит, USDT',riskPercent:'Риск на сделку, %',leverageX:'Кредитное плечо',marginMode:'Режим маржи',saveSettings:'Сохранить',subscription:'ПОДПИСКА',monthlyAccess:'Месячный доступ',subscriptionCopy:'Автосигналы, сканер и полные торговые планы.',paymentInstructions:'Инструкция по оплате',overview:'Обзор',signals:'Сигналы',trial:'Пробный доступ',signalsLeft:'сигналов осталось',active:'Активна',inactive:'Неактивна',entry:'Вход',stop:'Стоп',confidence:'Уверенность',saved:'Настройки сохранены',paymentHelp:'Открываю инструкцию по оплате в боте...',paymentUnavailable:'Не удалось открыть бота. Закрой приложение и отправь /subscribe.',noSignals:'Сигналов пока нет',noSetupFor:'Сетапа по {symbol} сейчас нет.',currentPrice:'Цена сейчас',tp1:'TP1',tp2:'TP2',positionSize:'Объём позиции',marginRequired:'Нужно маржи',stopRisk:'Риск по стопу',backToSignals:'Назад к сигналам',tradeSetup:'ТОРГОВЫЙ СЕТАП',livePrice:'ЦЕНА ОНЛАЙН',signalLevels:'УРОВНИ СИГНАЛА',levelsTitle:'Уровни',personalSizing:'ПЕРСОНАЛЬНЫЙ РАСЧЁТ',positionPlan:'План позиции',trialComplete:'Пробный доступ завершён',trialCompleteCopy:'Ты использовал 5 бесплатных сигналов. Оформи подписку, чтобы получать новые сетапы.',unlockSignals:'Открыть доступ',marketOffline:'BingX НЕ В СЕТИ',bullish:'РОСТ',bearish:'ПАДЕНИЕ',marketView:'ОБЗОР РЫНКА',legendEntry:'Вход',legendStop:'Стоп',legendTargets:'TP1 / TP2',trendLabel:'ТРЕНД',setupLabel:'СЕТАП',timeframeLabel:'ТАЙМФРЕЙМ',requestPlan:'Запросить план',payExact:'Точная сумма',copyAddress:'Копировать',txHash:'Хеш транзакции',submitHash:'Отправить хеш',paymentFailed:'Платёж не подтверждён. Проверь хеш и повтори.',retryPayment:'Повторить',accessOpen:'Доступ открыт',accessOpenCopy:'Доступ открыт на этом экране.',listing:'Листинг',copied:'Адрес скопирован',filterEmpty:'В фильтре {side} пусто.',saveFailed:'Не удалось сохранить настройки.',settingsAccessCopy:'Доступ открыт. Повторная оплата не нужна.',levCapped:'Плечо снижено до максимума BingX для этой монеты.',minContract:'Минимальный контракт BingX слишком велик для этого риска. Сделку открывать не нужно.',sizeDisclaimer:'Бот считает размер. Ордер ставишь ты.',regimeLabel:'Режим',network:'Сеть',flat:'Флэт',regimeTrend:'Тренд',regimeRange:'Диапазон',needAccess:'Нужен доступ',openMexc:'Скопировать сетап',copiedSetup:'Сетап скопирован',confidenceNote:'Оценка правил, не вероятность.',tf1d:'Тренд 1Д',tf4h:'Тренд 4Ч',tfStruct:'Структура 4Ч',languageLabel:'Язык',paymentWaiting:'Ждём проверку',paymentMismatch:'Не сошлось.',accessOpenUntil:'Доступ открыт до {date}.',scannerSilent:'Сканер молчал.',lastScan:'Последний скан {time}.',scanNever:'ещё не было',ageMinute:'м',ageHour:'ч',ageDay:'д'},
  de:{btcChart:'BITCOIN-MARKT',majorTrades:'BTC-, ETH- UND SOL-TRADES',waitingSetup:'Warten auf ein 4H/1D-Setup',workspace:'PRIVATER ARBEITSBEREICH',hello:'Hallo',marketLive:'BingX LIVE',deposit:'Kapital',riskTrade:'Risiko / Trade',leverage:'Hebel',access:'Zugang',cross:'Cross',isolated:'Isoliert',scanner:'MARKTSCANNER',latestSignals:'Neueste Signale',viewAll:'Alle anzeigen',signalHistory:'Signalverlauf',all:'Alle',riskProfile:'RISIKOPROFIL',settings:'Einstellungen',depositUsdt:'Kapital, USDT',riskPercent:'Risiko pro Trade, %',leverageX:'Hebel',marginMode:'Margin-Modus',saveSettings:'Speichern',subscription:'ABONNEMENT',monthlyAccess:'Monatlicher Zugang',subscriptionCopy:'Automatische Signale, Scanner und vollständige Pläne.',paymentInstructions:'Zahlungsanleitung',overview:'Übersicht',signals:'Signale',trial:'Testzugang',signalsLeft:'Signale übrig',active:'Aktiv',inactive:'Inaktiv',entry:'Einstieg',stop:'Stop',confidence:'Konfidenz',saved:'Einstellungen gespeichert',paymentHelp:'Zahlungsanleitung wird im Bot geöffnet...',paymentUnavailable:'Der Bot konnte nicht geöffnet werden. Schließe die App und sende /subscribe.',noSignals:'Noch keine Signale',noSetupFor:'Kein Setup für {symbol}.',currentPrice:'Aktueller Preis',tp1:'TP1',tp2:'TP2',positionSize:'Positionsgröße',marginRequired:'Benötigte Margin',stopRisk:'Stop-Risiko',backToSignals:'Zurück zu Signalen',tradeSetup:'TRADE-SETUP',livePrice:'LIVE-PREIS',signalLevels:'SIGNALNIVEAUS',executionPlan:'Ausführungsplan',personalSizing:'PERSÖNLICHE GRÖSSE',positionPlan:'Positionsplan',trialComplete:'Testphase beendet',trialCompleteCopy:'Du hast 5 kostenlose Signale genutzt. Abonniere, um neue Setups zu erhalten.',unlockSignals:'Signale freischalten',marketOffline:'BingX OFFLINE',bullish:'STEIGEND',bearish:'FALLEND',marketView:'MARKTÜBERBLICK',legendEntry:'Einstieg',legendStop:'Stop',legendTargets:'TP1 / TP2',trendLabel:'TREND',setupLabel:'SETUP',timeframeLabel:'ZEITRAHMEN',requestPlan:'Plan anfordern',payExact:'Genauer Betrag',copyAddress:'Kopieren',txHash:'Transaktions-Hash',submitHash:'Hash senden',paymentFailed:'Zahlung nicht bestätigt. Prüfe den Hash und versuche es erneut.',retryPayment:'Erneut versuchen',accessOpen:'Zugang offen',accessOpenCopy:'Der Zugang ist auf diesem Bildschirm offen.',listing:'Listing',copied:'Adresse kopiert',filterEmpty:'Keine {side}-Signale in diesem Filter.',saveFailed:'Einstellungen konnten nicht gespeichert werden.',settingsAccessCopy:'Der Zugang ist offen. Eine erneute Zahlung ist nicht nötig.',levCapped:'Der Hebel wurde auf das BingX-Maximum für diesen Markt gesenkt.',minContract:'Der minimale BingX-Kontrakt ist für dieses Risiko zu groß. Trade nicht eröffnen.',sizeDisclaimer:'Der Bot berechnet die Größe. Die Order setzt du.',regimeLabel:'Regime',network:'Netzwerk',flat:'Seitwärts',regimeTrend:'Trend',regimeRange:'Range',needAccess:'Zugang nötig',openMexc:'Setup kopieren',copiedSetup:'Setup kopiert',confidenceNote:'Regeleinschätzung, keine Wahrscheinlichkeit.',tf1d:'Trend 1D',tf4h:'Trend 4H',tfStruct:'Struktur 4H',languageLabel:'Sprache',paymentWaiting:'Warten auf die Prüfung',paymentMismatch:'Es hat nicht gepasst.',accessOpenUntil:'Zugang offen bis {date}.',scannerSilent:'Der Scanner war still.',lastScan:'Letzter Scan {time}.',scanNever:'noch keiner',ageMinute:'m',ageHour:'h',ageDay:'T'},
  fr:{btcChart:'MARCHÉ DU BITCOIN',majorTrades:'TRADES BTC, ETH ET SOL',waitingSetup:'En attente d’un setup 4H/1J',workspace:'ESPACE PRIVÉ',hello:'Bonjour',marketLive:'BingX EN DIRECT',deposit:'Dépôt',riskTrade:'Risque / trade',leverage:'Levier',access:'Accès',cross:'Cross',isolated:'Isolée',scanner:'SCANNER DU MARCHÉ',latestSignals:'Derniers signaux',viewAll:'Tout voir',signalHistory:'Historique des signaux',all:'Tous',riskProfile:'PROFIL DE RISQUE',settings:'Paramètres',depositUsdt:'Dépôt, USDT',riskPercent:'Risque par trade, %',leverageX:'Levier',marginMode:'Mode de marge',saveSettings:'Enregistrer',subscription:'ABONNEMENT',monthlyAccess:'Accès mensuel',subscriptionCopy:'Signaux automatiques, scanner et plans complets.',paymentInstructions:'Instructions de paiement',overview:'Aperçu',signals:'Signaux',trial:'Essai',signalsLeft:'signaux restants',active:'Actif',inactive:'Inactif',entry:'Entrée',stop:'Stop',confidence:'Confiance',saved:'Paramètres enregistrés',paymentHelp:'Ouverture des instructions de paiement dans le bot...',paymentUnavailable:'Impossible d\'ouvrir le bot. Ferme l\'application et envoie /subscribe.',noSignals:'Aucun signal',noSetupFor:'Pas de setup pour {symbol}.',currentPrice:'Prix actuel',tp1:'TP1',tp2:'TP2',positionSize:'Taille de position',marginRequired:'Marge requise',stopRisk:'Risque au stop',backToSignals:'Retour aux signaux',tradeSetup:'CONFIGURATION',livePrice:'PRIX EN DIRECT',signalLevels:'NIVEAUX DU SIGNAL',executionPlan:'Plan d\'exécution',personalSizing:'TAILLE PERSONNELLE',positionPlan:'Plan de position',trialComplete:'Essai terminé',trialCompleteCopy:'Tu as utilisé 5 signaux gratuits. Abonne-toi pour continuer à recevoir de nouveaux setups.',unlockSignals:'Débloquer les signaux',marketOffline:'BingX HORS LIGNE',bullish:'HAUSSIER',bearish:'BAISSIER',marketView:'VUE DU MARCHÉ',legendEntry:'Entrée',legendStop:'Stop',legendTargets:'TP1 / TP2',trendLabel:'TENDANCE',setupLabel:'SETUP',timeframeLabel:'UNITÉ DE TEMPS',requestPlan:'Demander un plan',payExact:'Montant exact',copyAddress:'Copier',txHash:'Hash de transaction',submitHash:'Envoyer le hash',paymentFailed:'Paiement non confirmé. Vérifie le hash et réessaie.',retryPayment:'Réessayer',accessOpen:'Accès ouvert',accessOpenCopy:'L\'accès est ouvert sur cet écran.',listing:'Listing',copied:'Adresse copiée',filterEmpty:'Aucun signal {side} dans ce filtre.',saveFailed:'Impossible d\'enregistrer les paramètres.',settingsAccessCopy:'L\'accès est ouvert. Un nouveau paiement n\'est pas nécessaire.',levCapped:'Le levier a été réduit au maximum BingX de ce marché.',minContract:'Le contrat minimum BingX est trop grand pour ce risque. N\'ouvre pas le trade.',sizeDisclaimer:'Le bot calcule la taille. Tu passes l\'ordre.',regimeLabel:'Régime',network:'Réseau',flat:'Plat',regimeTrend:'Tendance',regimeRange:'Range',needAccess:'Accès requis',openMexc:'Copier le setup',copiedSetup:'Setup copié',confidenceNote:'Estimation des règles, pas une probabilité.',tf1d:'Tendance 1J',tf4h:'Tendance 4H',tfStruct:'Structure 4H',languageLabel:'Langue',paymentWaiting:'En attente de la vérification',paymentMismatch:'Ça ne correspond pas.',accessOpenUntil:'Accès ouvert jusqu\'au {date}.',scannerSilent:'Le scanner est resté silencieux.',lastScan:'Dernier scan {time}.',scanNever:'pas encore',ageMinute:'min',ageHour:'h',ageDay:'j'},
  es:{btcChart:'MERCADO DE BITCOIN',majorTrades:'OPERACIONES BTC, ETH Y SOL',waitingSetup:'Esperando un setup 4H/1D',workspace:'ESPACIO PRIVADO',hello:'Hola',marketLive:'BingX EN VIVO',deposit:'Depósito',riskTrade:'Riesgo / operación',leverage:'Apalancamiento',access:'Acceso',cross:'Cruzado',isolated:'Aislado',scanner:'ESCÁNER DE MERCADO',latestSignals:'Últimas señales',viewAll:'Ver todas',signalHistory:'Historial de señales',all:'Todas',riskProfile:'PERFIL DE RIESGO',settings:'Ajustes',depositUsdt:'Depósito, USDT',riskPercent:'Riesgo por operación, %',leverageX:'Apalancamiento',marginMode:'Modo de margen',saveSettings:'Guardar',subscription:'SUSCRIPCIÓN',monthlyAccess:'Acceso mensual',subscriptionCopy:'Señales automáticas, escáner y planes completos.',paymentInstructions:'Instrucciones de pago',overview:'Resumen',signals:'Señales',trial:'Prueba',signalsLeft:'señales restantes',active:'Activo',inactive:'Inactivo',entry:'Entrada',stop:'Stop',confidence:'Confianza',saved:'Ajustes guardados',paymentHelp:'Abriendo las instrucciones de pago en el bot...',paymentUnavailable:'No se pudo abrir el bot. Cierra la aplicación y envía /subscribe.',noSignals:'Aún no hay señales',noSetupFor:'No hay setup para {symbol}.',currentPrice:'Precio actual',tp1:'TP1',tp2:'TP2',positionSize:'Tamaño de posición',marginRequired:'Margen necesario',stopRisk:'Riesgo al stop',backToSignals:'Volver a señales',tradeSetup:'CONFIGURACIÓN',livePrice:'PRECIO EN VIVO',signalLevels:'NIVELES DE SEÑAL',executionPlan:'Plan de ejecución',personalSizing:'TAMAÑO PERSONAL',positionPlan:'Plan de posición',trialComplete:'Prueba finalizada',trialCompleteCopy:'Has usado 5 señales gratis. Suscríbete para seguir recibiendo nuevos setups.',unlockSignals:'Desbloquear señales',marketOffline:'BingX SIN CONEXIÓN',bullish:'ALCISTA',bearish:'BAJISTA',marketView:'VISTA DEL MERCADO',legendEntry:'Entrada',legendStop:'Stop',legendTargets:'TP1 / TP2',trendLabel:'TENDENCIA',setupLabel:'SETUP',timeframeLabel:'MARCO TEMPORAL',requestPlan:'Pedir un plan',payExact:'Importe exacto',copyAddress:'Copiar',txHash:'Hash de la transacción',submitHash:'Enviar hash',paymentFailed:'El pago no se confirmó. Revisa el hash e inténtalo de nuevo.',retryPayment:'Reintentar',accessOpen:'Acceso abierto',accessOpenCopy:'El acceso está abierto en esta pantalla.',listing:'Listing',copied:'Dirección copiada',filterEmpty:'No hay señales {side} en este filtro.',saveFailed:'No se pudieron guardar los ajustes.',settingsAccessCopy:'El acceso está abierto. No hace falta pagar otra vez.',levCapped:'El apalancamiento se redujo al máximo de BingX para este mercado.',minContract:'El contrato mínimo BingX es demasiado grande para este riesgo. No abras la operación.',sizeDisclaimer:'El bot calcula el tamaño. La orden la pones tú.',regimeLabel:'Régimen',network:'Red',flat:'Plano',regimeTrend:'Tendencia',regimeRange:'Rango',needAccess:'Hace falta acceso',openMexc:'Copiar el setup',copiedSetup:'Setup copiado',confidenceNote:'Estimación de reglas, no una probabilidad.',tf1d:'Tendencia 1D',tf4h:'Tendencia 4H',tfStruct:'Estructura 4H',languageLabel:'Idioma',paymentWaiting:'Esperando la comprobación',paymentMismatch:'No coincidió.',accessOpenUntil:'Acceso abierto hasta {date}.',scannerSilent:'El escáner estuvo en silencio.',lastScan:'Último escaneo {time}.',scanNever:'aún no',ageMinute:'min',ageHour:'h',ageDay:'d'}
};

Object.assign(translations.en,{tradeNumber:'Trade',signalFrom:'Signal from',statusReplaying:'Restoring history',statusWaiting:'Waiting for entry',statusActive:'Trade active',statusTp1:'TP1 reached',statusTp2:'TP2 reached',statusStopped:'Stopped',statusExpired:'Expired',actionNow:'ACTION NOW',takeHalf:'Take profit on 50% of the position',moveBreakeven:'Move the Stop on the remainder to break-even',beReference:'Break-even reference',actualEntryNote:'If your actual fill differed, use your own entry price.'});
Object.assign(translations.en,{noQualifiedSetup:'No new signals: the scanner publishes only setups that pass the 1D and 4H checks.'});
Object.assign(translations.ru,{noQualifiedSetup:'Новых сигналов нет: сканер публикует только сетапы, прошедшие проверки 1Д и 4Ч.'});
Object.assign(translations.de,{noQualifiedSetup:'Keine neuen Signale: Der Scanner veröffentlicht nur Setups, die die 1D- und 4H-Prüfungen bestehen.'});
Object.assign(translations.fr,{noQualifiedSetup:'Aucun nouveau signal : le scanner ne publie que les setups qui passent les vérifications 1J et 4H.'});
Object.assign(translations.es,{noQualifiedSetup:'No hay señales nuevas: el escáner solo publica setups que superan las comprobaciones de 1D y 4H.'});
Object.assign(translations.ru,{tradeNumber:'Сделка',signalFrom:'Сигнал от',statusReplaying:'Восстанавливаем историю',statusWaiting:'Ожидает входа',statusActive:'Сделка активна',statusTp1:'TP1 достигнут',statusTp2:'TP2 достигнут',statusStopped:'Закрыта по Stop',statusExpired:'Сигнал истёк',actionNow:'ДЕЙСТВИЕ СЕЙЧАС',takeHalf:'Зафиксируйте 50% позиции',moveBreakeven:'Перенесите Stop оставшейся позиции в безубыток',beReference:'Ориентир БУ',actualEntryNote:'Если ваша фактическая цена входа отличалась, используйте свою цену.'});
Object.assign(translations.de,{tradeNumber:'Trade',signalFrom:'Signal vom',statusReplaying:'Verlauf wird rekonstruiert',statusWaiting:'Wartet auf Einstieg',statusActive:'Trade aktiv',statusTp1:'TP1 erreicht',statusTp2:'TP2 erreicht',statusStopped:'Am Stop beendet',statusExpired:'Abgelaufen',actionNow:'JETZT HANDELN',takeHalf:'50% der Position sichern',moveBreakeven:'Stop der Restposition auf Einstand setzen',beReference:'Einstand-Referenz',actualEntryNote:'Bei abweichender Ausführung den eigenen Einstieg verwenden.'});
Object.assign(translations.fr,{tradeNumber:'Trade',signalFrom:'Signal du',statusReplaying:'Historique en cours',statusWaiting:'En attente d’entrée',statusActive:'Trade actif',statusTp1:'TP1 atteint',statusTp2:'TP2 atteint',statusStopped:'Clôturé au Stop',statusExpired:'Expiré',actionNow:'ACTION MAINTENANT',takeHalf:'Prenez vos bénéfices sur 50% de la position',moveBreakeven:'Déplacez le Stop du solde au seuil de rentabilité',beReference:'Référence du seuil',actualEntryNote:'Si votre exécution diffère, utilisez votre prix d’entrée réel.'});
Object.assign(translations.es,{tradeNumber:'Operación',signalFrom:'Señal del',statusReplaying:'Restaurando historial',statusWaiting:'Esperando entrada',statusActive:'Operación activa',statusTp1:'TP1 alcanzado',statusTp2:'TP2 alcanzado',statusStopped:'Cerrada por Stop',statusExpired:'Expirada',actionNow:'ACCIÓN AHORA',takeHalf:'Asegura el 50% de la posición',moveBreakeven:'Mueve el Stop del resto al punto de equilibrio',beReference:'Referencia de equilibrio',actualEntryNote:'Si tu ejecución fue distinta, usa tu precio de entrada real.'});
Object.assign(translations.en,{tradeClosed:'TRADE CLOSED',tradeCancelled:'The setup is cancelled. Do not re-enter it.',waitNewSignal:'Wait for a new signal. Its new entry, Stop, TP1 and TP2 will appear here.'});
Object.assign(translations.ru,{tradeClosed:'СДЕЛКА ЗАКРЫТА',tradeCancelled:'Сетап аннулирован. Не входите повторно.',waitNewSignal:'Дождитесь нового сигнала. Здесь появятся его новые вход, Stop, TP1 и TP2.'});
Object.assign(translations.de,{tradeClosed:'TRADE GESCHLOSSEN',tradeCancelled:'Das Setup ist aufgehoben. Nicht erneut einsteigen.',waitNewSignal:'Warte auf ein neues Signal. Der neue Einstieg, Stop, TP1 und TP2 erscheinen hier.'});
Object.assign(translations.fr,{tradeClosed:'TRADE CLÔTURÉ',tradeCancelled:'Le setup est annulé. Ne rentrez pas à nouveau.',waitNewSignal:'Attendez un nouveau signal. Sa nouvelle entrée, son Stop, TP1 et TP2 apparaîtront ici.'});
Object.assign(translations.es,{tradeClosed:'OPERACIÓN CERRADA',tradeCancelled:'El setup queda anulado. No vuelvas a entrar.',waitNewSignal:'Espera una nueva señal. Aquí aparecerán su nueva entrada, Stop, TP1 y TP2.'});
Object.assign(translations.en,{referralOffer:'BINGX REFERRAL OFFER',referralTitle:'Access for 10 USDT',referralCopy:'Register through our BingX link, then submit your numeric UID. BingX verifies it automatically.',registerBingx:'Register on BingX',bingxUid:'BingX UID',submitReferral:'Verify UID',referralNone:'The discount is activated after automatic verification by BingX.',referralPending:'BingX is temporarily unavailable. Your UID is waiting for manual review.',referralVerified:'Referral verified. The 10 USDT price is active.',referralRejected:'UID was not found among our team’s direct referrals. Check it and submit again.',referralUidUsed:'This BingX UID is already linked to another Telegram account.',referralInvalid:'Enter a BingX UID containing 6–20 digits.',referralFailed:'Could not submit the UID. Try again.'});
Object.assign(translations.ru,{referralOffer:'ПРЕДЛОЖЕНИЕ ДЛЯ РЕФЕРАЛОВ BINGX',referralTitle:'Доступ за 10 USDT',referralCopy:'Зарегистрируйтесь по нашей ссылке BingX и отправьте цифровой UID. BingX проверит его автоматически.',registerBingx:'Регистрация на BingX',bingxUid:'BingX UID',submitReferral:'Проверить UID',referralNone:'Скидка включится после автоматической проверки BingX.',referralPending:'BingX временно недоступен. UID ожидает ручной проверки.',referralVerified:'Реферал подтверждён. Цена 10 USDT активна.',referralRejected:'UID не найден среди прямых рефералов нашей команды. Проверьте его и отправьте ещё раз.',referralUidUsed:'Этот BingX UID уже привязан к другому Telegram-аккаунту.',referralInvalid:'Введите BingX UID из 6–20 цифр.',referralFailed:'Не удалось отправить UID. Попробуйте ещё раз.'});
Object.assign(translations.de,{referralOffer:'BINGX-EMPFEHLUNG',referralTitle:'Zugang für 10 USDT',referralCopy:'Registriere dich über unseren BingX-Link und sende deine numerische UID. BingX prüft sie automatisch.',registerBingx:'Bei BingX registrieren',bingxUid:'BingX UID',submitReferral:'UID prüfen',referralNone:'Der Rabatt wird nach der automatischen BingX-Prüfung aktiviert.',referralPending:'BingX ist vorübergehend nicht verfügbar. Die UID wartet auf manuelle Prüfung.',referralVerified:'Empfehlung bestätigt. Der Preis von 10 USDT ist aktiv.',referralRejected:'Die UID wurde nicht unter den direkten Empfehlungen unseres Teams gefunden.',referralUidUsed:'Diese BingX UID ist bereits mit einem anderen Telegram-Konto verknüpft.',referralInvalid:'Gib eine BingX UID mit 6–20 Ziffern ein.',referralFailed:'UID konnte nicht gesendet werden.'});
Object.assign(translations.fr,{referralOffer:'OFFRE DE PARRAINAGE BINGX',referralTitle:'Accès pour 10 USDT',referralCopy:'Inscris-toi via notre lien BingX et envoie ton UID numérique. BingX le vérifiera automatiquement.',registerBingx:'S’inscrire sur BingX',bingxUid:'UID BingX',submitReferral:'Vérifier l’UID',referralNone:'La remise sera activée après vérification automatique par BingX.',referralPending:'BingX est temporairement indisponible. L’UID attend une vérification manuelle.',referralVerified:'Parrainage vérifié. Le tarif de 10 USDT est actif.',referralRejected:'L’UID ne figure pas parmi les filleuls directs de notre équipe.',referralUidUsed:'Cet UID BingX est déjà lié à un autre compte Telegram.',referralInvalid:'Saisis un UID BingX de 6 à 20 chiffres.',referralFailed:'Impossible d’envoyer l’UID.'});
Object.assign(translations.es,{referralOffer:'OFERTA PARA REFERIDOS DE BINGX',referralTitle:'Acceso por 10 USDT',referralCopy:'Regístrate mediante nuestro enlace de BingX y envía tu UID numérico. BingX lo verificará automáticamente.',registerBingx:'Registrarse en BingX',bingxUid:'UID de BingX',submitReferral:'Verificar UID',referralNone:'El descuento se activará tras la verificación automática de BingX.',referralPending:'BingX no está disponible temporalmente. El UID espera una revisión manual.',referralVerified:'Referido verificado. El precio de 10 USDT está activo.',referralRejected:'El UID no aparece entre los referidos directos de nuestro equipo.',referralUidUsed:'Este UID de BingX ya está vinculado a otra cuenta de Telegram.',referralInvalid:'Introduce un UID de BingX de 6–20 dígitos.',referralFailed:'No se pudo enviar el UID.'});
Object.assign(translations.en,{referralExpired:'Your previous referral verification expired with the subscription. Enter your BingX UID again to recheck eligibility for the 10 USDT price.'});
Object.assign(translations.ru,{referralExpired:'Срок предыдущей проверки реферала закончился вместе с подпиской. Введите BingX UID заново, чтобы снова проверить право на цену 10 USDT.'});
Object.assign(translations.de,{referralExpired:'Die vorherige Empfehlungsprüfung ist mit dem Abonnement abgelaufen. Gib deine BingX UID erneut ein, um den Preis von 10 USDT neu zu prüfen.'});
Object.assign(translations.fr,{referralExpired:'La vérification précédente a expiré avec l’abonnement. Saisis à nouveau ton UID BingX pour revérifier le tarif de 10 USDT.'});
Object.assign(translations.es,{referralExpired:'La verificación anterior caducó con la suscripción. Introduce de nuevo tu UID de BingX para volver a comprobar el precio de 10 USDT.'});
Object.assign(translations.en,{tp1Profit:'TP1 profit · 50%',tp2Profit:'TP2 profit · 50%',totalProfit:'Total at TP2',sizeDisclaimer:'The bot calculates the size. Profit is estimated before fees and slippage. You place the order.'});
Object.assign(translations.ru,{tp1Profit:'Прибыль TP1 · 50%',tp2Profit:'Прибыль TP2 · 50%',totalProfit:'Итого при TP2',sizeDisclaimer:'Бот считает размер. Прибыль указана до комиссий и проскальзывания. Ордер ставишь ты.'});
Object.assign(translations.de,{tp1Profit:'TP1-Gewinn · 50%',tp2Profit:'TP2-Gewinn · 50%',totalProfit:'Gesamt bei TP2',sizeDisclaimer:'Der Bot berechnet die Größe. Der Gewinn ist vor Gebühren und Slippage geschätzt. Du setzt die Order.'});
Object.assign(translations.fr,{tp1Profit:'Gain TP1 · 50 %',tp2Profit:'Gain TP2 · 50 %',totalProfit:'Total à TP2',sizeDisclaimer:'Le bot calcule la taille. Le gain est estimé avant frais et slippage. Tu passes l’ordre.'});
Object.assign(translations.es,{tp1Profit:'Ganancia TP1 · 50 %',tp2Profit:'Ganancia TP2 · 50 %',totalProfit:'Total en TP2',sizeDisclaimer:'El bot calcula el tamaño. La ganancia se estima antes de comisiones y deslizamiento. Tú colocas la orden.'});
Object.assign(translations.en,{statusCancelledBeforeEntry:'Cancelled before entry',signalCancelled:'SIGNAL CANCELLED',entryWasNotReached:'The entry level was not reached',tp1ReachedFirst:'Price reached TP1 before entry',cancelledWaitNew:'Do not enter this setup. Wait for a new signal.'});
Object.assign(translations.ru,{statusCancelledBeforeEntry:'Аннулирована до входа',signalCancelled:'СИГНАЛ АННУЛИРОВАН',entryWasNotReached:'Точка входа не была достигнута',tp1ReachedFirst:'Цена достигла TP1 раньше входа',cancelledWaitNew:'Не входите в этот сетап. Дождитесь нового сигнала.'});
Object.assign(translations.de,{statusCancelledBeforeEntry:'Vor Einstieg aufgehoben',signalCancelled:'SIGNAL AUFGEHOBEN',entryWasNotReached:'Der Einstieg wurde nicht erreicht',tp1ReachedFirst:'Der Preis erreichte TP1 vor dem Einstieg',cancelledWaitNew:'Nicht in dieses Setup einsteigen. Warte auf ein neues Signal.'});
Object.assign(translations.fr,{statusCancelledBeforeEntry:'Annulé avant l’entrée',signalCancelled:'SIGNAL ANNULÉ',entryWasNotReached:'Le niveau d’entrée n’a pas été atteint',tp1ReachedFirst:'Le prix a atteint TP1 avant l’entrée',cancelledWaitNew:'N’entrez pas sur ce setup. Attendez un nouveau signal.'});
Object.assign(translations.es,{statusCancelledBeforeEntry:'Anulada antes de la entrada',signalCancelled:'SEÑAL ANULADA',entryWasNotReached:'No se alcanzó el nivel de entrada',tp1ReachedFirst:'El precio alcanzó TP1 antes de la entrada',cancelledWaitNew:'No entres en este setup. Espera una nueva señal.'});
// Lifecycle events describe market prices, not orders placed by this user.
// Only explicit per-user tracking represents a personal trading decision.
const signalLifecycleCopy={
  en:{majorTrades:'BTC, ETH AND SOL SIGNALS',tradeNumber:'Signal',signalFrom:'Published',signalHistoryNote:'These are market signals, not your personal trades. You decide whether to enter.',statusWaiting:'Waiting for entry level',statusActive:'Signal entry reached',statusTp1:'Price reached TP1',statusTp2:'Price reached TP2',statusStopped:'Price reached Stop',statusExpired:'Signal expired',statusCancelledBeforeEntry:'Signal no longer valid',signalCancelled:'SIGNAL NO LONGER VALID',tradeClosed:'SIGNAL FINISHED',tradeCancelled:'The previous signal levels no longer apply.',entryWasNotReached:'Signal entry was not confirmed',tp1ReachedFirst:'Price reached TP1 before confirmed entry',cancelledWaitNew:'Do not use these levels. Wait for a new signal.'},
  ru:{majorTrades:'СИГНАЛЫ BTC, ETH И SOL',tradeNumber:'Сигнал',signalFrom:'Опубликован',signalHistoryNote:'Здесь история сигналов рынка, а не ваших личных сделок. Вход решаете вы.',statusWaiting:'Ожидает уровня входа',statusActive:'Цена достигла входа',statusTp1:'Цена достигла TP1',statusTp2:'Цена достигла TP2',statusStopped:'Цена достигла Stop',statusExpired:'Срок сигнала истёк',statusCancelledBeforeEntry:'Сигнал неактуален',signalCancelled:'СИГНАЛ НЕАКТУАЛЕН',tradeClosed:'СИГНАЛ ЗАВЕРШЁН',tradeCancelled:'Прежние уровни сигнала больше не действуют.',entryWasNotReached:'Вход по сигналу не подтверждён',tp1ReachedFirst:'Цена достигла TP1 раньше подтверждённого входа',cancelledWaitNew:'Не используйте прежние уровни. Дождитесь нового сигнала.'},
  de:{majorTrades:'BTC-, ETH- UND SOL-SIGNALE',tradeNumber:'Signal',signalFrom:'Veröffentlicht',signalHistoryNote:'Dies sind Marktsignale, keine persönlichen Trades. Du entscheidest über den Einstieg.',statusWaiting:'Wartet auf Einstiegsniveau',statusActive:'Signal-Einstieg erreicht',statusTp1:'Preis erreichte TP1',statusTp2:'Preis erreichte TP2',statusStopped:'Preis erreichte Stop',statusExpired:'Signal abgelaufen',statusCancelledBeforeEntry:'Signal nicht mehr gültig',signalCancelled:'SIGNAL NICHT MEHR GÜLTIG',tradeClosed:'SIGNAL BEENDET',tradeCancelled:'Die bisherigen Signalniveaus gelten nicht mehr.',entryWasNotReached:'Signal-Einstieg nicht bestätigt',tp1ReachedFirst:'Preis erreichte TP1 vor bestätigtem Einstieg',cancelledWaitNew:'Diese Niveaus nicht verwenden. Warte auf ein neues Signal.'},
  fr:{majorTrades:'SIGNAUX BTC, ETH ET SOL',tradeNumber:'Signal',signalFrom:'Publié le',signalHistoryNote:'Ce sont des signaux de marché, pas vos trades personnels. Vous décidez de l’entrée.',statusWaiting:'En attente du niveau d’entrée',statusActive:'Entrée du signal atteinte',statusTp1:'Prix au niveau TP1',statusTp2:'Prix au niveau TP2',statusStopped:'Prix au niveau Stop',statusExpired:'Signal expiré',statusCancelledBeforeEntry:'Signal non valable',signalCancelled:'SIGNAL NON VALABLE',tradeClosed:'SIGNAL TERMINÉ',tradeCancelled:'Les anciens niveaux du signal ne sont plus valables.',entryWasNotReached:'Entrée du signal non confirmée',tp1ReachedFirst:'Prix au TP1 avant entrée confirmée',cancelledWaitNew:'N’utilisez pas ces niveaux. Attendez un nouveau signal.'},
  es:{majorTrades:'SEÑALES BTC, ETH Y SOL',tradeNumber:'Señal',signalFrom:'Publicada el',signalHistoryNote:'Son señales del mercado, no tus operaciones personales. Tú decides si entras.',statusWaiting:'Esperando nivel de entrada',statusActive:'Entrada de señal alcanzada',statusTp1:'Precio alcanzó TP1',statusTp2:'Precio alcanzó TP2',statusStopped:'Precio alcanzó Stop',statusExpired:'Señal vencida',statusCancelledBeforeEntry:'Señal ya no válida',signalCancelled:'SEÑAL YA NO VÁLIDA',tradeClosed:'SEÑAL FINALIZADA',tradeCancelled:'Los niveles anteriores de la señal ya no son válidos.',entryWasNotReached:'Entrada de señal no confirmada',tp1ReachedFirst:'Precio alcanzó TP1 antes de entrada confirmada',cancelledWaitNew:'No uses estos niveles. Espera una nueva señal.'},
};
for(const [lang,copy] of Object.entries(signalLifecycleCopy))Object.assign(translations[lang],copy);
const personalSignalStatusCopy={
  en:['Entered trade','Exited trade'],
  ru:['Вошёл в сделку','Вышел из сделки'],
  de:['Trade eröffnet','Trade beendet'],
  fr:['Entré en position','Sorti de la position'],
  es:['Entré en la operación','Salí de la operación'],
};
for(const [lang,labels] of Object.entries(personalSignalStatusCopy))Object.assign(translations[lang],{listEntered:labels[0],listExited:labels[1]});

Object.assign(translations.en,{chartHistorical:'historical',chartPriceMismatch:'Signal levels do not match BingX candles'});
Object.assign(translations.ru,{chartHistorical:'история',chartPriceMismatch:'Уровни сигнала не совпадают со свечами BingX'});
Object.assign(translations.de,{chartHistorical:'historisch',chartPriceMismatch:'Signalniveaus passen nicht zu BingX-Kerzen'});
Object.assign(translations.fr,{chartHistorical:'historique',chartPriceMismatch:'Les niveaux ne correspondent pas aux bougies BingX'});
Object.assign(translations.es,{chartHistorical:'histórico',chartPriceMismatch:'Los niveles no coinciden con las velas de BingX'});

const taglines={
  en:'Setups, risk and execution — one screen.',
  ru:'Сетапы и риск — на одном экране.',
  de:'Setups, Risiko und Ausführung — auf einem Bildschirm.',
  fr:'Setups, risque et exécution — sur un seul écran.',
  es:'Setups, riesgo y ejecución — en una sola pantalla.'
};

const brandCredits={
  en:'Mini App developed by YO!BIG Digital Bureau',
  ru:'Mini App разработано диджитал бюро YO!BIG',
  de:'Mini App entwickelt vom Digitalbüro YO!BIG',
  fr:'Mini App développée par le bureau digital YO!BIG',
  es:'Mini App desarrollada por el estudio digital YO!BIG'
};
for(const [lang,credit] of Object.entries(brandCredits))translations[lang].brandCredit=credit;

const groupFilterCopy={
  en:{coinGroup:'Coin group',allGroups:'All groups',resetFilters:'Reset filters',groupFilterNote:'Filters only change this list, not bot notifications.',filteredSignalCount:'Showing {shown} of {total} loaded signals',noMatchingSignals:'No signals match these filters.'},
  ru:{coinGroup:'Группа монет',allGroups:'Все группы',resetFilters:'Сбросить фильтры',groupFilterNote:'Фильтры меняют только список, не уведомления бота.',filteredSignalCount:'Показано {shown} из {total} загруженных сигналов',noMatchingSignals:'По выбранным фильтрам сигналов нет.'},
  de:{coinGroup:'Coin-Gruppe',allGroups:'Alle Gruppen',resetFilters:'Filter zurücksetzen',groupFilterNote:'Filter ändern nur diese Liste, nicht die Bot-Benachrichtigungen.',filteredSignalCount:'{shown} von {total} geladenen Signalen angezeigt',noMatchingSignals:'Keine Signale für diese Filter.'},
  fr:{coinGroup:'Groupe de monnaies',allGroups:'Tous les groupes',resetFilters:'Réinitialiser les filtres',groupFilterNote:'Les filtres modifient uniquement cette liste, pas les notifications du bot.',filteredSignalCount:'{shown} signaux affichés sur {total} chargés',noMatchingSignals:'Aucun signal ne correspond à ces filtres.'},
  es:{coinGroup:'Grupo de monedas',allGroups:'Todos los grupos',resetFilters:'Restablecer filtros',groupFilterNote:'Los filtros solo cambian esta lista, no las notificaciones del bot.',filteredSignalCount:'Mostrando {shown} de {total} señales cargadas',noMatchingSignals:'No hay señales con estos filtros.'}
};
for(const [lang,copy] of Object.entries(groupFilterCopy))Object.assign(translations[lang],copy);

const personalCopy={"en": {"coinGroups": "Coin groups", "groupFilterNote": "Selected groups apply to signals and bot notifications.", "bingxAccount": "BingX futures account", "accountHelp": "Connect a key with read access to your futures balance, positions and orders.", "connectAccount": "Connect BingX", "disconnectAccount": "Disconnect", "accountConnected": "Connected", "accountDisconnected": "Not connected", "accountFailed": "Could not connect BingX. Check the keys and read permissions.", "balanceUnavailable": "BingX balance unavailable. Position calculation is paused.", "enterTrade": "I’m in the trade", "exitTrade": "I’ve exited", "trackingOn": "Trade updates are enabled.", "trackingOff": "Trade updates stopped.", "trackingFailed": "Could not change tracking. Open a current signal and try again.", "orderLinked": "TP1 order linked to BingX.", "orderFilled": "TP1 execution confirmed by BingX.", "orderUnverified": "Price updates enabled; a matching TP1 order has not yet been linked."}, "ru": {"coinGroups": "Группы монет", "groupFilterNote": "Выбранные группы применяются к сигналам и уведомлениям бота.", "bingxAccount": "Фьючерсный аккаунт BingX", "accountHelp": "Подключите ключ с доступом на чтение фьючерсного баланса, позиций и ордеров.", "connectAccount": "Подключить BingX", "disconnectAccount": "Отключить", "accountConnected": "Подключён", "accountDisconnected": "Не подключён", "accountFailed": "Не удалось подключить BingX. Проверьте ключи и разрешения на чтение.", "balanceUnavailable": "Баланс BingX недоступен. Расчёт позиции приостановлен.", "enterTrade": "Я в сделке", "exitTrade": "Я вышел", "trackingOn": "Сопровождение сделки включено.", "trackingOff": "Сопровождение сделки прекращено.", "trackingFailed": "Не удалось изменить сопровождение. Откройте актуальный сигнал и попробуйте снова.", "orderLinked": "Ордер TP1 связан с BingX.", "orderFilled": "Исполнение TP1 подтверждено BingX.", "orderUnverified": "Обновления по цене включены; соответствующий ордер TP1 ещё не связан."}, "de": {"coinGroups": "Coin-Gruppen", "groupFilterNote": "Ausgewählte Gruppen gelten für Signale und Bot-Benachrichtigungen.", "bingxAccount": "BingX-Futures-Konto", "accountHelp": "Verbinde einen Schlüssel mit Lesezugriff auf Futures-Guthaben, Positionen und Orders.", "connectAccount": "BingX verbinden", "disconnectAccount": "Trennen", "accountConnected": "Verbunden", "accountDisconnected": "Nicht verbunden", "accountFailed": "BingX konnte nicht verbunden werden. Prüfe Schlüssel und Leserechte.", "balanceUnavailable": "BingX-Guthaben nicht verfügbar. Positionsberechnung pausiert.", "enterTrade": "Ich bin im Trade", "exitTrade": "Ich bin ausgestiegen", "trackingOn": "Trade-Updates sind aktiviert.", "trackingOff": "Trade-Updates beendet.", "trackingFailed": "Tracking konnte nicht geändert werden. Öffne ein aktuelles Signal.", "orderLinked": "TP1-Order mit BingX verknüpft.", "orderFilled": "TP1-Ausführung durch BingX bestätigt.", "orderUnverified": "Preis-Updates aktiviert; eine passende TP1-Order ist noch nicht verknüpft."}, "fr": {"coinGroups": "Groupes de monnaies", "groupFilterNote": "Les groupes sélectionnés s’appliquent aux signaux et aux notifications du bot.", "bingxAccount": "Compte futures BingX", "accountHelp": "Connectez une clé avec accès en lecture au solde futures, aux positions et aux ordres.", "connectAccount": "Connecter BingX", "disconnectAccount": "Déconnecter", "accountConnected": "Connecté", "accountDisconnected": "Non connecté", "accountFailed": "Connexion BingX impossible. Vérifiez les clés et les droits de lecture.", "balanceUnavailable": "Solde BingX indisponible. Calcul de position suspendu.", "enterTrade": "Je suis en position", "exitTrade": "Je suis sorti", "trackingOn": "Suivi du trade activé.", "trackingOff": "Suivi du trade arrêté.", "trackingFailed": "Impossible de modifier le suivi. Ouvrez un signal actuel.", "orderLinked": "Ordre TP1 associé à BingX.", "orderFilled": "Exécution de TP1 confirmée par BingX.", "orderUnverified": "Suivi des prix activé ; aucun ordre TP1 correspondant n’est encore associé."}, "es": {"coinGroups": "Grupos de monedas", "groupFilterNote": "Los grupos seleccionados se aplican a señales y notificaciones del bot.", "bingxAccount": "Cuenta de futuros BingX", "accountHelp": "Conecta una clave con acceso de lectura al saldo de futuros, posiciones y órdenes.", "connectAccount": "Conectar BingX", "disconnectAccount": "Desconectar", "accountConnected": "Conectada", "accountDisconnected": "No conectada", "accountFailed": "No se pudo conectar BingX. Revisa las claves y los permisos de lectura.", "balanceUnavailable": "Saldo BingX no disponible. Cálculo de posición pausado.", "enterTrade": "Estoy en la operación", "exitTrade": "He salido", "trackingOn": "Seguimiento activado.", "trackingOff": "Seguimiento detenido.", "trackingFailed": "No se pudo cambiar el seguimiento. Abre una señal actual.", "orderLinked": "Orden TP1 vinculada a BingX.", "orderFilled": "Ejecución de TP1 confirmada por BingX.", "orderUnverified": "Seguimiento de precios activado; aún no hay una orden TP1 vinculada."}};
for(const [lang,copy] of Object.entries(personalCopy))Object.assign(translations[lang],copy);
const accountCopy={
  "en": {
    "sizingRefreshPending": "Waiting for an updated position calculation.",
    "settings": "Account",
    "saveSettings": "Save changes",
    "saved": "Changes saved",
    "futuresBalance": "BingX futures balance",
    "manualBalance": "Calculation deposit",
    "manualDeposit": "Calculation deposit, USDT",
    "manualBalanceNote": "Entered manually. Connect BingX to use your actual futures balance.",
    "syncedBalanceNote": "Updated from your BingX USDT futures account.",
    "emptyBalanceNote": "Your futures balance is zero. Position sizing will be available when the balance is positive.",
    "refreshBalance": "Refresh balance",
    "refreshingBalance": "Refreshing…",
    "balanceUpdated": "Updated {time}",
    "manageConnection": "Manage BingX connection",
    "tradePreferences": "Trading parameters",
    "tradePreferencesNote": "Used to calculate new trade plans. Set the order parameters on BingX when entering a trade.",
    "riskAmount": "Risk budget: {amount} USDT",
    "riskAmountUnavailable": "A current balance is needed to calculate risk in USDT.",
    "appPreferences": "Preferences",
    "chooseGroups": "Choose groups",
    "selectedGroupCount": "Selected: {count}",
    "noGroupsSelected": "No groups selected",
    "unsavedChanges": "You have unsaved changes",
    "discardChanges": "Cancel changes",
    "balanceLoaded": "Balance updated",
    "settingsSavedFeedPending": "Changes saved. Signals will refresh automatically.",
    "connectingAccount": "Connecting…"
  },
  "ru": {
    "sizingRefreshPending": "Ожидается обновлённый расчёт позиции.",
    "settings": "Аккаунт",
    "saveSettings": "Сохранить изменения",
    "saved": "Изменения сохранены",
    "futuresBalance": "Баланс фьючерсов BingX",
    "manualBalance": "Расчётный депозит",
    "manualDeposit": "Расчётный депозит, USDT",
    "manualBalanceNote": "Указан вручную. Подключите BingX, чтобы использовать фактический баланс фьючерсов.",
    "syncedBalanceNote": "Обновляется из вашего USDT-фьючерсного аккаунта BingX.",
    "emptyBalanceNote": "На фьючерсном счёте пока нулевой баланс. Расчёт позиции появится при положительном балансе.",
    "refreshBalance": "Обновить баланс",
    "refreshingBalance": "Обновляем…",
    "balanceUpdated": "Обновлён {time}",
    "manageConnection": "Управление подключением BingX",
    "tradePreferences": "Параметры торговли",
    "tradePreferencesNote": "Используются для расчёта новых сделок. Параметры ордера задаются на BingX при входе в сделку.",
    "riskAmount": "Лимит риска: {amount} USDT",
    "riskAmountUnavailable": "Для расчёта риска в USDT нужен актуальный баланс.",
    "appPreferences": "Предпочтения",
    "chooseGroups": "Выбрать группы",
    "selectedGroupCount": "Выбрано: {count}",
    "noGroupsSelected": "Группы не выбраны",
    "unsavedChanges": "Есть несохранённые изменения",
    "discardChanges": "Отменить изменения",
    "balanceLoaded": "Баланс обновлён",
    "settingsSavedFeedPending": "Изменения сохранены. Сигналы обновятся автоматически.",
    "connectingAccount": "Подключаем…"
  },
  "de": {
    "sizingRefreshPending": "Eine aktualisierte Positionsberechnung wird erwartet.",
    "settings": "Konto",
    "saveSettings": "Änderungen speichern",
    "saved": "Änderungen gespeichert",
    "futuresBalance": "BingX-Futures-Guthaben",
    "manualBalance": "Berechnungskapital",
    "manualDeposit": "Berechnungskapital, USDT",
    "manualBalanceNote": "Manuell eingegeben. Verbinde BingX für dein tatsächliches Futures-Guthaben.",
    "syncedBalanceNote": "Wird aus deinem BingX-USDT-Futures-Konto aktualisiert.",
    "emptyBalanceNote": "Dein Futures-Guthaben ist null. Die Positionsberechnung ist bei positivem Guthaben verfügbar.",
    "refreshBalance": "Guthaben aktualisieren",
    "refreshingBalance": "Wird aktualisiert…",
    "balanceUpdated": "Aktualisiert: {time}",
    "manageConnection": "BingX-Verbindung verwalten",
    "tradePreferences": "Handelsparameter",
    "tradePreferencesNote": "Für die Berechnung neuer Trade-Pläne. Orderparameter beim Einstieg auf BingX einstellen.",
    "riskAmount": "Risikobudget: {amount} USDT",
    "riskAmountUnavailable": "Für das Risiko in USDT wird ein aktuelles Guthaben benötigt.",
    "appPreferences": "Präferenzen",
    "chooseGroups": "Gruppen wählen",
    "selectedGroupCount": "Ausgewählt: {count}",
    "noGroupsSelected": "Keine Gruppen ausgewählt",
    "unsavedChanges": "Nicht gespeicherte Änderungen",
    "discardChanges": "Änderungen verwerfen",
    "balanceLoaded": "Guthaben aktualisiert",
    "settingsSavedFeedPending": "Änderungen gespeichert. Signale werden automatisch aktualisiert.",
    "connectingAccount": "Verbindung wird hergestellt…"
  },
  "fr": {
    "sizingRefreshPending": "En attente du calcul de position actualisé.",
    "settings": "Compte",
    "saveSettings": "Enregistrer les modifications",
    "saved": "Modifications enregistrées",
    "futuresBalance": "Solde futures BingX",
    "manualBalance": "Capital de calcul",
    "manualDeposit": "Capital de calcul, USDT",
    "manualBalanceNote": "Saisi manuellement. Connectez BingX pour utiliser votre solde futures réel.",
    "syncedBalanceNote": "Actualisé depuis votre compte futures USDT BingX.",
    "emptyBalanceNote": "Votre solde futures est nul. Le calcul de position sera disponible avec un solde positif.",
    "refreshBalance": "Actualiser le solde",
    "refreshingBalance": "Actualisation…",
    "balanceUpdated": "Actualisé : {time}",
    "manageConnection": "Gérer la connexion BingX",
    "tradePreferences": "Paramètres de trading",
    "tradePreferencesNote": "Pour calculer les nouveaux plans. Réglez les paramètres de l’ordre sur BingX à l’entrée en position.",
    "riskAmount": "Budget de risque : {amount} USDT",
    "riskAmountUnavailable": "Un solde actuel est nécessaire pour calculer le risque en USDT.",
    "appPreferences": "Préférences",
    "chooseGroups": "Choisir les groupes",
    "selectedGroupCount": "Sélectionnés : {count}",
    "noGroupsSelected": "Aucun groupe sélectionné",
    "unsavedChanges": "Modifications non enregistrées",
    "discardChanges": "Annuler les modifications",
    "balanceLoaded": "Solde actualisé",
    "settingsSavedFeedPending": "Modifications enregistrées. Les signaux seront actualisés automatiquement.",
    "connectingAccount": "Connexion…"
  },
  "es": {
    "sizingRefreshPending": "Esperando el cálculo de posición actualizado.",
    "settings": "Cuenta",
    "saveSettings": "Guardar cambios",
    "saved": "Cambios guardados",
    "futuresBalance": "Saldo de futuros BingX",
    "manualBalance": "Capital de cálculo",
    "manualDeposit": "Capital de cálculo, USDT",
    "manualBalanceNote": "Introducido manualmente. Conecta BingX para usar tu saldo real de futuros.",
    "syncedBalanceNote": "Actualizado desde tu cuenta de futuros USDT de BingX.",
    "emptyBalanceNote": "Tu saldo de futuros es cero. El cálculo de posición estará disponible con un saldo positivo.",
    "refreshBalance": "Actualizar saldo",
    "refreshingBalance": "Actualizando…",
    "balanceUpdated": "Actualizado: {time}",
    "manageConnection": "Gestionar conexión BingX",
    "tradePreferences": "Parámetros de trading",
    "tradePreferencesNote": "Para calcular nuevos planes. Configura los parámetros de la orden en BingX al entrar.",
    "riskAmount": "Presupuesto de riesgo: {amount} USDT",
    "riskAmountUnavailable": "Se necesita un saldo actual para calcular el riesgo en USDT.",
    "appPreferences": "Preferencias",
    "chooseGroups": "Elegir grupos",
    "selectedGroupCount": "Seleccionados: {count}",
    "noGroupsSelected": "Ningún grupo seleccionado",
    "unsavedChanges": "Tienes cambios sin guardar",
    "discardChanges": "Cancelar cambios",
    "balanceLoaded": "Saldo actualizado",
    "settingsSavedFeedPending": "Cambios guardados. Las señales se actualizarán automáticamente.",
    "connectingAccount": "Conectando…"
  }
};
for(const [lang,copy] of Object.entries(accountCopy))Object.assign(translations[lang],copy);
const demoCopy={
  en:['Virtual balance · read only','Separate from your live account and position calculations.',
      'Use a separate read-only key for VST. Do not enter your live account key.',
      'Connect BingX Demo','Manage BingX Demo','Disconnect Demo','Could not connect BingX Demo.',
      'Could not refresh. Showing the last confirmed balance.','Demo balance unavailable.'],
  ru:['Виртуальный баланс · только чтение','Не связан с реальным счётом и не используется для расчёта позиций.',
      'Используй отдельный ключ для VST только на чтение. Не вводи ключ реального счёта.',
      'Подключить BingX Demo','Управление BingX Demo','Отключить демосчёт','Не удалось подключить BingX Demo.',
      'Не удалось обновить. Показан последний подтверждённый баланс.','Демо-баланс недоступен.'],
  de:['Virtuelles Guthaben · nur Lesezugriff','Getrennt vom Live-Konto und der Positionsberechnung.',
      'Verwende einen separaten VST-Schlüssel mit Lesezugriff. Gib keinen Live-Schlüssel ein.',
      'BingX Demo verbinden','BingX Demo verwalten','Demo trennen','BingX Demo konnte nicht verbunden werden.',
      'Aktualisierung fehlgeschlagen. Letztes bestätigtes Guthaben.','Demo-Guthaben nicht verfügbar.'],
  fr:['Solde virtuel · lecture seule','Séparé du compte réel et du calcul des positions.',
      'Utilisez une clé VST distincte en lecture seule. Ne saisissez pas la clé du compte réel.',
      'Connecter BingX Demo','Gérer BingX Demo','Déconnecter la démo','Impossible de connecter BingX Demo.',
      'Actualisation impossible. Dernier solde confirmé affiché.','Solde démo indisponible.'],
  es:['Saldo virtual · solo lectura','Separado de la cuenta real y del cálculo de posiciones.',
      'Usa una clave VST independiente de solo lectura. No introduzcas la clave de la cuenta real.',
      'Conectar BingX Demo','Gestionar BingX Demo','Desconectar demo','No se pudo conectar BingX Demo.',
      'No se pudo actualizar. Se muestra el último saldo confirmado.','Saldo demo no disponible.'],
};
const demoStrings=['demoReadOnly','demoBalanceNote','demoKeyHelp','demoConnect','demoManage','demoDisconnect','demoFailed','demoStale','demoUnavailable'];
for(const [lang,values] of Object.entries(demoCopy))demoStrings.forEach((key,i)=>translations[lang][key]=values[i]);
const marketSignalsCopy={en:'SIGNALS BY MARKET',ru:'СИГНАЛЫ ПО МОНЕТАМ',de:'SIGNALE NACH MARKT',fr:'SIGNAUX PAR MARCHÉ',es:'SEÑALES POR MERCADO'};
for(const [lang,label] of Object.entries(marketSignalsCopy))translations[lang].activeMarketSignals=label;
const signalPreferencesCopy={
  en:['Signal notifications','Choose what the bot sends. Leaving both lists empty pauses new setups, not updates for tracked trades.','Longs','Shorts','Restore previous delivery','Your previous notification settings are in use.','Delivery follows your selection.','New setup notifications are paused.','Unsaved changes.','Groups filter this list. New setups in Telegram follow your notification selection.'],
  ru:['Уведомления о сигналах','Выбери, что бот будет присылать. Пустой выбор ставит новые сетапы на паузу. Обновления по отслеживаемым сделкам продолжат приходить.','Лонги','Шорты','Вернуть прежнюю рассылку','Действуют прежние настройки уведомлений.','Бот присылает сетапы по твоему выбору.','Новые уведомления о сетапах на паузе.','Есть несохранённые изменения.','Группы фильтруют этот список. Новые сетапы в Telegram приходят по твоему выбору в уведомлениях.'],
  de:['Signalbenachrichtigungen','Wähle, welche Signale der Bot sendet. Leere Listen pausieren neue Setups, nicht Updates zu beobachteten Trades.','Longs','Shorts','Vorherigen Versand wiederherstellen','Die bisherigen Einstellungen sind aktiv.','Der Bot sendet Signale nach deiner Auswahl.','Neue Setup-Benachrichtigungen sind pausiert.','Ungespeicherte Änderungen.','Gruppen filtern diese Liste. Neue Setups in Telegram folgen deiner Benachrichtigungsauswahl.'],
  fr:['Notifications de signaux','Choisis les signaux envoyés par le bot. Deux listes vides suspendent les nouveaux setups, pas le suivi des trades en cours.','Longs','Shorts','Rétablir les notifications précédentes','Les paramètres précédents sont actifs.','Le bot envoie les setups selon ta sélection.','Les notifications de nouveaux setups sont en pause.','Modifications non enregistrées.','Les groupes filtrent cette liste. Les nouveaux setups Telegram suivent tes préférences de notification.'],
  es:['Notificaciones de señales','Elige las señales que envía el bot. Dos listas vacías pausan las nuevas configuraciones, no las actualizaciones de operaciones seguidas.','Largos','Cortos','Restaurar las notificaciones anteriores','Se aplican los ajustes anteriores.','El bot envía señales según tu selección.','Las notificaciones de nuevas configuraciones están en pausa.','Cambios sin guardar.','Los grupos filtran esta lista. Las nuevas señales en Telegram siguen tus preferencias de notificación.'],
};
const signalPreferenceKeys=['signalNotifications','signalPrefsHelp','signalPrefsLong','signalPrefsShort','signalPrefsReset','signalPrefsLegacy','signalPrefsActive','signalPrefsPaused','signalPrefsDirty','signalPrefsGroupNote'];
for(const [lang,copy] of Object.entries(signalPreferencesCopy))signalPreferenceKeys.forEach((key,i)=>translations[lang][key]=copy[i]);
const demoAccountPath='/api/bingx-demo-account';
const deliveryCopy={
  en:['Telegram notifications are paused. Unblock the bot if needed and send /start.','Open bot'],
  ru:['Уведомления в Telegram приостановлены. Чтобы возобновить их, отправь боту /start. Если нужно, сначала разблокируй его.','Открыть бота'],
  de:['Telegram-Benachrichtigungen sind pausiert. Entsperre den Bot bei Bedarf und sende /start.','Bot öffnen'],
  fr:['Les notifications Telegram sont en pause. Débloque le bot si besoin et envoie /start.','Ouvrir le bot'],
  es:['Las notificaciones de Telegram están en pausa. Desbloquea el bot si es necesario y envía /start.','Abrir el bot']
};
for(const [lang,[deliveryPaused,openBot]] of Object.entries(deliveryCopy))Object.assign(translations[lang],{deliveryPaused,openBot});
let demoAccount=null,demoAction='',demoError='';
let settingsDirty=false,settingsBusy=false,balanceBusy=false;
let groupBusy=false,trackingBusy=false,accountBusy=false;
let signalPreferencesDirty=false,signalPreferencesBusy=false;
let profile=null,signals=[],language='en',activeFilter='ALL',activeGroups=null,selectedSignal=null;
const pinnedNoSetup=(()=>{const raw=new URLSearchParams(window.location.search).get('no_setup')||'';const symbol=raw.trim().toUpperCase();return /^[A-Z0-9]{2,20}_USDT$/.test(symbol)?symbol:'';})();
const HOME_CHART_SYMBOL='BTC_USDT';
const CHART_INTERVAL_SECONDS={'15m':900,'1h':3600,'4h':14400,'1d':86400};
let overviewSymbol=HOME_CHART_SYMBOL,overviewTimeframe='4h',detailTimeframe='4h';
let chartFollowsSelectedSignal=false;
let overviewChart=null,detailChart=null;
let chartRequest=0;
let feedRequest=0,feedUnavailable=false;
for(const [lang,[chartUnavailable,signalsUnavailable,profileUnavailable]] of Object.entries({
  ru:['Не удалось загрузить график BingX. Обнови страницу.','Сигналы временно недоступны. Обнови страницу.','Не удалось обновить профиль.'],
  en:['BingX chart unavailable. Refresh to try again.','Signals unavailable. Refresh to try again.','Could not refresh your account.'],
  de:['BingX-Chart nicht verfügbar. Bitte aktualisieren.','Signale nicht verfügbar. Bitte aktualisieren.','Konto konnte nicht aktualisiert werden.'],
  fr:['Graphique BingX indisponible. Actualise la page.','Signaux indisponibles. Actualise la page.','Impossible de mettre à jour le profil.'],
  es:['Gráfico de BingX no disponible. Actualiza la página.','Señales no disponibles. Actualiza la página.','No se pudo actualizar el perfil.']
}))Object.assign(translations[lang],{chartUnavailable,signalsUnavailable,profileUnavailable});
const initData=tg?.initData||'';
const headers={'Content-Type':'application/json','X-Telegram-Init-Data':initData};
const $=selector=>document.querySelector(selector);
const tr=key=>key==='tagline'?(taglines[language]||taglines.en):(translations[language]?.[key]||translations.en[key]||key);
const fmt=value=>value==null||!Number.isFinite(Number(value))?'—':Number(value).toLocaleString(language,{maximumFractionDigits:Math.abs(Number(value))<1?8:2});
const escapeHtml=value=>String(value??'').replace(/[&<>'"]/g,char=>({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[char]));
const clamp=(value,min,max)=>Math.min(Math.max(Number(value)||0,min),max);
const displaySymbol=symbol=>String(symbol||'').replace('_',' / ');
const isUsdtPair=symbol=>String(symbol||'').toUpperCase().split(':',1)[0].replace(/[/-]/g,'_').endsWith('_USDT');
const coinBase=symbol=>AssetIcons.base(symbol).replace(/[^A-Z0-9]/g,'').slice(0,40);
function coinIconMarkup(symbol,assetType='crypto'){
  const path=AssetIcons.resolve(symbol,assetType);
  return `<span class="asset-icon"><span class="coin-fallback">${escapeHtml(coinBase(symbol).slice(0,2)||'?')}</span>${path?`<img data-asset-src="${escapeHtml(path)}" alt="" width="36" height="36" decoding="async">`:''}</span>`;
}

function hydrateCoinIcons(root=document){
  root.querySelectorAll('img[data-asset-src]').forEach(img=>{
    const path=img.dataset.assetSrc;
    delete img.dataset.assetSrc;
    img.addEventListener('load',()=>img.parentElement.classList.add('loaded'),{once:true});
    img.addEventListener('error',()=>img.remove(),{once:true});
    img.src=path;
  });
}

for(const [lang,[diary,assistantProfile]] of Object.entries({
  ru:['Дневник','Память и настройки UCB AI'],en:['Journal','UCB AI settings'],de:['Journal','UCB AI Einstellungen'],
  fr:['Journal','Réglages UCB AI'],es:['Diario','Ajustes de UCB AI']
}))Object.assign(translations[lang],{diary,assistantProfile});
function applyLanguage(){
  document.documentElement.lang=language;
  document.querySelectorAll('[data-i18n]').forEach(element=>element.textContent=tr(element.dataset.i18n));
  $('#language').value=language;
  renderProfile();
  renderSignals();
  renderMajorMarkets();
  renderHome();
  paintPaymentState();
  const context=chartContext();
  syncChartIdentity(context.symbol);
  if(overviewChart?.data&&overviewChart.key?.startsWith(context.symbol+':')){
    const matches=renderChart(overviewChart,overviewChart.data,context.signal,overviewChart.key);
    const regime=$('#chart-regime');
    if(regime&&!matches)regime.textContent=tr('chartPriceMismatch');
  }
}

function paywalled(){
  if(!profile)return false;
  const paid=Boolean(profile.has_paid_access)||(profile.paid_until&&new Date(profile.paid_until)>new Date());
  return !paid&&Number(profile.trial_left)<=0;
}

function renderProfile(){
  renderAccount();
  renderSignalPreferences();
  if(profile&&!groupBusy)activeGroups=profile.signal_groups??null;
  if(!profile)return;
  $('#delivery-notice').hidden=!profile.telegram_delivery_paused;
  $('#open-bot').hidden=!profile.bot_username;
  const set=(selector,value)=>{const node=$(selector);if(node)node.textContent=value;};
  set('#first-name',profile.first_name||'Trader');
  set('#deposit-metric',fmt(profile.deposit));
  set('#risk-metric',fmt(profile.risk_pct));
  set('#leverage-metric',`x${fmt(profile.leverage)}`);
  if(!settingsDirty){
  if($('#deposit-input'))$('#deposit-input').value=profile.deposit??'';
  if($('#risk-input'))$('#risk-input').value=profile.risk_pct;
  if($('#leverage-input'))$('#leverage-input').value=profile.leverage;
  const margin=profile.margin==='isolated'?'isolated':'cross';
  const marginInput=document.querySelector(`input[name=margin][value="${margin}"]`);
  if(marginInput)marginInput.checked=true;
  }
  renderRiskBudget();
  const paid=Boolean(profile.has_paid_access)||(profile.paid_until&&new Date(profile.paid_until)>new Date());
  const locked=paywalled();
  set('#access-metric',paid?tr('active'):locked?tr('inactive'):tr('trial'));
  set('#access-detail',paid?new Date(profile.paid_until).toLocaleDateString(language):`${profile.trial_left} ${tr('signalsLeft')}`);
  document.querySelectorAll('.trial-paywall').forEach(element=>element.hidden=!locked);
  const market=$('#market-state');
  if(market){
    const live=Boolean(profile.scanner_live);
    market.classList.toggle('live',live);
    const label=$('#market-live-label');
    if(label)label.textContent=live?tr('marketLive'):tr('marketOffline');
  }
  const price=profile.payment_amount_usdt||profile.subscription_price_usdt||'—';
  const days=profile.subscription_days??'—';
  document.querySelectorAll('.subscription-price').forEach(node=>{node.textContent=price;});
  document.querySelectorAll('.subscription-days').forEach(node=>{node.textContent=days;});
  const title=$('#subscription-title');
  const copy=$('#subscription-copy');
  const pay=$('#payment-button');
  const priceBlock=$('#subscription-price-block');
  const referralStatus=profile.bingx_referral_status||'none';
  const referralPending=referralStatus==='pending';
  if(title&&copy&&pay&&priceBlock){
    title.textContent=paid?tr('accessOpen'):tr('monthlyAccess');
    copy.textContent=paid?tr('settingsAccessCopy'):referralPending?tr('referralPending'):referralStatus==='expired'?tr('referralExpired'):tr('subscriptionCopy');
    pay.hidden=paid||referralPending;
    priceBlock.hidden=paid||referralPending;
  }
  const referralForm=$('#referral-form');
  const referralNote=$('#referral-status');
  const referralInput=$('#bingx-uid');
  if(referralInput&&profile.bingx_referral_uid&&!referralInput.value)referralInput.value=profile.bingx_referral_uid;
  if(referralForm)referralForm.hidden=referralStatus==='pending'||referralStatus==='verified';
  if(referralNote){
    const key={pending:'referralPending',verified:'referralVerified',rejected:'referralRejected',expired:'referralExpired'}[referralStatus]||'referralNone';
    referralNote.textContent=tr(key);
    referralNote.dataset.status=referralStatus;
  }
}

function openBingxReferral(){
  const raw=String(profile?.bingx_referral_url||'');
  try{
    const url=new URL(raw);
    if(url.protocol!=='https:'||!(url.hostname==='bingx.com'||url.hostname.endsWith('.bingx.com')))throw new Error('unsafe referral URL');
    if(tg?.openLink)tg.openLink(url.toString());
    else window.open(url.toString(),'_blank','noopener');
  }catch(error){showToast(tr('referralFailed'))}
}

async function submitReferral(event){
  event.preventDefault();
  const input=$('#bingx-uid');
  const button=$('#referral-form button[type=submit]');
  const bingx_uid=input.value.trim();
  if(!/^\d{6,20}$/.test(bingx_uid)){showToast(tr('referralInvalid'));input.focus();return;}
  button.disabled=true;
  try{
    const response=await fetch('/api/bingx-referral',{method:'POST',headers,body:JSON.stringify({bingx_uid})});
    const body=await response.json().catch(()=>({}));
    if(!response.ok){showToast(tr(body.reason==='uid_used'?'referralUidUsed':'referralFailed'));return;}
    profile={...profile,bingx_referral_uid:bingx_uid,bingx_referral_status:body.status||'pending'};
    renderProfile();
    const toastKey={verified:'referralVerified',rejected:'referralRejected',pending:'referralPending'}[profile.bingx_referral_status]||'referralPending';
    showToast(tr(toastKey));
  }catch(error){showToast(tr('referralFailed'))}
  finally{button.disabled=false;}
}

function signalMetrics(signal){
  const server=signal?.sizing;
  if(!server||!Number.isFinite(Number(server.position_usdt)))return null;
  const optionalNumber=value=>value===null||value===undefined||value===''?null:(Number.isFinite(Number(value))?Number(value):null);
  return{riskUsdt:Number(server.risk_usdt),position:Number(server.position_usdt),margin:Number(server.margin_usdt),leverage:Number(server.effective_leverage),tp1Profit:optionalNumber(server.tp1_profit_usdt),tp2Profit:optionalNumber(server.tp2_profit_usdt),totalProfit:optionalNumber(server.total_profit_usdt)};
}

function profitValue(value){
  return Number.isFinite(value)?`+${fmt(value)} USDT`:'—';
}

function confidenceLabel(signal){
  if(signal.strategy?.experimental)return groupStrategyLabel(signal);
  return `${Math.round(clamp(signal.confidence,0,1)*100)}%`;
}

function groupStrategyLabel(signal,details=false){
  if(!signal.strategy?.experimental)return '';
  if(signal.strategy?.mode==='journal_idea'){
    const journal={
      ru:['Идея для оценки','Оценка условий','Это не вероятность прибыли. Решение о входе принимаете вы.','1Д против направления.','BTC против направления.','Базовый актив не проверен.'],
      en:['Idea for review','Setup score','This is not a profit probability. You decide whether to enter.','Daily context opposes this direction.','BTC opposes this direction.','Underlying-asset reference is unverified.'],
      de:['Idee zur Prüfung','Setup-Bewertung','Keine Gewinnwahrscheinlichkeit. Du entscheidest über den Einstieg.','Tageskontext spricht dagegen.','BTC spricht dagegen.','Basiswert-Referenz ungeprüft.'],
      fr:['Idée à évaluer','Évaluation du setup','Ce n’est pas une probabilité de gain. Vous décidez de l’entrée.','Contexte journalier opposé.','BTC opposé.','Référence du sous-jacent non vérifiée.'],
      es:['Idea para evaluar','Evaluación del setup','No es probabilidad de beneficio. Tú decides si entras.','Contexto diario opuesto.','BTC se opone.','Referencia del subyacente no verificada.'],
    };
    const words=journal[language]||journal.en;
    const score=Math.round(clamp(signal.confidence,0,1)*100);
    if(!details)return `${words[0]} · ${score}%`;
    const warnings=[];
    if(signal.strategy.criteria?.daily_close===false)warnings.push(words[3]);
    if(signal.strategy.criteria?.btc_context===false)warnings.push(words[4]);
    if(signal.strategy.group==='rwa')warnings.push(words[5]);
    return `${words[0]} · ${words[1]} ${score}%. ${words[2]} ${warnings.join(' ')}`.trim();
  }
  const labels={
    ru:['Экспериментальная стратегия','Вход по пробою (STOP), не лимитный ордер. Прибыльность не подтверждена.'],
    en:['Experimental strategy','Breakout entry (STOP), not a limit order. Profitability is unverified.'],
    de:['Experimentelle Strategie','Ausbruchseinstieg (STOP), keine Limit-Order. Profitabilität unbestätigt.'],
    fr:['Stratégie expérimentale','Entrée à la cassure (STOP), pas un ordre limite. Rentabilité non validée.'],
    es:['Estrategia experimental','Entrada por ruptura (STOP), no una orden límite. Rentabilidad no validada.'],
  };
  const words=labels[language]||labels.en;
  return details?`${words[0]} · 4H / 1D. ${words[1]}`:words[0];
}

function groupCancellationReason(){
  return ({
    ru:'Прежние уровни сигнала не действуют: достигнут уровень отмены или порядок касаний неизвестен.',
    en:'Previous signal levels no longer apply: an invalidation level was reached or touch order is unknown.',
    de:'Die bisherigen Signalniveaus gelten nicht mehr: Ungültigkeitsniveau erreicht oder Reihenfolge unklar.',
    fr:'Les anciens niveaux du signal ne sont plus valables : niveau d’invalidation atteint ou ordre des contacts inconnu.',
    es:'Los niveles anteriores de la señal ya no valen: se alcanzó el nivel de invalidación o se desconoce el orden de los contactos.',
  })[language]||'Previous signal levels no longer apply.';
}

function rewardRisk(signal){
  const entry=Number(signal.entry);
  const stop=Number(signal.stop);
  const target=Number(signal.tp1);
  const risk=Math.abs(entry-stop);
  const reward=Math.abs(target-entry);
  if(!Number.isFinite(risk)||!Number.isFinite(reward)||risk===0)return '—';
  return `${(reward/risk).toLocaleString(language,{maximumFractionDigits:2})}R`;
}

function signalAge(signal){
  const then=new Date(signal.created_at).valueOf();
  if(!Number.isFinite(then))return '—';
  const minutes=Math.max(0,Math.round((Date.now()-then)/60000));
  if(minutes<60)return `${minutes}${tr('ageMinute')}`;
  const hours=Math.round(minutes/60);
  if(hours<48)return `${hours}${tr('ageHour')}`;
  return `${Math.round(hours/24)}${tr('ageDay')}`;
}

function signalDate(signal){
  const value=new Date(signal?.created_at);
  if(!Number.isFinite(value.valueOf()))return '—';
  return `${value.toLocaleString(language,{timeZone:'UTC',day:'2-digit',month:'2-digit',year:'numeric',hour:'2-digit',minute:'2-digit',hour12:false})} UTC`;
}

function signalStatus(signal){
  const status=String(signal?.trade_status||'untracked');
  const keys={replay_pending:'statusReplaying',waiting_entry:'statusWaiting',active:'statusActive',tp1_reached:'statusTp1',tp2_reached:'statusTp2',stopped:'statusStopped',expired:'statusExpired',cancelled_before_entry:'statusCancelledBeforeEntry'};
  return{status,label:keys[status]?tr(keys[status]):''};
}

function lastScanLine(){
  const raw=profile?.last_scan_at;
  const time=raw?new Date(raw).toLocaleString(language):tr('scanNever');
  return tr('lastScan').split('{time}').join(time);
}

const stopInvalidationReason={
  en:'Price reached the stop level without a confirmed signal entry.',
  ru:'Цена достигла уровня стопа, но вход по сигналу не подтверждён.',
  de:'Der Preis erreichte das Stop-Niveau ohne bestätigten Signaleinstieg.',
  fr:'Le prix a atteint le stop sans entrée confirmée sur le signal.',
  es:'El precio alcanzó el stop sin confirmar la entrada de la señal.',
};

function signalCard(signal){
  const side=String(signal.side||'').toUpperCase()==='SHORT'?'SHORT':'LONG';
  const signalId=Number.isSafeInteger(Number(signal.id))?Number(signal.id):0;
  const symbol=escapeHtml(displaySymbol(signal.symbol));
  const alert=!isSetup(signal);
  const group=AssetGroups.classify(signal.symbol,signal.asset_type);
  const direction=signal.source==='listing'?'':`<span class="side ${side.toLowerCase()}">${side}</span>`;
  const personalStatus=signal.tracking_status==='active'&&isOpenSetup(signal)?'active':signal.tracking_status==='exited'?'exited':'';
  const badge=alert?`<small class="trade-state">${escapeHtml(alertLabel(signal))}</small>`
    :personalStatus?`<small class="trade-state ${personalStatus}">${escapeHtml(tr(personalStatus==='active'?'listEntered':'listExited'))}</small>`:'';
  return `<button type="button" class="signal-row" data-signal-id="${signalId}" data-side="${side}" data-group="${group}"><span class="instrument-identity"><span class="coin-dot" aria-hidden="true">${coinIconMarkup(signal.symbol,signal.asset_type)}</span><span class="instrument-copy"><strong>${symbol}</strong><small>${alert?`${escapeHtml(alertLabel(signal))} · `:''}#${signalId} · ${escapeHtml(signalDate(signal))}</small></span></span>${direction}<b>${alert?'':escapeHtml(rewardRisk(signal))}</b>${badge}<span class="signal-group-badge">${escapeHtml(AssetGroups.label(group,language))}${signal.strategy?.experimental?` · ${escapeHtml(groupStrategyLabel(signal))}`:''}</span></button>`;
}

function emptySignals(filterOnly){
  if(feedUnavailable)return '<p role="status">'+escapeHtml(tr('signalsUnavailable'))+'</p>';
  const reason=filterOnly?tr('noMatchingSignals'):profile?.scanner_live?tr('noQualifiedSetup'):tr('scannerSilent');
  const action=filterOnly?'':`<button type="button" class="primary-button empty-action" data-empty-action="plan">${escapeHtml(tr('requestPlan'))}</button>`;
  return `<div class="empty-state"><p>${escapeHtml(reason)}</p><p>${escapeHtml(lastScanLine())}</p>${action}</div>`;
}

function activeMarketSymbols(){
  return Array.isArray(profile?.signal_markets)
    ? [...new Set(profile.signal_markets.filter(symbol=>typeof symbol==='string'&&/^[A-Z0-9]{1,20}_USDT$/.test(symbol)))]
    : [];
}

function activeMarketGroups(){
  const grouped=new Map();
  for(const symbol of activeMarketSymbols()){
    const id=AssetGroups.classify(symbol);
    if(!grouped.has(id))grouped.set(id,[]);
    grouped.get(id).push(coinBase(symbol));
  }
  return grouped;
}
function latestMajorSignal(symbol){
  // The lifecycle, not the original entry window, decides how long a trade is live.
  const open=signals.filter(signal=>signal.symbol===symbol&&isOpenSetup(signal));
  return open.find(signal=>signal.tracking_status==='active')||open[0]||null;
}

function preferredSignal(){
  if(pinnedNoSetup)return null;
  const tracked=signals.find(s=>s.tracking_status==='active'&&isOpenSetup(s));
  if(tracked)return tracked;
  for(const symbol of activeMarketSymbols()){
    const signal=latestMajorSignal(symbol);
    if(signal)return signal;
  }
  return null;
}

function chartContext(){
  const signal=homeSignal();
  return {symbol:signal?.symbol||pinnedNoSetup||HOME_CHART_SYMBOL,signal:signal&&isOpenSetup(signal)?signal:null};
}

function historicalChartTime(timeframe){
  if(!chartFollowsSelectedSignal||!selectedSignal)return 0;
  const createdAt=new Date(selectedSignal.created_at).valueOf();
  const interval=CHART_INTERVAL_SECONDS[timeframe];
  if(!Number.isFinite(createdAt)||!interval||Date.now()-createdAt<=130*interval*1000)return 0;
  return Math.floor(createdAt/1000);
}

function syncChartIdentity(symbol){
  const normalized=String(symbol||HOME_CHART_SYMBOL).toUpperCase();
  const title=$('#chart-title');
  if(title){title.removeAttribute('data-i18n');title.textContent=!chartFollowsSelectedSignal&&normalized===HOME_CHART_SYMBOL?tr('btcChart'):displaySymbol(normalized);}
  const coin=$('#chart-coin');
  if(coin&&coin.dataset.symbol!==normalized){coin.dataset.symbol=normalized;coin.innerHTML=coinIconMarkup(normalized);hydrateCoinIcons(coin);}
  const chart=$('#chart');
  if(chart)chart.setAttribute('aria-label',`${displaySymbol(normalized)} price chart`);
}

function renderMajorMarkets(){
  const list=$('#major-market-list');
  if(!list)return;
  if(feedUnavailable){list.replaceChildren();return;}
  list.innerHTML=activeMarketSymbols().map(symbol=>{
    const signal=latestMajorSignal(symbol);
    const content=signal
      ? `<span class="side ${String(signal.side).toLowerCase()}">${escapeHtml(String(signal.side).toUpperCase())}</span><b>${escapeHtml(rewardRisk(signal))}</b><small>${escapeHtml(signalAge(signal))}</small>`
      : `<span class="major-waiting">${escapeHtml(tr('waitingSetup'))}</span>`;
    const signalId=signal&&Number.isSafeInteger(Number(signal.id))?` data-signal-id="${Number(signal.id)}"`:'';
    return `<button type="button" class="major-market-card${signal?' active-setup':' waiting'}"${signalId}${signal?'':' disabled'}><span class="instrument-identity"><span class="coin-dot" aria-hidden="true">${coinIconMarkup(symbol)}</span><strong>${escapeHtml(displaySymbol(symbol))}</strong></span>${content}</button>`;
  }).join('');
  hydrateCoinIcons(list);
}

function renderSignalFilters(shown){
  const picker=$('#signal-group');
  const options=[['ALL',tr('allGroups')],...[...activeMarketGroups()].map(([id,members])=>[
    id,members.length>1?`${AssetGroups.label(id,language)} · ${members.join(', ')}`:AssetGroups.label(id,language)
  ])];
  picker.innerHTML=options.map(([id,label])=>`<label><input type="checkbox" data-group-id="${id}" ${((id==='ALL'&&activeGroups===null)||(id!=='ALL'&&activeGroups?.includes(id)))?'checked':''} ${groupBusy?'disabled':''}><span>${escapeHtml(label)}</span></label>`).join('');
  const reset=$('#reset-signal-filters');
  reset.hidden=activeGroups===null&&activeFilter==='ALL';reset.disabled=groupBusy;
  const pilotSelection=profile?.signal_direction_pilot&&profile.signal_preferences!=null;
  $('#signal-filter-note').textContent=tr(pilotSelection?'signalPrefsGroupNote':'groupFilterNote');
  document.querySelectorAll('[data-filter]').forEach(button=>{
    const selected=button.dataset.filter===activeFilter;
    button.classList.toggle('selected',selected);button.setAttribute('aria-pressed',String(selected));
  });
  const count=$('#signal-filter-count');
  if(count)count.textContent=tr('filteredSignalCount').replace('{shown}',String(shown)).replace('{total}',String(signals.length));
}

function renderSignals(){
  const filtered=signals.filter(signal=>(signal.tracking_status==='active'||activeGroups===null||activeGroups.includes(AssetGroups.classify(signal.symbol,signal.asset_type)))&&(activeFilter==='ALL'||signal.side===activeFilter||(activeFilter==='SETUP'&&isSetup(signal))||signal.source===activeFilter.toLowerCase()));
  const filterOnly=activeFilter!=='ALL'||activeGroups!==null;
  renderSignalFilters(filtered.length);
  const history=$('#signal-history');
  if(history)history.innerHTML=filtered.length?filtered.map(signalCard).join(''):emptySignals(filterOnly);
  hydrateCoinIcons();
}

function chartBundle(container){
  if(typeof LightweightCharts==='undefined')throw new Error('Chart library unavailable');
  const chart=LightweightCharts.createChart(container,{
    width:container.clientWidth,height:container.clientHeight||290,
    layout:{background:{type:'solid',color:'#101722'},textColor:'#a9b7ca',fontFamily:'-apple-system, BlinkMacSystemFont, Segoe UI, sans-serif',fontSize:11},
    grid:{vertLines:{visible:false},horzLines:{color:'#263343'}},
    rightPriceScale:{borderVisible:false,scaleMargins:{top:.08,bottom:.25}},
    timeScale:{borderColor:'#35455b',timeVisible:true,secondsVisible:false,rightOffset:5,barSpacing:7,minBarSpacing:3},
    crosshair:{mode:LightweightCharts.CrosshairMode.Normal,vertLine:{color:'#aab6cb',width:1,style:2,labelBackgroundColor:'#526482'},horzLine:{color:'#aab6cb',width:1,style:2,labelBackgroundColor:'#526482'}},
    handleScale:{mouseWheel:true,pinch:true,axisPressedMouseMove:true},
    handleScroll:{mouseWheel:false,pressedMouseMove:true,horzTouchDrag:true,vertTouchDrag:false}
  });
  const candles=chart.addCandlestickSeries({upColor:'#15977b',downColor:'#d65c70',borderVisible:false,wickUpColor:'#15977b',wickDownColor:'#d65c70',priceLineVisible:true,lastValueVisible:true});
  const volume=chart.addHistogramSeries({priceFormat:{type:'volume'},priceScaleId:'volume',lastValueVisible:false,priceLineVisible:false});
  const ema20=chart.addLineSeries({color:'#2f8cff',lineWidth:1,priceLineVisible:false,lastValueVisible:false,crosshairMarkerVisible:false});
  const ema50=chart.addLineSeries({color:'#f2b84b',lineWidth:1,priceLineVisible:false,lastValueVisible:false,crosshairMarkerVisible:false});
  chart.priceScale('volume').applyOptions({scaleMargins:{top:.82,bottom:0}});
  const bundle={chart,candles,volume,ema20,ema50,container,key:null,data:null,levels:[],lines:[]};
  if(typeof ResizeObserver!=='undefined')new ResizeObserver(()=>resizeChart(bundle)).observe(container);
  return bundle;
}

function resizeChart(bundle){
  if(bundle?.container.clientWidth&&bundle.container.clientHeight){
    bundle.chart.applyOptions({width:bundle.container.clientWidth,height:bundle.container.clientHeight});
  }
}

function emaData(data,period){
  const multiplier=2/(period+1);
  let value=null;
  return data.map(candle=>{value=value==null?Number(candle.close):(Number(candle.close)-value)*multiplier+value;return{time:candle.time,value}});
}

function chartSignalLevels(signal){
  if(!signal)return [];
  return [{key:'entry',title:tr('legendEntry'),color:'#2f8cff'},{key:'stop',title:tr('legendStop'),color:'#f05d6f'},{key:'tp1',title:tr('tp1'),color:'#17c89b'},{key:'tp2',title:tr('tp2'),color:'#17c89b'}]
    .map(level=>({...level,price:Number(signal[level.key])}))
    .filter(level=>Number.isFinite(level.price)&&level.price>0);
}

function chartPriceFormat(data){
  const price=Number(data.at(-1)?.close);
  const precision=Number.isFinite(price)&&price>0
    ?Math.max(2,Math.min(12,Math.ceil(-Math.log10(price))+3))
    :2;
  return{type:'price',precision,minMove:10**-precision};
}

function chartDataMatchesSignal(data,signal,key){
  if(!signal||!data.length)return true;
  const createdAt=new Date(signal.created_at).valueOf()/1000;
  const entry=Number(signal.entry);
  const timeframe=key.split(':')[1];
  const interval=CHART_INTERVAL_SECONDS[timeframe];
  if(!Number.isFinite(createdAt)||!Number.isFinite(entry)||entry<=0||!interval)return false;
  const nearest=data.reduce((closest,candle)=>Math.abs(candle.time-createdAt)<Math.abs(closest.time-createdAt)?candle:closest,data[0]);
  const close=Number(nearest.close);
  return Math.abs(nearest.time-createdAt)<=interval*2&&Number.isFinite(close)&&close>0&&Math.abs(entry-close)/close<=.25;
}

function renderChart(bundle,data,signal,key){
  const sameMarket=bundle.key===key;
  const visible=sameMarket?bundle.chart.timeScale().getVisibleLogicalRange():null;
  if(!sameMarket){
    // A manually moved price scale must never carry ETH's range into BTC, or vice versa.
    bundle.chart.priceScale('right').applyOptions({autoScale:true});
    const priceFormat=chartPriceFormat(data);
    for(const series of [bundle.candles,bundle.ema20,bundle.ema50])series.applyOptions({priceFormat});
  }
  bundle.key=key;
  bundle.data=data;
  const matches=chartDataMatchesSignal(data,signal,key);
  const levels=chartSignalLevels(matches?signal:null);
  bundle.levels=levels;
  bundle.candles.setData(data);
  bundle.volume.setData(data.map(candle=>({time:candle.time,value:Number(candle.volume)||0,color:candle.close>=candle.open?'rgba(21,151,123,.25)':'rgba(214,92,112,.25)'})));
  bundle.ema20.setData(emaData(data,20));
  bundle.ema50.setData(emaData(data,50));
  bundle.lines.forEach(line=>bundle.candles.removePriceLine(line));
  bundle.lines=levels.map(level=>bundle.candles.createPriceLine({price:level.price,color:level.color,lineWidth:1,lineStyle:2,axisLabelVisible:true,title:level.title}));
  if(visible)bundle.chart.timeScale().setVisibleLogicalRange(visible);
  else bundle.chart.timeScale().fitContent();
  resizeChart(bundle);
  return matches;
}

async function api(path,options={}){
  const response=await fetch(path,{...options,headers:{...headers,...options.headers}});
  if(!response.ok)throw new Error(await response.text());
  return response.json();
}

const ALERT_SOURCES=new Set(['listing']);
const OPEN_TRADE_STATUSES=new Set(['waiting_entry','active','tp1_reached']);
const alertLabels={en:['Listing','Market observation','Setups'],ru:['Листинг','Наблюдение за рынком','Сетапы'],de:['Listing','Marktbeobachtung','Setups'],fr:['Listing','Observation du marché','Setups'],es:['Listado','Observación del mercado','Setups']};
for(const [lang,copy] of Object.entries(alertLabels))Object.assign(translations[lang],{alertListing:copy[0],alertCaution:copy[1],filterTrades:copy[2]});
function alertLabel(signal){return tr({listing:'alertListing'}[String(signal?.source||'').toLowerCase()]||'tradeSetup');}
function isSetup(signal){
  return !ALERT_SOURCES.has(String(signal?.source||'').toLowerCase());
}
function isOpenSetup(signal){
  return isSetup(signal)&&OPEN_TRADE_STATUSES.has(signal?.trade_status);
}
function homeSignal(){
  if(chartFollowsSelectedSignal&&selectedSignal)return selectedSignal;
  if(pinnedNoSetup)return null;
  return preferredSignal();
}
function biasWord(value){
  const key=String(value||'').toLowerCase();
  if(key==='up')return tr('bullish');
  if(key==='down')return tr('bearish');
  if(key==='flat')return tr('flat');
  if(key==='trend')return tr('regimeTrend');
  if(key==='range')return tr('regimeRange');
  return '';
}
function regimeParts(raw){
  const found={};
  String(raw||'').split(';').forEach(piece=>{
    const index=piece.indexOf('=');
    if(index>0)found[piece.slice(0,index)]=piece.slice(index+1);
  });
  return found;
}
function regimeLine(signal){
  const parts=regimeParts(signal?.regime);
  const day=biasWord(parts['1d']);
  const hour=biasWord(parts['4h']);
  if(!day&&!hour)return '—';
  return `1D ${day} · 4H ${hour}`.trim();
}
function reasonLine(signal){
  const lines=[];
  String(signal?.reason||'').split(' · ').forEach(piece=>{
    const item=piece.trim();
    if(!item||/entry|midrange|deposit/i.test(item))return;
    const value=item.split('=').slice(1).join('=');
    let word='';
    if(item.startsWith('trend_1d='))word=biasWord(value),lines.push(word?`${tr('tf1d')}: ${word}`:'');
    else if(item.startsWith('trend_4h='))word=biasWord(value),lines.push(word?`${tr('tf4h')}: ${word}`:'');
    else if(item.startsWith('struct_4h='))word=biasWord(value),lines.push(word?`${tr('tfStruct')}: ${word}`:'');
    else if(item.startsWith('regime='))word=biasWord(value),lines.push(word?`${tr('regimeLabel')}: ${word}`:'');
    else if(item.startsWith('bos='))lines.push(`BOS/CHOCH: ${value}`);
  });
  return lines.filter(Boolean).join(' · ');
}
function selectTimeframe(value){
  const next=String(value||'4h').toLowerCase();
  if(['15m','1h','4h','1d'].includes(next))overviewTimeframe=next;
  document.querySelectorAll('#overview-timeframe button').forEach(button=>button.classList.toggle('selected',button.dataset.timeframe===overviewTimeframe));
}
function renderHome(){
  const signal=homeSignal();
  const empty=$('#plan-empty');
  const body=$('#plan-body');
  if(empty){
    empty.hidden=Boolean(signal);
    const note=empty.querySelector('p');
    const action=empty.querySelector('[data-empty-action]');
    if(feedUnavailable){
      if(note)note.textContent=tr('signalsUnavailable');
      if(action)action.hidden=true;
    }else if(!signal&&pinnedNoSetup){
      if(note)note.textContent=tr('noSetupFor').split('{symbol}').join(displaySymbol(pinnedNoSetup));
      if(action)action.hidden=true;
    }else if(!signal){
      if(note)note.textContent=tr('noSignals');
      if(action)action.hidden=false;
    }
  }
  if(body)body.hidden=!signal||!isSetup(signal);
  if(body){
    const archived=signal&&isSetup(signal)&&!isOpenSetup(signal);
    body.classList.toggle('archived',Boolean(archived));
    body.querySelector('.home-kicker').textContent=[
      tr(archived?'signalHistory':'tradeSetup'),signalStatus(signal).label
    ].filter(Boolean).join(' · ');
  }
  const alertBody=$('#alert-body');
  if(alertBody)alertBody.hidden=!signal||isSetup(signal);
  renderTracking(signal);
  if(!signal)return;
  if(!isSetup(signal)){
    const type=$('#alert-type');if(type)type.textContent=alertLabel(signal);
    const symbol=$('#alert-symbol');if(symbol)symbol.textContent=displaySymbol(signal.symbol);
    const reference=$('#alert-reference');if(reference)reference.textContent=`#${Number(signal.id)} · ${signalDate(signal)} · ${String(signal.timeframe||'').toUpperCase()}`;
    const levels=$('#alert-levels');
    const fields=[['price',tr('currentPrice')]];
    if(levels)levels.innerHTML=fields.filter(([key])=>Number(signal[key])>0).map(([key,label])=>detailMetric(label,fmt(signal[key]),key)).join('');
    const note=$('#alert-note');if(note)note.textContent=tr('alertCaution');
    return;
  }
  const side=String(signal.side||'').toUpperCase()==='SHORT'?'SHORT':'LONG';
  const sideNode=$('#plan-side');
  if(sideNode){sideNode.textContent=side;sideNode.className=`side ${side.toLowerCase()}`;}
  const symbolNode=$('#plan-symbol');
  if(symbolNode)symbolNode.textContent=displaySymbol(signal.symbol);
  const priceNode=$('#plan-price');
  if(priceNode)priceNode.textContent=signal.price==null?'—':`${fmt(signal.price)} USDT`;
  const confidence=$('#plan-confidence');
  if(confidence)confidence.textContent=signal.strategy?.experimental?groupStrategyLabel(signal,true):`${tr('confidence')} ${confidenceLabel(signal)} · ${tr('confidenceNote')}`;
  const reference=$('#plan-reference');
  if(reference)reference.textContent=`${tr('tradeNumber')} #${Number(signal.id)} · ${tr('signalFrom')} ${signalDate(signal)}`;
  const headingCoin=$('#plan-heading-coin');
  if(headingCoin){headingCoin.innerHTML=coinIconMarkup(signal.symbol,signal.asset_type);hydrateCoinIcons(headingCoin);}
  const sizing=signal.sizing||{};
  const notes=[];
  if(signal.sizing_error)notes.push(tr(signal.sizing_error==='sizing_refresh_pending'?'sizingRefreshPending':'balanceUnavailable'));
  const requested=Number(sizing.requested_leverage);
  const effective=Number(sizing.effective_leverage);
  if(Number.isFinite(requested)&&Number.isFinite(effective)&&effective<requested)notes.push(tr('levCapped'));
  if(Array.isArray(sizing.errors)&&sizing.errors.includes('position_below_min_contract'))notes.push(tr('minContract'));
  const caveat=$('#plan-caveat');
  if(caveat){caveat.hidden=!notes.length;caveat.textContent=notes.join(' ');}
  const metrics=signalMetrics(signal);
  const levels=$('#plan-levels');
  if(levels)levels.innerHTML=[
    detailMetric(tr('entry'),fmt(signal.entry),'entry'),
    detailMetric(tr('stop'),fmt(signal.stop),'risk'),
    detailMetric(tr('tp1'),fmt(signal.tp1),'target'),
    detailMetric(tr('tp2'),fmt(signal.tp2),'target'),
  ].join('');
  const numbers=$('#plan-numbers');
  if(numbers){
    numbers.innerHTML=[
      detailMetric(tr('positionSize'),metrics?`${fmt(metrics.position)} USDT`:'—'),
      detailMetric(tr('marginRequired'),metrics?`${fmt(metrics.margin)} USDT`:'—'),
      detailMetric(tr('stopRisk'),metrics?`${fmt(metrics.riskUsdt)} USDT`:'—','risk'),
    ].join('');
  }
  const profits=$('#plan-profits');
  if(profits){
    profits.innerHTML=[
      detailMetric(tr('tp1Profit'),profitValue(metrics?.tp1Profit),'profit'),
      detailMetric(tr('tp2Profit'),profitValue(metrics?.tp2Profit),'profit'),
      detailMetric(tr('totalProfit'),profitValue(metrics?.totalProfit),'profit'),
    ].join('');
  }
  const reason=$('#plan-reason');
  if(reason)reason.textContent=reasonLine(signal);
  const action=$('#plan-action');
  const state=signalStatus(signal);
  if(action){
    const stopped=state.status==='stopped';
    const cancelledBeforeEntry=state.status==='cancelled_before_entry';
    const stoppedWithoutEntry=cancelledBeforeEntry&&signal.cancellation_reason==='stop_without_confirmed_entry';
    const cancelled=stopped||cancelledBeforeEntry;
    action.hidden=state.status!=='tp1_reached'&&!cancelled;
    action.classList.toggle('cancelled',cancelled);
    const kicker=action.querySelector(':scope>p');
    const status=$('#plan-action-status');
    const steps=$('#plan-action-steps');
    const note=$('#plan-action-note');
    if(kicker)kicker.textContent=cancelledBeforeEntry?tr('signalCancelled'):(stopped?tr('tradeClosed'):tr('actionNow'));
    if(status)status.textContent=state.label;
    if(steps)steps.innerHTML=cancelledBeforeEntry
      ?`${stoppedWithoutEntry?`<li>${escapeHtml(stopInvalidationReason[language]||stopInvalidationReason.en)}</li>`:signal.strategy?.entry_type==='stop'?`<li>${escapeHtml(groupCancellationReason())}</li>`:`<li>${escapeHtml(tr('entryWasNotReached'))}</li><li>${escapeHtml(tr('tp1ReachedFirst'))}</li>`}<li>${escapeHtml(tr('cancelledWaitNew'))}</li>`
      :(stopped
        ?`<li>${escapeHtml(tr('tradeCancelled'))}</li><li>${escapeHtml(tr('waitNewSignal'))}</li>`
        :`<li>${escapeHtml(tr('takeHalf'))}</li><li>${escapeHtml(tr('moveBreakeven'))}</li><li>${escapeHtml(tr('beReference'))}: <strong>${escapeHtml(fmt(signal.entry))}</strong></li>`);
    if(note){note.hidden=cancelled;note.textContent=cancelled?'':tr('actualEntryNote');}
  }
}
async function loadHomeChart(){
  const frame=$('#chart-frame');
  const context=chartContext();
  const signal=context.signal;
  const timeframe=overviewTimeframe;
  const historicalAt=historicalChartTime(timeframe);
  const request=++chartRequest;
  const warning=$('#chart-error');
  warning.hidden=true;
  frame?.classList.add('loading');
  overviewSymbol=context.symbol;
  syncChartIdentity(overviewSymbol);
  $('#chart-timeframe').textContent=timeframe.toUpperCase();
  $('#chart-price').textContent='—';
  $('#chart-regime').textContent='—';
  try{
    const data=await api(`/api/market/${context.symbol}?timeframe=${timeframe}${historicalAt?`&at=${historicalAt}`:''}`);
    if(request!==chartRequest)return;
    if(!Array.isArray(data)||!data.length)throw new Error('empty chart');
    if(!overviewChart)overviewChart=chartBundle($('#chart'));
    const matches=renderChart(overviewChart,data,signal,`${context.symbol}:${timeframe}:${historicalAt||'latest'}`);
    frame.classList.remove('unavailable');
    const last=data.at(-1);
    const price=$('#chart-price');
    if(price){price.textContent=`${fmt(last?.close)} USDT${historicalAt?` · ${tr('chartHistorical')}`:''}`;price.classList.remove('negative');}
    const regime=$('#chart-regime');
    if(regime){regime.textContent=signal?(matches?regimeLine(signal):tr('chartPriceMismatch')):`BingX · ${displaySymbol(overviewSymbol).replaceAll(' ','')}`;regime.classList.toggle('warning',!matches);}
  }catch{
    if(request!==chartRequest)return;
    frame.classList.add('unavailable');
    warning.textContent=tr('chartUnavailable');
    warning.hidden=false;
  }finally{
    if(request===chartRequest)frame?.classList.remove('loading');
  }
}
function detailMetric(label,value,accent=''){
  return `<div class="detail-metric ${escapeHtml(accent)}"><span>${escapeHtml(label)}</span><strong>${escapeHtml(value)}</strong></div>`;
}
async function openSignalDetail(signalId){
  selectedSignal=signals.find(signal=>String(signal.id)===String(signalId));
  if(!selectedSignal)return;
  chartFollowsSelectedSignal=true;
  selectTimeframe(selectedSignal.timeframe||'4h');
  renderHome();
  showView('overview');
  await loadHomeChart();
}
function showView(name,navTarget=name){
  if(name!=='assistant')window.ucbAdvisor.leaveChat();
  document.querySelectorAll('.view').forEach(view=>view.classList.toggle('active',view.dataset.view===name));
  document.querySelectorAll('.bottom-nav button').forEach(button=>button.classList.toggle('active',button.dataset.target===navTarget));
  window.scrollTo({top:0,behavior:'instant'});
  if(name==='overview')requestAnimationFrame(()=>resizeChart(overviewChart));
  if(name==='settings')refreshDemoAccountIfVisible();
  if(name==='assistant'||name==='diary')window.ucbAdvisor.open(name);
}
function showToast(text){
  const toast=$('#toast');
  toast.textContent=text;
  toast.classList.add('show');
  setTimeout(()=>toast.classList.remove('show'),2600);
}
function signalIdFromLocation(){
  const params=new URLSearchParams(window.location.search);
  const hashParams=new URLSearchParams(window.location.hash.replace(/^#/,''));
  const candidates=[
    params.get('signal_id'),
    params.get('tgWebAppStartParam'),
    tg?.initDataUnsafe?.start_param,
    hashParams.get('signal_id')
  ];
  for(const candidate of candidates){
    const match=String(candidate||'').match(/^(?:signal(?:_id)?[_=-]?)?(\d+)$/i);
    const id=Number(match?.[1]||'');
    if(Number.isSafeInteger(id)&&id>0)return id;
  }
  return 0;
}
function displayableSignals(signals){
  return signals.filter(signal=>isUsdtPair(signal.symbol)&&!['spike','smc','scalp'].includes(signal.source));
}
function replaceSignals(rows){
  const previous=chartFollowsSelectedSignal?selectedSignal:null;
  feedUnavailable=!Array.isArray(rows);
  signals=feedUnavailable?[]:displayableSignals(rows);
  let next=null;
  if(previous){
    const same=signals.find(s=>s.id===previous.id);
    if(same&&(!isSetup(same)||isOpenSetup(same)))next=same;
    else if(isSetup(previous)){
      next=latestMajorSignal(previous.symbol);
      if(!next&&!isOpenSetup(previous))next=same;
    }
    if(next&&next.id!==previous.id)selectTimeframe(next.timeframe||'4h');
  }
  chartFollowsSelectedSignal=Boolean(next);
  selectedSignal=next||preferredSignal();
}

async function load(){
  const requested=pinnedNoSetup?0:signalIdFromLocation();
  const signalsUrl=requested?`/api/signals?signal_id=${encodeURIComponent(requested)}`:'/api/signals';
  const request=++feedRequest;
  const [account,feed]=await Promise.allSettled([api('/api/me'),api(signalsUrl)]);
  if(request!==feedRequest)return;
  if(account.status==='fulfilled')profile=account.value;
  language=profile?.language||tg?.initDataUnsafe?.user?.language_code?.split('-')[0]||'en';
  if(!translations[language])language='en';
  if(!profile){
    replaceSignals(null);
    $('#chart-frame').classList.remove('loading');
    renderHome();
    showToast(tr('profileUnavailable'));
    return;
  }
  replaceSignals(feed.value);
  if(requested){
    const linked=signals.find(signal=>Number(signal.id)===requested);
    if(linked){selectedSignal=linked;chartFollowsSelectedSignal=true;}
  }
  if(!pinnedNoSetup)selectTimeframe(selectedSignal?.timeframe||'4h');
  applyLanguage();
  const firstView=new URLSearchParams(window.location.search).get('view');
  if(firstView==='settings'||firstView==='account')showView('settings');
  if(firstView==='assistant'||firstView==='diary')showView(firstView);
  if($('#overview-view').classList.contains('active'))await loadHomeChart();
}
async function refreshLiveData(){
  if(document.hidden||!profile)return;
  const request=++feedRequest;
  const [account,feed]=await Promise.allSettled([api('/api/me'),api('/api/signals')]);
  if(request!==feedRequest)return;
  if(account.status==='fulfilled')profile=account.value;
  replaceSignals(feed.value);
  if(account.status!=='fulfilled'){
    if(profile.bingx_account?.connected)profile.bingx_account.unavailable=true;
    invalidatePersonalSizing(profile.bingx_account?.connected?'bingx_balance_unavailable':'sizing_refresh_pending');
    showToast(tr('profileUnavailable'));
  }
  renderProfile();
  renderSignals();
  renderMajorMarkets();
  renderHome();
  if($('#overview-view').classList.contains('active'))await loadHomeChart();
}
document.querySelectorAll('.bottom-nav button').forEach(button=>button.addEventListener('click',async()=>{
  showView(button.dataset.target);
  if(button.dataset.target==='overview'){
    if(chartFollowsSelectedSignal){chartFollowsSelectedSignal=false;selectedSignal=preferredSignal();selectTimeframe('4h');renderHome()}
    await loadHomeChart();
  }
}));
document.querySelectorAll('[data-go]').forEach(button=>button.addEventListener('click',()=>showView(button.dataset.go)));
document.querySelectorAll('[data-filter]').forEach(button=>button.addEventListener('click',()=>{activeFilter=button.dataset.filter;renderSignals()}));
$('#signal-preferences-form').addEventListener('change',()=>{
  signalPreferencesDirty=true;
  renderSignalPreferences();
});
$('#signal-preferences-form').addEventListener('submit',event=>{
  event.preventDefault();
  const checked=new FormData(event.currentTarget);
  void saveSignalPreferences({long:checked.getAll('long'),short:checked.getAll('short')});
});
$('#reset-signal-preferences').addEventListener('click',()=>saveSignalPreferences(null));
$('#signal-group').addEventListener('change',event=>{
  const id=event.target.dataset.groupId;if(!id)return;
  if(id==='ALL'){saveGroups(event.target.checked?null:[]);return;}
  const selected=new Set(activeGroups||[]);
  if(event.target.checked)selected.add(id);else selected.delete(id);
  saveGroups([...selected]);
});
$('#reset-signal-filters').addEventListener('click',()=>{activeFilter='ALL';saveGroups(null)});
document.querySelectorAll('#overview-timeframe button').forEach(button=>button.addEventListener('click',async()=>{overviewTimeframe=button.dataset.timeframe;document.querySelectorAll('#overview-timeframe button').forEach(item=>item.classList.toggle('selected',item===button));await loadHomeChart()}));
document.querySelectorAll('#detail-timeframe button').forEach(button=>button.addEventListener('click',async()=>{detailTimeframe=button.dataset.timeframe;document.querySelectorAll('#detail-timeframe button').forEach(item=>item.classList.toggle('selected',item===button));await loadHomeChart()}));
['#signal-preview','#signal-history','#overview-view'].forEach(selector=>{
  const node=$(selector);
  if(!node)return;
  node.addEventListener('click',event=>{
    if(event.target.closest('[data-empty-action]')){requestPlan();return}
    const card=event.target.closest('[data-signal-id]');
    if(card)openSignalDetail(card.dataset.signalId);
  });
});
$('#language').addEventListener('change',async event=>{const previous=language;const next=event.target.value;language=next;applyLanguage();try{await api('/api/settings',{method:'PATCH',body:JSON.stringify({language:next})});if(profile)profile.language=next;}catch(error){language=previous;applyLanguage();showToast(tr('saveFailed'))}});
$('#settings-form').addEventListener('input',()=>{settingsDirty=true;renderSettingsStatus();renderRiskBudget();});
$('#account-discard').addEventListener('click',()=>{settingsDirty=false;$('#form-status').textContent='';renderProfile();});
$('#settings-form').addEventListener('submit',async event=>{
  event.preventDefault();if(settingsBusy)return;
  const payload={...(profile?.bingx_account?.connected?{}:{deposit:Number($('#deposit-input').value)}),risk_pct:Number($('#risk-input').value),leverage:Number($('#leverage-input').value),margin:document.querySelector('input[name=margin]:checked').value};
  const status=$('#form-status');settingsBusy=true;renderSettingsStatus();
  try{
    await api('/api/settings',{method:'PATCH',body:JSON.stringify(payload)});
    Object.assign(profile,payload);settingsDirty=false;invalidatePersonalSizing();
    renderProfile();renderHome();status.classList.remove('error');status.textContent=tr('saved');showToast(tr('saved'));
    try{
      await reloadPersonalSignals();
    }catch(error){status.textContent=tr('settingsSavedFeedPending');}
  }catch(error){status.classList.add('error');status.textContent=tr('saveFailed');showToast(tr('saveFailed'));}
  finally{settingsBusy=false;renderSettingsStatus(false);}
});
$('#bingx-referral-link').addEventListener('click',openBingxReferral);
$('#referral-form').addEventListener('submit',submitReferral);
function setPaymentState(state, until=''){
  const node=$('#payment-state');
  if(!node)return;
  node.dataset.state=state;
  node.dataset.until=until||'';
  if(state==='waiting')node.textContent=tr('paymentWaiting');
  else if(state==='mismatch')node.textContent=tr('paymentMismatch');
  else if(state==='open')node.textContent=tr('accessOpenUntil').split('{date}').join(until||'—');
}
function paintPaymentState(){
  const node=$('#payment-state');
  if(node?.dataset.state)setPaymentState(node.dataset.state, node.dataset.until||'');
}
function showPaymentForm(){
  $('#payment-details').hidden=false;
  $('#payment-title').hidden=false;
  $('#payment-form').hidden=false;
  $('#payment-error').hidden=true;
  $('#payment-retry').hidden=true;
  $('#payment-success').hidden=true;
  setPaymentState('waiting');
}
function showPaymentError(message){
  $('#payment-error').textContent=message||tr('paymentFailed');
  $('#payment-error').hidden=false;
  $('#payment-form').hidden=true;
  $('#payment-retry').hidden=false;
  $('#payment-success').hidden=true;
  setPaymentState('mismatch');
}
function showPaymentSuccess(until){
  $('#payment-details').hidden=true;
  $('#payment-title').hidden=true;
  $('#payment-form').hidden=true;
  $('#payment-error').hidden=true;
  $('#payment-retry').hidden=true;
  $('#payment-success').hidden=false;
  const date=until?new Date(until):null;
  const label=date&&!Number.isNaN(date.valueOf())?date.toLocaleDateString(language):'—';
  setPaymentState('open', label);
}
$('#open-bot').addEventListener('click',()=>openBotChat('resume'));
function requestPlan(){openBotChat('plan');}
function openBotChat(action){
  const username=profile?.bot_username;
  if(username){
    const url=`https://t.me/${username}?start=${action}`;
    if(tg?.openTelegramLink)tg.openTelegramLink(url);
    else window.open(url,'_blank','noopener');
    return;
  }
  showToast(tr('requestPlan'));
}
let paymentReturnFocus=null;
function closePayment(){
  $('#payment-sheet').hidden=true;
  document.body.classList.remove('payment-open');
  document.querySelectorAll('.topbar,main,.bottom-nav').forEach(node=>node.inert=false);
  if(paymentReturnFocus?.getClientRects().length)paymentReturnFocus.focus();
  else document.querySelector('.bottom-nav button.active')?.focus();
}
async function openPayment(){
  const sheet=$('#payment-sheet');
  if(!sheet)return;
  paymentReturnFocus=document.activeElement;
  sheet.hidden=false;
  document.body.classList.add('payment-open');
  document.querySelectorAll('.topbar,main,.bottom-nav').forEach(node=>node.inert=true);
  $('#payment-close').setAttribute('aria-label',({ru:'Закрыть',en:'Close',de:'Schließen',fr:'Fermer',es:'Cerrar'})[language]||'Close');
  $('#payment-close').focus();
  showPaymentForm();
  try{
    profile=await api('/api/me');
    renderProfile();
  }catch(error){}
  $('#payment-amount').textContent=profile?.payment_amount_usdt||'—';
  $('#payment-address').textContent=profile?.payment_wallet||'—';
  $('#payment-network').textContent=profile?.payment_network||'';
  if(!profile?.payment_wallet)showPaymentError(tr('paymentFailed'));
}
async function copyPaymentAddress(){
  const text=$('#payment-address').textContent||'';
  if(!text||text==='—')return;
  try{await navigator.clipboard.writeText(text)}
  catch(error){
    const input=document.createElement('textarea');
    input.value=text;
    document.body.append(input);
    input.select();
    document.execCommand('copy');
    input.remove();
  }
  showToast(tr('copied'));
}
async function submitPayment(event){
  event.preventDefault();
  const submit=$('#payment-form button[type=submit]');
  if(submit.disabled)return;
  submit.disabled=true;
  $('#payment-form').setAttribute('aria-busy','true');
  const tx_hash=$('#payment-hash').value.trim();
  setPaymentState('waiting');
  try{
    const response=await fetch('/api/payment',{method:'POST',headers,body:JSON.stringify({tx_hash})});
    const body=await response.json().catch(()=>({}));
    if(!response.ok||body.access_open!==true){
      showPaymentError(tr('paymentFailed'));
      return;
    }
    const paidUntil=body.paid_until?new Date(body.paid_until*1000).toISOString():profile.paid_until;
    showPaymentSuccess(paidUntil);
    profile={...profile,has_paid_access:true,paid_until:paidUntil};
    renderProfile();
  }catch(error){
    showPaymentError(tr('paymentFailed'));
  }finally{
    submit.disabled=false;
    $('#payment-form').removeAttribute('aria-busy');
  }
}
$('#payment-button').addEventListener('click',openPayment);
document.querySelectorAll('.paywall-button').forEach(button=>button.addEventListener('click',openPayment));
$('#payment-copy').addEventListener('click',copyPaymentAddress);
$('#payment-form').addEventListener('submit',submitPayment);
$('#payment-retry').addEventListener('click',()=>{showPaymentForm();$('#payment-hash').focus()});
$('#payment-close').addEventListener('click',closePayment);
$('#payment-sheet').addEventListener('click',event=>{if(event.target.id==='payment-sheet')closePayment()});
document.addEventListener('keydown',event=>{
  if($('#payment-sheet').hidden)return;
  if(event.key==='Escape'){event.preventDefault();closePayment();return;}
  if(event.key!=='Tab')return;
  const controls=[...$('#payment-panel').querySelectorAll('button:not(:disabled),input:not(:disabled)')].filter(el=>el.getClientRects().length);
  const first=controls[0],last=controls[controls.length-1];
  if(event.shiftKey&&document.activeElement===first){event.preventDefault();last?.focus();}
  else if(!event.shiftKey&&(document.activeElement===last||!controls.includes(document.activeElement))){event.preventDefault();first?.focus();}
});
$('#refresh').addEventListener('click',async()=>{
  const view=$('.view.active')?.dataset.view;
  if(view==='assistant'&&($('#advisor .ua-form')||$('#advisor textarea')?.value))return;
  if(view==='assistant'||view==='diary')return window.ucbAdvisor.open(view);
  if(profile)await refreshLiveData();else await load();
});
window.addEventListener('resize',()=>resizeChart(overviewChart));
tg?.setHeaderColor?.('#0b1019');
tg?.setBackgroundColor?.('#0b1019');
load();
setInterval(refreshLiveData,60000);
setInterval(refreshDemoAccountIfVisible,60000);
document.addEventListener('visibilitychange',refreshDemoAccountIfVisible);


function renderSignalPreferences(){
  const panel=$('#signal-preferences-panel');
  panel.hidden=!profile?.signal_direction_pilot;
  if(panel.hidden)return;
  const selected=profile.signal_preferences??null;
  const form=$('#signal-preferences-form');
  form.setAttribute('aria-busy',String(signalPreferencesBusy));
  for(const input of form.querySelectorAll('input')){
    if(!signalPreferencesDirty&&!signalPreferencesBusy)input.checked=Boolean(selected?.[input.name]?.includes(input.value));
    input.disabled=signalPreferencesBusy;
  }
  form.querySelector('button[type=submit]').disabled=signalPreferencesBusy;
  $('#reset-signal-preferences').disabled=signalPreferencesBusy||(!selected&&!signalPreferencesDirty);
  const status=signalPreferencesDirty?'signalPrefsDirty':selected===null?'signalPrefsLegacy':
    selected.long.length||selected.short.length?'signalPrefsActive':'signalPrefsPaused';
  $('#signal-preferences-status').textContent=tr(status);
}

async function saveSignalPreferences(selection){
  if(signalPreferencesBusy||!profile?.signal_direction_pilot)return;
  signalPreferencesBusy=true;
  renderSignalPreferences();
  try{
    const saved=await api('/api/settings',{method:'PATCH',body:JSON.stringify({signal_preferences:selection})});
    profile.signal_preferences=saved.signal_preferences;
    signalPreferencesDirty=false;
    showToast(tr('saved'));
  }catch(error){
    showToast(tr('saveFailed'));
  }finally{
    signalPreferencesBusy=false;
    renderSignalPreferences();
    renderSignals();
  }
}

async function saveGroups(next){
  if(groupBusy)return;
  groupBusy=true;renderSignals();
  try{
    await api('/api/settings',{method:'PATCH',body:JSON.stringify({signal_groups:next})});
    activeGroups=next;profile.signal_groups=next;
    try{await reloadPersonalSignals();showToast(tr('saved'));}
    catch{showToast(tr('settingsSavedFeedPending'));}
  }catch(error){showToast(tr('saveFailed'));}
  finally{groupBusy=false;renderSignals();renderHome();renderMajorMarkets();renderAccount();}
}

function accountMoney(value){
  if(value==null||!Number.isFinite(Number(value)))return '—';
  const n=Number(value);return n.toLocaleString(language,{minimumFractionDigits:2,maximumFractionDigits:n>0&&n<.01?8:2});
}
function renderSettingsStatus(showDirty=true){
  $('#account-save').disabled=settingsBusy||accountBusy;
  $('#account-discard').hidden=!settingsDirty;
  $('#account-discard').disabled=settingsBusy;
  $('#settings-form').setAttribute('aria-busy',String(settingsBusy));
  $('#settings-form').querySelectorAll('input').forEach(input=>{input.disabled=settingsBusy||accountBusy||(input.id==='deposit-input'&&Boolean(profile?.bingx_account?.connected));});
  $('#account-connect').disabled=accountBusy||balanceBusy||settingsBusy;
  $('#account-disconnect').disabled=accountBusy||balanceBusy||settingsBusy;
  if(settingsDirty&&showDirty){$('#form-status').classList.remove('error');$('#form-status').textContent=tr('unsavedChanges');}
}
function renderRiskBudget(){
  const account=profile?.bingx_account||{};
  const raw=account.connected?(account.unavailable?null:profile?.deposit):$('#deposit-input').value;
  const risk=Number($('#risk-input').value);
  const valid=raw!=null&&raw!==''&&Number.isFinite(Number(raw))&&Number(raw)>=0&&risk>=.1&&risk<=5;
  $('#account-risk-amount').textContent=valid?tr('riskAmount').replace('{amount}',accountMoney(Number(raw)*risk/100)):tr('riskAmountUnavailable');
}
function renderAccount(){
  renderDemoAccount();
  if(!profile)return;
  const account=profile.bingx_account||{};
  const connected=Boolean(account.connected),unavailable=connected&&account.unavailable;
  const name=profile.first_name||'Trader';
  $('#account-name').textContent=name;
  $('#account-avatar').textContent=Array.from(name.trim()).slice(0,1).join('').toLocaleUpperCase(language)||'U';
  const badge=$('#account-connection-badge');
  badge.textContent=unavailable?tr('marketOffline'):(connected?'BingX · '+tr('accountConnected'):tr('accountDisconnected'));
  badge.dataset.state=unavailable?'unavailable':connected?'connected':'disconnected';
  $('#account-balance-label').textContent=tr(connected?'futuresBalance':'manualBalance');
  $('#account-balance').textContent=accountMoney(unavailable?null:profile.deposit);
  $('#account-balance-note').textContent=tr(unavailable?'balanceUnavailable':!connected?'manualBalanceNote':Number(profile.deposit)===0?'emptyBalanceNote':'syncedBalanceNote');
  const checked=account.checked_at?new Date(account.checked_at):null;
  $('#account-balance-updated').textContent=connected&&checked&&!Number.isNaN(checked.valueOf())?tr('balanceUpdated').replace('{time}',checked.toLocaleString(language,{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})):'';
  $('#account-refresh').hidden=!connected;
  $('#account-refresh').disabled=balanceBusy||accountBusy;
  $('#account-refresh').textContent=tr(balanceBusy?'refreshingBalance':'refreshBalance');
  $('#account-connection-title').textContent=tr(connected?'manageConnection':'connectAccount');
  $('#account-status').textContent=unavailable?tr('balanceUnavailable'):(connected?`${tr('accountConnected')} · ••••${account.key_hint||''}`:tr('accountDisconnected'));
  $('#account-disconnect').hidden=!connected;
  $('#account-disconnect').disabled=accountBusy||balanceBusy||settingsBusy;
  $('#account-connect').disabled=accountBusy||balanceBusy||settingsBusy;
  $('#account-connect').textContent=tr(accountBusy?'connectingAccount':'connectAccount');
  $('#manual-deposit-field').hidden=connected;
  $('#deposit-input').disabled=connected;
  const groups=profile.signal_groups?.filter(id=>activeMarketGroups().has(id))??null;
  $('#account-group-summary').textContent=groups==null?tr('allGroups'):groups.length?tr('selectedGroupCount').replace('{count}',groups.length):tr('noGroupsSelected');
  renderSettingsStatus();renderRiskBudget();
}
function invalidatePersonalSizing(reason='sizing_refresh_pending'){
  for(const signal of signals){signal.sizing=null;signal.sizing_error=reason;}
  if(selectedSignal){selectedSignal.sizing=null;selectedSignal.sizing_error=reason;}
}
async function reloadPersonalSignals(){
  const request=++feedRequest;
  try{
    const rows=await api('/api/signals');
    if(request===feedRequest)replaceSignals(rows);
  }catch(error){
    if(request===feedRequest)replaceSignals(null);
    throw error;
  }finally{
    if(request===feedRequest){renderHome();renderSignals();renderMajorMarkets();}
  }
}
$('#account-refresh').addEventListener('click',async()=>{
  if(balanceBusy||accountBusy)return;
  balanceBusy=true;renderAccount();
  try{
    const fresh=await api('/api/me');
    profile={...profile,deposit:fresh.deposit,bingx_account:fresh.bingx_account};
    invalidatePersonalSizing();renderProfile();renderHome();
    try{await reloadPersonalSignals();}catch(error){}
    showToast(tr(profile.bingx_account?.unavailable?'balanceUnavailable':'balanceLoaded'));
  }catch(error){
    if(profile?.bingx_account?.connected){profile.deposit=null;profile.bingx_account.unavailable=true;}
    invalidatePersonalSizing('bingx_balance_unavailable');renderProfile();renderHome();showToast(tr('balanceUnavailable'));
  }finally{balanceBusy=false;renderAccount();}
});

$('#account-form').addEventListener('submit',async event=>{
  event.preventDefault();if(accountBusy)return;
  const payload={api_key:$('#account-key').value,api_secret:$('#account-secret').value};
  // Clear secrets immediately; never put them in application storage or profile state.
  $('#account-key').value='';$('#account-secret').value='';
  accountBusy=true;renderAccount();
  try{
    const account=await api('/api/bingx-account',{method:'POST',body:JSON.stringify(payload)});
    profile.bingx_account=account;profile.deposit=account.balance;$('#account-connection').open=false;
    invalidatePersonalSizing();renderProfile();renderHome();showToast(tr('accountConnected'));
    try{await reloadPersonalSignals();}catch(error){}
  }catch(error){showToast(tr('accountFailed'));}
  finally{payload.api_key='';payload.api_secret='';accountBusy=false;renderAccount();}
});

$('#account-disconnect').addEventListener('click',async()=>{
  if(accountBusy)return;accountBusy=true;renderAccount();
  try{
    await api('/api/bingx-account',{method:'DELETE'});
    profile.bingx_account={connected:false};renderProfile();showToast(tr('accountDisconnected'));
  }catch(error){showToast(tr('saveFailed'));}
  finally{accountBusy=false;renderAccount();}
});

function renderDemoAccount(){
  const section=$('#bingx-demo-account');
  section.hidden=!initData;
  if(section.hidden)return;
  const connected=Boolean(demoAccount?.connected);
  const stale=connected&&(demoAccount.stale||demoError==='demoUnavailable');
  const badge=$('#demo-connection-badge');
  badge.dataset.state=stale||demoError?'unavailable':connected?'connected':'disconnected';
  badge.textContent=demoError?tr(demoError):stale?tr('demoStale'):
    connected?tr('accountConnected'):demoAction==='GET'?tr('refreshingBalance'):tr('accountDisconnected');
  $('#demo-balance').textContent=accountMoney(demoAccount?.balance);
  const checked=demoAccount?.checked_at?new Date(demoAccount.checked_at):null;
  $('#demo-balance-updated').textContent=connected&&checked&&!Number.isNaN(checked.valueOf())?
    tr('balanceUpdated').replace('{time}',checked.toLocaleString(language,{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})):'';
  $('#demo-connection-title').textContent=tr(connected?'demoManage':'demoConnect');
  $('#demo-connect').textContent=tr(demoAction==='POST'?'connectingAccount':'demoConnect');
  $('#demo-refresh').textContent=tr(demoAction==='GET'?'refreshingBalance':'refreshBalance');
  for(const id of ['demo-refresh','demo-disconnect'])$(`#${id}`).hidden=!connected;
  for(const id of ['demo-refresh','demo-disconnect','demo-connect','demo-key','demo-secret'])$(`#${id}`).disabled=Boolean(demoAction);
}

async function updateDemoAccount(method, body){
  if(!initData||demoAction)return;
  demoAction=method;demoError='';renderDemoAccount();
  try{
    demoAccount=await api(demoAccountPath,{method,body});
    if(method==='POST'||method==='DELETE')$('#demo-connection').open=false;
  }catch{
    demoError=method==='POST'?'demoFailed':method==='DELETE'?'saveFailed':
      demoAccount?.connected?'demoStale':'demoUnavailable';
  }finally{demoAction='';renderDemoAccount();}
}
function refreshDemoAccountIfVisible(){
  const panel=$('#settings-view');
  if(initData&&!document.hidden&&panel.classList.contains('active'))void updateDemoAccount('GET');
}
$('#demo-refresh').addEventListener('click',()=>updateDemoAccount('GET'));
$('#demo-disconnect').addEventListener('click',()=>updateDemoAccount('DELETE'));
$('#demo-account-form').addEventListener('submit',event=>{
  event.preventDefault();
  if(!initData||demoAction)return;
  const key=$('#demo-key'),secret=$('#demo-secret');
  const body=JSON.stringify({api_key:key.value,api_secret:secret.value});
  key.value='';secret.value='';
  void updateDemoAccount('POST',body);
});

function renderTracking(signal){
  const panel=$('#tracking-panel');
  panel.hidden=!signal||!isOpenSetup(signal);if(panel.hidden)return;
  const button=$('#tracking-button');
  const active=signal.tracking_status==='active';
  const exited=signal.tracking_status==='exited';
  button.textContent=tr(active?'exitTrade':'enterTrade');
  button.disabled=trackingBusy||exited;
  $('#tracking-status').textContent=active?`${tr('trackingOn')} ${tr(signal.execution_state==='tp1_filled'?'orderFilled':signal.execution_state==='order_linked'?'orderLinked':'orderUnverified')}`:(exited?tr('trackingOff'):'');
}

$('#tracking-button').addEventListener('click',async()=>{
  const signal=homeSignal();if(!signal||trackingBusy)return;
  const active=signal.tracking_status!=='active';
  trackingBusy=true;renderTracking(signal);
  try{
    const result=await api(`/api/signals/${Number(signal.id)}/tracking`,{method:'PATCH',body:JSON.stringify({active})});
    Object.assign(signal,result);showToast(tr(active?'trackingOn':'trackingOff'));
  }catch(error){showToast(tr('trackingFailed'));}
  finally{trackingBusy=false;renderTracking(homeSignal());renderSignals();}
});

document.getElementById('ua-settings').onclick=()=>{window.ucbAdvisor.configure();showView('assistant')};
document.getElementById('ua-signal').onclick=()=>{
  const id=homeSignal()?.id;
  if(!id)return;
  window.ucbAdvisor.prefill('Разбери сигнал #'+id);
  showView('assistant');
};
